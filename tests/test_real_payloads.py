"""Adapters against real API responses (tests/fixtures/<ats>/real_*.json).

The synthetic fixtures cover edge cases; these check that the adapters read the
fields the live APIs actually return.
"""
from datetime import timezone

from ingest.adapters import get_adapter
from ingest.config import GreenhouseCompany, SuccessFactorsCompany, WorkdayCompany
from ingest.location import matches_city

ADYEN = GreenhouseCompany(name="Adyen", slug="adyen", ats="greenhouse", board="adyen")
SCALAPAY = GreenhouseCompany(name="Scalapay", slug="scalapay", ats="greenhouse", board="scalapaysrl")


def _milan(jobs):
    return {j.external_id for j in jobs if matches_city(j.locations, "milano")}


def test_greenhouse_adyen_real(client):
    jobs = get_adapter("greenhouse", client).run(ADYEN)
    assert len(jobs) == 3
    assert _milan(jobs) == {"8376508", "8094027"}
    lead = next(j for j in jobs if j.external_id == "8094027")
    assert lead.title == "Team Lead, Account Management"
    assert lead.department == "Account Management"
    assert str(lead.url) == "https://job-boards.greenhouse.io/adyen/jobs/8094027"
    # posted_at comes from first_published, not updated_at
    assert lead.posted_at.astimezone(timezone.utc).isoformat() == "2026-08-06T07:31:22+00:00"


def test_greenhouse_eu_board_served_by_global_api(client):
    # Scalapay's board lives on job-boards.eu.greenhouse.io, but the global
    # boards-api.greenhouse.io host serves it: no region switch is needed.
    jobs = get_adapter("greenhouse", client).run(SCALAPAY)
    assert _milan(jobs) == {"4905135101", "5049746101"}
    assert all(str(j.url).startswith("https://job-boards.eu.greenhouse.io/scalapaysrl/") for j in jobs)


BLACKROCK = WorkdayCompany(
    name="BlackRock", slug="blackrock", ats="workday",
    host="blackrock.wd1.myworkdayjobs.com", tenant="blackrock", site="BlackRock_Professional",
)


def test_workday_blackrock_real(client):
    jobs = {j.external_id: j for j in get_adapter("workday", client).run(BLACKROCK)}
    assert set(jobs) == {"R267397", "R267239", "R267430"}
    # "2 Locations" is resolved through the detail endpoint
    assert jobs["R267430"].locations == ["Edinburgh, Scotland", "London, Greater London"]
    assert jobs["R267430"].posted_at.date().isoformat() == "2026-12-09"  # detail startDate
    assert str(jobs["R267239"].url) == (
        "https://blackrock.wd1.myworkdayjobs.com/BlackRock_Professional"
        "/job/London-Greater-London/VP--Trading-Product-Manager_R267239"
    )
    assert not any(matches_city(j.locations, "milano") for j in jobs.values())


INTESA = SuccessFactorsCompany(name="Intesa Sanpaolo", slug="intesa-sanpaolo",
                               ats="successfactors", host="jobs.intesasanpaolo.com")


def test_successfactors_intesa_real(client, replay):
    jobs = {j.external_id: j for j in get_adapter("successfactors", client).run(INTESA)}
    assert set(jobs) == {"1465484933", "1466222733"}
    # one request, to the job feed that robots.txt allows (not /services/rss/)
    assert [(c.method, c.url.path) for c in replay.calls] == [("GET", "/sitemap.xml")]

    ba = jobs["1466222733"]
    assert ba.title == "Junior Business Analyst"  # " (Milano - Torino, IT)" dropped
    assert ba.locations == ["Milano - Torino, IT"]
    assert ba.department == "Digital, Tech & Data Management"
    assert str(ba.url) == "https://jobs.intesasanpaolo.com/job/Milano-Torino-Junior-Business-Analyst/1466222733/"
    assert ba.posted_at is None  # the feed has no publication date
    assert ba.id == "successfactors:intesa-sanpaolo:1466222733"
    assert _milan(jobs.values()) == {"1466222733"}
