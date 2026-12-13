"""Validated, source-agnostic raw historical evidence contracts."""

from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, field_validator


class SourceType(str, Enum):
    SLACK = "slack"
    GITHUB = "github"
    JIRA = "jira"


class SourceRecord(BaseModel):
    """One original event, not an LLM-generated fact or relationship."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=256, pattern=r"^[a-z0-9][a-z0-9:_-]*$")
    source_type: SourceType
    source_uri: str = Field(min_length=1, max_length=2048)
    author: str = Field(min_length=1, max_length=256)
    title: str = Field(min_length=1, max_length=512)
    content: str = Field(min_length=1, max_length=20000)
    occurred_at: datetime
    ingested_at: datetime

    @field_validator("occurred_at", "ingested_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("timestamps must include a timezone")
        return value.astimezone(timezone.utc)


class RecordList(BaseModel):
    items: list[SourceRecord]
    count: int = Field(ge=0)
