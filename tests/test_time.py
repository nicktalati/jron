from datetime import UTC, datetime

import pytest

from jron.core.time import format_duration, parse_duration, resolve_since, resolve_timestamp


class TestResolveTimestamp:
    def test_none_returns_now(self) -> None:
        ts = resolve_timestamp(None)
        assert "T" in ts  # ISO 8601 format
        assert "+" in ts or "-" in ts[10:]  # has offset

    def test_yesterday(self) -> None:
        ts = resolve_timestamp("yesterday")
        assert "T" in ts

    def test_explicit_date(self) -> None:
        ts = resolve_timestamp("2026-02-15")
        assert ts.startswith("2026-02-15T12:00:00")

    def test_invalid_date(self) -> None:
        with pytest.raises(ValueError, match="unrecognized date"):
            resolve_timestamp("nextweek")


class TestParseDuration:
    def test_minutes(self) -> None:
        assert parse_duration("30m") == 1800

    def test_hours_minutes(self) -> None:
        assert parse_duration("1h15m") == 4500

    def test_full(self) -> None:
        assert parse_duration("1h30m15s") == 5415

    def test_seconds_only(self) -> None:
        assert parse_duration("90s") == 90

    def test_days(self) -> None:
        assert parse_duration("7d") == 604800

    def test_days_hours(self) -> None:
        assert parse_duration("1d12h") == 129600

    def test_invalid(self) -> None:
        with pytest.raises(ValueError, match="expected duration"):
            parse_duration("bad")


class TestResolveSince:
    def test_none(self) -> None:
        assert resolve_since(None) is None

    def test_window(self) -> None:
        now = datetime(2026, 2, 17, 12, 0, 0, tzinfo=UTC)
        assert resolve_since("2h", now=now) == "2026-02-17T10:00:00+00:00"

    def test_invalid(self) -> None:
        with pytest.raises(ValueError, match="expected duration"):
            resolve_since("not-a-window")


class TestFormatDuration:
    def test_minutes(self) -> None:
        assert format_duration(1800) == "30m"

    def test_hours_minutes(self) -> None:
        assert format_duration(4500) == "1h15m"

    def test_full(self) -> None:
        assert format_duration(5415) == "1h30m15s"

    def test_seconds(self) -> None:
        assert format_duration(45) == "45s"

    def test_zero(self) -> None:
        assert format_duration(0) == "0s"

    def test_days(self) -> None:
        assert format_duration(86400) == "1d"

    def test_days_hours(self) -> None:
        assert format_duration(90000) == "1d1h"

    def test_roundtrip(self) -> None:
        """Parsing then formatting should give the same string (when already normalized)."""
        for s in ("30m", "1h15m", "7m35s", "1h", "1h30m15s", "7d", "1d12h"):
            assert format_duration(parse_duration(s)) == s

    def test_normalizes(self) -> None:
        """90s becomes 1m30s — format_duration normalizes to largest units."""
        assert format_duration(90) == "1m30s"
