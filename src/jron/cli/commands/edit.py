import click

from jron.cli.context import get_schema, resolve_entry_ref
from jron.core.db import open_connection, update_entry
from jron.core.entry import Entry
from jron.core.parse import parse_entry_fields, tokenize_edit_args
from jron.core.paths import db_path
from jron.core.presentation import format_fields, format_short_date
from jron.core.time import resolve_timestamp


@click.command(context_settings={"ignore_unknown_options": True})
@click.argument("args", nargs=-1, type=click.UNPROCESSED)
@click.option("--last", is_flag=True, help="Edit the most recent entry")
@click.option("--activity", default=None, help="With --last, filter by activity")
@click.pass_context
def edit(
    ctx: click.Context, args: tuple[str, ...], last: bool, activity: str | None
) -> None:
    """Edit an entry's fields and tags."""
    schema = get_schema(ctx)

    if last:
        ref = None
        mod_args = args
    else:
        if not args:
            raise click.ClickException("provide an entry ID prefix or use --last")
        ref = args[0]
        mod_args = args[1:]

    if not mod_args:
        raise click.ClickException("no modifications provided")

    try:
        mods = tokenize_edit_args(mod_args)
    except ValueError as e:
        raise click.ClickException(str(e))

    with open_connection(db_path()) as conn:
        entry = resolve_entry_ref(conn, ref=ref, last=last, activity=activity)

        activity_def = schema.activities.get(entry.activity)
        if activity_def is None:
            raise click.ClickException(
                f"activity '{entry.activity}' is no longer in the schema. "
                "Re-add it to edit this entry."
            )

        try:
            parsed_fields = parse_entry_fields(mods.fields, activity_def)
        except ValueError as e:
            raise click.ClickException(str(e))

        new_fields = dict(entry.fields)
        new_fields.update(parsed_fields)

        new_tags = list(entry.tags)
        for tag in mods.add_tags:
            if tag not in new_tags:
                new_tags.append(tag)
        for tag in mods.remove_tags:
            if tag in new_tags:
                new_tags.remove(tag)

        if mods.timestamp is not None:
            try:
                new_timestamp = resolve_timestamp(mods.timestamp)
            except ValueError as e:
                raise click.ClickException(str(e))
        else:
            new_timestamp = entry.timestamp

        updated = Entry(
            id=entry.id,
            timestamp=new_timestamp,
            activity=entry.activity,
            tags=new_tags,
            fields=new_fields,
        )

        with conn:
            update_entry(conn, updated)

    date_str = format_short_date(new_timestamp)
    summary = format_fields(new_fields, activity_def, new_tags)
    if summary:
        click.echo(f"Updated: {entry.activity} -- {summary} ({date_str})")
    else:
        click.echo(f"Updated: {entry.activity} ({date_str})")
