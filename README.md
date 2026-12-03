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
| 0 · Census | `companies/census_milano.yaml`: 17 employers, platform per career site |
| 1 · Adapters | Greenhouse (verified on real responses), Lever, SmartRecruiters, Workday (synthetic fixtures only) |
| Active companies | Adyen, Scalapay. Visa and Qonto listed but inactive, with the reason in `note` |

Next: confirm one Workday tenant of a finance employer, then the adapters for the banks
(Oracle Recruiting Cloud, SuccessFactors, Avature, Radancy). See `CLAUDE.md`.
