"""Fixes of 2026-12-06 (file-by-file walk of the Final Decision folder): ISSUE-112 to ISSUE-119. No network, no key."""
import contextlib
import io
import json
import os
import subprocess
import sys

S = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts")
sys.path.insert(0, S)
import final_decision as FD  # noqa: E402
import ledger as LG  # noqa: E402
import process_checks as PC  # noqa: E402
import setup_file as SF  # noqa: E402
import workflow as W  # noqa: E402


def it(name, pl="", why="", **m):
    return {"item": name, "meta": m, "raw": {}, "placed_in": pl, "reason": why}


def quiet(f, *a):
    with contextlib.redirect_stdout(io.StringIO()) as out:
        r = f(*a)
    return r, out.getvalue()


def ledger(tmp_path, sources, **extra):
    p = tmp_path / "l.json"
    p.write_text(json.dumps({"mode": "brief", "topic": "Widget Repair", "sources": sources, **extra}), encoding="utf-8")
    return str(p)


# ---------------------------------------------------------------- ISSUE-114: OTHER is data for another page, not "removed"
def test_other_page_items_get_their_own_file_and_drop_stays_in_removed(tmp_path):
    p = ledger(tmp_path, [{"name": "Entity & Attributes: Attributes — a.com", "kind": "attribute", "items": [
        it("Cost", "3"), it("Warranty", "Drop", "not about repair"), it("Shipping", "OTHER:/blog/shipping/"),
        it("Parts", "4"), it("parts", "OTHER:/blog/parts/")]}])
    folder, _w = quiet(FD.build, p)[0]
    removed = open(os.path.join(folder, "_Removed", "05 - Entity and Attributes.md"), encoding="utf-8").read()
    assert "Warranty" in removed and "Shipping" not in removed
    other = open(os.path.join(folder, "_For other pages", "blog-shipping.md"), encoding="utf-8").read()
    assert "/blog/shipping/" in other and "Shipping" in other and "05 - Entity and Attributes" in other
    parts = open(os.path.join(folder, "_For other pages", "blog-parts.md"), encoding="utf-8").read()
    assert "parts" in parts.lower() and "also used here" in parts.lower()     # used in row 4 here AND owned elsewhere
    final = open(os.path.join(folder, "05 - Entity and Attributes.md"), encoding="utf-8").read()
    assert "2 in this file, 1 dropped, 1 for other pages" in final
    index = open(os.path.join(folder, "00 - INDEX.md"), encoding="utf-8").read()
    assert "| Dropped (with reason) | For other pages |" in index
    assert FD.problems(p) == []


def test_a_stale_other_page_file_is_removed_on_rebuild(tmp_path):
    p = ledger(tmp_path, [{"name": "KD Terms: Terms", "kind": "attribute", "items": [it("torque", "OTHER:/blog/tools/")]}])
    folder, _w = quiet(FD.build, p)[0]
    assert os.path.exists(os.path.join(folder, "_For other pages", "blog-tools.md"))
    led = json.load(open(p)); led["sources"][0]["items"][0]["placed_in"] = "2"; json.dump(led, open(p, "w"))
    quiet(FD.build, p)
    assert not os.path.exists(os.path.join(folder, "_For other pages", "blog-tools.md"))


# ---------------------------------------------------------------- ISSUE-112: the user is shown what left the page
def test_removed_command_lists_every_dropped_and_other_page_item(tmp_path):
    p = ledger(tmp_path, [{"name": "KD Terms: Terms", "kind": "attribute", "items": [
        it("torque", "Drop", "too technical for B1"), it("gasket", "OTHER:/blog/seals/"), it("bolt", "2")]}])
    _r, out = quiet(FD.build, p)
    assert "1 dropped" in out and "1 for other pages" in out and "removed" in out   # build tells to show them
    r, out = quiet(FD.main, ["final_decision.py", "removed", p])
    assert r == 0
    assert "torque" in out and "too technical for B1" in out and "gasket" in out and "/blog/seals/" in out
    assert "bolt" not in out


