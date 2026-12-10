import io
import json
import os
import urllib.error

import pytest

from server import koray_server as K
from server.engines import firecrawl as F
from server.evidence import Evidence

PAGE = "<html><head><title>Mera Peak</title></head><body><nav>Home</nav><h1>Mera Peak Climbing</h1>" \
       "<p>Mera Peak is 6,476 m high and is the highest trekking peak in Nepal.</p>" + "<p>filler text</p>" * 20 + \
       "</body></html>"


@pytest.fixture(autouse=True)
def fresh(tmp_path, monkeypatch):
    K.STATE.clear()
    K.start_path("brief", str(tmp_path))
    monkeypatch.setattr(F, "fallback_fetch", lambda out_dir, url: (0, "fallback ok"))
    yield
    K.STATE.clear()


def _eids(out):
    return [ln.split("evidence: ", 1)[1].strip() for ln in out.splitlines() if "evidence: " in ln]


def test_firecrawl_html_saved_then_html2text(tmp_path, monkeypatch):
    monkeypatch.setenv("FIRECRAWL_API_KEY", "fc-testkey1234567890abcd")
    monkeypatch.setattr(F, "http_post", lambda url, body, headers: {"success": True, "data": {"rawHtml": PAGE}})
    out = K.ingest_page(urls=["https://www.example.com/mera"])
    text = (tmp_path / "research-data" / "text" / "example.txt").read_text()
    assert "[H1] Mera Peak Climbing" in text
    assert Evidence(str(tmp_path)).get(_eids(out)[0])["note"] == "firecrawl"


def test_402_falls_back_and_says_so(tmp_path, monkeypatch):
    monkeypatch.setenv("FIRECRAWL_API_KEY", "fc-testkey1234567890abcd")

    def boom(url, body, headers):
        raise urllib.error.HTTPError(url, 402, "Payment Required", {}, io.BytesIO(b'{"error":"credits"}'))
    monkeypatch.setattr(F, "http_post", boom)
    out = K.ingest_page(urls=["https://example.com/"])
    assert Evidence(str(tmp_path)).get(_eids(out)[0])["note"].startswith("fallback: 402")


def test_empty_page_not_saved_as_page(tmp_path, monkeypatch):
    monkeypatch.setenv("FIRECRAWL_API_KEY", "fc-testkey1234567890abcd")
    monkeypatch.setattr(F, "http_post", lambda url, body, headers: {"success": True, "data": {"rawHtml": "<p>x</p>"}})
    out = K.ingest_page(urls=["https://example.com/"])
    assert not (tmp_path / "research-data" / "html" / "example.html").exists()
    assert "fallback: empty" in Evidence(str(tmp_path)).get(_eids(out)[0])["note"]


def test_no_key_uses_fallback(tmp_path, monkeypatch):
    monkeypatch.delenv("FIRECRAWL_API_KEY", raising=False)
    out = K.ingest_page(urls=["https://example.com/"])
    assert Evidence(str(tmp_path)).get(_eids(out)[0])["note"].startswith("fallback: no FIRECRAWL_API_KEY")


def test_saved_file_ingested(tmp_path):
    f = tmp_path / "saved.html"
    f.write_text(PAGE)
    K.ingest_page(files=[str(f)])
    assert "[H1] Mera Peak Climbing" in (tmp_path / "research-data" / "text" / "saved.txt").read_text()


def test_key_not_in_evidence(tmp_path, monkeypatch):
    monkeypatch.setenv("FIRECRAWL_API_KEY", "fc-testkey1234567890abcd")
    monkeypatch.setattr(F, "http_post", lambda url, body, headers: {"success": True, "data": {"rawHtml": PAGE}})
    K.ingest_page(urls=["https://example.com/"])
    blob = "".join(p.read_text() for p in (tmp_path / ".koray").iterdir() if p.is_file())
    assert "fc-testkey1234567890abcd" not in blob
