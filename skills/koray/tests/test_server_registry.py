import pytest

from server import koray_server as K
from server.engines import registry as R

ALL_KEYS = ["SERPAPI_KEY", "TEXTRAZOR_KEY", "FIRECRAWL_API_KEY", "GEMINI_API_KEY", "PERPLEXITY_API_KEY",
            "OPENAI_API_KEY", "DATAFORSEO_LOGIN", "DATAFORSEO_PASSWORD", "GOOGLE_ENTITY_KEY", "PAGESPEED_KEY",
            "BING_WMT_KEY"]


@pytest.fixture(autouse=True)
def no_keys(monkeypatch):
    for k in ALL_KEYS:
        monkeypatch.delenv(k, raising=False)
    K.STATE.clear()


def _state(name):
    return next(e for e in R.status() if e["name"] == name)


def test_paid_engines_off_without_key():
    for name in ("openai", "dataforseo"):
        e = _state(name)
        assert e["state"] == "off" and e["paid"] and "paid" in e["text"]


def test_textrazor_on_with_key(monkeypatch):
    monkeypatch.setenv("TEXTRAZOR_KEY", "x" * 20)
    assert _state("textrazor")["state"] == "on"


def test_keyless_engine_on():
    assert _state("wikidata")["state"] == "on"


def test_status_tool_lists_engines(tmp_path):
    K.start_path("brief", str(tmp_path))
    out = K.status()
    assert "textrazor" in out and "openai" in out


def test_salience_without_key_message(tmp_path):
    (tmp_path / "p.txt").write_text("TITLE: x\n[H1] Mera Peak\nMera Peak is in Nepal.\n")
    K.start_path("brief", str(tmp_path))
    out = K.salience("p.txt")
    assert "TEXTRAZOR_KEY is not set" in out
