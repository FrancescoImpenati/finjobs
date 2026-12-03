"""Adapters against real API responses (tests/fixtures/<ats>/real_*.json).

The synthetic fixtures cover edge cases; these check that the adapters read the
fields the live APIs actually return.
"""
from datetime import timezone

from ingest.adapters import get_adapter
from ingest.config import GreenhouseCompany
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
