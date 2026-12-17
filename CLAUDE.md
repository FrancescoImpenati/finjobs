# CLAUDE.md

FinJobs Milano: a job board for finance roles at selected Milan employers.
This repo holds the **job-ingest pipeline**: it collects postings from company
career sites (public ATS APIs) and filters them by city.

## Scope (current phase)

- Ingest only: fetch, normalise, filter by city, write `out/jobs.json`.
- **No database and no frontend yet.** Do not add them until asked.

## Layout

```
ingest/
  models.py          RawJob (exact API payload) and Job (normalised record)
  config.py          companies/<city>.yaml schema (one entry per company, keyed by `ats`)
  location.py        city filter (Milano: "Milano", "Milan", postcodes 201xx)
  http.py            shared httpx client, retry on 429/5xx, recording transport
  adapters/
    base.py          Adapter interface: fetch(company) -> RawJob*, normalize(raw) -> Job
    greenhouse.py    GET  boards-api.greenhouse.io/v1/boards/{board}/jobs
    lever.py         GET  api[.eu].lever.co/v0/postings/{site}?mode=json  (skip/limit)
    smartrecruiters.py GET api.smartrecruiters.com/v1/companies/{id}/postings (offset/limit)
    successfactors.py GET {host}/sitemap.xml  (Google Base job feed, one request; robots.txt bars /services/)
    workday.py       POST {host}/wday/cxs/{tenant}/{site}/jobs  (offset/limit, max 20)
  cli.py             python -m ingest run --city milano
companies/milano.yaml          companies the pipeline fetches (only active: true)
companies/census_milano.yaml   phase 0 census: target employers and their platforms
tests/fixtures/<ats>/          API responses replayed through httpx.MockTransport
                               real_*.json = trimmed real responses; the rest are synthetic.
                               JSON bodies go under "json", XML feeds under "text"
```

## Rules for the network

- One adapter per platform (ATS), never one per company.
- At most 1 request per second per host (`HostThrottle` in `ingest/http.py`).
- Set `FINJOBS_CONTACT=you@example.com` so the User-Agent carries a contact address.
- Respect robots.txt. Never fetch LinkedIn, Indeed or Glassdoor.
- Store title, location, dates, URL and a short snippet only; never recruiter names or emails.

## Conventions

- Python 3.11+, Pydantic v2, httpx (sync). Inject the `httpx.Client` into adapters
  so tests never touch the network.
- Each adapter does two pure things: `fetch` returns raw payloads as they came, and
  `normalize` maps one payload to a `Job`. The city filter runs after normalisation,
  on `Job.locations`.
- When one company fails, log the error, record it in the output and carry on.
- `Job.id` = `"{ats}:{company_slug}:{external_id}"`, stable across runs.
- To add an adapter, copy the browser request (DevTools → Copy as cURL), register
  the class in `adapters/__init__.py`, add a config model in `config.py`, and add
  fixtures and a test.

## Commands

```bash
pip install -r requirements-ingest.txt
python -m ingest run --city milano                 # -> out/jobs.json
python -m ingest run --city milano --record tests/fixtures/_recorded   # also save raw HTTP responses
pytest                # offline: replays fixtures
pytest -m live        # calls the real APIs; run from your laptop
```
