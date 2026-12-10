"""Plugin doctor 2026-12-08 (third run, the user's decisions of ~13:00): ISSUE-152 (K179 notes), ISSUE-34 (not cited),
ISSUE-151 a/b (all named rows to the judge; U-137 by script, K261), ISSUE-40 (DevTools scroll), ISSUE-153 (competitor C&P,
K260 and the ledger gate), ISSUE-154 (cluster C&P in the plan, K262), judges.py edit. Made-up data only."""
import json
import os
import shutil
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
S = os.path.join(os.path.dirname(HERE), "scripts")
sys.path.insert(0, S)
sys.path.insert(0, HERE)
import test_koray as TK  # noqa: E402
import validate_brief as VB  # noqa: E402
import process_checks as PC  # noqa: E402
import judges as J  # noqa: E402
import ledger as L  # noqa: E402
import devtools_signals as DS  # noqa: E402


# ---------------------------------------------------------------- ISSUE-152
def test_issue152_k179_skips_sibling_and_cluster_notes():
    import extraction_checks as EX
    rows = [{"vector": "Ridge Trail in May", "level": "H1", "steps": ["Short answer: the ridge trail and its glacier walk open in May."]}]
    for k in range(7):
        rows.append({"vector": f"Ridge Question {k}?", "level": "H2",
                     "steps": ["Sibling variation: the June page has its own glacier walk angle.",
                               "Cluster context and perspective (Keyword Segregator): context 'glacier walk', perspective 'hiker'.",
                               "Answer plan: say the opening hours."]})
    rows.append({"vector": "Ridge Question Last?", "level": "H2",
                 "steps": ["Answer plan: the glacier walk needs a guide."], "connection": 'Anchor: "Glacier Walk Guide" -> /glacier-walk/'})
    seen = {}
    EX.run({"page": {"central_entity": "Ridge Trail", "main_keyword": "ridge trail in may"}, "rows": rows}, rows, None,
           lambda cid, ok, msg, severity="error": seen.__setitem__(cid, (ok, msg)))
    assert "K179" in seen and "named in" not in seen["K179"][1], seen.get("K179")


# ---------------------------------------------------------------- ISSUE-34
def test_issue34_not_cited_passes_placeholder_fails():
    ok = VB.aio_passages_problems
    assert ok({"url": "https://a.example/x", "aio_passages": "not cited"}) == []
    assert ok({"url": "https://our.example/x", "aio_passages": "no citation anywhere (AI Overview, ChatGPT, Gemini, Perplexity)"}) == []
    assert ok({"url": "https://a.example/x", "aio_passages": [{"passage": "Not cited: no engine took a sentence from it"}]}) == []
    assert ok({"url": "https://a.example/x", "aio_passages": [{"passage": "the permit costs 20 dollars", "distance": 1}]}) == []
    assert "placeholder" in ok({"url": "https://a.example/x", "aio_passages": [{"passage": "none taken - nothing cited"}]})[0]
    assert "placeholder" in ok({"url": "https://a.example/x", "aio_passages": "n/a"})[0]


def test_issue34_missing_or_empty_still_fails():
    b = TK.brief()
    b["competitor_read"] = [{"url": "https://a.example/x", "read": "full", "aio_passages": []}]
    res = {r["id"]: r for r in VB.run_checks(b, {}, [], None, TK.aio_ledger(), None)}
    assert res["K124"]["status"] == "FAIL" and "aio_passages" in res["K124"]["detail"] and "not cited" in res["K124"]["detail"]


# ---------------------------------------------------------------- ISSUE-151 (a), (b)
def test_issue151a_rows_named():
    assert J.rows_named("row 1, visual spec", 9) == [1]
    assert J.rows_named("row 1 facts box and rows 2-4", 9) == [1, 2, 3, 4]
    assert J.rows_named("rows 2, 5 and 7; row 2025 data", 9) == [2, 5, 7]


def test_issue151a_judge_gets_every_named_row():
    b = TK.brief()
    b["rule_review"] = {"PASS": {"U-107": {"where": "row 1, heading", "quote": b["rows"][0]["vector"],
                                           "why": "the attributes are answered in rows 2-3"}}}
    rules = {r["id"]: r["text"] for r in VB.load_rules(None)}
    x = next(c for c in J.claims(b, rules) if c["rule"] == "U-107")
    for r in b["rows"][:3]:
        assert r["vector"] in x["text"]


