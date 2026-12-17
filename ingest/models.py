"""Data models: RawJob (what the ATS returned) and Job (normalised record)."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, computed_field

AtsName = Literal["greenhouse", "lever", "smartrecruiters", "successfactors", "workday"]


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class RawJob(BaseModel):
    """One posting exactly as the ATS returned it, plus provenance."""

    model_config = ConfigDict(frozen=True)

    ats: AtsName
    company_slug: str
    external_id: str
    payload: dict[str, Any]
    fetched_at: datetime = Field(default_factory=utcnow)


class Job(BaseModel):
    """Normalised posting, the same shape whatever the ATS."""

    model_config = ConfigDict(frozen=True)

    ats: AtsName
    company: str
    company_slug: str
    external_id: str
    title: str
    url: HttpUrl
    locations: list[str] = Field(default_factory=list)
    department: str | None = None
    employment_type: str | None = None
    remote: bool | None = None
    posted_at: datetime | None = None
    fetched_at: datetime = Field(default_factory=utcnow)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def id(self) -> str:
        return f"{self.ats}:{self.company_slug}:{self.external_id}"
