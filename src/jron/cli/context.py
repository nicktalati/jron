import sqlite3

import click

from jron.core.db import query_by_id_prefix, query_latest_entry
from jron.core.entry import Entry
from jron.core.paths import schema_path
from jron.core.presentation import format_short_date
from jron.core.schema import Schema, SchemaError, load_schema


def get_schema(ctx: click.Context) -> Schema:
    """Load schema on first access, cached in ctx.obj."""
    if "schema" not in ctx.obj:
        try:
            ctx.obj["schema"] = load_schema(schema_path())
        except SchemaError as e:
            raise click.ClickException(str(e))
    schema: Schema = ctx.obj["schema"]
    return schema


def resolve_entry_ref(
    conn: sqlite3.Connection,
    *,
    ref: str | None,
    last: bool,
    activity: str | None,
) -> Entry:
    """Resolve a prefix or --last flag to a single Entry, or raise ClickException."""
    if not last and activity:
        raise click.ClickException("--activity can only be used with --last")
    if last:
        if ref is not None:
            raise click.ClickException("cannot use both a prefix and --last")
        entry = query_latest_entry(conn, activity=activity)
        if entry is None:
            msg = "no entries found"
            if activity:
                msg += f" for activity '{activity}'"
            raise click.ClickException(msg)
        return entry

    if ref is None:
        raise click.ClickException("provide an entry ID prefix or use --last")

    matches = query_by_id_prefix(conn, ref)
    if len(matches) == 0:
        raise click.ClickException(f"no entry matches prefix '{ref}'")
    if len(matches) == 1:
        return matches[0]

    lines = []
    for match in matches[:10]:
        lines.append(
            f"  {match.id[:8]}  {format_short_date(match.timestamp)}  {match.activity}"
        )
    msg = f"prefix '{ref}' is ambiguous, matches {len(matches)} entries:\n" + "\n".join(lines)
    if len(matches) > 10:
        msg += f"\n  ... and {len(matches) - 10} more"
    msg += "\nUse a longer prefix to narrow it down."
    raise click.ClickException(msg)


def resolve_activity_filter(
    schema: Schema, *, activity: str | None, group: str | None
) -> list[str] | None:
    """Turn --activity/--group CLI options into an activity name list for queries."""
    if activity and group:
        raise click.ClickException("--activity and --group are mutually exclusive")
    if activity:
        if activity not in schema.activities:
            known = ", ".join(sorted(schema.activities.keys()))
            raise click.ClickException(f"unknown activity '{activity}'. Known: {known}")
        return [activity]
    if group:
        if group not in schema.groups:
            known = ", ".join(sorted(schema.groups.keys()))
            raise click.ClickException(f"unknown group '{group}'. Known: {known}")
        names = schema.activities_for_group(group)
        if not names:
            raise click.ClickException(f"no activities in group '{group}'")
        return names
    return None
