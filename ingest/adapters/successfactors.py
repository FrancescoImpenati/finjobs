"""SAP SuccessFactors Recruiting Marketing career sites (jobs.<company>.com, careers.<company>.com).

These sites publish every open posting in one job feed at /sitemap.xml: an RSS 2.0
document in the Google Base format, one <item> per posting:

    <item>
      <title>Junior Business Analyst (Milano - Torino, IT)</title>
      <description><![CDATA[ full job description, HTML-escaped ]]></description>
      <link>https://jobs.intesasanpaolo.com/job/Milano-Torino-Junior-Business-Analyst/1466222733/</link>
      <guid>1466222733</guid>
      <g:id>1466222733</g:id>
      <g:expiration_date>2027-01-16</g:expiration_date>
      <g:employer>Intesa Sanpaolo Group</g:employer>
      <g:job_function>Digital, Tech &amp; Data Management</g:job_function>
      <g:location>Milano - Torino, IT</g:location>
    </item>

One GET per company, no pagination. We read this feed and not the RSS search feed
(/services/rss/job/): the sites' robots.txt disallows /services/ but allows /sitemap.xml.

Quirks:
- The title ends with " (<location>)"; we drop that suffix, the location has its own field.
- The feed has no publication date, so `posted_at` stays empty.
- The description is the whole job ad: we keep it in the raw payload only.
"""
from __future__ import annotations

from typing import Iterator

from defusedxml import ElementTree as ET

from ingest.adapters.base import Adapter
from ingest.config import SuccessFactorsCompany
from ingest.http import request_text
from ingest.models import Job, RawJob

G = "{http://base.google.com/ns/1.0}"
_FIELDS = ("id", "location", "job_function", "employer", "expiration_date")


class SuccessFactorsAdapter(Adapter[SuccessFactorsCompany]):
    ats = "successfactors"

    def fetch(self, company: SuccessFactorsCompany) -> Iterator[RawJob]:
        xml = request_text(
            self.client,
            "GET",
            f"https://{company.host}/sitemap.xml",
            headers={"Accept": "application/rss+xml, application/xml, text/xml"},
        )
        root = ET.fromstring(xml)
        for item in root.iter("item"):
            payload = {
                "title": _text(item, "title"),
                "link": _text(item, "link"),
                "description": _text(item, "description"),
                **{f: _text(item, G + f) for f in _FIELDS},
            }
            external_id = payload["id"] or _text(item, "guid")
            if not external_id or not payload["title"] or not payload["link"]:
                continue  # not a job posting
            yield self._raw(company, external_id, payload)

    def normalize(self, raw: RawJob, company: SuccessFactorsCompany) -> Job:
        p = raw.payload
        location = (p.get("location") or "").strip()
        return Job(
            ats=self.ats,
            company=company.name,
            company_slug=company.slug,
            external_id=raw.external_id,
            title=_strip_location_suffix(p["title"], location),
            url=p["link"].strip(),
            locations=[location] if location else [],
            department=(p.get("job_function") or "").strip() or None,
            fetched_at=raw.fetched_at,
        )


def _text(item, tag: str) -> str | None:
    el = item.find(tag)
    return el.text.strip() if el is not None and el.text else None


def _strip_location_suffix(title: str, location: str) -> str:
    """'Junior Analyst (Milano, IT)' -> 'Junior Analyst' when the suffix is the location."""
    title = title.strip()
    suffix = f"({location})"
    if location and title.endswith(suffix):
        return title[: -len(suffix)].rstrip(" -–")
    return title
