import pytest

from jron.core.entry_codec import EntryCodecError, decode_entry_dict, decode_entry_row


class TestDecodeEntryDict:
    def test_strict_mode_rejects_invalid_shapes(self) -> None:
        with pytest.raises(EntryCodecError, match="'tags' must be a list"):
            decode_entry_dict(
                {
                    "id": "1",
                    "timestamp": "2026-02-17T12:00:00-05:00",
                    "activity": "run",
                    "tags": "oops",
                    "fields": {},
                },
                strict=True,
            )

    def test_best_effort_mode_coerces_values(self) -> None:
        entry = decode_entry_dict(
            {
                "id": 1,
                "timestamp": "2026-02-17T12:00:00-05:00",
                "activity": "run",
                "tags": 7,
                "fields": {"pace": {"min": 7, "sec": 35}, 99: True},
            },
            strict=False,
        )
        assert entry.id == "1"
        assert entry.tags == ["7"]
        assert entry.fields == {"pace": '{"min": 7, "sec": 35}', "99": True}

    def test_missing_required_field_raises(self) -> None:
        with pytest.raises(EntryCodecError, match="missing required field 'id'"):
            decode_entry_dict(
                {
                    "timestamp": "2026-02-17T12:00:00-05:00",
                    "activity": "run",
                },
                strict=False,
            )


class TestDecodeEntryRow:
    def test_invalid_json_payloads_are_normalized(self) -> None:
        entry = decode_entry_row(("1", "ts", "run", "{bad", "{also bad"))
        assert entry is not None
        assert entry.tags == []
        assert entry.fields == {}

    def test_wrong_row_width_returns_none(self) -> None:
        assert decode_entry_row(("x", "y")) is None
