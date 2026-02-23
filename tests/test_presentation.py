from jron.core.presentation import format_fields, format_short_date
from jron.core.schema import ActivityDef, FieldDef, FieldType


class TestFormatFields:
    def test_formats_duration_string_and_tags(self) -> None:
        activity = ActivityDef(
            fields={
                "duration": FieldDef(type=FieldType.DURATION),
                "notes": FieldDef(type=FieldType.STR),
                "miles": FieldDef(type=FieldType.FLOAT),
            }
        )
        result = format_fields(
            {"duration": 90, "notes": "cold morning", "miles": 4.2},
            activity,
            ["outdoor"],
        )
        assert result == '1m30s duration, "cold morning" notes, 4.2 miles, +outdoor'

    def test_duration_field_with_non_int_value_falls_back_to_raw(self) -> None:
        activity = ActivityDef(fields={"duration": FieldDef(type=FieldType.DURATION)})
        result = format_fields({"duration": "unknown"}, activity, [])
        assert result == "unknown duration"


class TestFormatShortDate:
    def test_valid_timestamp(self) -> None:
        assert format_short_date("2026-02-17T12:00:00-05:00") == "Feb 17"

    def test_invalid_timestamp(self) -> None:
        assert format_short_date("not-a-date") == "invalid"
