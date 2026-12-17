import json

import httpx

from ingest.http import RecordingTransport
from tests.conftest import ReplayTransport, load_fixtures


def test_recording_transport_roundtrip(tmp_path):
    inner = httpx.MockTransport(lambda r: httpx.Response(200, json={"jobs": [{"id": 1}]}))
    rec = RecordingTransport(tmp_path, inner=inner)
    with httpx.Client(transport=rec) as c:
        c.post("https://x.example/wday/cxs/t/s/jobs", json={"limit": 20, "offset": 0})
    files = list(tmp_path.glob("*.json"))
    assert len(files) == 1
    saved = json.loads(files[0].read_text())
    assert saved["request"]["method"] == "POST" and saved["json"] == {"jobs": [{"id": 1}]}

    # a recording can be replayed by the test harness as is
    with httpx.Client(transport=ReplayTransport(load_fixtures(tmp_path))) as c:
        r = c.post("https://x.example/wday/cxs/t/s/jobs", json={"offset": 0, "limit": 20})
    assert r.json() == {"jobs": [{"id": 1}]}


def test_recording_transport_keeps_non_json_bodies(tmp_path):
    """XML feeds (SuccessFactors) are saved as text, so they can be replayed as fixtures."""
    import json as _json

    import httpx

    from ingest.http import RecordingTransport

    inner = httpx.MockTransport(lambda req: httpx.Response(
        200, text="<rss><channel/></rss>", headers={"content-type": "text/xml"}))
    with httpx.Client(transport=RecordingTransport(tmp_path, inner=inner)) as c:
        c.get("https://jobs.example.com/sitemap.xml")
    (rec_file,) = tmp_path.iterdir()
    rec = _json.loads(rec_file.read_text(encoding="utf-8"))
    assert rec["json"] is None
    assert rec["text"] == "<rss><channel/></rss>" and rec["content_type"] == "text/xml"
