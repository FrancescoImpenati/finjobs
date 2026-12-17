from datetime import datetime, timezone

import httpx
import pytest

from ingest.adapters import ADAPTERS, get_adapter
from ingest.adapters.base import Adapter
from ingest.adapters.workday import WorkdayAdapter, parse_posted_on
from ingest.config import (
    GreenhouseCompany,
    LeverCompany,
    SmartRecruitersCompany,
    WorkdayCompany,
)

GH = GreenhouseCompany(name="Acme Fintech", slug="acme-fintech", ats="greenhouse", board="acmefintech")
LV = LeverCompany(name="Brera Labs", slug="brera-labs", ats="lever", site="breralabs", region="eu")
SR = SmartRecruitersCompany(name="Navigli Foods", slug="navigli-foods", ats="smartrecruiters", company_id="NavigliFoods")
WD = WorkdayCompany(name="Duomo Bank", slug="duomo-bank", ats="workday",
                    host="duomobank.wd3.myworkdayjobs.com", tenant="duomobank", site="External")


def test_registry_covers_all_ats():
    assert set(ADAPTERS) == {"greenhouse", "lever", "smartrecruiters", "successfactors", "workday"}
    assert all(issubclass(a, Adapter) for a in ADAPTERS.values())


def test_adapter_is_abstract():
    with pytest.raises(TypeError):
        Adapter(httpx.Client())  # type: ignore[abstract]


# ---------- Greenhouse ----------

def test_greenhouse(client):
    jobs = {j.external_id: j for j in get_adapter("greenhouse", client).run(GH)}
    assert set(jobs) == {"4011001", "4011002", "4011003", "4011004"}
    q = jobs["4011001"]
    assert q.title == "Quantitative Analyst"
    assert q.locations == ["Milan, Italy"]  # location + office deduplicated
    assert q.department == "Risk & Quant"
    assert str(q.url) == "https://boards.greenhouse.io/acmefintech/jobs/4011001"
    assert q.posted_at == datetime(2026, 11, 18, 14, tzinfo=timezone.utc)
    rm = jobs["4011003"]
    assert rm.locations == ["Remote - Italy", "Via Tortona 31, 20144 Milano MI"]
    assert rm.remote is True
    assert jobs["4011004"].posted_at is not None  # falls back to updated_at


# ---------- Lever ----------

def test_lever_eu(client, replay):
    jobs = {j.title: j for j in get_adapter("lever", client).run(LV)}
    assert replay.calls[0].url.host == "api.eu.lever.co"
    assert len(replay.calls) == 1  # 3 < page size, so no second request
    pd = jobs["Product Designer"]
    assert pd.locations == ["Milan"]
    assert pd.department == "Product" and pd.employment_type == "Full-time"
    assert pd.remote is None  # hybrid
    assert pd.posted_at == datetime(2026, 11, 24, 10, tzinfo=timezone.utc)
    assert jobs["Sales Lead DACH"].locations == ["Munich", "Milan"]
    assert jobs["Sales Lead DACH"].remote is False
    assert jobs["Customer Success Manager"].remote is True


def test_lever_paginates(monkeypatch):
    monkeypatch.setattr("ingest.adapters.lever.PAGE", 2)
    seen = []

    def handler(req: httpx.Request):
        skip = int(req.url.params["skip"])
        seen.append((skip, int(req.url.params["limit"])))
        ids = list(range(5))[skip: skip + 2]
        return httpx.Response(200, json=[
            {"id": str(i), "text": f"Job {i}", "hostedUrl": f"https://jobs.lever.co/x/{i}", "categories": {}}
            for i in ids
        ])

    with httpx.Client(transport=httpx.MockTransport(handler)) as c:
        jobs = get_adapter("lever", c).run(LV)
    assert [j.external_id for j in jobs] == ["0", "1", "2", "3", "4"]
    assert seen == [(0, 2), (2, 2), (4, 2)]


