"""Workday career sites (CXS JSON API, the one the site's own frontend calls).

List:   POST https://{host}/wday/cxs/{tenant}/{site}/jobs
        body {"appliedFacets": {}, "limit": 20, "offset": N, "searchText": ""}
        -> {"total": T, "jobPostings": [{title, externalPath, locationsText,
            postedOn, bulletFields}]}
Detail: GET  https://{host}/wday/cxs/{tenant}/{site}{externalPath}
        -> {"jobPostingInfo": {location, additionalLocations, timeType, startDate, ...}}

Quirks:
- `limit` above 20 is rejected by many tenants.
- `total` is reliable only on the first page (later pages often report 0), so we
  read it once from the first page.
- When a posting has several sites, `locationsText` is just "N Locations" (or, on a site
  served in Italian, "Sedi: N"). We then call the detail endpoint so the city filter
  sees the real sites.
- `postedOn` is relative text ("Posted 3 Days Ago"). We turn it into a date
  measured from fetch time, and use the detail endpoint's `startDate` when we have it.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta
from typing import Iterator

from ingest.adapters.base import MAX_PAGES, Adapter, dedupe, parse_dt
from ingest.config import WorkdayCompany
from ingest.http import request_json
from ingest.models import Job, RawJob

PAGE = 20
_WORDS = r"(?:locations|sedi|standorte|sites|emplacements|ubicaciones)"
_MULTI = re.compile(rf"^\s*(?:\d+\s+{_WORDS}|{_WORDS}\s*:\s*\d+)\s*$", re.I)
_DAYS = re.compile(r"(\d+)\+?\s+days?\s+ago", re.I)


class WorkdayAdapter(Adapter[WorkdayCompany]):
    ats = "workday"

    def __init__(self, client, resolve_multi_locations: bool = True):
        super().__init__(client)
        self.resolve_multi_locations = resolve_multi_locations

    @staticmethod
    def _base(company: WorkdayCompany) -> str:
        return f"https://{company.host}/wday/cxs/{company.tenant}/{company.site}"

    def fetch(self, company: WorkdayCompany) -> Iterator[RawJob]:
        base = self._base(company)
        total: int | None = None
        offset = 0
        for _ in range(MAX_PAGES):
            data = request_json(
                self.client,
                "POST",
                f"{base}/jobs",
                json={"appliedFacets": {}, "limit": PAGE, "offset": offset, "searchText": ""},
            )
            if total is None:
                total = int(data.get("total") or 0)
            postings = data.get("jobPostings") or []
            for p in postings:
                if self.resolve_multi_locations and _MULTI.match(p.get("locationsText") or ""):
                    p = {**p, "_detail": request_json(
                        self.client, "GET", f"{base}{p['externalPath']}"
                    )}
                yield self._raw(company, _external_id(p), p)
            offset += len(postings)
            if not postings or offset >= total:
                return

    def normalize(self, raw: RawJob, company: WorkdayCompany) -> Job:
        p = raw.payload
        info = (p.get("_detail") or {}).get("jobPostingInfo") or {}
        locs: list[str | None] = []
        if info:
            locs += [info.get("location"), *(info.get("additionalLocations") or [])]
        if not _MULTI.match(p.get("locationsText") or ""):
            locs.append(p.get("locationsText"))
        posted = parse_dt(info.get("startDate")) if info.get("startDate") else None
        return Job(
            ats=self.ats,
            company=company.name,
            company_slug=company.slug,
            external_id=raw.external_id,
            title=p["title"].strip(),
            url=f"https://{company.host}/{company.site}{p['externalPath']}",
            locations=dedupe(locs),
            employment_type=info.get("timeType"),
            remote=_remote(info.get("remoteType")),
            posted_at=posted or parse_posted_on(p.get("postedOn"), raw.fetched_at),
            fetched_at=raw.fetched_at,
        )


def _external_id(p: dict) -> str:
    bullets = p.get("bulletFields") or []
    return str(bullets[0]) if bullets else p["externalPath"].rsplit("/", 1)[-1]


def _remote(remote_type: str | None) -> bool | None:
    if not remote_type:
        return None
    rt = remote_type.lower()
    if "remote" in rt or "fully" in rt:
        return True
    return False if "on" in rt and "site" in rt else None


def parse_posted_on(text: str | None, now: datetime) -> datetime | None:
    """'Posted Today' / 'Posted Yesterday' / 'Posted 5 Days Ago'. '30+' gives None (too vague)."""
    if not text:
        return None
    t = text.lower()
    if "today" in t:
        days = 0
    elif "yesterday" in t:
        days = 1
    elif (m := _DAYS.search(t)) and "+" not in t:
        days = int(m.group(1))
    else:
        return None
    return (now - timedelta(days=days)).replace(hour=0, minute=0, second=0, microsecond=0)
