"""ISSUE-127b: the drop-step check also reads "Removed after" wording and LLM Decision items, warns on "Do NOT state: X",
stays quiet on an unrelated drop step, and a "never dropped" reason is not a dropped part. No network, no key."""
import contextlib
import io
import json
import os
import sys

S = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts")
sys.path.insert(0, S)
import final_decision as FD  # noqa: E402

S5 = "Trails are quiet with minimal crowds, and Lukla flight tickets are generally easier to get than in peak seasons."
K70 = "Korean word for 'January' with GSC impressions (K70: a query with demand is never dropped); no Korean text is written"


def quiet(f, *a):
    with contextlib.redirect_stdout(io.StringIO()):
        return f(*a)


def files(tmp_path, step, source="AI Overview: Sentences", item=S5, reason="placed in its owner row", corroboration="confirmed: park counts"):
    it = {"item": item, "meta": {}, "raw": {}, "placed_in": "2", "reason": reason, "corroboration": corroboration}
    led = tmp_path / "l.json"
    led.write_text(json.dumps({"mode": "brief", "topic": "Widget Repair", "sources": [
        {"name": source, "kind": "aio", "items": [it]}]}), encoding="utf-8")
    brief = tmp_path / "brief.json"
    brief.write_text(json.dumps({"rows": [{"steps": ["Answer first."]}, {"steps": ["Answer first.", step]}]}), encoding="utf-8")
    quiet(FD.build, str(led), str(brief))
    return str(led), str(brief)


def load(led, brief):
    return json.load(open(led, encoding="utf-8")), json.load(open(brief, encoding="utf-8"))


def test_removed_after_wording_fails_final_check(tmp_path):
    led, brief = files(tmp_path, "Passage: Lukla ticket availability. Removed after the U-90 verify round: only the AI Overview says it.")
    assert [x for x in FD.problems(led, brief, None, True) if "row 2" in x and "Lukla ticket availability" in x]


def test_llm_item_in_dropped_passage_fails(tmp_path):
    led, brief = files(tmp_path, "Passage: Lukla ticket availability. Dropped after the U-90 verify round.", source="LLM Decision: Lines")
    assert [x for x in FD.problems(led, brief, None, True) if "row 2" in x and "03 - LLM Decision" in x]


def test_do_not_state_warns_not_fails(tmp_path):
    led, brief = files(tmp_path, "Do NOT state: Lukla ticket availability (dropped U-90)")
    assert FD.problems(led, brief, None, True) == []
    assert [x for x in FD.drop_step_warnings(*load(led, brief)) if "row 2" in x]


def test_unrelated_drop_step_is_quiet(tmp_path):
    led, brief = files(tmp_path, "Passage: helicopter seat price. Dropped after the U-90 verify round.")
    assert FD.problems(led, brief, None, True) == []
    assert FD.drop_step_warnings(*load(led, brief)) == []


def test_never_dropped_reason_is_not_a_part(tmp_path):
    led, brief = files(tmp_path, "Answer first.", source="Keyword Segregator: Queries", item="1월", reason=K70, corroboration="")
    text = open(os.path.join(FD.out_folder(led, json.load(open(led, encoding="utf-8")), None), "11 - Keyword Segregator.md"), encoding="utf-8").read()
    assert "| Part not used |" not in text
    comps = FD.merged_items(json.load(open(led, encoding="utf-8"))["sources"])
    assert [m["dropped_part"] for b in comps.values() for m in b["items"].values()] == [[]]