# ---------- SmartRecruiters ----------

def test_smartrecruiters(client):
    jobs = {j.title: j for j in get_adapter("smartrecruiters", client).run(SR)}
    bm = jobs["Brand Manager"]
    assert bm.locations == ["Milano, Lombardia, Italy", "20121, Milano"]
    assert str(bm.url) == "https://jobs.smartrecruiters.com/NavigliFoods/744000090000001"
    assert bm.employment_type == "Full-time" and bm.department == "Marketing"
    assert bm.remote is False


def test_smartrecruiters_paginates(monkeypatch):
    monkeypatch.setattr("ingest.adapters.smartrecruiters.PAGE", 2)
    offsets = []

    def handler(req: httpx.Request):
        off = int(req.url.params["offset"])
        offsets.append(off)
        ids = list(range(3))[off: off + 2]
        return httpx.Response(200, json={
            "offset": off, "limit": 2, "totalFound": 3,
            "content": [{"id": str(i), "name": f"J{i}", "location": {"city": "Milano"}} for i in ids],
        })

    with httpx.Client(transport=httpx.MockTransport(handler)) as c:
        jobs = get_adapter("smartrecruiters", c).run(SR)
    assert len(jobs) == 3 and offsets == [0, 2]


# ---------- Workday ----------

def test_workday(client, replay):
    jobs = {j.external_id: j for j in get_adapter("workday", client).run(WD)}
    assert set(jobs) == {"R-1001", "R-1002", "R-1003"}
    first = replay.calls[0]
    assert first.method == "POST"
    assert first.url.path == "/wday/cxs/duomobank/External/jobs"
    # only the "2 Locations" posting triggers a detail request
    assert [c.method for c in replay.calls] == ["POST", "GET"]

    q = jobs["R-1001"]
    assert q.locations == ["Milano"]
    assert str(q.url) == "https://duomobank.wd3.myworkdayjobs.com/External/job/Milano/Equity-Derivatives-Quant_R-1001"
    assert q.posted_at is not None

    cr = jobs["R-1002"]
    assert cr.locations == ["Roma", "Milano - Piazza Gae Aulenti"]
    assert cr.employment_type == "Full time"
    assert cr.posted_at == datetime(2026, 11, 26)
    assert jobs["R-1003"].posted_at is None  # "30+ Days Ago"


def test_workday_paginates_with_limit_offset_and_total_quirk(monkeypatch):
    bodies = []

    def handler(req: httpx.Request):
        import json
        body = json.loads(req.content)
        bodies.append(body)
        off, lim = body["offset"], body["limit"]
        n = 45
        page = [
            {"title": f"J{i}", "externalPath": f"/job/Milano/J_{i}", "locationsText": "Milano",
             "postedOn": "Posted Today", "bulletFields": [f"R{i}"]}
            for i in range(off, min(off + lim, n))
        ]
        # real tenants report the total only on the first page
        return httpx.Response(200, json={"total": n if off == 0 else 0, "jobPostings": page})

    with httpx.Client(transport=httpx.MockTransport(handler)) as c:
        jobs = get_adapter("workday", c).run(WD)
    assert len(jobs) == 45
    assert [(b["offset"], b["limit"]) for b in bodies] == [(0, 20), (20, 20), (40, 20)]
    assert all(b["appliedFacets"] == {} and b["searchText"] == "" for b in bodies)


def test_workday_without_detail_resolution(client, replay):
    jobs = {j.external_id: j for j in WorkdayAdapter(client, resolve_multi_locations=False).run(WD)}
    assert jobs["R-1002"].locations == []
    assert len(replay.calls) == 1


