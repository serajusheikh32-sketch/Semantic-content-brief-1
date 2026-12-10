"""Plugin doctor 2026-12-08 (third run, old OPEN issues): 29, 31, 32, 33, 36, 37/103, 41, 53, 60 (held values), 65 (name),
71, 73, 102 (H1 in <header>). Made-up data only."""
import json
import os
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
S = os.path.join(os.path.dirname(HERE), "scripts")
PLUGIN = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, S)
import process_checks as PC  # noqa: E402
import ledger as L  # noqa: E402
import claim_cards as CC  # noqa: E402
import draft_check as DC  # noqa: E402
import aio_audit as AA  # noqa: E402
import ids as IDS  # noqa: E402


def agent_text():
    return open(os.path.join(PLUGIN, "agents", "competitor-reader.md"), encoding="utf-8").read()


@pytest.mark.skipif(os.name != "nt", reason="the 260-character limit is a Windows limit")
def test_issue29_long_path_is_read(tmp_path):
    deep = "\\\\?\\" + str(tmp_path) + "\\" + "\\".join(["a-very-long-research-folder-name-for-a-topic"] * 6)
    os.makedirs(deep)
    with open(deep + "\\page.txt", "w", encoding="utf-8") as f:
        f.write("the ridge trail opens in may")
    rel = os.path.relpath(deep[4:] + "\\page.txt", str(tmp_path))
    assert len(os.path.join(str(tmp_path), rel)) >= 260
    assert "ridge trail" in PC._read(PC._path(str(tmp_path), rel))


def test_issue31_bare_text_file_is_found_or_fails(tmp_path):
    d = tmp_path / "research-data" / "competitor-read"
    d.mkdir(parents=True)
    (d / "a.example.txt").write_text("The ridge trail opens in May for every hiker on the route.", encoding="utf-8")
    x = {"url": "https://a.example/x", "read": "full", "reader": "competitor-reader agent", "text_file": "a.example.txt",
         "intents": [{"intent": "when", "status": "yes", "quote": "the ridge trail closes in winter"}]}
    p = PC.competitor_depth_problems({"competitor_read": [x]}, str(tmp_path))
    assert any("quote is not in the page's saved text" in m for m in p), p
    x["text_file"] = "missing.txt"
    assert any("is not in the project folder" in m for m in PC.competitor_depth_problems({"competitor_read": [x]}, str(tmp_path)))


def test_issue32_agent_file_is_the_output_file_not_the_agent():
    t = agent_text()
    assert "<this file's path>" not in t and '"agent_file": "research-data/competitor-read/<domain>.json"' in t


def test_issue33_36_agent_procedure():
    t = agent_text()
    assert "<domain>-work/" in t and "the whole clause that states it" in t


def handoff(tmp_path, md, gpt):
    f = tmp_path / "merged.md"
    f.write_text(md, encoding="utf-8")
    return subprocess.run([sys.executable, os.path.join(S, "research", "koray_handoff.py"), str(f), "--gpt", gpt,
                           "--out", str(tmp_path / f"{gpt[:2]}.xlsx")], capture_output=True, text=True, encoding="utf-8",
                          env={**os.environ, "PYTHONUTF8": "1"}).stdout


EA_HEAD = "| Entity | Attribute | Attribute Type | Semantic Triple (S-P-O) | Context | Search Intent | Content Recommendation | Design Recommendation | Class |\n|---|---|---|---|---|---|---|---|---|\n"
MERGED = ("# Merged\n\n## Attributes\n\n" + EA_HEAD +
          "| Ridge Trail | length | Root | Ridge Trail has length 12 km | trip | info | say it | table | Root |\n"
          "| Ridge Trail | opening month | Rare | Ridge Trail opens in May | season | info | say it | box | Rare |\n\n"
          "## Gaps\n\n| Attribute | Why |\n|---|---|\n| hut heating | no competitor names it |\n")


def test_issue103_gaps_are_a_finding_not_attributes(tmp_path):
    out = handoff(tmp_path, MERGED, "Entity & Attributes")
    assert "Attributes 2 rows" in out and "Findings 1 rows" in out, out


def test_issue37_triples_handoff_does_not_warn_for_gaps(tmp_path):
    out = handoff(tmp_path, MERGED, "Semantic Triples")
    assert "NOT IN THE LEDGER: section 'Gaps'" not in out and "TAKEN BY THE Entity & Attributes HAND-OFF" in out, out


def test_issue41_mixed_says_how_many():
    import devtools_signals as DS
    name = sorted(DS.BOOLEAN)[0]
    pages = [{"key": f"c{k}", "role": "competitor", "signals": {"position": k + 1, name: v}} for k, v in enumerate([True, False, True, True])]
    pages.append({"key": "ours", "role": "ours", "signals": {name: False}})
    row = next(r for r in DS.patterns(pages) if r["signal"] == name)
    assert row["pattern"].startswith("mixed: 3 of 4") and "ours does not" in row["pattern"], row


def test_issue53_help_names_the_kinds_refused_as_ref():
    assert all(k in L.__doc__.split("REF is refused for")[1][:120] for k in ("ngram", "perspective", "addition", "aio"))


def test_issue60_held_value_needs_no_card():
    data = {"rows": [{"steps": ["Answer plan: VERIFY the sleeping bag rating of -20 C before it is stated."]}],
            "claims_map": [], "claim_cards": []}
    assert not any("VERIFY" in m or "no card" in m for m in CC.brief_problems(data, "."))


def test_issue65_ledger_names_hold_the_query():
    src = open(os.path.join(S, "serp_fetch.py"), encoding="utf-8").read()
    assert 'tag = f"{query} — ' in src


def test_issue71_ids_data_takes_several_ids(tmp_path):
    (tmp_path / "a.csv").write_text("x", encoding="utf-8")
    (tmp_path / "b.csv").write_text("y", encoding="utf-8")
    reg = {"path": "brief", "ledger": "l.json", "created": "", "steps": [], "data": [], "_folder": str(tmp_path)}
    IDS.scan(reg)
    IDS.save(reg)
    ids_ = ",".join(d["id"] for d in reg["data"])
    assert IDS.main(["ids.py", "data", str(tmp_path), ids_, "--not-used", "the user said these are scratch files"]) == 0
    got = IDS.find_register(str(tmp_path))
    assert {d["status"] for d in got["data"]} == {"not used"}


def test_issue73_role_byline_is_meta():
    assert DC.is_meta("Coordinator: Jane Roe") and DC.is_meta("Author: [Jane Roe](/team/jane/)")
    assert not DC.is_meta("Short answer: Yes, in May.") and not DC.is_meta("Guide: the trail is open")


def test_issue102_h1_inside_header_is_found():
    p = AA.PageParser()
    p.feed("<html><body><header><nav>Menu</nav><h1>Ridge Trail in May</h1><p>Site tag line text here</p></header>"
           "<main><p>The ridge trail opens in May for hikers.</p><h2>Weather</h2><p>Nights are cold at the hut.</p></main></body></html>")
    assert [b["type"] for b in p.blocks][:2] == ["h1", "paragraph"]
    assert AA.zone_of(p.blocks, 1) == "intro (under H1)"
    assert not any("tag line" in b["text"] for b in p.blocks)
