import uuid
from dataclasses import dataclass, field
from typing import Self

from jron.core.types import FieldValue


@dataclass
class Entry:
    id: str
    timestamp: str
    activity: str
    tags: list[str] = field(default_factory=list)
    fields: dict[str, FieldValue] = field(default_factory=dict)

    @classmethod
    def new(
        cls,
        activity: str,
        fields: dict[str, FieldValue],
        tags: list[str] | None = None,
        *,
        timestamp: str,
    ) -> Self:
        """Create an Entry with a generated UUID."""
        return cls(
            id=str(uuid.uuid4()),
            timestamp=timestamp,
            activity=activity,
            tags=tags if tags is not None else [],
            fields=fields,
        )

    def to_dict(self) -> dict[str, object]:
        """Serialize to a plain dict for JSONL export."""
        return {
            "id": self.id,
            "timestamp": self.timestamp,
            "activity": self.activity,
            "tags": self.tags,
            "fields": self.fields,
        }

