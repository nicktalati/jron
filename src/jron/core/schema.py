from enum import StrEnum
from pathlib import Path
from typing import Self

import yaml
from pydantic import BaseModel, Field, ValidationError, field_validator, model_validator


class SchemaError(Exception):
    pass


class FieldType(StrEnum):
    STR = "str"
    INT = "int"
    FLOAT = "float"
    BOOL = "bool"
    ENUM = "enum"
    DURATION = "duration"


class FieldDef(BaseModel):
    type: FieldType
    values: list[str] | None = None

    @model_validator(mode="after")
    def check_enum_values(self) -> Self:
        if self.type == FieldType.ENUM and not self.values:
            raise ValueError("enum fields must define 'values'")
        if self.type != FieldType.ENUM and self.values is not None:
            raise ValueError("'values' is only valid for enum fields")
        return self


class GroupDef(BaseModel):
    description: str | None = None


class ActivityDef(BaseModel):
    groups: list[str] = Field(default_factory=list)
    fields: dict[str, FieldDef] = Field(default_factory=dict)


class Schema(BaseModel):
    groups: dict[str, GroupDef] = Field(default_factory=dict)
    activities: dict[str, ActivityDef] = Field(default_factory=dict)

    @field_validator("groups", mode="before")
    @classmethod
    def normalize_groups(cls, v: dict[str, object]) -> dict[str, object]:
        """Handle bare keys like `learning:` which PyYAML parses as None."""
        if isinstance(v, dict):
            return {name: defn or {} for name, defn in v.items()}
        return v

    @field_validator("activities", mode="before")
    @classmethod
    def normalize_activities(cls, v: dict[str, object]) -> dict[str, object]:
        """Handle bare activity keys parsed as None."""
        if isinstance(v, dict):
            return {name: defn or {} for name, defn in v.items()}
        return v

    @model_validator(mode="after")
    def validate_group_references(self) -> Self:
        known = set(self.groups.keys())
        for activity_name, activity in self.activities.items():
            for group in activity.groups:
                if group not in known:
                    known_str = ", ".join(sorted(known))
                    raise ValueError(
                        f"unknown group '{group}' in activity '{activity_name}'. "
                        f"Known groups: {known_str}"
                    )
        return self

    def activities_for_group(self, group: str) -> list[str]:
        """Return activity names belonging to the given group."""
        return [name for name, defn in self.activities.items() if group in defn.groups]


def load_schema(path: Path) -> Schema:
    if not path.exists():
        raise SchemaError(
            f"Schema file not found: {path}\n"
            f"Create a schema.yaml at this path. "
            f"See the README for an example schema."
        )
    try:
        text = path.read_text()
    except OSError as e:
        raise SchemaError(f"Cannot read schema file: {e}") from e
    except UnicodeDecodeError as e:
        raise SchemaError(f"Schema file is not valid UTF-8: {e}") from e
    try:
        raw = yaml.safe_load(text)
    except yaml.YAMLError as e:
        raise SchemaError(f"Invalid schema YAML: {e}") from e
    if raw is None:
        raise SchemaError(f"Schema file is empty: {path}")
    try:
        return Schema.model_validate(raw)
    except ValidationError as e:
        raise SchemaError(f"Invalid schema: {e}") from e
