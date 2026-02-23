from jron.core.entry import Entry
from jron.core.entry_codec import decode_entry_dict


class TestNewEntry:
    def test_generates_uuid(self) -> None:
        e = Entry.new("run", {"miles": 4.2}, timestamp="2026-02-17T12:00:00-05:00")
        assert len(e.id) == 36  # UUID format

    def test_custom_timestamp(self) -> None:
        e = Entry.new("run", {}, timestamp="2026-02-17T12:00:00-05:00")
        assert e.timestamp == "2026-02-17T12:00:00-05:00"

    def test_tags(self) -> None:
        e = Entry.new("run", {}, tags=["outdoor", "cold"], timestamp="2026-02-17T12:00:00-05:00")
        assert e.tags == ["outdoor", "cold"]

    def test_fields(self) -> None:
        e = Entry.new("run", {"miles": 4.2}, timestamp="2026-02-17T12:00:00-05:00")
        assert e.fields == {"miles": 4.2}


class TestEntrySerialization:
    def test_roundtrip(self) -> None:
        e = Entry(
            id="abc-123",
            timestamp="2026-02-17T12:00:00-05:00",
            activity="run",
            tags=["outdoor"],
            fields={"miles": 4.2},
        )
        d = e.to_dict()
        e2 = decode_entry_dict(d, strict=True)
        assert e == e2

    def test_from_dict_defaults(self) -> None:
        e = decode_entry_dict(
            {"id": "x", "timestamp": "t", "activity": "run"}, strict=True
        )
        assert e.tags == []
        assert e.fields == {}
