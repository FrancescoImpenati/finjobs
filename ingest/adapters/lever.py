"""Lever Postings API: https://github.com/lever/postings-api

GET https://api.lever.co/v0/postings/{site}?mode=json&skip=N&limit=M
(EU accounts use api.eu.lever.co). Returns a JSON array; a page shorter than
`limit` is the last one.
"""
from __future__ import annotations

from typing import Iterator

from ingest.adapters.base import MAX_PAGES, Adapter, dedupe, parse_dt
from ingest.config import LeverCompany
from ingest.http import request_json
from ingest.models import Job, RawJob

HOSTS = {"global": "https://api.lever.co", "eu": "https://api.eu.lever.co"}
PAGE = 100


class LeverAdapter(Adapter[LeverCompany]):
    ats = "lever"

    def fetch(self, company: LeverCompany) -> Iterator[RawJob]:
        url = f"{HOSTS[company.region]}/v0/postings/{company.site}"
        for page in range(MAX_PAGES):
            batch = request_json(
                self.client,
                "GET",
                url,
                params={"mode": "json", "skip": page * PAGE, "limit": PAGE},
            )
            for posting in batch:
                yield self._raw(company, posting["id"], posting)
            if len(batch) < PAGE:
                return

    def normalize(self, raw: RawJob, company: LeverCompany) -> Job:
        p = raw.payload
        cat = p.get("categories") or {}
        locations = dedupe([cat.get("location"), *(cat.get("allLocations") or [])])
        wpt = (p.get("workplaceType") or "").lower()
        return Job(
            ats=self.ats,
            company=company.name,
            company_slug=company.slug,
            external_id=raw.external_id,
            title=p["text"].strip(),
            url=p["hostedUrl"],
            locations=locations,
            department=cat.get("department") or cat.get("team"),
            employment_type=cat.get("commitment"),
            remote={"remote": True, "onsite": False}.get(wpt),
            posted_at=parse_dt(p.get("createdAt")),
            fetched_at=raw.fetched_at,
        )