# ---------------------------------------------------------------- ISSUE-115: keyword sources have a Final Decision file
def test_query_sources_without_a_plugin_file_go_to_14_queries(tmp_path):
    p = ledger(tmp_path, [
        {"name": "Semrush US Keyword Magic — widget repair", "kind": "query", "items": [
            it("widget repair cost", "2", Volume="590"), it("widget forum", "Drop", "a forum")]},
        {"name": "Search Console: page queries", "kind": "query", "items": [it("fix widget", "OTHER:/blog/fix/", impressions="40")]},
        {"name": "Keyword Segregator: Queries", "kind": "query", "items": [it("widget repair", "1")]}])
    folder, written = quiet(FD.build, p)[0]
    assert "14 - Queries" in written and "11 - Keyword Segregator" in written
    text = open(os.path.join(folder, "14 - Queries.md"), encoding="utf-8").read()
    assert "widget repair cost" in text and "590" in text and "Volume" in text
    assert "Keyword Segregator" not in text                                # a Segregator query stays in file 11
    assert "fix widget" in open(os.path.join(folder, "_For other pages", "blog-fix.md"), encoding="utf-8").read()
    assert "14 - Queries" in open(os.path.join(folder, "00 - INDEX.md"), encoding="utf-8").read()


def test_brief_query_list_and_coverage_sheet_keep_the_volume():
    led = {"sources": [{"name": "Semrush", "kind": "query", "items": [it("widget repair cost", "2", Volume="590")]}]}
    q = LG.to_brief_lists(led)[0][0]
    assert q["volume"] == "590"
    import build_brief as BB
    import inspect
    assert "Volume" in inspect.getsource(BB.build)


# ---------------------------------------------------------------- ISSUE-116: the B1 file is checked at every close
def _setup_ledger(tmp_path):
    inputs = {k: {"status": "answered", "value": "x", "note": "", "source": ""} for k in SF.KEYS}
    for k in SF.FILE_KEYS:
        inputs[k]["note"] = "test data, not a file"
    p = ledger(tmp_path, [], b1_inputs=inputs)
    quiet(SF.build, p)
    quiet(SF.confirm, p, "haan")
    return p


def test_a_changed_b1_answer_blocks_later_phases_and_the_final_check(tmp_path):
    p = _setup_ledger(tmp_path)
    assert SF.problems(p) == []
    led = json.load(open(p))
    assert not [x for x in W.close_problems("brief", led, "B4", {"ledger_path": p})[0] if "Setup and Inputs" in x]
    led["b1_inputs"]["main_keyword"]["value"] = "widget fix"
    json.dump(led, open(p, "w"))
    led = json.load(open(p))
    assert [x for x in W.close_problems("brief", led, "B4", {"ledger_path": p})[0] if "Setup and Inputs" in x]
    r, out = quiet(FD.main, ["final_decision.py", "check", p, "--final"])
    assert r == 1 and "Setup and Inputs" in out


# ---------------------------------------------------------------- ISSUE-117: a data-file input names its ledger source
def test_a_data_file_input_needs_a_source_or_a_reason(tmp_path):
    inputs = {k: {"status": "answered", "value": "x", "note": "", "source": ""} for k in SF.KEYS}
    p = ledger(tmp_path, [], b1_inputs=inputs)
    r, out = quiet(SF.build, p)
    assert r == 1 and "llm_answers" not in out and "ChatGPT, Gemini and Perplexity answers" in out and "--source" in out
    r, out = quiet(SF.main, ["setup_file.py", "set", p, "llm_answers", "9 answer files", "--note", "pasted into the chat, no file"])
    assert r == 0 and json.load(open(p))["b1_inputs"]["llm_answers"]["note"] == "pasted into the chat, no file"


