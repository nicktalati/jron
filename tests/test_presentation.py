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

    def test_empty_fields_and_no_tags(self) -> None:
        activity = ActivityDef(fields={})
        assert format_fields({}, activity, []) == ""

    def test_tags_only(self) -> None:
        activity = ActivityDef(fields={})
        assert format_fields({}, activity, ["outdoor", "cold"]) == "+outdoor, +cold"

    def test_int_field(self) -> None:
        activity = ActivityDef(fields={"sends": FieldDef(type=FieldType.INT)})
        result = format_fields({"sends": 5}, activity, [])
        assert result == "5 sends"

    def test_bool_field(self) -> None:
        activity = ActivityDef(fields={"raining": FieldDef(type=FieldType.BOOL)})
        result = format_fields({"raining": True}, activity, [])
        assert result == "True raining"

    def test_no_activity_def_falls_back_to_raw(self) -> None:
        result = format_fields({"miles": 4.2, "notes": "good"}, None, [])
        assert result == '4.2 miles, good notes'

    def test_enum_field_displayed_as_raw(self) -> None:
        activity = ActivityDef(
            fields={"grade": FieldDef(type=FieldType.ENUM, values=["v1", "v2", "v3"])}
        )
        result = format_fields({"grade": "v2"}, activity, [])
        assert result == "v2 grade"

    def test_multiple_tags(self) -> None:
        activity = ActivityDef(fields={"miles": FieldDef(type=FieldType.FLOAT)})
        result = format_fields({"miles": 3.0}, activity, ["outdoor", "morning", "pr"])
        assert result == "3.0 miles, +outdoor, +morning, +pr"


class TestFormatShortDate:
    def test_valid_timestamp(self) -> None:
        assert format_short_date("2026-02-17T12:00:00-05:00") == "Feb 17"

    def test_invalid_timestamp(self) -> None:
        assert format_short_date("not-a-date") == "invalid"

    def test_utc_timestamp(self) -> None:
        assert format_short_date("2026-01-01T00:00:00+00:00") == "Jan 1"

    def test_date_only_string(self) -> None:
        assert format_short_date("2025-12-25") == "Dec 25"

    def test_empty_string(self) -> None:
        assert format_short_date("") == "invalid"
