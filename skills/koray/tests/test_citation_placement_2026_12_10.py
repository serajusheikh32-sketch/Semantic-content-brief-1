"""Citation placement (2026-12-10): a pattern is applied only when the writer can read it in a row (K225), the brief xlsx
lists which line is for which engine, the strategy note is checked before the score, and the AI Overview's cited
sources table reaches the ledger (ISSUE-195)."""
import copy
import json
import os
import sys

from openpyxl import load_workbook

import test_koray as TK  # puts the scripts folder on the path
import build_brief as B
import draft_check as D

LINE = "the service cost starts at USD 20"


def test_k225_row_without_the_pattern_fails():
    ec = TK.ExpertChecks()
    d0, led = ec.brief()

    def k225(value, limit=None):
        d = copy.deepcopy(d0)
        d["expert"]["patterns"]["P01"] = value
        if limit is not None:
            d["rows"][1]["word_limit"] = limit
        return ec.kb(d, led)["K225"]

    assert k225(f'row 2: "{LINE}"')[0]
    assert not k225("row 2")[0]                                       # a row number alone proves nothing
    assert not k225('row 2: "words that no writer will ever read here"')[0]
    assert not k225('row 2: "USD 20"')[0]                             # under 5 words
    assert not k225(f'row 3: "{LINE}"')[0]                            # the words are in another row
    assert not k225(f'row 2: "{LINE}"', limit=0)[0]                   # a heading-only row writes nothing
    assert k225("n/a — this page asks no question with a number")[0]
    # the writer cell is what counts when the row has one, not the check-only steps
    d = copy.deepcopy(d0)
    d["rows"][1]["writer"] = {"plan": ["Open with the monthly price of the basic plan."]}
    assert not ec.kb(d, led)["K225"][0]
    d["expert"]["patterns"] = {p: 'row 2: "Open with the monthly price"' for p in ("P01", "P02")} | {"P03": "expert.retrieval"}
    assert ec.kb(d, led)["K225"][0]


def test_citation_placement_sheet(tmp_path):
    d = TK.brief()
    d["rows"][1]["writer"] = {"plan": ["Say the price in the first sentence."]}
    d["expert"] = {"patterns": {"P01": 'row 2: "Say the price in the first"', "P03": "expert.retrieval"}}
    out = str(tmp_path / "b.xlsx")
    B.build(d, out, [])
    got = [[c.value for c in r] for r in load_workbook(out)["Citation Placement"].iter_rows()]
    assert got[0] == ["Engine", "Pattern", "Row", "Heading", "Writer plan line"]
    assert len(got) == 2                                              # P03 lives in no row
    engine, pattern, row, heading, line = got[1]
    assert "ChatGPT" in engine and "Perplexity" in engine and pattern.startswith("P01")
    assert row == 2 and heading == d["rows"][1]["vector"] and line == "1. Say the price in the first sentence."


NOTE = """Reader: a small team lead who has to pick a plan this week.
Main answer: Basic is enough while the team stays under five people.
Price lives in the opening section only, and we say who set it there once.
Koray decides the order of everything we write.
Slawski decides which question each part answers first.
Petrovic wants that answer near the top; King adds follow-ups where one exists.
Barnard wants proof the first time we claim something.
AI Overview and Gemini read the price section; ChatGPT reads the top box; Perplexity reads the short list.
"""
BRIEF = {"page": {}, "rows": [{"steps": ["Decisive sentence: the basic plan costs USD 20 a month as of Oct 2026."]}]}


def test_score_needs_strategy_note_in_own_words(tmp_path, capsys):
    draft = tmp_path / "d.md"
    draft.write_text("# T\n\nBasic costs USD 20 a month.\n", encoding="utf-8")
    note = tmp_path / "strategy-note.md"
    probs = lambda: " | ".join(D.strategy_note_problems(str(draft), BRIEF))  # noqa: E731
    assert "no strategy-note.md" in probs()
    note.write_text(NOTE, encoding="utf-8")
    assert probs() == ""
    note.write_text("\n".join(NOTE.splitlines()[:5]), encoding="utf-8")
    assert "8 lines" in probs()
    note.write_text(NOTE.replace("Barnard", "someone").replace("Perplexity", "another"), encoding="utf-8")
    assert "Barnard" in probs() and "Perplexity" in probs()
    note.write_text(NOTE + "The basic plan costs USD 20 a month as of Oct.\n", encoding="utf-8")
    assert "copied" in probs()
    # the score gate says it, in the full run and in the human pass
    note.unlink()
    (tmp_path / "b.json").write_text(json.dumps(BRIEF), encoding="utf-8")
    for layer in ([], ["--layer", "human"]):
        assert D.main(["x", "score", str(draft), "--brief", str(tmp_path / "b.json")] + layer) == 1
        assert "no strategy-note.md" in capsys.readouterr().out


def test_aio_cited_sources_reach_the_ledger(tmp_path, capsys):
    sys.path.insert(0, os.path.join(TK.S, "research"))
    import koray_handoff as H
    md = tmp_path / "AIO Decision.md"
    md.write_text("# AIO\n\n## Cited sources (desktop)\n\n| Source | URL | Declared competitor |\n|---|---|---|\n"
                  "| a.com | https://a.com/x | yes |\n| b.com | https://b.com/y | no |\n\n"
                  "## Patterns\n\n| Pattern | Logic |\n|---|---|\n| answer first | lifted |\n", encoding="utf-8")
    out = tmp_path / "h.xlsx"
    H.main(["koray_handoff.py", str(md), "--gpt", "AIO Decision", "--out", str(out)])
    said = capsys.readouterr().out
    rows = [[c.value for c in r] for r in load_workbook(out)["Findings"].iter_rows()]
    assert [r[0] for r in rows[1:]] == ["https://a.com/x", "https://b.com/y"]
    assert '--name "AIO Decision findings" --kind finding' in said
    assert "KEPT BY THE IMPORT" not in said and "NOT IN THE LEDGER" not in said
