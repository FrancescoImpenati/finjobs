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
| 0 · Census | `companies/census_milano.yaml`: 17 employers, platform per career site (Generali and Mediobanca found 2026-12-09) |
| 1 · Adapters | Greenhouse and Workday verified on real responses; Lever and SmartRecruiters on synthetic fixtures |
| Active companies | Adyen, Scalapay, BlackRock. Visa and Qonto listed but inactive, with the reason in `note` |

Next: an inRecruiting adapter (Mediobanca and many Italian employers), then Go Generali,
Oracle Recruiting Cloud, SuccessFactors, Avature. See `CLAUDE.md`.
