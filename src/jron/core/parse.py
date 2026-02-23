from dataclasses import dataclass, field

from jron.core.schema import ActivityDef, FieldDef, FieldType
from jron.core.time import parse_duration
from jron.core.types import FieldValue


@dataclass
class ParsedInput:
    fields: dict[str, str] = field(default_factory=dict)
    tags: list[str] = field(default_factory=list)
    timestamp: str | None = None


@dataclass
class ParsedEdit:
    fields: dict[str, str] = field(default_factory=dict)
    add_tags: list[str] = field(default_factory=list)
    remove_tags: list[str] = field(default_factory=list)
    timestamp: str | None = None


def tokenize_args(args: tuple[str, ...]) -> ParsedInput:
    """Split CLI args into field assignments, tags, and an optional @date."""
    fields: dict[str, str] = {}
    tags: list[str] = []
    timestamp: str | None = None

    for arg in args:
        if arg.startswith("+"):
            tag = arg[1:]
            if not tag:
                raise ValueError("empty tag token '+' is not allowed")
            tags.append(tag)
        elif arg.startswith("@"):
            if timestamp is not None:
                raise ValueError("multiple @date tokens provided")
            timestamp = arg[1:]
        elif ":" in arg:
            key, value = arg.split(":", 1)
            if not key:
                raise ValueError(f"empty field name in '{arg}'")
            if key in fields:
                raise ValueError(f"duplicate field '{key}' provided")
            fields[key] = value
        else:
            raise ValueError(f"unrecognized argument: '{arg}'")

    return ParsedInput(fields=fields, tags=tags, timestamp=timestamp)


def tokenize_edit_args(args: tuple[str, ...]) -> ParsedEdit:
    """Split CLI args for edit: field assignments, +tag adds, -tag removes, and optional @date."""
    fields: dict[str, str] = {}
    add_tags: list[str] = []
    remove_tags: list[str] = []
    timestamp: str | None = None

    for arg in args:
        if arg.startswith("+"):
            tag = arg[1:]
            if not tag:
                raise ValueError("empty tag token '+' is not allowed")
            add_tags.append(tag)
        elif arg.startswith("-"):
            tag = arg[1:]
            if not tag:
                raise ValueError("empty tag removal '-' is not allowed")
            remove_tags.append(tag)
        elif arg.startswith("@"):
            if timestamp is not None:
                raise ValueError("multiple @date tokens provided")
            timestamp = arg[1:]
        elif ":" in arg:
            key, value = arg.split(":", 1)
            if not key:
                raise ValueError(f"empty field name in '{arg}'")
            if key in fields:
                raise ValueError(f"duplicate field '{key}' provided")
            fields[key] = value
        else:
            raise ValueError(f"unrecognized argument: '{arg}'")

    return ParsedEdit(
        fields=fields, add_tags=add_tags, remove_tags=remove_tags, timestamp=timestamp
    )


def parse_field(value: str, field: FieldDef) -> FieldValue:
    """Parse a raw string into a typed Python value based on the field definition."""
    match field.type:
        case FieldType.STR:
            return value
        case FieldType.INT:
            return _parse_int(value)
        case FieldType.FLOAT:
            return _parse_float(value)
        case FieldType.BOOL:
            return _parse_bool(value)
        case FieldType.ENUM:
            return _parse_enum(value, field.values or [])
        case FieldType.DURATION:
            return parse_duration(value)
        case _:
            raise ValueError(f"unsupported field type: {field.type}")


def parse_entry_fields(raw: dict[str, str], activity: ActivityDef) -> dict[str, FieldValue]:
    """Validate and parse all fields for an entry against its activity definition.

    Checks for unknown field names, then parses each value. Collects all errors
    so the user sees everything wrong at once.
    """
    unknown = set(raw.keys()) - set(activity.fields.keys())
    if unknown:
        raise ValueError(f"unknown fields: {', '.join(sorted(unknown))}")

    parsed = {}
    errors = []
    for name, value in raw.items():
        try:
            parsed[name] = parse_field(value, activity.fields[name])
        except ValueError as e:
            errors.append(f"  {name}: {e}")

    if errors:
        raise ValueError("field errors:\n" + "\n".join(errors))

    return parsed


def _parse_int(value: str) -> int:
    try:
        return int(value)
    except ValueError:
        raise ValueError(f"expected integer, got '{value}'")


def _parse_float(value: str) -> float:
    try:
        return float(value)
    except ValueError:
        raise ValueError(f"expected number, got '{value}'")


def _parse_bool(value: str) -> bool:
    low = value.lower()
    if low in ("true", "yes", "1"):
        return True
    if low in ("false", "no", "0"):
        return False
    raise ValueError(f"expected bool (true/false/yes/no/1/0), got '{value}'")


def _parse_enum(value: str, allowed: list[str]) -> str:
    if value not in allowed:
        opts = ", ".join(allowed)
        raise ValueError(f"expected one of [{opts}], got '{value}'")
    return value
