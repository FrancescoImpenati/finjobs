# Fixtures

Each file holds one HTTP exchange in the format `ingest.http.RecordingTransport`
writes: `{"request": {method, url, body}, "status", "json"}`. A response that is not
JSON (the SuccessFactors XML feed) is stored as `"text"` with its `"content_type"`.
`tests/conftest.py` replays them by matching method, URL (query order ignored)
and JSON body.

Two kinds:

- `real_*.json`: real responses captured between 2026-12-03 and 2026-12-18, trimmed
  to a few jobs and short descriptions. Used by `tests/test_real_payloads.py`.
- everything else: synthetic, built by hand from each ATS's public docs to
  cover edge cases (multiple offices, postcodes, Workday "N Locations").
  They use the fictional companies in `companies_synthetic.yaml`.

To record more real responses, from a machine that reaches the ATS hosts:

```bash
python -m ingest run --city milano --record tests/fixtures/_recorded
```

then trim the files, rename them `real_<company>.json`, move them into the
right `<ats>/` folder and add a test.
