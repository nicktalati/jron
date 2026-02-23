import re
from datetime import UTC, date, datetime, timedelta

_DURATION_RE = re.compile(r"^(?=\d)(?:(\d+)d)?(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?$")


def resolve_timestamp(raw: str | None) -> str:
    """Convert a @date token to ISO 8601, or return current time if None."""
    now = datetime.now(UTC).astimezone()
    if raw is None:
        return now.isoformat()
    if raw == "yesterday":
        return (now - timedelta(days=1)).isoformat()
    try:
        d = date.fromisoformat(raw)
        return datetime(d.year, d.month, d.day, 12, 0, 0, tzinfo=now.tzinfo).isoformat()
    except ValueError as e:
        raise ValueError(f"unrecognized date: '@{raw}'. Use @yesterday or @YYYY-MM-DD") from e


def resolve_since(last: str | None, *, now: datetime | None = None) -> str | None:
    """Convert a --last window string to an ISO 8601 cutoff timestamp."""
    if last is None:
        return None
    current = now or datetime.now(UTC).astimezone()
    seconds = parse_duration(last)
    return (current - timedelta(seconds=seconds)).isoformat()


def format_duration(seconds: int) -> str:
    """Format integer seconds back to a human-readable duration string.

    Zero is canonically represented as "0s", so parse/format may normalise
    inputs like "0m" or "0h" to "0s".
    """
    d, remainder = divmod(seconds, 86400)
    h, remainder = divmod(remainder, 3600)
    m, s = divmod(remainder, 60)
    parts = []
    if d:
        parts.append(f"{d}d")
    if h:
        parts.append(f"{h}h")
    if m:
        parts.append(f"{m}m")
    if s:
        parts.append(f"{s}s")
    return "".join(parts) or "0s"


def parse_duration(value: str) -> int:
    """Parse a human duration string into integer seconds.

    Accepts: 30m, 1h15m, 90s, 2d, 1d12h, etc. At least one component required.
    """
    m = _DURATION_RE.match(value)
    if not m:
        raise ValueError(f"expected duration (e.g. 30m, 1h15m, 2d), got '{value}'")
    days = int(m.group(1) or 0)
    hours = int(m.group(2) or 0)
    minutes = int(m.group(3) or 0)
    seconds = int(m.group(4) or 0)
    return days * 86400 + hours * 3600 + minutes * 60 + seconds
