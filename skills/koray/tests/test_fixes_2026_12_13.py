import json
import os

import pytest

from server import koray_server as K
from server.engines import firecrawl as F

PAGE = "<html><head><title>T</title></head><body><h1>Page {n}</h1><p>Some real text here.</p>" + "<p>filler</p>" * 20 + "</body></html>"


@pytest.fixture(autouse=True)
def fresh(tmp_path, monkeypatch):
    K.STATE.clear()
    K.start_path("brief", str(tmp_path))
    monkeypatch.delenv("FIRECRAWL_API_KEY", raising=False)
    monkeypatch.setattr(F, "fallback_fetch", lambda out_dir, url: (0, "fallback ok"))
    yield
    K.STATE.clear()


def _data(tmp_path):
    h, t = tmp_path / "research-data" / "html", tmp_path / "research-data" / "text"
    h.mkdir(parents=True, exist_ok=True)
    t.mkdir(parents=True, exist_ok=True)
    return h, t


def test_ingest_converts_only_new_pages(tmp_path, monkeypatch):
    h, t = _data(tmp_path)
    (h / "old.html").write_text(PAGE.format(n="OLD"), encoding="utf-8")
    (t / "old.txt").write_text("TEXT OF THE NEWER PAGE", encoding="utf-8")
    monkeypatch.setenv("FIRECRAWL_API_KEY", "fc-testkey1234567890abcd")
    monkeypatch.setattr(F, "http_post", lambda url, body, headers: {"success": True, "data": {"rawHtml": PAGE.format(n="NEW")}})
    K.ingest_page(urls=["https://new.com/"])
    assert (t / "old.txt").read_text(encoding="utf-8") == "TEXT OF THE NEWER PAGE"
    assert "Page NEW" in (t / "new.txt").read_text(encoding="utf-8")


def test_ingest_files_does_not_overwrite_other_url(tmp_path):
    h, t = _data(tmp_path)
    old = PAGE.format(n="OLD")
    (h / "a.html").write_text(old, encoding="utf-8")
    (h / "sources.json").write_text(json.dumps({"a": "https://a.com/trip"}), encoding="utf-8")
    f = tmp_path / "a.html"
    f.write_text(PAGE.format(n="OTHER"), encoding="utf-8")
    K.ingest_page(files=[str(f)])
    assert (h / "a.html").read_text(encoding="utf-8") == old
    assert any("Page OTHER" in p.read_text(encoding="utf-8") for p in h.glob("*.html"))
