"""Calls the real APIs. Skipped by default; run with:  pytest -m live

Run it from a machine whose network reaches the ATS hosts (your laptop, not a
cloud sandbox). It checks every active company in companies/milano.yaml.
"""
from pathlib import Path

import pytest

from ingest.adapters import get_adapter
from ingest.config import load_companies
from ingest.http import make_client

ROOT = Path(__file__).resolve().parents[1]
ACTIVE = [c for c in load_companies(ROOT / "companies" / "milano.yaml").companies if c.active]


@pytest.mark.live
@pytest.mark.parametrize("company", ACTIVE, ids=[c.slug for c in ACTIVE])
def test_company_returns_jobs(company):
    with make_client() as client:
        jobs = get_adapter(company.ats, client).run(company)
    assert jobs, f"{company.slug}: 0 jobs, check the board id or the adapter"
    assert all(j.title and j.url for j in jobs)
