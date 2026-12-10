"""ISSUE-24 (2026-12-07): `ledger.py aio-import` reads citation_audit.py's JSON for the LLM lines (kind aio,
`AI answer (<engine>, <date>)`), so K142/K143 can close without hand-made import files."""
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "scripts"))
sys.path.insert(0, HERE)
import ledger as L  # noqa: E402
import validate_brief as VB  # noqa: E402
import validate_map as VM  # noqa: E402
from test_koray import brief  # noqa: E402

SRC = "AI answer (Perplexity, 2026-12-02)"
A1 = "The trek takes 14 days from Lukla."
A2 = "Permits cost USD 50."
A3 = "Porters carry 25 kg."


def _line(engine, text, mt, fmt="paragraph", pos="top", verdict="match"):
    return {"engine": engine, "answer_line": text, "cited": "yes", "cited_urls": "https://p.test/a", "match_type": mt,
            "format": fmt, "position": pos, "verdict": verdict, "numbers_not_in_source": ""}


def _setup():
    d = tempfile.mkdtemp()
    led = {"mode": "brief", "page": "/ebc/", "site": "x.com", "gate": {}, "sources": [{"name": SRC, "kind": "aio", "items": [
        {"item": A1, "placed_in": "2"},
        {"item": A2 + " " + A3, "placed_in": "2"}]}]}
    audit = {"audits": [
        {"engine": "Gemini", "lines": [_line("Gemini", A1, "copy", "list item", "bottom")]},
        {"engine": "Perplexity", "lines": [_line("Perplexity", A1, "paraphrase", "table cell", "middle"),
                                           _line("Perplexity", A2, "close"),
                                           _line("Perplexity", A3, "none", "none", "none", "no cited passage found")]}],
        "patterns": {"Perplexity": {"format": {"paragraph": 2}, "position": {"top": 2}}, "Gemini": {"format": {"list item": 1}}}}
    lp, ap = os.path.join(d, "ledger.json"), os.path.join(d, "citation-audit.json")
    json.dump(led, open(lp, "w", encoding="utf-8"))
    json.dump(audit, open(ap, "w", encoding="utf-8"))
    return d, lp, ap


def _import():
    d, lp, ap = _setup()
    try:
        L.cmd_aio_import(["ledger.py", "aio-import", lp, "--name", SRC, ap])  # SystemExit fails the test
        return json.load(open(lp, encoding="utf-8"))
    finally:
        shutil.rmtree(d, ignore_errors=True)


def test_aio_import_reads_citation_audit():
    src = _import()["sources"][0]
    i1, i2 = src["items"]
    # item 1 equals a Perplexity line; the Gemini line with the same text is not used
    assert (i1["match_type"], i1["source_format"], i1["source_position"]) == ("paraphrase", "table cell", "middle")
    # item 2 holds two lines: the strongest match wins
    assert i2["match_type"] == "close"
    assert (i2["source_format"], i2["source_position"]) == ("paragraph", "top")
    assert src["aio_pattern"] == {"format": {"paragraph": 2}, "position": {"top": 2}}


def test_llm_lines_close_b3_after_citation_import(monkeypatch, tmp_path):
    monkeypatch.setattr(L, "UPLOADS_DIR", str(tmp_path))  # the real uploads folder must not leak in
    led = _import()
    for it in led["sources"][0]["items"]:
        it["drift"] = "none"
    b = brief()
    b["aio_pattern"] = {"format": {"paragraph": 2}, "position": {"top": 2}, "passage_style": "paragraph sentence first"}
    res = {r["id"]: (r["status"], r["detail"]) for r in VB.run_checks(b, {}, [], None, led, VM.load_rules(), False)}
    assert res["K142"][0] == "PASS", res["K142"]
    assert res["K143"][0] == "PASS", res["K143"]
