import click

from jron.cli.context import get_schema, resolve_activity_filter
from jron.core.db import open_connection, query_entries
from jron.core.paths import db_path
from jron.core.presentation import format_fields, format_short_date
from jron.core.time import resolve_since


@click.command("list")
@click.option("--activity", default=None, help="Filter by activity name")
@click.option("--group", default=None, help="Filter by group name")
@click.option("--last", "last", default=None, help="Filter by duration (e.g. 2d, 12h, 7d)")
@click.pass_context
def list_entries(
    ctx: click.Context, activity: str | None, group: str | None, last: str | None
) -> None:
    """List logged entries."""
    schema = get_schema(ctx)
    activities = resolve_activity_filter(schema, activity=activity, group=group)

    try:
        since = resolve_since(last)
    except ValueError as e:
        raise click.ClickException(str(e))

    with open_connection(db_path()) as conn:
        entries = query_entries(conn, activities=activities, since=since)

    if not entries:
        click.echo("No entries found.")
        return

    max_activity = max(len(e.activity) for e in entries)

    for entry in entries:
        short_id = entry.id[:8]
        date_str = format_short_date(entry.timestamp).ljust(7)
        activity_str = entry.activity.ljust(max_activity)
        activity_def = schema.activities.get(entry.activity)
        summary = format_fields(entry.fields, activity_def, entry.tags)

        if summary:
            click.echo(f"{short_id}  {date_str}  {activity_str}  {summary}")
        else:
            click.echo(f"{short_id}  {date_str}  {activity_str}")
