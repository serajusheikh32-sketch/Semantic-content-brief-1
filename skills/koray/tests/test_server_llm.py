import json
import os
import sys

import pytest

from server import koray_server as K
from server.engines import llm_answers as L

FIX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "llm")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import aio_audit  # noqa: E402


def fx(name):
    return json.load(open(os.path.join(FIX, name + ".json")))


@pytest.fixture(autouse=True)
def fresh(tmp_path, monkeypatch):
    for k in ("OPENAI_API_KEY", "DATAFORSEO_LOGIN", "DATAFORSEO_PASSWORD", "GEMINI_API_KEY", "PERPLEXITY_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    K.STATE.clear()
    K.start_path("brief", str(tmp_path))
    yield
    K.STATE.clear()


def test_pasted_text_kept_verbatim():
    text = "Mera Peak is 6,476 m high [1]. Autumn is best.\n- Permits are needed."
    a = L.parse_pasted("ChatGPT", "mera peak height", text, ["https://a.com/mera"])
    assert [ln.text for ln in a.lines] == ["Mera Peak is 6,476 m high [1].", "Autumn is best.", "- Permits are needed."]
    assert a.lines[0].cited == ["https://a.com/mera"] and a.lines[1].cited == []


def test_written_file_parses_in_aio_audit(tmp_path):
    a = L.from_perplexity(fx("perplexity"), "mera peak")
    path = L.write_answer_file(a, str(tmp_path))
    data = aio_audit.read_input(path)
    assert data["engine"] == "Perplexity" and data["query"] == "mera peak"
    assert data["groups"][1]["cited"] == ["https://a.com/mera", "https://c.com/season"]
    assert data["groups"][2]["cited"] == []


def test_from_gemini():
    a = L.from_gemini(fx("gemini"), "q")
    assert a.surface == "api" and a.lines[1].cited == ["https://a.com/mera", "https://b.com/nepal"]


def test_from_openai():
    a = L.from_openai(fx("openai"), "q")
    assert a.lines[0].cited == ["https://a.com/mera"] and a.lines[1].cited == ["https://c.com/season"]


def test_from_dataforseo():
    a = L.from_dataforseo(fx("dataforseo"), "q")
    assert a.engine == "ChatGPT" and a.lines[0].cited == ["https://a.com/mera"]


def test_openai_off_without_key():
    assert "off: set OPENAI_API_KEY" in K.fetch_llm_answer("openai", "q")


def test_paid_needs_cost_confirm(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test0000000000000000")
    monkeypatch.setattr(L, "http_post", lambda *a, **k: pytest.fail("no call before the cost is confirmed"))
    assert "confirm_cost=True" in K.fetch_llm_answer("openai", "q")


def test_api_answer_marked_api(tmp_path, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "AIzaTestTestTestTestTestTest0000")
    monkeypatch.setattr(L, "http_post", lambda url, body, headers=None: fx("gemini"))
    out = K.fetch_llm_answer("gemini", "mera peak height")
    f = next((tmp_path / "llm-answers").iterdir())
    assert "SURFACE: api" in f.read_text() and "evidence: E-" in out
    assert "AIzaTest" not in "".join(p.read_text() for p in (tmp_path / ".koray").iterdir() if p.is_file())


def test_ingest_tool_writes_app_answer(tmp_path):
    out = K.ingest_llm_answer("ChatGPT", "mera peak height", "Mera Peak is 6,476 m high.", ["https://a.com/mera"])
    f = next((tmp_path / "llm-answers").iterdir())
    assert "SURFACE: app" in f.read_text() and "evidence: E-" in out


def test_unconfirmed_paid_call_is_not_a_failure(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test0000000000000000")
    K.fetch_llm_answer("openai", "q")
    assert "failed" not in [ln for ln in K.status().splitlines() if "openai" in ln][0]
