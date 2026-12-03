import json
from pathlib import Path

import httpx

from ingest import cli
from tests.conftest import ReplayTransport

ROOT = Path(__file__).resolve().parents[1]
MILANO = ROOT / "tests" / "fixtures" / "companies_synthetic.yaml"

EXPECTED_IDS = {
    "greenhouse:acme-fintech:4011001",   # "Milan, Italy"
    "greenhouse:acme-fintech:4011003",   # office "20144 Milano"
    "greenhouse:acme-fintech:4011004",   # postcode 20123 only
    "lever:brera-labs:0f3c1a2b-1111-4c1e-9a10-aaaaaaaaaaa1",  # Milan
    "lever:brera-labs:0f3c1a2b-2222-4c1e-9a10-aaaaaaaaaaa2",  # allLocations has Milan
    "smartrecruiters:navigli-foods:744000090000001",          # Milano 20121
    "workday:duomo-bank:R-1001",                              # Milano
    "workday:duomo-bank:R-1002",                              # resolved from "2 Locations"
}


def test_run_milano(client):
    result = cli.run("milano", MILANO, client)
    assert {j["id"] for j in result["jobs"]} == EXPECTED_IDS
    assert result["count"] == len(EXPECTED_IDS)
    assert result["errors"] == []
    assert result["stats"]["isola-ai"] == {"fetched": 2, "kept": 0}
    assert result["stats"]["duomo-bank"] == {"fetched": 3, "kept": 2}


def test_one_failing_company_does_not_stop_run(fixture_table, no_sleep):
    transport = ReplayTransport(
        fixture_table, overrides={"https://api.smartrecruiters.com/": 503}
    )
    with httpx.Client(transport=transport) as c:
        result = cli.run("milano", MILANO, c)
    assert [e["company"] for e in result["errors"]] == ["navigli-foods"]
    assert "smartrecruiters:navigli-foods:744000090000001" not in {j["id"] for j in result["jobs"]}
    assert result["count"] == len(EXPECTED_IDS) - 1
    # 503 is retried before giving up
    sr_calls = [r for r in transport.calls if r.url.host == "api.smartrecruiters.com"]
    assert len(sr_calls) == 4


def test_main_writes_out_jobs_json(tmp_path, monkeypatch, fixture_table):
    def fake_client(record_dir=None, timeout=20.0):
        return httpx.Client(transport=ReplayTransport(fixture_table))

    monkeypatch.setattr("ingest.http.make_client", fake_client)
    monkeypatch.chdir(ROOT)
    out = tmp_path / "out" / "jobs.json"
    rc = cli.main(["run", "--city", "milano", "--companies", str(MILANO), "--out", str(out)])
    assert rc == 0
    data = json.loads(out.read_text())
    assert data["city"] == "milano"
    assert {j["id"] for j in data["jobs"]} == EXPECTED_IDS
    sample = data["jobs"][0]
    assert set(sample) >= {"id", "ats", "company", "title", "url", "locations", "posted_at"}
