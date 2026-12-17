"""Adapter registry: ats name -> Adapter class."""
from __future__ import annotations

import httpx

from ingest.adapters.base import Adapter
from ingest.adapters.greenhouse import GreenhouseAdapter
from ingest.adapters.lever import LeverAdapter
from ingest.adapters.smartrecruiters import SmartRecruitersAdapter
from ingest.adapters.successfactors import SuccessFactorsAdapter
from ingest.adapters.workday import WorkdayAdapter

ADAPTERS: dict[str, type[Adapter]] = {
    a.ats: a
    for a in (GreenhouseAdapter, LeverAdapter, SmartRecruitersAdapter, SuccessFactorsAdapter,
              WorkdayAdapter)
}


def get_adapter(ats: str, client: httpx.Client) -> Adapter:
    return ADAPTERS[ats](client)


__all__ = ["ADAPTERS", "Adapter", "get_adapter"]