# ---------------------------------------------------------------- ISSUE-118: a missing input that is now in the ledger
def test_a_stale_missing_input_blocks_the_b1_file(tmp_path):
    p = _setup_ledger(tmp_path)
    led = json.load(open(p))
    led["missing_inputs"] = [{"input": "LLM Decision", "effect": "no answer files, citation-analyst does not run"}]
    led["sources"] = [{"name": "LLM Decision: Patterns", "kind": "finding", "items": [it("lists win", "REF")]}]
    json.dump(led, open(p, "w"))
    r, out = quiet(SF.build, p)
    assert r == 1 and "LLM Decision" in out and "--remove" in out
    r, out = quiet(LG.cmd_missing, ["ledger.py", "missing", p, "LLM Decision", "--remove"])
    assert json.load(open(p))["missing_inputs"] == []
    assert quiet(SF.build, p)[0] == 0


# ---------------------------------------------------------------- ISSUE-119: more B1 answers are compared with brief.json
def test_main_keyword_mode_and_reading_level_must_agree_with_brief_json(tmp_path):
    p = _setup_ledger(tmp_path)
    led = json.load(open(p))
    led["b1_inputs"]["main_keyword"]["value"] = "widget repair"
    led["b1_inputs"]["mode"]["value"] = "NEW"
    led["b1_inputs"]["reading_level"]["value"] = "B1-B2 (default)"
    json.dump(led, open(p, "w"))
    b = tmp_path / "brief.json"
    b.write_text(json.dumps({"mode": "update", "page": {"main_keyword": "widget fix"}, "style_targets": {"reading_level": "C1-C2"}}))
    out = " ".join(SF.brief_problems(json.load(open(p)), json.load(open(b))))
    assert "page.main_keyword" in out and "mode" in out and "reading_level" in out
    b.write_text(json.dumps({"mode": "new", "page": {"main_keyword": "Widget Repair"}, "style_targets": {"reading_level": "B1-B2"}}))
    assert SF.brief_problems(json.load(open(p)), json.load(open(b))) == []


# ---------------------------------------------------------------- ISSUE-113: each gap names its Must Cover row
def _read(tmp_path, **x):
    mc = tmp_path / "mc.md"
    mc.write_text("## Must cover\n\n| Item | Why | Evidence | Found by |\n|---|---|---|---|\n"
                  "| Price per seat with date | gap | \"USD 5\" | coverage_gaps |\n"
                  "| Payment in cash or card | question | \"pay\" | return_to_serp |\n", encoding="utf-8")
    base = {"agent_version": 3, "research_files": {"must_cover": str(mc)},
            "coverage_gaps": [{"heading": "H2 Price", "gap": "no date on the price", "must_cover": "Price per seat with date"}],
            "return_to_serp": {"questions": [{"question": "how do I pay", "must_cover": "Payment in cash or card"}]},
            "intents": [{"intent": "book", "status": "yes"}, {"intent": "refund", "status": "no", "must_cover": "no row: owned by the refund page"}]}
    base.update(x)
    return base


def test_v3_read_links_every_gap_question_and_open_intent_to_a_must_cover_row(tmp_path):
    assert PC.must_cover_link_problems(_read(tmp_path), "a.com", str(tmp_path)) == []
    bad = _read(tmp_path, coverage_gaps=[{"heading": "H2 Price", "gap": "no date"}, {"heading": "H2 Map", "gap": "no map", "must_cover": "A map"}])
    out = " ".join(PC.must_cover_link_problems(bad, "a.com", str(tmp_path)))
    assert "no date" in out and "'A map' is not an Item" in out
    open_intent = _read(tmp_path, intents=[{"intent": "refund", "status": "partly"}])
    assert "refund" in " ".join(PC.must_cover_link_problems(open_intent, "a.com", str(tmp_path)))


def test_v2_reads_are_not_asked_for_the_link(tmp_path):
    assert PC.must_cover_link_problems(_read(tmp_path, agent_version=2, coverage_gaps=["no date"]), "a.com", str(tmp_path)) == []


def test_the_agent_file_asks_for_the_link_and_version_4():
    agent = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(S))), "agents", "competitor-reader.md")
    text = open(agent, encoding="utf-8").read()
    assert '"agent_version": 4' in text and "must_cover" in text and "ngram_use" in text
