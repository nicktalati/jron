from importlib.metadata import version

import click

from jron.cli.commands import delete, edit, export, import_entries, list_entries, log, tags


@click.group()
@click.version_option(version=version("jron"))
@click.pass_context
def app(ctx: click.Context) -> None:
    """A simple terminal-first activity logger"""
    ctx.ensure_object(dict)


app.add_command(log)
app.add_command(list_entries)
app.add_command(delete)
app.add_command(edit)
app.add_command(tags)
app.add_command(export)
app.add_command(import_entries)
