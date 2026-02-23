from collections import Counter

import click

from jron.cli.context import get_schema, resolve_activity_filter
from jron.core.db import open_connection, query_all_tags
from jron.core.paths import db_path


@click.command()
@click.option("--activity", default=None, help="Filter by activity name")
@click.option("--group", default=None, help="Filter by group name")
@click.pass_context
def tags(ctx: click.Context, activity: str | None, group: str | None) -> None:
    """List all tags with usage counts."""
    schema = get_schema(ctx)
    activities = resolve_activity_filter(schema, activity=activity, group=group)

    with open_connection(db_path()) as conn:
        all_tags = query_all_tags(conn, activities=activities)

    if not all_tags:
        click.echo("No tags found.")
        return

    counts = Counter(all_tags)
    for tag, count in counts.most_common():
        click.echo(f"{tag} ({count})")
