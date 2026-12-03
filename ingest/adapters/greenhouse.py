"""Greenhouse Job Board API: https://developers.greenhouse.io/job-board.html

GET https://boards-api.greenhouse.io/v1/boards/{board}/jobs?content=true
returns every job in one response, with no pagination.
"""
from __future__ import annotations

from typing import Iterator

from ingest.adapters.base import Adapter, dedupe, parse_dt
from ingest.config import GreenhouseCompany
from ingest.http import request_json
from ingest.models import Job, RawJob

BASE = "https://boards-api.greenhouse.io/v1/boards"


class GreenhouseAdapter(Adapter[GreenhouseCompany]):
    ats = "greenhouse"

    def fetch(self, company: GreenhouseCompany) -> Iterator[RawJob]:
        data = request_json(
            self.client, "GET", f"{BASE}/{company.board}/jobs", params={"content": "true"}
        )
        for job in data.get("jobs", []):
            yield self._raw(company, job["id"], job)

    def normalize(self, raw: RawJob, company: GreenhouseCompany) -> Job:
        p = raw.payload
        offices = p.get("offices") or []
        locations = dedupe(
            [(p.get("location") or {}).get("name")]
            + [o.get("location") or o.get("name") for o in offices]
        )
        depts = [d.get("name") for d in p.get("departments") or [] if d.get("name")]
        return Job(
            ats=self.ats,
            company=company.name,
            company_slug=company.slug,
            external_id=raw.external_id,
            title=p["title"].strip(),
            url=p["absolute_url"],
            locations=locations,
            department=depts[0] if depts else None,
            remote=_remote_from_text(locations),
            posted_at=parse_dt(p.get("first_published") or p.get("updated_at")),
            fetched_at=raw.fetched_at,
        )


def _remote_from_text(locations: list[str]) -> bool | None:
    return True if any("remote" in loc.lower() for loc in locations) else None