def test_issue151b_u137_not_sent_to_judges_and_k261_needs_proof(tmp_path):
    b = TK.brief()
    b["rule_review"] = {"PASS": {"U-137": {"where": "row 1, heading", "quote": b["rows"][0]["vector"], "why": "research steps"}}}
    out = J.build(b, TK.aio_ledger(), judgments=[])
    assert "U-137" not in {v["rule"] for v in out["key"]["items"].values()}
    led = {"sources": [{"name": "SERP Analysis: N-grams", "kind": "ngram", "items": []}], "raw_files": []}
    p, _ = PC.research_process_problems({}, led, str(tmp_path))
    assert p and "not handed off" in p[0]
    f = tmp_path / "handoff-serp.xlsx"
    f.write_text("x", encoding="utf-8")
    led["raw_files"] = [{"gpt": "SERP Analysis", "file": f.name, "sections": [
        {"title": "N-grams", "path": str(f) + "#N-grams", "added_as": ["SERP Analysis: N-grams"]}]}]
    assert PC.research_process_problems({}, led, str(tmp_path))[0] == []
    facts = {"facts": [{"entity": "Ridge Trail", "attribute": "length", "status": "verified", "source": "Topic mode research"}]}
    assert "VERIFY" in PC.research_process_problems(facts, led, str(tmp_path))[0][0]
    os.remove(f)
    assert "not in the project folder" in PC.research_process_problems({}, led, str(tmp_path))[0][0]


# ---------------------------------------------------------------- ISSUE-40
NODE = shutil.which("node")


@pytest.mark.skipif(not NODE, reason="node is not installed")
def test_issue40_extractor_scrolls_to_top_and_refuses_when_it_cannot():
    js, h = os.path.join(S, "devtools_extract.js"), os.path.join(HERE, "devtools_extract_harness.js")
    run = lambda y, works: json.loads(subprocess.run([NODE, h, js, str(y), works], capture_output=True, text=True,  # noqa: E731
                                                     encoding="utf-8").stdout)
    ok = run(300, "1")
    assert ok["calls"][0] in ([0, 0], {"top": 0, "left": 0, "behavior": "instant"}) and ok["result"]["scroll_y"] == 0 and "error" not in ok["result"], ok
    stuck = run(300, "0")
    assert stuck["result"]["scroll_y"] == 300 and "scrolled" in stuck["result"]["error"]


def test_issue40_save_refuses_a_scrolled_read(tmp_path):
    f = tmp_path / "r.json"
    f.write_text(json.dumps({"extract_version": DS.extract_version(), "url": "https://a.example/x", "scroll_y": 300,
                             "error": "the page stays scrolled to 300px"}), encoding="utf-8")
    assert "not saved" in DS.save(str(tmp_path / "dv"), "https://a.example/x", "desktop", str(f))


# ---------------------------------------------------------------- ISSUE-153
ROWS = [{"vector": "Ridge Trail in May", "level": "H1", "steps": [
            "Section job: give the verdict for a hiker picking dates in May.",
            "Answer plan: say the night low at the upper hut first, then the guide rule for solo hikers on the ridge."]},
        {"vector": "Is the Ridge Trail Safe Alone in May?", "level": "H2", "steps": [
            "Answer plan: a solo hiker takes a guide because the ridge path is empty in May."]}]


def cp_ledger(items):
    return {"mode": "brief", "sources": [{"name": "Context & Perspective: Contexts — a.example", "kind": "context", "items": items}]}


def test_issue153_placed_item_must_quote_its_rows_plan_step():
    bad = cp_ledger([{"item": "Hire a guide when the trail is empty", "placed_in": "2", "answer": "Section job"}])
    assert "quote" in PC.cp_problems(ROWS, bad)[0][0]
    good = cp_ledger([{"item": "Hire a guide when the trail is empty", "placed_in": "2",
                       "answer": 'Answer plan: "a solo hiker takes a guide because the ridge path is empty"'}])
    assert PC.cp_problems(ROWS, good)[0] == []
    wrong_row = cp_ledger([{"item": "Hire a guide when the trail is empty", "placed_in": "1",
                            "answer": 'Answer plan: "a solo hiker takes a guide because the ridge path is empty"'}])
    assert "not in row 1" in PC.cp_problems(ROWS, wrong_row)[0][0]