@pytest.mark.parametrize(
    "text,expected",
    [
        ("Posted Today", datetime(2026, 11, 27, tzinfo=timezone.utc)),
        ("Posted Yesterday", datetime(2026, 11, 26, tzinfo=timezone.utc)),
        ("Posted 5 Days Ago", datetime(2026, 11, 22, tzinfo=timezone.utc)),
        ("Posted 30+ Days Ago", None),
        (None, None),
        ("Pubblicato oggi", None),
    ],
)
def test_parse_posted_on(text, expected):
    now = datetime(2026, 11, 27, 15, 30, tzinfo=timezone.utc)
    assert parse_posted_on(text, now) == expected


def test_workday_localised_multi_location_text():
    """A site served in Italian says "Sedi: 2" instead of "2 Locations" (Prometeia, 2026-12-18)."""
    co = WorkdayCompany(name="P", slug="p", ats="workday", host="p.wd3.myworkdayjobs.com",
                        tenant="p", site="Portal")
    calls = []

    def handler(req: httpx.Request):
        calls.append(req.method)
        if req.method == "POST":
            return httpx.Response(200, json={"total": 1, "jobPostings": [{
                "title": "Product Analyst", "externalPath": "/job/Bologna/Product-Analyst_JR1",
                "locationsText": "Sedi: 2", "postedOn": "Pubblicato oggi", "bulletFields": ["JR1"]}]})
        return httpx.Response(200, json={"jobPostingInfo": {
            "location": "Bologna", "additionalLocations": ["Milano - Brera"]}})

    with httpx.Client(transport=httpx.MockTransport(handler)) as c:
        (job,) = get_adapter("workday", c).run(co)
    assert calls == ["POST", "GET"]
    assert job.locations == ["Bologna", "Milano - Brera"]



# ---------- SuccessFactors ----------

def test_successfactors_feed_edge_cases():
    from ingest.adapters.successfactors import _strip_location_suffix
    from ingest.config import SuccessFactorsCompany

    feed = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:g="http://base.google.com/ns/1.0"><channel><title>X</title>
<item><title>Quant Analyst (Milano, IT)</title><link>https://jobs.x.com/job/Milano-Quant/1/</link>
  <g:id>1</g:id><g:location>Milano, IT</g:location></item>
<item><title>Risk (Model Validation) Specialist</title><link>https://jobs.x.com/job/Roma-Risk/2/</link>
  <guid>2</guid><g:location>Roma, IT</g:location><g:job_function>Risk</g:job_function></item>
<item><title>No link, skipped</title><g:id>3</g:id></item>
</channel></rss>"""
    co = SuccessFactorsCompany(name="X", slug="x", ats="successfactors", host="jobs.x.com")
    with httpx.Client(transport=httpx.MockTransport(
        lambda req: httpx.Response(200, text=feed, headers={"content-type": "text/xml"})
    )) as c:
        jobs = {j.external_id: j for j in get_adapter("successfactors", c).run(co)}
    assert set(jobs) == {"1", "2"}  # id falls back to <guid>; items without a link are skipped
    assert jobs["1"].title == "Quant Analyst"
    assert jobs["2"].title == "Risk (Model Validation) Specialist"  # brackets that are not the location stay
    assert jobs["2"].department == "Risk"
    assert _strip_location_suffix("Analyst - (Milano, IT)", "Milano, IT") == "Analyst"


def test_successfactors_rejects_entity_expansion():
    """The feed is untrusted XML: an entity bomb must fail, not expand."""
    from defusedxml import EntitiesForbidden
    from ingest.config import SuccessFactorsCompany

    bomb = ('<?xml version="1.0"?><!DOCTYPE r [<!ENTITY a "aaaaaaaaaa">'
            '<!ENTITY b "&a;&a;&a;&a;&a;&a;&a;&a;&a;&a;">]><rss><channel><item>'
            '<title>&b;</title></item></channel></rss>')
    co = SuccessFactorsCompany(name="X", slug="x", ats="successfactors", host="jobs.x.com")
    with httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(200, text=bomb))) as c:
        with pytest.raises(EntitiesForbidden):
            get_adapter("successfactors", c).run(co)
