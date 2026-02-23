import pytest

from jron.core.parse import parse_entry_fields, parse_field, tokenize_args, tokenize_edit_args
from jron.core.schema import ActivityDef, FieldDef, FieldType


class TestTokenizeArgs:
    def test_fields(self) -> None:
        result = tokenize_args(("miles:4.2", "pace:7m35s"))
        assert result.fields == {"miles": "4.2", "pace": "7m35s"}
        assert result.tags == []
        assert result.timestamp is None

    def test_tags(self) -> None:
        result = tokenize_args(("+outdoor", "+cold"))
        assert result.tags == ["outdoor", "cold"]

    def test_timestamp(self) -> None:
        result = tokenize_args(("@yesterday",))
        assert result.timestamp == "yesterday"

    def test_mixed(self) -> None:
        result = tokenize_args(("miles:4.2", "+outdoor", "@yesterday", "notes:good"))
        assert result.fields == {"miles": "4.2", "notes": "good"}
        assert result.tags == ["outdoor"]
        assert result.timestamp == "yesterday"

    def test_empty(self) -> None:
        result = tokenize_args(())
        assert result.fields == {}
        assert result.tags == []
        assert result.timestamp is None

    def test_split_on_first_colon(self) -> None:
        result = tokenize_args(("notes:has:colons:in:it",))
        assert result.fields == {"notes": "has:colons:in:it"}

    def test_multiple_timestamps_rejected(self) -> None:
        with pytest.raises(ValueError, match="multiple"):
            tokenize_args(("@yesterday", "@2026-01-01"))

    def test_unrecognized_arg(self) -> None:
        with pytest.raises(ValueError, match="unrecognized"):
            tokenize_args(("bareword",))

    def test_empty_field_name(self) -> None:
        with pytest.raises(ValueError, match="empty field name"):
            tokenize_args((":value",))

    def test_empty_tag_rejected(self) -> None:
        with pytest.raises(ValueError, match="empty tag token"):
            tokenize_args(("+",))

    def test_duplicate_field_rejected(self) -> None:
        with pytest.raises(ValueError, match="duplicate field 'miles'"):
            tokenize_args(("miles:4.2", "miles:4.3"))


class TestParseField:
    def test_str(self) -> None:
        assert parse_field("hello", FieldDef(type=FieldType.STR)) == "hello"

    def test_int(self) -> None:
        assert parse_field("42", FieldDef(type=FieldType.INT)) == 42

    def test_int_invalid(self) -> None:
        with pytest.raises(ValueError, match="expected integer"):
            parse_field("abc", FieldDef(type=FieldType.INT))

    def test_float(self) -> None:
        assert parse_field("4.2", FieldDef(type=FieldType.FLOAT)) == 4.2

    def test_float_invalid(self) -> None:
        with pytest.raises(ValueError, match="expected number"):
            parse_field("abc", FieldDef(type=FieldType.FLOAT))

    def test_bool_true(self) -> None:
        for v in ("true", "True", "yes", "1"):
            assert parse_field(v, FieldDef(type=FieldType.BOOL)) is True

    def test_bool_false(self) -> None:
        for v in ("false", "False", "no", "0"):
            assert parse_field(v, FieldDef(type=FieldType.BOOL)) is False

    def test_bool_invalid(self) -> None:
        with pytest.raises(ValueError, match="expected bool"):
            parse_field("maybe", FieldDef(type=FieldType.BOOL))

    def test_enum(self) -> None:
        fd = FieldDef(type=FieldType.ENUM, values=["a", "b", "c"])
        assert parse_field("b", fd) == "b"

    def test_enum_invalid(self) -> None:
        fd = FieldDef(type=FieldType.ENUM, values=["a", "b"])
        with pytest.raises(ValueError, match="expected one of"):
            parse_field("c", fd)

    def test_duration(self) -> None:
        assert parse_field("30m", FieldDef(type=FieldType.DURATION)) == 1800

    def test_duration_compound(self) -> None:
        assert parse_field("1h15m", FieldDef(type=FieldType.DURATION)) == 4500

    def test_duration_full(self) -> None:
        assert parse_field("1h30m15s", FieldDef(type=FieldType.DURATION)) == 5415

    def test_duration_invalid(self) -> None:
        with pytest.raises(ValueError, match="expected duration"):
            parse_field("fast", FieldDef(type=FieldType.DURATION))


class TestParseEntryFields:
    def test_valid(self) -> None:
        activity = ActivityDef(
            fields={
                "miles": FieldDef(type=FieldType.FLOAT),
                "pace": FieldDef(type=FieldType.DURATION),
            }
        )
        result = parse_entry_fields({"miles": "4.2", "pace": "7m35s"}, activity)
        assert result == {"miles": 4.2, "pace": 455}

    def test_unknown_field(self) -> None:
        activity = ActivityDef(fields={"miles": FieldDef(type=FieldType.FLOAT)})
        with pytest.raises(ValueError, match="unknown fields: weight"):
            parse_entry_fields({"weight": "180"}, activity)

    def test_multiple_errors(self) -> None:
        activity = ActivityDef(
            fields={
                "miles": FieldDef(type=FieldType.FLOAT),
                "sends": FieldDef(type=FieldType.INT),
            }
        )
        with pytest.raises(ValueError, match="miles.*\n.*sends"):
            parse_entry_fields({"miles": "abc", "sends": "xyz"}, activity)

    def test_empty_fields(self) -> None:
        activity = ActivityDef(fields={})
        assert parse_entry_fields({}, activity) == {}


class TestTokenizeEditArgs:
    def test_fields_and_tags(self) -> None:
        result = tokenize_edit_args(("miles:5.0", "+pr", "-outdoor"))
        assert result.fields == {"miles": "5.0"}
        assert result.add_tags == ["pr"]
        assert result.remove_tags == ["outdoor"]

    def test_timestamp(self) -> None:
        result = tokenize_edit_args(("@2026-02-17",))
        assert result.timestamp == "2026-02-17"

    def test_empty_remove_tag_rejected(self) -> None:
        with pytest.raises(ValueError, match="empty tag removal"):
            tokenize_edit_args(("-",))

    def test_mixed(self) -> None:
        result = tokenize_edit_args(("miles:5.0", "+pr", "-outdoor", "@yesterday"))
        assert result.fields == {"miles": "5.0"}
        assert result.add_tags == ["pr"]
        assert result.remove_tags == ["outdoor"]
        assert result.timestamp == "yesterday"
