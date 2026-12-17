from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from ingest.config import WorkdayCompany, load_companies
from ingest.models import Job, RawJob

ROOT = Path(__file__).resolve().parents[1]


def test_job_id_and_serialisation():
    j = Job(ats="lever", company="X", company_slug="x", external_id="42",
            title="T", url="https://jobs.lever.co/x/42")
    assert j.id == "lever:x:42"
    dumped = j.model_dump(mode="json")
    assert dumped["id"] == "lever:x:42" and dumped["url"] == "https://jobs.lever.co/x/42"


def test_job_rejects_bad_url_and_ats():
    with pytest.raises(ValidationError):
        Job(ats="lever", company="X", company_slug="x", external_id="1", title="T", url="not a url")
    with pytest.raises(ValidationError):
        Job(ats="taleo", company="X", company_slug="x", external_id="1", title="T", url="https://a.b")


def test_rawjob_is_frozen():
    r = RawJob(ats="greenhouse", company_slug="x", external_id="1", payload={"a": 1})
    with pytest.raises(ValidationError):
        r.external_id = "2"


def test_load_synthetic_yaml():
    cfg = load_companies(ROOT / "tests" / "fixtures" / "companies_synthetic.yaml")
    assert cfg.city == "milano"
    assert len(cfg.companies) == 5
    assert {c.ats for c in cfg.companies} == {"greenhouse", "lever", "smartrecruiters", "workday"}
    wd = next(c for c in cfg.companies if c.ats == "workday")
    assert isinstance(wd, WorkdayCompany) and wd.site == "External"
    assert all(c.active for c in cfg.companies)


def test_load_real_milano_yaml():
    cfg = load_companies(ROOT / "companies" / "milano.yaml")
    active = {c.slug for c in cfg.companies if c.active}
    assert {"adyen", "scalapay", "blackrock", "euronext", "deutsche-bank", "prometeia"} <= active
    assert not active & {"visa", "qonto", "franklin-templeton", "bank-of-america"}
    assert all(c.note for c in cfg.companies if not c.active)  # inactive entries say why
    # every active Workday entry records when its tenant and site were checked live
    assert all("verified live" in (c.note or "") for c in cfg.companies
               if c.active and c.ats == "workday")


def test_cli_skips_inactive(client, tmp_path):
    """Run the CLI on the real entries that have fixtures, plus the inactive ones."""
    from ingest import cli

    real = yaml.safe_load((ROOT / "companies" / "milano.yaml").read_text(encoding="utf-8"))
    keep = {"adyen", "scalapay", "blackrock", "visa", "qonto"}
    real["companies"] = [c for c in real["companies"] if c["slug"] in keep]
    path = tmp_path / "milano.yaml"
    path.write_text(yaml.safe_dump(real), encoding="utf-8")

    result = cli.run("milano", path, client)
    assert set(result["stats"]) == {"adyen", "scalapay", "blackrock"}
    assert result["stats"]["blackrock"] == {"fetched": 3, "kept": 0}
    assert result["stats"]["adyen"] == {"fetched": 3, "kept": 2}
    assert result["stats"]["scalapay"] == {"fetched": 3, "kept": 2}
    assert result["errors"] == []


def test_config_errors(tmp_path):
    bad = tmp_path / "c.yaml"
    bad.write_text("city: milano\ncompanies:\n  - {name: A, slug: a, ats: taleo}\n")
    with pytest.raises(ValidationError):
        load_companies(bad)
    bad.write_text("city: milano\ncompanies:\n  - {name: A, slug: a, ats: lever}\n")  # missing site
    with pytest.raises(ValidationError):
        load_companies(bad)
    bad.write_text(
        "city: milano\ncompanies:\n"
        "  - {name: A, slug: a, ats: lever, site: a}\n"
        "  - {name: B, slug: a, ats: lever, site: b}\n"
    )
    with pytest.raises(ValueError, match="duplicate"):
        load_companies(bad)
