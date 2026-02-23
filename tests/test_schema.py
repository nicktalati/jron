from pathlib import Path

import pytest

from jron.core.schema import FieldType, Schema, SchemaError, load_schema


class TestSchemaValidation:
    def test_valid_schema(self) -> None:
        schema = Schema.model_validate(
            {
                "groups": {"fitness": {"description": "Physical training"}},
                "activities": {
                    "run": {
                        "groups": ["fitness"],
                        "fields": {"miles": {"type": "float"}},
                    }
                },
            }
        )
        assert "run" in schema.activities
        assert schema.activities["run"].fields["miles"].type == FieldType.FLOAT

    def test_unknown_group_reference(self) -> None:
        with pytest.raises(ValueError, match="unknown group 'fitnss'"):
            Schema.model_validate(
                {
                    "groups": {"fitness": {}},
                    "activities": {"run": {"groups": ["fitnss"], "fields": {}}},
                }
            )

    def test_enum_requires_values(self) -> None:
        with pytest.raises(ValueError, match="enum fields must define 'values'"):
            Schema.model_validate(
                {
                    "groups": {},
                    "activities": {
                        "climb": {"fields": {"style": {"type": "enum"}}}
                    },
                }
            )

    def test_values_only_for_enum(self) -> None:
        with pytest.raises(ValueError, match="only valid for enum"):
            Schema.model_validate(
                {
                    "groups": {},
                    "activities": {
                        "run": {
                            "fields": {"miles": {"type": "float", "values": ["a"]}}
                        }
                    },
                }
            )

    def test_bare_yaml_keys_normalized(self) -> None:
        """Groups and activities with None values (bare YAML keys) are treated as empty."""
        schema = Schema.model_validate(
            {
                "groups": {"fitness": None},
                "activities": {"bed": None},
            }
        )
        assert "fitness" in schema.groups
        assert "bed" in schema.activities

    def test_empty_activity(self) -> None:
        schema = Schema.model_validate(
            {
                "groups": {"habits": {}},
                "activities": {"bed": {"groups": ["habits"], "fields": {}}},
            }
        )
        assert schema.activities["bed"].fields == {}


class TestLoadSchema:
    def test_missing_file(self, tmp_path: Path) -> None:
        with pytest.raises(SchemaError, match="Schema file not found"):
            load_schema(tmp_path / "nonexistent.yaml")

    def test_empty_file(self, tmp_path: Path) -> None:
        p = tmp_path / "schema.yaml"
        p.write_text("")
        with pytest.raises(SchemaError, match="empty"):
            load_schema(p)

    def test_invalid_yaml(self, tmp_path: Path) -> None:
        p = tmp_path / "schema.yaml"
        p.write_text("groups: [")
        with pytest.raises(SchemaError, match="Invalid schema YAML"):
            load_schema(p)

    def test_unreadable_file(self, tmp_path: Path) -> None:
        p = tmp_path / "schema.yaml"
        p.write_text("groups: {}")
        p.chmod(0o000)
        with pytest.raises(SchemaError, match="Cannot read schema file"):
            load_schema(p)

    def test_non_utf8_file(self, tmp_path: Path) -> None:
        p = tmp_path / "schema.yaml"
        p.write_bytes(b"\xff\xfe" + b"\x00" * 20)
        with pytest.raises(SchemaError, match="not valid UTF-8"):
            load_schema(p)

    def test_valid_file(self, tmp_path: Path) -> None:
        p = tmp_path / "schema.yaml"
        p.write_text(
            """
groups:
  fitness: {}
activities:
  run:
    groups: [fitness]
    fields:
      miles: { type: float }
"""
        )
        schema = load_schema(p)
        assert "run" in schema.activities
        assert schema.activities["run"].fields["miles"].type == FieldType.FLOAT
