"""python -m ingest run --city milano [--companies PATH] [--out PATH] [--record DIR]"""
from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

import httpx

from ingest.adapters import get_adapter
from ingest.config import load_companies
from ingest.location import get_city
from ingest.models import Job, utcnow

log = logging.getLogger("ingest")


def run(city: str, companies_path: Path, client: httpx.Client) -> dict:
    rule = get_city(city)
    cfg = load_companies(companies_path)
    jobs: list[Job] = []
    errors: list[dict] = []
    stats: dict[str, dict[str, int]] = {}
    for company in cfg.companies:
        if not company.active:
            log.info("%-24s skipped (inactive): %s", company.slug, company.note or "")
            continue
        try:
            all_jobs = get_adapter(company.ats, client).run(company)
        except Exception as exc:  # one broken company must not sink the run
            log.error("%s (%s): %s", company.slug, company.ats, exc)
            errors.append({"company": company.slug, "ats": company.ats, "error": repr(exc)})
            continue
        kept = [j for j in all_jobs if any(rule.matches(loc) for loc in j.locations)]
        stats[company.slug] = {"fetched": len(all_jobs), "kept": len(kept)}
        log.info("%-24s %-16s fetched=%4d kept=%4d", company.slug, company.ats, len(all_jobs), len(kept))
        jobs.extend(kept)

    unique = {j.id: j for j in jobs}  # same posting listed twice -> keep one
    ordered = sorted(unique.values(), key=lambda j: (j.company_slug, j.title, j.id))
    return {
        "city": city,
        "generated_at": utcnow().isoformat(),
        "count": len(ordered),
        "stats": stats,
        "errors": errors,
        "jobs": [j.model_dump(mode="json") for j in ordered],
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m ingest")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="fetch, normalise, filter by city, write JSON")
    r.add_argument("--city", required=True)
    r.add_argument("--companies", type=Path, help="default: companies/<city>.yaml")
    r.add_argument("--out", type=Path, default=Path("out/jobs.json"))
    r.add_argument("--record", type=Path, help="also save raw HTTP responses to this dir")
    r.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s %(name)s: %(message)s",
    )
    companies = args.companies or Path("companies") / f"{args.city.lower()}.yaml"

    from ingest.http import make_client

    with make_client(record_dir=args.record) as client:
        result = run(args.city, companies, client)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    log.info("wrote %d jobs to %s (%d company errors)", result["count"], args.out, len(result["errors"]))
    # exit 1 only if every company failed
    return 1 if result["errors"] and not result["stats"] else 0
