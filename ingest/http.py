"""Shared HTTP plumbing: client factory, retry, optional response recording."""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import time
from pathlib import Path
from typing import Any

import httpx

log = logging.getLogger(__name__)

# Identify the bot and give site owners a way to reach you: set FINJOBS_CONTACT=you@example.com
_CONTACT = os.environ.get("FINJOBS_CONTACT", "").strip()
USER_AGENT = "finjobs-ingest/0.1" + (f" (+mailto:{_CONTACT})" if _CONTACT else "")
RETRY_STATUS = {429, 500, 502, 503, 504}
MIN_INTERVAL_PER_HOST = 1.0  # seconds between two requests to the same host


class HostThrottle:
    """httpx request hook: at most one request per `min_interval` seconds per host."""

    def __init__(self, min_interval: float = MIN_INTERVAL_PER_HOST, clock=time.monotonic, sleep=time.sleep):
        self.min_interval = min_interval
        self.clock = clock
        self.sleep = sleep
        self.last: dict[str, float] = {}

    def __call__(self, request: httpx.Request) -> None:
        host = request.url.host
        now = self.clock()
        prev = self.last.get(host)
        if prev is not None and now - prev < self.min_interval:
            self.sleep(self.min_interval - (now - prev))
            now = self.clock()
        self.last[host] = now


def _send(
    client: httpx.Client,
    method: str,
    url: str,
    *,
    retries: int = 3,
    backoff: float = 1.0,
    **kwargs: Any,
) -> httpx.Response:
    """Send a request, retrying 429/5xx and transport errors; raise on any other error."""
    for attempt in range(retries + 1):
        try:
            resp = client.request(method, url, **kwargs)
        except httpx.TransportError:
            if attempt == retries:
                raise
            time.sleep(backoff * 2**attempt)
            continue
        if resp.status_code in RETRY_STATUS and attempt < retries:
            wait = float(resp.headers.get("Retry-After", backoff * 2**attempt))
            log.warning("%s %s -> %s, retry in %.1fs", method, url, resp.status_code, wait)
            time.sleep(wait)
            continue
        resp.raise_for_status()
        return resp
    raise RuntimeError("unreachable")  # pragma: no cover


def request_json(client: httpx.Client, method: str, url: str, **kwargs: Any) -> Any:
    """Send a request (see `_send`) and return its decoded JSON."""
    return _send(client, method, url, **kwargs).json()


def request_text(client: httpx.Client, method: str, url: str, **kwargs: Any) -> str:
    """Send a request (see `_send`) and return its body as text (XML feeds, HTML)."""
    return _send(client, method, url, **kwargs).text


def fixture_name(request: httpx.Request) -> str:
    """Stable file name for a request: <host>_<path>_<hash(query+body)>.json."""
    slug = re.sub(r"[^A-Za-z0-9]+", "_", f"{request.url.host}{request.url.path}").strip("_")
    h = hashlib.sha1(request.url.query + request.content).hexdigest()[:10]
    return f"{request.method.lower()}_{slug}_{h}.json"


class RecordingTransport(httpx.BaseTransport):
    """Wraps a real transport and saves every response to `directory`.

    JSON bodies go under "json"; anything else (XML feeds) under "text", with its
    "content_type".
    """

    def __init__(self, directory: str | Path, inner: httpx.BaseTransport | None = None):
        self.dir = Path(directory)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.inner = inner or httpx.HTTPTransport()

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        resp = self.inner.handle_request(request)
        resp.read()
        record = {
            "request": {
                "method": request.method,
                "url": str(request.url),
                "body": request.content.decode() or None,
            },
            "status": resp.status_code,
            "json": _try_json(resp),
        }
        if record["json"] is None and resp.content:
            record["text"] = resp.text
            record["content_type"] = resp.headers.get("content-type")
        (self.dir / fixture_name(request)).write_text(
            json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        return resp


def _try_json(resp: httpx.Response) -> Any:
    try:
        return resp.json()
    except ValueError:
        return None


def make_client(
    record_dir: str | Path | None = None,
    timeout: float = 20.0,
    min_interval: float = MIN_INTERVAL_PER_HOST,
) -> httpx.Client:
    transport = RecordingTransport(record_dir) if record_dir else None
    return httpx.Client(
        transport=transport,
        timeout=timeout,
        headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
        follow_redirects=True,
        event_hooks={"request": [HostThrottle(min_interval)]},
    )
