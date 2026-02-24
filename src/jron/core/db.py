import json
import sqlite3
from collections.abc import Iterable, Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path

from jron.core.entry import Entry
from jron.core.entry_codec import decode_entry_row, encode_entry_for_storage


def _connect(db_path: Path) -> sqlite3.Connection:
    """Open the database, creating the table if needed."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS entries (
            id TEXT PRIMARY KEY,
            timestamp TEXT NOT NULL,
            activity TEXT NOT NULL,
            tags TEXT NOT NULL DEFAULT '[]',
            fields TEXT NOT NULL DEFAULT '{}'
        )
        """
    )
    conn.execute("CREATE INDEX IF NOT EXISTS idx_entries_activity ON entries(activity)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_entries_timestamp ON entries(timestamp)")
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_entries_activity_timestamp"
        " ON entries(activity, timestamp)"
    )
    return conn


@contextmanager
def open_connection(db_path: Path) -> Iterator[sqlite3.Connection]:
    """Open a database connection and always close it."""
    conn = _connect(db_path)
    try:
        yield conn
    finally:
        conn.close()


def insert_entry(conn: sqlite3.Connection, entry: Entry) -> None:
    """Insert one entry without committing."""
    conn.execute(
        "INSERT INTO entries (id, timestamp, activity, tags, fields) VALUES (?, ?, ?, ?, ?)",
        encode_entry_for_storage(entry),
    )


def query_entries(
    conn: sqlite3.Connection,
    *,
    activities: Sequence[str] | None = None,
    since: str | None = None,
) -> list[Entry]:
    """Query entries, optionally filtered by activities and/or a timestamp cutoff.

    Timestamp comparisons use SQLite's unixepoch conversion, so ordering and
    cutoffs are based on absolute time even when UTC offsets differ.
    """
    query = "SELECT id, timestamp, activity, tags, fields FROM entries"
    conditions: list[str] = []
    params: list[str] = []

    if activities:
        placeholders = ", ".join("?" * len(activities))
        conditions.append(f"activity IN ({placeholders})")
        params.extend(activities)

    if since:
        conditions.append("unixepoch(timestamp) >= unixepoch(?)")
        params.append(since)

    if conditions:
        query += " WHERE " + " AND ".join(conditions)

    query += (
        " ORDER BY "
        "CASE WHEN unixepoch(timestamp) IS NULL THEN 1 ELSE 0 END, "
        "unixepoch(timestamp) DESC, "
        "timestamp DESC"
    )

    entries: list[Entry] = []
    for row in conn.execute(query, params).fetchall():
        entry = decode_entry_row(row)
        if entry is not None:
            entries.append(entry)
    return entries


def _insert_or_ignore(conn: sqlite3.Connection, entry: Entry) -> bool:
    cursor = conn.execute(
        "INSERT OR IGNORE INTO entries (id, timestamp, activity, tags, fields)"
        " VALUES (?, ?, ?, ?, ?)",
        encode_entry_for_storage(entry),
    )
    return cursor.rowcount > 0


def import_entries_batch(conn: sqlite3.Connection, entries: Iterable[Entry]) -> tuple[int, int]:
    """Insert many entries without committing.

    Returns a tuple of (inserted_count, duplicate_count).
    """
    inserted = 0
    duplicates = 0
    for entry in entries:
        if _insert_or_ignore(conn, entry):
            inserted += 1
        else:
            duplicates += 1
    return inserted, duplicates


def query_by_id_prefix(conn: sqlite3.Connection, prefix: str) -> list[Entry]:
    """Find entries whose UUID starts with the given prefix."""
    rows = conn.execute(
        "SELECT id, timestamp, activity, tags, fields FROM entries"
        " WHERE substr(id, 1, length(?)) = ?",
        (prefix, prefix),
    ).fetchall()
    entries: list[Entry] = []
    for row in rows:
        entry = decode_entry_row(row)
        if entry is not None:
            entries.append(entry)
    return entries


def query_latest_entry(
    conn: sqlite3.Connection, *, activity: str | None = None
) -> Entry | None:
    """Return the most recent entry, optionally filtered by activity."""
    query = "SELECT id, timestamp, activity, tags, fields FROM entries"
    params: list[str] = []
    if activity:
        query += " WHERE activity = ?"
        params.append(activity)
    query += (
        " ORDER BY "
        "CASE WHEN unixepoch(timestamp) IS NULL THEN 1 ELSE 0 END, "
        "unixepoch(timestamp) DESC, "
        "timestamp DESC "
        "LIMIT 1"
    )
    rows = conn.execute(query, params).fetchall()
    if not rows:
        return None
    return decode_entry_row(rows[0])


def delete_entry(conn: sqlite3.Connection, entry_id: str) -> None:
    """Delete an entry by its exact UUID."""
    conn.execute("DELETE FROM entries WHERE id = ?", (entry_id,))


def update_entry(conn: sqlite3.Connection, entry: Entry) -> None:
    """Update an existing entry's timestamp, tags, and fields."""
    conn.execute(
        "UPDATE entries SET timestamp = ?, tags = ?, fields = ? WHERE id = ?",
        (entry.timestamp, json.dumps(entry.tags), json.dumps(entry.fields), entry.id),
    )


def query_all_tags(
    conn: sqlite3.Connection,
    *,
    activities: Sequence[str] | None = None,
) -> list[str]:
    """Return all tags from all entries as a flat list.

    Rows with invalid JSON in the tags column are silently skipped so that
    malformed historical data cannot crash the read path.
    """
    inner = "SELECT tags FROM entries WHERE json_valid(tags)"
    params: list[str] = []
    if activities:
        placeholders = ", ".join("?" * len(activities))
        inner += f" AND activity IN ({placeholders})"
        params.extend(activities)
    query = f"SELECT j.value FROM ({inner}) AS e, json_each(e.tags) AS j"
    rows = conn.execute(query, params).fetchall()
    return [str(row[0]) for row in rows]
