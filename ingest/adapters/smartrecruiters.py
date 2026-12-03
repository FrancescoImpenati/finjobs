"""SmartRecruiters Posting API: https://developers.smartrecruiters.com/docs/posting-api

GET https://api.smartrecruiters.com/v1/companies/{company_id}/postings?offset=N&limit=M
returns {"offset", "limit", "totalFound", "content": [...]}.
"""
from __future__ import annotations

from typing import Iterator

from ingest.adapters.base import MAX_PAGES, Adapter, dedupe, parse_dt
from ingest.config import SmartRecruitersCompany
from ingest.http import request_json
from ingest.models import Job, RawJob

BASE = "https://api.smartrecruiters.com/v1/companies"
PAGE = 100


class SmartRecruitersAdapter(Adapter[SmartRecruitersCompany]):
    ats = "smartrecruiters"

    def fetch(self, company: SmartRecruitersCompany) -> Iterator[RawJob]:
        url = f"{BASE}/{company.company_id}/postings"
        offset = 0
        for _ in range(MAX_PAGES):
            data = request_json(
                self.client, "GET", url, params={"offset": offset, "limit": PAGE}
            )
            content = data.get("content") or []
            for posting in content:
                yield self._raw(company, posting["id"], posting)
            offset += len(content)
            if not content or offset >= int(data.get("totalFound") or 0):
                return

    def normalize(self, raw: RawJob, company: SmartRecruitersCompany) -> Job:
        p = raw.payload
        loc = p.get("location") or {}
        city_line = ", ".join(x for x in (loc.get("postalCode"), loc.get("city")) if x)
        locations = dedupe([loc.get("fullLocation"), city_line or None])
        return Job(
            ats=self.ats,
            company=company.name,
            company_slug=company.slug,
            external_id=raw.external_id,
            title=p["name"].strip(),
            url=f"https://jobs.smartrecruiters.com/{company.company_id}/{raw.external_id}",
            locations=locations,
            department=(p.get("department") or {}).get("label"),
            employment_type=(p.get("typeOfEmployment") or {}).get("label"),
            remote=loc.get("remote"),
            posted_at=parse_dt(p.get("releasedDate")),
            fetched_at=raw.fetched_at,
        )
