"""Plugin doctor 2026-12-08 (13:40 run): the watcher's review of the 12:37 run (ISSUE-99, ISSUE-64, ISSUE-69/91 follow-ups)
and of the 13:24 run. Made-up data only."""
import json
import os
import re
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "scripts"))
import ledger as L  # noqa: E402
import claim_cards as CC  # noqa: E402


# ISSUE-155 (ISSUE-99 follow-up): the hint must be a command cmd_init accepts
def test_issue155_setup_file_hint_runs_through_cmd_init(tmp_path, capsys):
    import setup_file as SF
    lp = str(tmp_path / "ledger.json")
    assert SF.main(["setup_file.py", "set", lp, "page_type", "Informational"]) == 1
    hint = re.search(r"`ledger\.py (init .*?)`", capsys.readouterr().out).group(1)
    import shlex
    argv = ["ledger.py"] + [x.strip('"') for x in shlex.split(hint.replace("<domain>", "example.org").replace("<url>", "/a-page/"),
                                                              posix=False)]  # the path holds a space: the hint quotes it
    L.cmd_init(argv)  # SystemExit (usage error) fails the test
    led = json.load(open(lp, encoding="utf-8"))
    assert led["site"] == "example.org" and led["mode"] == "brief" and led["page"] == "/a-page/"


# ISSUE-156 (ISSUE-64 follow-up): both sentence paths share one abbreviation list
def test_issue156_plain_text_path_keeps_abbreviations(tmp_path):
    p = tmp_path / "plain.txt"
    p.write_text("The view from Mt. Kalden is wide. Trail A vs. Trail B differ in length.\n", encoding="utf-8")
    assert L.sentences_of(str(p)) == ["The view from Mt. Kalden is wide.", "Trail A vs. Trail B differ in length."]


def test_issue156_both_paths_split_the_same(tmp_path):
    text = "The view from Mt. Kalden is wide. Trail A vs. Trail B differ in length."
    a, b = tmp_path / "a.txt", tmp_path / "b-aio.txt"
    a.write_text(text + "\n", encoding="utf-8")
    b.write_text("QUERY: x\nAIO:\n" + text + "\n", encoding="utf-8")
    assert L.sentences_of(str(a)) == L.sentences_of(str(b))


def test_issue156_old_ledger_split_at_vs_still_matches_the_audit(tmp_path):
    lp, ap = str(tmp_path / "ledger.json"), str(tmp_path / "aio-audit.json")
    src = "AI Overview: Sentences"
    items = [{"id": "D-0101", "item": "Trail A vs."}, {"id": "D-0102", "item": "Trail B differ in length."},
             {"id": "D-0103", "item": "Pack light."}]
    json.dump({"mode": "brief", "sources": [{"name": src, "kind": "aio", "items": items}]}, open(lp, "w", encoding="utf-8"))
    json.dump({"sentences": [{"sentence": "Trail A vs. Trail B differ in length.", "match_type": "close", "cited_urls": "https://a.test"},
                             {"sentence": "Pack light.", "match_type": "copy", "cited_urls": ""}]}, open(ap, "w", encoding="utf-8"))
    L.cmd_aio_import(["ledger.py", "aio-import", lp, "--name", src, ap])
    out = json.load(open(lp, encoding="utf-8"))["sources"][0]["items"]
    assert [i["id"] for i in out] == ["D-0101", "D-0102", "D-0103"]
    assert [i["match_type"] for i in out] == ["close", "close", "copy"]


# ISSUE-157 (ISSUE-69/91 follow-up): a superlative first word is a claim even before a capitalised word
@pytest.mark.parametrize("s", ["Cheapest Nepal treks start at $500.", "Cheapest Nepal treks start in spring.",
                               "Highest Everest views are from Kala Patthar."])
def test_issue157_superlative_first_word_is_a_claim(s):
    assert CC.is_claim(s)


@pytest.mark.parametrize("s", ["Bardonest Valley Trail opens in May.", "Everest Base Camp sits below the icefall."])
def test_issue157_name_first_word_is_no_claim(s):
    assert not CC.is_claim(s)


# ---------------------------------------------------------------- the watcher's review of the 13:24 run
import shutil  # noqa: E402
import subprocess  # noqa: E402
import aio_audit as AA  # noqa: E402
import process_checks as PC  # noqa: E402
import judges as J  # noqa: E402
import devtools_signals as DS  # noqa: E402

S = os.path.join(os.path.dirname(HERE), "scripts")


def _cc_problems(step):
    return CC.brief_problems({"rows": [{"vector": "H", "steps": [step]}], "claims_map": [], "claim_cards": []}, None)


# ISSUE-158 (ISSUE-60 follow-up): a VERIFY clause skips only itself, not a stated claim in the same sentence
def test_issue158_stated_claim_next_to_verify_needs_a_card():
    p = _cc_problems("Answer plan: the ridge permit costs 20 dollars; VERIFY the hut fee before writing it.")
    assert p and "no card" in p[0] and "VERIFY" not in p[0].split(":")[0], p
    assert _cc_problems("Answer plan: VERIFY the hut fee before writing it.") == []


