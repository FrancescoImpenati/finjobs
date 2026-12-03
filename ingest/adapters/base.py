"""Adapter interface. One subclass per ATS."""
from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime
from typing import ClassVar, Generic, Iterator, TypeVar

import httpx

from ingest.config import _Company
from ingest.models import AtsName, Job, RawJob

C = TypeVar("C", bound=_Company)

MAX_PAGES = 200  # stops a loop if an API keeps paginating forever


class Adapter(ABC, Generic[C]):
    ats: ClassVar[AtsName]

    def __init__(self, client: httpx.Client):
        self.client = client

    @abstractmethod
    def fetch(self, company: C) -> Iterator[RawJob]:
        """Yield every posting of `company`, payloads unchanged."""

    @abstractmethod
    def normalize(self, raw: RawJob, company: C) -> Job:
        """Map one raw payload to a Job. Pure: no I/O."""

    def run(self, company: C) -> list[Job]:
        return [self.normalize(r, company) for r in self.fetch(company)]

    def _raw(self, company: C, external_id: object, payload: dict) -> RawJob:
        return RawJob(
            ats=self.ats, company_slug=company.slug, external_id=str(external_id), payload=payload
        )


def parse_dt(value: str | int | float | None) -> datetime | None:
    """ISO-8601 string, or epoch milliseconds (Lever)."""
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        from datetime import timezone

        return datetime.fromtimestamp(value / 1000, tz=timezone.utc)
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def dedupe(items: list[str | None]) -> list[str]:
    seen: dict[str, None] = {}
    for it in items:
        if it and it.strip():
            seen.setdefault(it.strip(), None)
    return list(seen)
