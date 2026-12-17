# FinJobs Milano: job ingest

Collects job postings from the career sites of selected Milan finance employers,
through the platforms (ATS) behind those sites, and keeps the ones based in Milan.

## Quick start

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows  (macOS/Linux: source .venv/bin/activate)
pip install -r requirements-ingest.txt

pytest                            # offline tests, replay recorded responses
set FINJOBS_CONTACT=you@example.com   # Windows (macOS/Linux: export ...)
pytest -m live                    # calls the real APIs for the active companies
python -m ingest run --city milano    # writes out/jobs.json
```

## Status

| Phase | State |
| --- | --- |
| 0 · Census | `companies/census_milano.yaml`: 80 employers (all Tier 1, about half of Tier 2), platform per career site |
| 1 · Adapters | Greenhouse, Workday and SuccessFactors verified on real responses; Lever and SmartRecruiters on synthetic fixtures |
| Active companies | 19: Adyen, Scalapay, BlackRock, 15 Workday sites checked live on 2026-12-18, Intesa Sanpaolo. Inactive entries say why in `note` |

Next: check the other SuccessFactors sites (Allianz, EY, KPMG, Nomura, HSBC), then
Avature, Oracle Recruiting Cloud, Ashby, inRecruiting, Talentsoft, Go Generali. See `CLAUDE.md`.
