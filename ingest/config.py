"""Schema of companies/<city>.yaml."""
from __future__ import annotations

from pathlib import Path
from typing import Annotated, Literal, Union

import yaml
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter


class _Company(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str
    slug: str = Field(pattern=r"^[a-z0-9][a-z0-9-]*$")
    active: bool = True  # false = listed but skipped by `run` (unverified or pending a decision)
    note: str | None = None  # why it is inactive, where the config came from


class GreenhouseCompany(_Company):
    ats: Literal["greenhouse"]
    board: str  # boards.greenhouse.io/<board>


class LeverCompany(_Company):
    ats: Literal["lever"]
    site: str  # jobs.lever.co/<site>
    region: Literal["global", "eu"] = "global"  # eu -> api.eu.lever.co


class SmartRecruitersCompany(_Company):
    ats: Literal["smartrecruiters"]
    company_id: str  # jobs.smartrecruiters.com/<company_id>


class SuccessFactorsCompany(_Company):
    ats: Literal["successfactors"]
    host: str  # career site of SAP SuccessFactors Recruiting Marketing, e.g. jobs.intesasanpaolo.com


class WorkdayCompany(_Company):
    ats: Literal["workday"]
    host: str  # e.g. acme.wd3.myworkdayjobs.com
    tenant: str  # e.g. acme
    site: str  # e.g. External


CompanyConfig = Annotated[
    Union[GreenhouseCompany, LeverCompany, SmartRecruitersCompany, SuccessFactorsCompany,
          WorkdayCompany],
    Field(discriminator="ats"),
]


class CompaniesFile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    city: str
    companies: list[CompanyConfig]


def load_companies(path: str | Path) -> CompaniesFile:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    cfg = TypeAdapter(CompaniesFile).validate_python(data)
    slugs = [c.slug for c in cfg.companies]
    dupes = {s for s in slugs if slugs.count(s) > 1}
    if dupes:
        raise ValueError(f"duplicate company slugs: {sorted(dupes)}")
    return cfg
