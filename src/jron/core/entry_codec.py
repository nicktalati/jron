import json
import logging
from collections.abc import Mapping, Sequence
from typing import Any

from jron.core.entry import Entry
from jron.core.types import FieldValue

logger = logging.getLogger(__name__)


class EntryCodecError(ValueError):
    pass


def encode_entry_for_storage(entry: Entry) -> tuple[str, str, str, str, str]:
    """Encode an entry as SQLite row values."""
    return (
        entry.id,
        entry.timestamp,
        entry.activity,
        json.dumps(entry.tags),
        json.dumps(entry.fields),
    )


def decode_entry_dict(raw: Mapping[str, Any], *, strict: bool) -> Entry:
    """Normalize an untrusted mapping into an Entry."""
    entry_id = _required_text(raw, "id", strict=strict)
    timestamp = _required_text(raw, "timestamp", strict=strict)
    activity = _required_text(raw, "activity", strict=strict)
    tags = _normalize_tags(raw.get("tags"), strict=strict)
    fields = _normalize_fields(raw.get("fields"), strict=strict)
    return Entry(
        id=entry_id,
        timestamp=timestamp,
        activity=activity,
        tags=tags,
        fields=fields,
    )


def decode_entry_row(row: Sequence[Any]) -> Entry | None:
    """Decode a database row into an Entry. Returns None when required values are invalid."""
    if len(row) != 5:
        logger.warning("skipping row with %d columns (expected 5)", len(row))
        return None
    raw: dict[str, Any] = {
        "id": row[0],
        "timestamp": row[1],
        "activity": row[2],
        "tags": _parse_json_payload(row[3]),
        "fields": _parse_json_payload(row[4]),
    }
    try:
        return decode_entry_dict(raw, strict=False)
    except EntryCodecError as e:
        logger.warning("skipping malformed entry (id=%s): %s", row[0], e)
        return None


def _required_text(raw: Mapping[str, Any], key: str, *, strict: bool) -> str:
    if key not in raw or raw[key] is None:
        raise EntryCodecError(f"missing required field '{key}'")
    value = raw[key]
    if isinstance(value, str):
        return value
    if strict:
        raise EntryCodecError(f"'{key}' must be a string")
    return str(value)


def _normalize_tags(raw: Any, *, strict: bool) -> list[str]:
    if raw is None:
        return []
    if isinstance(raw, list):
        return [str(tag) for tag in raw]
    if strict:
        raise EntryCodecError("'tags' must be a list")
    return [str(raw)]


def _normalize_fields(raw: Any, *, strict: bool) -> dict[str, FieldValue]:
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        if strict:
            raise EntryCodecError("'fields' must be an object")
        return {}

    normalized: dict[str, FieldValue] = {}
    for key, value in raw.items():
        if strict and not isinstance(key, str):
            raise EntryCodecError("field names must be strings")
        name = str(key)
        normalized[name] = _normalize_field_value(value, strict=strict)
    return normalized


def _normalize_field_value(raw: Any, *, strict: bool) -> FieldValue:
    if isinstance(raw, (bool, int, float, str)):
        return raw
    if strict:
        raise EntryCodecError("field values must be bool/int/float/str")
    try:
        return json.dumps(raw, sort_keys=True)
    except TypeError:
        return str(raw)


def _parse_json_payload(raw: Any) -> Any:
    if isinstance(raw, str):
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return None
    return raw
