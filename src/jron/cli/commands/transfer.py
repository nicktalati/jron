import json
from collections.abc import Mapping
from typing import TextIO

import click

from jron.cli.context import get_schema, resolve_activity_filter
from jron.core.db import import_entries_batch, open_connection, query_entries
from jron.core.entry import Entry
from jron.core.entry_codec import EntryCodecError, decode_entry_dict
from jron.core.paths import db_path
from jron.core.time import resolve_since

_IMPORT_BATCH_SIZE = 1000


@click.command()
@click.option("--activity", default=None, help="Filter by activity name")
@click.option("--group", default=None, help="Filter by group name")
@click.option("--last", "last", default=None, help="Filter by duration (e.g. 2d, 12h, 7d)")
@click.pass_context
def export(ctx: click.Context, activity: str | None, group: str | None, last: str | None) -> None:
    """Export entries as JSONL to stdout."""
    schema = get_schema(ctx)
    activities = resolve_activity_filter(schema, activity=activity, group=group)

    try:
        since = resolve_since(last)
    except ValueError as e:
        raise click.ClickException(str(e))

    with open_connection(db_path()) as conn:
        entries = query_entries(conn, activities=activities, since=since)

    for entry in entries:
        click.echo(json.dumps(entry.to_dict()))


@click.command("import")
@click.argument("file", type=click.File("r"))
@click.option(
    "--strict/--best-effort",
    default=False,
    help="Stop on first invalid line instead of skipping malformed entries.",
)
def import_entries(file: TextIO, strict: bool) -> None:
    """Import entries from JSONL. Duplicates are skipped; invalid lines can be skipped."""
    imported = 0
    duplicates = 0
    invalid = 0
    pending: list[Entry] = []

    with open_connection(db_path()) as conn:
        def flush_pending(*, commit: bool) -> None:
            nonlocal imported, duplicates
            if not pending:
                return
            if commit:
                with conn:
                    inserted_count, duplicate_count = import_entries_batch(conn, pending)
            else:
                inserted_count, duplicate_count = import_entries_batch(conn, pending)
            imported += inserted_count
            duplicates += duplicate_count
            pending.clear()

        if strict:
            lineno = 0
            try:
                with conn:
                    for lineno, line in enumerate(file, 1):
                        line = line.strip()
                        if not line:
                            continue
                        loaded = json.loads(line)
                        if not isinstance(loaded, Mapping):
                            raise EntryCodecError("entry must be a JSON object")
                        entry = decode_entry_dict(loaded, strict=True)
                        pending.append(entry)
                        if len(pending) >= _IMPORT_BATCH_SIZE:
                            flush_pending(commit=False)
                    flush_pending(commit=False)
            except (json.JSONDecodeError, EntryCodecError, TypeError, ValueError) as e:
                raise click.ClickException(f"line {lineno}: invalid entry: {e}")
        else:
            for lineno, line in enumerate(file, 1):
                line = line.strip()
                if not line:
                    continue
                try:
                    loaded = json.loads(line)
                    if not isinstance(loaded, Mapping):
                        raise EntryCodecError("entry must be a JSON object")
                    entry = decode_entry_dict(loaded, strict=False)
                except (json.JSONDecodeError, EntryCodecError, TypeError, ValueError):
                    invalid += 1
                    continue

                pending.append(entry)
                if len(pending) >= _IMPORT_BATCH_SIZE:
                    flush_pending(commit=True)
            flush_pending(commit=True)

    msg = f"Imported {imported} entries, skipped {duplicates} duplicates"
    if invalid:
        msg += f", skipped {invalid} invalid lines"
    click.echo(msg + ".")
