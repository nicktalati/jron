import logging
from collections.abc import Mapping
from datetime import datetime

from jron.core.schema import ActivityDef, FieldType
from jron.core.time import format_duration

logger = logging.getLogger(__name__)


def format_fields(
    fields: Mapping[str, object],
    activity_def: ActivityDef | None,
    tags: list[str],
) -> str:
    """Format fields and tags for display in CLI output."""
    parts: list[str] = []
    for name, value in fields.items():
        field_def = activity_def.fields.get(name) if activity_def else None
        if field_def and field_def.type == FieldType.DURATION and isinstance(value, int):
            parts.append(f"{format_duration(value)} {name}")
        elif field_def and field_def.type == FieldType.STR and isinstance(value, str):
            parts.append(f'"{value}" {name}')
        else:
            parts.append(f"{value} {name}")

    for tag in tags:
        parts.append(f"+{tag}")

    return ", ".join(parts)


def format_short_date(timestamp: str) -> str:
    """Format an ISO timestamp for compact list/log output."""
    try:
        ts = datetime.fromisoformat(timestamp)
        return f"{ts.strftime('%b')} {ts.day}"
    except ValueError:
        logger.warning("unparseable timestamp: %r", timestamp)
        return "invalid"
