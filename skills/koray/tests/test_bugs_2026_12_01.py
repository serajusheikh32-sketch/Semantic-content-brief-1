"""Bugs of the 2026-12-01 brief. Each test failed before its fix."""
import io
import json
import os
import sys
import urllib.error

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import serp_fetch as SF  # noqa: E402
from server.engines import gaps as G  # noqa: E402
from server.engines import llm_answers as L  # noqa: E402
from server.engines import registry as R  # noqa: E402

VIEWER = "https://www.google.com/searchviewer/10?svid=abc"
O = {"gl": "us", "hl": "en", "device": "desktop"}


def res(**kw):
    return {"fetched": "2026-12-01 10:00", "references": ["https://a.com/x", VIEWER], "organic": ["https://a.com/x"],
            "aio": [{"text": "It costs [Highlight start] $40 to $60 per visit [Highlight end] , with tax.",
                     "links": ["https://a.com/x", VIEWER], "item": False},
                    {"text": "Local listings include A and B.", "links": [VIEWER], "item": False}], **kw}


def files(tmp_path, r):
    SF.write_files("dental visit", r, O, str(tmp_path))
    txt = (tmp_path / "dental-visit-desktop-2026-12-01-aio.txt").read_text(encoding="utf-8")
    meta = json.loads((tmp_path / "dental-visit-desktop-2026-12-01-fetch.json").read_text(encoding="utf-8"))
    return txt, meta


def test_highlight_markup_is_not_text(tmp_path):
    txt, _ = files(tmp_path, res())
    assert "S1: It costs $40 to $60 per visit, with tax.\n" in txt


def test_google_viewer_links_are_kept_apart(tmp_path):
    txt, meta = files(tmp_path, res())
    assert "searchviewer" not in txt and "CITED: https://a.com/x\n" in txt
    assert meta["google_viewer_links"] == {"S1": [VIEWER], "S2": [VIEWER]}
    assert meta["references"] == ["https://a.com/x"]


def test_rebuild_from_a_saved_fetch_keeps_the_viewer_links(tmp_path):
    files(tmp_path, res())
    p = tmp_path / "dental-visit-desktop-2026-12-01-fetch.json"
    SF.main(["serp_fetch.py", "dental visit", "--json", str(p), "--out", str(tmp_path)])
    meta = json.loads(p.read_text(encoding="utf-8"))
    assert meta["google_viewer_links"] == {"S1": [VIEWER], "S2": [VIEWER]} and "Highlight" not in meta["aio"][0]["text"]


def test_an_api_error_shows_the_servers_words(monkeypatch):
    def boom(req, timeout=0):
        raise urllib.error.HTTPError("u", 404, "Not Found", {}, io.BytesIO(b'{"error":{"message":"model is retired"}}'))
    monkeypatch.setattr(L.urllib.request, "urlopen", boom)
    with pytest.raises(RuntimeError, match="HTTP 404: model is retired"):
        L.http_post("https://x.test", {})


def test_gap_summary_shows_every_kind():
    g = {"path": "brief", "missing": [{"kind": "ledger item", "where": f"r{i}", "text": "t"} for i in range(200)]
         + [{"kind": "step", "where": "steps_done", "text": "step 3.2 is open"}], "unknown": [], "inferred": []}
    assert "step 3.2 is open" in G.summary(g, 40) and "before a phase close" in G.summary(g, 40)


def test_docs_name_the_real_parameter_and_command():
    plugin = os.path.dirname(os.path.dirname(ROOT))
    def rd(*p):
        return open(os.path.join(plugin, *p), encoding="utf-8").read()
    for f in (("skills", "koray", "SKILL.md"), *(("agents", a) for a in os.listdir(os.path.join(plugin, "agents")))):
        assert "evidence_view(id" not in rd(*f), f
    assert "--autosuggest --templates` (say the cost" in rd("skills", "koray-brief", "SKILL.md")


def test_serpapi_quota_is_not_a_fixed_number():
    assert "100" not in next(e for e in R.ENGINES if e["name"] == "serpapi")["cost"]
