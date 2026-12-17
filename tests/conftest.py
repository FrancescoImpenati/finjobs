"""Replay recorded HTTP exchanges from tests/fixtures through httpx.MockTransport."""
from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

import httpx
import pytest

FIXTURES = Path(__file__).parent / "fixtures"


def _key(method: str, url: str, body: str | bytes | None) -> tuple:
    parts = urlsplit(str(url))
    query = tuple(sorted(parse_qsl(parts.query, keep_blank_values=True)))
    if isinstance(body, bytes):
        body = body.decode() or None
    parsed = json.dumps(json.loads(body), sort_keys=True) if body else None
    return (method.upper(), f"{parts.scheme}://{parts.netloc}{parts.path}", query, parsed)


def load_fixtures(root: Path = FIXTURES) -> dict[tuple, dict]:
    table = {}
    for f in root.rglob("*.json"):
        rec = json.loads(f.read_text(encoding="utf-8"))
        r = rec["request"]
        table[_key(r["method"], r["url"], r.get("body"))] = rec
    return table


class ReplayTransport(httpx.MockTransport):
    def __init__(self, table: dict[tuple, dict], overrides: dict | None = None):
        self.table = table
        self.overrides = overrides or {}  # url prefix -> status code
        self.calls: list[httpx.Request] = []
        super().__init__(self._handle)

    def _handle(self, request: httpx.Request) -> httpx.Response:
        self.calls.append(request)
        for prefix, status in self.overrides.items():
            if str(request.url).startswith(prefix):
                return httpx.Response(status, json={"error": "forced"})
        rec = self.table.get(_key(request.method, str(request.url), request.content))
        if rec is None:
            return httpx.Response(404, json={"error": f"no fixture for {request.method} {request.url}"})
        if rec.get("text") is not None:
            return httpx.Response(rec["status"], text=rec["text"],
                                  headers={"content-type": rec.get("content_type") or "text/plain"})
        return httpx.Response(rec["status"], json=rec["json"])


@pytest.fixture(scope="session")
def fixture_table():
    return load_fixtures()


@pytest.fixture
def replay(fixture_table):
    return ReplayTransport(fixture_table)


@pytest.fixture
def client(replay):
    with httpx.Client(transport=replay) as c:
        yield c


@pytest.fixture
def no_sleep(monkeypatch):
    monkeypatch.setattr("ingest.http.time.sleep", lambda s: None)
