import click

from jron.cli.context import get_schema, resolve_entry_ref
from jron.core.db import delete_entry, open_connection
from jron.core.paths import db_path
from jron.core.presentation import format_fields, format_short_date


@click.command()
@click.argument("ref", required=False)
@click.option("--last", is_flag=True, help="Delete the most recent entry")
@click.option("--activity", default=None, help="With --last, filter by activity")
@click.option("--force", "-f", is_flag=True, help="Skip confirmation prompt")
@click.pass_context
def delete(
    ctx: click.Context,
    ref: str | None,
    last: bool,
    activity: str | None,
    force: bool,
) -> None:
    """Delete an entry by ID prefix or most recent."""
    schema = get_schema(ctx)

    with open_connection(db_path()) as conn:
        entry = resolve_entry_ref(conn, ref=ref, last=last, activity=activity)

        activity_def = schema.activities.get(entry.activity)
        summary = format_fields(entry.fields, activity_def, entry.tags)
        desc = entry.activity
        if summary:
            desc += f" -- {summary}"
        desc += f" ({format_short_date(entry.timestamp)})"

        if not force:
            click.confirm(f'Delete "{desc}"?', abort=True)

        with conn:
            delete_entry(conn, entry.id)

    click.echo(f"Deleted {entry.id[:8]}.")
