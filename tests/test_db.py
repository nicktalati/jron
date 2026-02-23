from pathlib import Path

from jron.core.db import (
    delete_entry,
    import_entries_batch,
    insert_entry,
    open_connection,
    query_all_tags,
    query_by_id_prefix,
    query_entries,
    query_latest_entry,
    update_entry,
)
from jron.core.entry import Entry


class TestDatabase:
    def test_insert_and_query(self, tmp_path: Path) -> None:
        with open_connection(tmp_path / "test.db") as conn:
            e = Entry.new(
                "run",
                {"miles": 4.2},
                tags=["outdoor"],
                timestamp="2026-02-17T12:00:00-05:00",
            )
            with conn:
                insert_entry(conn, e)

            entries = query_entries(conn)
            assert len(entries) == 1
            assert entries[0].activity == "run"
            assert entries[0].fields == {"miles": 4.2}
            assert entries[0].tags == ["outdoor"]

    def test_query_by_activity(self, tmp_path: Path) -> None:
        with open_connection(tmp_path / "test.db") as conn:
            with conn:
                insert_entry(
                    conn,
                    Entry.new("run", {"miles": 3.0}, timestamp="2026-02-17T12:00:00-05:00"),
                )
                insert_entry(
                    conn,
                    Entry.new("climb", {"sends": 5}, timestamp="2026-02-17T12:01:00-05:00"),
                )
                insert_entry(
                    conn,
                    Entry.new("run", {"miles": 4.0}, timestamp="2026-02-17T12:02:00-05:00"),
                )

            runs = query_entries(conn, activities=["run"])
            assert len(runs) == 2
            assert all(e.activity == "run" for e in runs)

    def test_query_ordered_by_timestamp_desc(self, tmp_path: Path) -> None:
        with open_connection(tmp_path / "test.db") as conn:
            with conn:
                insert_entry(
                    conn,
                    Entry.new("run", {}, timestamp="2026-02-15T12:00:00-05:00"),
                )
                insert_entry(
                    conn,
                    Entry.new("run", {}, timestamp="2026-02-17T12:00:00-05:00"),
                )
                insert_entry(
                    conn,
                    Entry.new("run", {}, timestamp="2026-02-16T12:00:00-05:00"),
                )

            entries = query_entries(conn)
            timestamps = [e.timestamp for e in entries]
            assert timestamps == sorted(timestamps, reverse=True)

    def test_query_uses_absolute_time_across_offsets(self, tmp_path: Path) -> None:
        with open_connection(tmp_path / "test.db") as conn:
            with conn:
                # 05:30 UTC
                insert_entry(
                    conn,
                    Entry(
                        id="older",
                        timestamp="2026-11-01T01:30:00-04:00",
                        activity="run",
                        tags=[],
                        fields={},
                    ),
                )
                # 06:15 UTC (later absolute time despite lower local clock hour/minute)
                insert_entry(
                    conn,
                    Entry(
                        id="newer",
                        timestamp="2026-11-01T01:15:00-05:00",
                        activity="run",
                        tags=[],
                        fields={},
                    ),
                )

            entries = query_entries(conn)
            assert [entry.id for entry in entries] == ["newer", "older"]

            since = "2026-11-01T01:45:00-04:00"  # 05:45 UTC
            filtered = query_entries(conn, since=since)
            assert [entry.id for entry in filtered] == ["newer"]

    def test_import_idempotent(self, tmp_path: Path) -> None:
        with open_connection(tmp_path / "test.db") as conn:
            e = Entry.new("run", {"miles": 4.2}, timestamp="2026-02-17T12:00:00-05:00")
            with conn:
                inserted, duplicates = import_entries_batch(conn, [e])
            assert inserted == 1
            assert duplicates == 0

            with conn:
                inserted, duplicates = import_entries_batch(conn, [e])  # duplicate
            assert inserted == 0
            assert duplicates == 1

            entries = query_entries(conn)
            assert len(entries) == 1

    def test_import_entries_batch(self, tmp_path: Path) -> None:
        with open_connection(tmp_path / "test.db") as conn:
            e1 = Entry.new("run", {"miles": 3.0}, timestamp="2026-02-17T12:00:00-05:00")
            e2 = Entry.new("run", {"miles": 4.0}, timestamp="2026-02-17T12:01:00-05:00")
            with conn:
                inserted, duplicates = import_entries_batch(conn, [e1, e2, e1])

            assert inserted == 2
            assert duplicates == 1
            assert len(query_entries(conn)) == 2

    def test_query_all_tags(self, tmp_path: Path) -> None:
        with open_connection(tmp_path / "test.db") as conn:
            with conn:
                insert_entry(
                    conn,
                    Entry.new(
                        "run",
                        {},
                        tags=["outdoor", "cold"],
                        timestamp="2026-02-17T12:00:00-05:00",
                    ),
                )
                insert_entry(
                    conn,
                    Entry.new(
                        "run",
                        {},
                        tags=["outdoor"],
                        timestamp="2026-02-17T12:01:00-05:00",
                    ),
                )
                insert_entry(
                    conn,
                    Entry.new(
                        "climb",
                        {},
                        tags=[],
                        timestamp="2026-02-17T12:02:00-05:00",
                    ),
                )

            tags = query_all_tags(conn)
            assert sorted(tags) == ["cold", "outdoor", "outdoor"]

    def test_query_all_tags_skips_invalid_json(self, tmp_path: Path) -> None:
        with open_connection(tmp_path / "test.db") as conn:
            with conn:
                # Valid row
                insert_entry(
                    conn,
                    Entry.new(
                        "run",
                        {},
                        tags=["outdoor"],
                        timestamp="2026-02-17T12:00:00-05:00",
                    ),
                )
                # Row with broken JSON in tags column
                conn.execute(
                    "INSERT INTO entries (id, timestamp, activity, tags, fields)"
                    " VALUES (?, ?, ?, ?, ?)",
                    ("bad", "2026-02-17T12:01:00-05:00", "run", "not-json{", "{}"),
                )

            tags = query_all_tags(conn)
            assert tags == ["outdoor"]

    def test_query_all_tags_coerces_scalar_json(self, tmp_path: Path) -> None:
        with open_connection(tmp_path / "test.db") as conn:
            with conn:
                conn.execute(
                    "INSERT INTO entries (id, timestamp, activity, tags, fields)"
                    " VALUES (?, ?, ?, ?, ?)",
                    ("x", "2026-02-17T12:00:00-05:00", "run", '"oops"', "{}"),
                )

            tags = query_all_tags(conn)
            assert tags == ["oops"]

    def test_query_entries_normalizes_malformed_tags_and_fields(self, tmp_path: Path) -> None:
        with open_connection(tmp_path / "test.db") as conn:
            with conn:
                conn.execute(
                    "INSERT INTO entries (id, timestamp, activity, tags, fields)"
                    " VALUES (?, ?, ?, ?, ?)",
                    ("x", "2026-02-17T12:00:00-05:00", "run", "1", "[1,2]"),
                )

            entries = query_entries(conn)
            assert len(entries) == 1
            assert entries[0].tags == ["1"]
            assert entries[0].fields == {}

    def test_creates_parent_dirs(self, tmp_path: Path) -> None:
        db_path = tmp_path / "nested" / "dirs" / "test.db"
        with open_connection(db_path):
            assert db_path.exists()

    def test_query_by_id_prefix(self, tmp_path: Path) -> None:
        with open_connection(tmp_path / "test.db") as conn:
            e1 = Entry(
                id="aaaa1111-0000-0000-0000-000000000000",
                timestamp="2026-02-17T12:00:00-05:00",
                activity="run",
            )
            e2 = Entry(
                id="aaaa2222-0000-0000-0000-000000000000",
                timestamp="2026-02-17T12:01:00-05:00",
                activity="climb",
            )
            e3 = Entry(
                id="bbbb1111-0000-0000-0000-000000000000",
                timestamp="2026-02-17T12:02:00-05:00",
                activity="run",
            )
            with conn:
                insert_entry(conn, e1)
                insert_entry(conn, e2)
                insert_entry(conn, e3)

            assert len(query_by_id_prefix(conn, "aaaa")) == 2
            assert len(query_by_id_prefix(conn, "aaaa1")) == 1
            assert query_by_id_prefix(conn, "aaaa1")[0].id == e1.id
            assert len(query_by_id_prefix(conn, "bbbb")) == 1
            assert len(query_by_id_prefix(conn, "cccc")) == 0

    def test_query_latest_entry(self, tmp_path: Path) -> None:
        with open_connection(tmp_path / "test.db") as conn:
            with conn:
                insert_entry(
                    conn,
                    Entry.new("run", {}, timestamp="2026-02-15T12:00:00-05:00"),
                )
                insert_entry(
                    conn,
                    Entry.new("climb", {}, timestamp="2026-02-17T12:00:00-05:00"),
                )
                insert_entry(
                    conn,
                    Entry.new("run", {}, timestamp="2026-02-16T12:00:00-05:00"),
                )

            latest = query_latest_entry(conn)
            assert latest is not None
            assert latest.activity == "climb"

            latest_run = query_latest_entry(conn, activity="run")
            assert latest_run is not None
            assert latest_run.activity == "run"
            assert "2026-02-16" in latest_run.timestamp

            assert query_latest_entry(conn, activity="swim") is None

    def test_delete_entry(self, tmp_path: Path) -> None:
        with open_connection(tmp_path / "test.db") as conn:
            e = Entry.new("run", {"miles": 4.2}, timestamp="2026-02-17T12:00:00-05:00")
            with conn:
                insert_entry(conn, e)
            assert len(query_entries(conn)) == 1

            with conn:
                delete_entry(conn, e.id)
            assert len(query_entries(conn)) == 0

    def test_update_entry(self, tmp_path: Path) -> None:
        with open_connection(tmp_path / "test.db") as conn:
            e = Entry.new(
                "run", {"miles": 4.2}, tags=["outdoor"], timestamp="2026-02-17T12:00:00-05:00"
            )
            with conn:
                insert_entry(conn, e)

            updated = Entry(
                id=e.id,
                timestamp=e.timestamp,
                activity=e.activity,
                tags=["outdoor", "pr"],
                fields={"miles": 5.0},
            )
            with conn:
                update_entry(conn, updated)

            entries = query_entries(conn)
            assert len(entries) == 1
            assert entries[0].fields == {"miles": 5.0}
            assert entries[0].tags == ["outdoor", "pr"]

    def test_query_all_tags_filtered_by_activities(self, tmp_path: Path) -> None:
        with open_connection(tmp_path / "test.db") as conn:
            with conn:
                insert_entry(
                    conn,
                    Entry.new("run", {}, tags=["outdoor"], timestamp="2026-02-17T12:00:00-05:00"),
                )
                insert_entry(
                    conn,
                    Entry.new(
                        "climb", {}, tags=["indoor"], timestamp="2026-02-17T12:01:00-05:00"
                    ),
                )

            all_tags = query_all_tags(conn)
            assert sorted(all_tags) == ["indoor", "outdoor"]

            run_tags = query_all_tags(conn, activities=["run"])
            assert run_tags == ["outdoor"]

            multi_tags = query_all_tags(conn, activities=["run", "climb"])
            assert sorted(multi_tags) == ["indoor", "outdoor"]