def test_issue153_blanket_reason_fails_check_and_gate():
    items = [{"item": f"Heading {k} of the competitor page", "placed_in": "REF",
              "reason": "research background used for the structure; no row states it"} for k in range(5)]
    p = PC.cp_problems(ROWS, cp_ledger(items))[0]
    assert any("one reason closes 5" in x for x in p), p
    gate, _ = L.gate_problems(cp_ledger(items))
    assert any("one reason closes 5" in x for x in gate)
    own = [{"item": "Byline: posted 3 March 2025 by the editor", "placed_in": "REF", "reason": "byline date of the page, not a reader question"},
           {"item": "Forecast source named: a national weather office", "placed_in": "REF",
            "reason": "the weather office name only sources their forecast; no row needs it"}]
    assert PC.cp_problems(ROWS, cp_ledger(own))[0] == []
    vague = [{"item": "Night low of minus fifteen at the upper hut", "placed_in": "Drop", "reason": "not needed here"}]
    assert "names nothing of it" in PC.cp_problems(ROWS, cp_ledger(vague))[0][0]


def test_issue153_place_shows_the_competitor_heading(tmp_path):
    led = cp_ledger([{"item": "A gear line nobody else names", "placed_in": "", "row": 4, "meta": {"Heading": "H2: Packing for May"}}])
    (tmp_path / "l.json").write_text(json.dumps(led), encoding="utf-8")
    (tmp_path / "b.json").write_text(json.dumps({"rows": ROWS}), encoding="utf-8")
    L.cmd_place(["ledger.py", "place", str(tmp_path / "l.json"), str(tmp_path / "b.json"), str(tmp_path / "p.csv")])
    assert "H2: Packing for May" in (tmp_path / "p.csv").read_text(encoding="utf-8-sig")


# ---------------------------------------------------------------- ISSUE-154
def seg_ledger(row="1"):
    return {"sources": [{"name": "Keyword Segregator: Queries", "kind": "query", "items": [
        {"item": "ridge trail early may", "placed_in": row, "meta": {"Context": "early against late May", "Perspective": "hiker picking dates"}}]}]}


def test_issue154_cluster_cp_must_shape_the_plan():
    note_only = [{"vector": "Ridge Trail in May", "level": "H1", "steps": [
        "Answer plan: say the night low first.",
        "Cluster context and perspective (Keyword Segregator): context 'early against late May', perspective 'hiker picking dates'."]}]
    p, n = PC.cluster_cp_problems(note_only, seg_ledger())
    assert n == 2 and len(p) == 2
    shaped = [{"vector": "Ridge Trail in May", "level": "H1", "steps": [
        "Answer plan: for the hiker picking dates, answer early against late May first, then the night low."]}]
    assert PC.cluster_cp_problems(shaped, seg_ledger())[0] == []


def test_new_checks_run_in_validate_brief():
    led = {**TK.aio_ledger(), **{"sources": TK.aio_ledger()["sources"] + seg_ledger("1")["sources"]}}
    res = {r["id"]: r for r in VB.run_checks(TK.brief(), {}, [], None, led, None)}
    assert {"K260", "K261", "K262"} <= set(res)
    assert res["K262"]["status"] == "FAIL"


# ---------------------------------------------------------------- judges.py edit (rows changed by the user's decision)
def test_judges_edit_applies_guarded_and_records_the_users_words():
    b = {"rows": [{"vector": "Ridge Trail in May", "level": "H1", "steps": ["Answer plan: say the night low first."]}],
         "rule_review": {}}
    done, sent = J.edit(b, [{"row": 1, "old": "say the night low first.", "new": "for the hiker picking dates, say the night low first."},
                            {"row": 1, "old": "night low", "new": "night low of 9 degrees"}], "user: brief banate waqt isko optimize karo")
    assert len(done) == 1 and len(sent) == 1 and "number" in sent[0][1]
    assert "hiker picking dates" in b["rows"][0]["steps"][0]
    assert b["judges"]["changes"] == [{"where": "row 1", "by": "user", "reason": "user: brief banate waqt isko optimize karo"}]
    with pytest.raises(SystemExit):
        J.edit(b, [], "short")
