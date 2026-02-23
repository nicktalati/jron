import click

from jron.cli.context import get_schema
from jron.core.db import insert_entry, open_connection
from jron.core.entry import Entry
from jron.core.parse import parse_entry_fields, tokenize_args
from jron.core.paths import db_path
from jron.core.presentation import format_fields, format_short_date
from jron.core.time import resolve_timestamp


@click.command()
@click.argument("activity")
@click.argument("args", nargs=-1)
@click.pass_context
def log(ctx: click.Context, activity: str, args: tuple[str, ...]) -> None:
    """Log an activity entry."""
    schema = get_schema(ctx)

    if activity not in schema.activities:
        known = ", ".join(sorted(schema.activities.keys()))
        raise click.ClickException(f"Unknown activity '{activity}'. Known: {known}")

    activity_def = schema.activities[activity]

    try:
        tokens = tokenize_args(args)
        timestamp = resolve_timestamp(tokens.timestamp)
        fields = parse_entry_fields(tokens.fields, activity_def)
    except ValueError as e:
        raise click.ClickException(str(e))

    entry = Entry.new(activity, fields, tags=tokens.tags, timestamp=timestamp)

    with open_connection(db_path()) as conn:
        with conn:
            insert_entry(conn, entry)

    date_str = format_short_date(timestamp)
    summary = format_fields(fields, activity_def, tokens.tags)
    if summary:
        click.echo(f"Logged: {activity} -- {summary} ({date_str})")
    else:
        click.echo(f"Logged: {activity} ({date_str})")
