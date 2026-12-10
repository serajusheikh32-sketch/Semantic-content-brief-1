"""ISSUE-01, 05, 13, 14, 19, 21, 25 (ISSUE-LOG.md). Written before the fixes; each must fail on 3.2.5."""
import json
import os
import subprocess
import sys
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
S = os.path.join(os.path.dirname(HERE), "scripts")
sys.path.insert(0, S)
sys.path.insert(0, HERE)
import aio_audit as AA  # noqa: E402


def run(script, *args):
    return subprocess.run([sys.executable, os.path.join(S, script), *args], capture_output=True, text=True, encoding="utf-8",
                          env={**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"})


# ISSUE-13 / 21
def test_register_keeps_every_page(tmp_path):
    from server.engines import firecrawl as F
    F.register_page(str(tmp_path), "a", "https://a.com/one")
    F.register_page(str(tmp_path), "a-two", "https://a.com/two")
    assert F.page_sources(str(tmp_path)) == {"a": "https://a.com/one", "a-two": "https://a.com/two"}


def test_parallel_register_loses_nothing(tmp_path):
    from server.engines import firecrawl as F
    ts = [threading.Thread(target=F.register_page, args=(str(tmp_path), f"p{i}", f"https://s.com/{i}")) for i in range(12)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert len(F.page_sources(str(tmp_path))) == 12


# ISSUE-01
def test_trailer_and_none_chip_are_not_citations(tmp_path):
    f = tmp_path / "a.txt"
    f.write_text("QUERY: q\nANSWER:\nS1: First line.\nCITED: https://one.com/a\nS2: Last line.\n"
                 "CITED: none [chip -> https://chip.com/x]\nSOURCES LISTED (3)\nhttps://t1.com/a\nALL SOURCES\nhttps://t2.com/b\n",
                 encoding="utf-8")
    g = {x["n"]: x["cited"] for x in AA.read_input(str(f))["groups"]}
    assert g == {1: ["https://one.com/a"], 2: []}


# ISSUE-14
def test_html_url_with_query_string_matches(tmp_path):
    page = tmp_path / "p.html"
    page.write_text("<html><body><h1>T</h1><p>Camp rooms cost forty dollars a night at the lodge.</p></body></html>", encoding="utf-8")
    aio = tmp_path / "aio.txt"
    aio.write_text("QUERY: q\nAIO:\nS1: Camp rooms cost forty dollars a night at the lodge.\nCITED: https://x.invalid/p?a=b\n", encoding="utf-8")
    out = tmp_path / "o.json"
    r = run("aio_audit.py", str(aio), str(tmp_path / "o.xlsx"), "--html", f"https://x.invalid/p?a=b={page}", "--json", str(out))
    assert "not read" not in out.read_text(encoding="utf-8"), r.stdout + r.stderr


# ISSUE-05 / 19 / 25
def _md(tmp_path, name, text):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return p


def _handoff(tmp_path, md, gpt):
    return run("research/koray_handoff.py", str(md), "--gpt", gpt, "--out", str(tmp_path / "h.xlsx"), "--tag", "t")


def test_serp_sections_get_a_place(tmp_path):
    md = _md(tmp_path, "s.md", "# T\n\n## 1. SERP composition table + intent mix\n\n| Type | Count |\n|---|---|\n| blog | 4 |\n\n"
             "## 5. Topic & subtopic clusters + coverage grid\n\n| Cluster | Pages |\n|---|---|\n| cost | 5 |\n\n"
             "## 11. Gaps & recommendations\n\n| Gap | Priority |\n|---|---|\n| permits | High |\n")
    r = _handoff(tmp_path, md, "SERP Analysis")
    assert "NOT IN THE LEDGER" not in r.stdout and 'SERP Analysis findings — t' in r.stdout, r.stdout + r.stderr


def test_aio_sections_kept_by_import_are_not_warned(tmp_path):
    md = _md(tmp_path, "a.md", "# T\n\n## Cited sources (desktop)\n\n| URL | Competitor |\n|---|---|\n| https://a.com | yes |\n\n"
             "## Sentences (desktop)\n\n| S | Sentence |\n|---|---|\n| S1 | text |\n\n## Patterns\n\n| Pattern | Logic |\n|---|---|\n| p | l |\n")
    r = _handoff(tmp_path, md, "AIO Decision")
    assert "NOT IN THE LEDGER" not in r.stdout and "KEPT BY THE IMPORT" in r.stdout, r.stdout + r.stderr
    assert "AIO Decision findings — t" in r.stdout  # ISSUE-195: the cited sources go in as a finding source


def test_llm_not_cited_and_compared_get_a_place(tmp_path):
    md = _md(tmp_path, "l.md", "# T\n\n## Patterns\n\n| Pattern | Logic |\n|---|---|\n| p | l |\n\n## Not cited\n\n| Page | Engine |\n|---|---|\n| a.com | gpt |\n\n"
             "## Engines compared\n\n| Engine | Style |\n|---|---|\n| gpt | short |\n")
    r = _handoff(tmp_path, md, "LLM Decision")
    assert "NOT IN THE LEDGER" not in r.stdout and 'LLM Decision findings — t' in r.stdout, r.stdout + r.stderr


import pytest


@pytest.mark.parametrize("head", ["Gaps", "3) Gaps", "11. Gaps & recommendations"])
def test_gaps_heading_with_or_without_number(tmp_path, head):
    md = _md(tmp_path, "g.md", "# T\n\n## %s\n\n| Gap | Priority |\n|---|---|\n| permits | High |\n" % head)
    r = _handoff(tmp_path, md, "SERP Analysis")
    assert "NOT IN THE LEDGER" not in r.stdout, r.stdout + r.stderr