# ISSUE-159 (ISSUE-102 follow-up): a header H1 is the page's H1 only when no other H1 exists; </header> ends it
def test_issue159_header_h1_gives_way_to_the_main_h1():
    p = AA.PageParser()
    p.feed("<body><header><h1 class='site-title'>Brandname</h1></header><main><h1>Ridge Trail in May</h1>"
           "<p>The ridge trail opens in May for hikers.</p></main></body>")
    assert [b["text"] for b in p.blocks if b["type"] == "h1"] == ["Ridge Trail in May"]
    assert p.blocks[0]["words_before"] == 0 and p.blocks[1]["words_before"] == 4


def test_issue159_unclosed_header_h1_ends_at_header_close():
    p = AA.PageParser()
    p.feed("<body><header><h1>Ridge Trail<nav>Menu</nav></header><main><p>The ridge trail opens in May for hikers.</p></main></body>")
    assert [b["type"] for b in p.blocks] == ["h1", "paragraph"]
    assert "opens" not in p.blocks[0]["text"]


# ISSUE-160 (ISSUE-40 follow-up): scroll to the top without smooth scrolling; the previous guarded extractor stays accepted
@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_issue160_extractor_scrolls_instantly():
    js, h = os.path.join(S, "devtools_extract.js"), os.path.join(HERE, "devtools_extract_harness.js")
    out = json.loads(subprocess.run([shutil.which("node"), h, js, "300", "1"], capture_output=True, text=True, encoding="utf-8").stdout)
    assert out["calls"][0] == {"top": 0, "left": 0, "behavior": "instant"} and out["result"]["scroll_y"] == 0, out


def test_issue160_prior_hashes_are_the_earlier_extractors_only():
    assert DS.PRIOR_HASHES == {"4df829f42818", "8a2d624307a3"} and DS.extract_hash() not in DS.PRIOR_HASHES


# ISSUE-161 (ISSUE-151b follow-up): K261 also checks U-137's "never analyses a page it could not fetch" and the E&A merge with gaps
def _k261_ledger(tmp_path, names, gaps=True):
    f = tmp_path / "handoff.xlsx"
    f.write_text("x", encoding="utf-8")
    secs = [{"title": n.split(":", 1)[1].split(" — ")[0].strip(), "path": str(f) + "#x", "added_as": [n]} for n in names]
    if gaps:
        secs.append({"title": "Gaps", "path": str(f) + "#Gaps", "added_as": ["E&A gaps — merged"]})
    return {"sources": [{"name": n, "items": []} for n in names], "raw_files": [{"file": f.name, "sections": secs}]}


def test_issue161_k261_research_on_a_blocked_page_fails(tmp_path):
    led = _k261_ledger(tmp_path, ["Context & Perspective: Contexts — a.example"])
    data = {"competitor_read": [{"url": "https://www.a.example/x/", "read": "blocked"}]}
    p, _ = PC.research_process_problems(data, led, str(tmp_path))
    assert p and "could not be fetched" in p[0], p
    data["competitor_read"][0]["read"] = "full"
    assert PC.research_process_problems(data, led, str(tmp_path))[0] == []


def test_issue161_k261_ea_needs_merged_list_and_gaps(tmp_path):
    names = ["Entity & Attributes: Attributes — a.example"]
    p, _ = PC.research_process_problems({}, _k261_ledger(tmp_path, names), str(tmp_path))
    assert p and "merged" in p[0], p
    names.append("Entity & Attributes: Attributes — merged")
    assert "Gaps" in PC.research_process_problems({}, _k261_ledger(tmp_path, names, gaps=False), str(tmp_path))[0][0]
    assert PC.research_process_problems({}, _k261_ledger(tmp_path, names), str(tmp_path))[0] == []


# ISSUE-162 (judges.py edit): a second user change of the same row keeps its own words; the CLI backs up and exits 1 on refusal
def _edit_brief():
    return {"rows": [{"vector": "H2: Ridge weather", "steps": ["Answer plan: say the nights are cold at the hut in May."]}]}


def test_issue162_second_edit_of_a_row_records_its_reason():
    data = _edit_brief()
    J.edit(data, [{"row": 1, "old": "the nights are cold", "new": "the nights are very cold"}], "the user said make it stronger")
    J.edit(data, [{"row": 1, "old": "at the hut", "new": "at the upper hut"}], "the user said name the upper hut")
    assert [c["reason"] for c in data["judges"]["changes"]] == ["the user said make it stronger", "the user said name the upper hut"]


def test_issue162_edit_cli_backs_up_and_exits_1_on_refusal(tmp_path):
    bp, ep = tmp_path / "brief.json", tmp_path / "edits.json"
    bp.write_text(json.dumps(_edit_brief()), encoding="utf-8")
    ep.write_text(json.dumps([{"row": 1, "old": "not in the row", "new": "x"}]), encoding="utf-8")
    assert J.main(["judges.py", "edit", str(bp), str(ep), "--reason", "the user said change it now"]) == 1
    assert any(n.startswith("brief.before-edit-") for n in os.listdir(tmp_path))
    ep.write_text(json.dumps([{"row": 1, "old": "the nights are cold", "new": "the nights are very cold"}]), encoding="utf-8")
    assert J.main(["judges.py", "edit", str(bp), str(ep), "--reason", "the user said change it now"]) == 0
    assert "very cold" in json.load(open(bp, encoding="utf-8"))["rows"][0]["steps"][0]
