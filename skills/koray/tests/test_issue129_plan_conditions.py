"""ISSUE-129 (plan #120, 2026-12-07): a "with conditions" fact could lose its conditions in writer.plan and no check noticed.
K258: a step with a bare "[with conditions]" tag (conditions never written). K258w: a conditional value in the plan without its
conditions. Written before the fix."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "scripts"))
import validate_brief as V  # noqa: E402


def run(steps, plan, final=False):
    out = {}

    def add(kid, ok, msg="", severity="error", **_):
        out[kid] = {"ok": ok, "msg": msg, "severity": severity}

    row = {"vector": "Booking", "word_limit": 200, "steps": steps,
           "writer": {"answers": "How to book", "plan": plan}}
    V.writer_checks({"page": {}}, [row], add, final=final)
    return out


def test_bare_with_conditions_tag_fails():
    r = run(["Evidence: 10% deposit [with conditions]"], ["A 10% deposit holds the date."], final=True)
    assert r["K258"]["ok"] is False and "10% deposit" in r["K258"]["msg"]


def test_plan_value_without_conditions_warns():
    r = run(["Evidence: 10% deposit [with conditions: the deposit is non-refundable; only the date can change]"],
            ["A 10% deposit holds the date."])
    assert r["K258w"]["ok"] is False and r["K258w"]["severity"] == "warn"


def test_plan_value_with_paraphrased_conditions_passes():
    r = run(["Evidence: 10% deposit [with conditions: the deposit is non-refundable; only the date can change]"],
            ["A 10% deposit holds the date; it is non-refundable, but you can move the trek to another date."])
    assert r["K258"]["ok"] and r["K258w"]["ok"]


def test_passage_conditions_word_for_word_passes():
    steps = ["Passage: Confirmed value: -15°C at night. Conditions: modelled averages for Gorak Shep."]
    r = run(steps, ["Nights reach -15°C at night (modelled averages for Gorak Shep). [Passage, with conditions]"])
    assert r["K258w"]["ok"]
    r = run(steps, ["Nights reach -15°C at night. [Passage, with conditions]"])
    assert r["K258w"]["ok"] is False


def test_k258_warns_while_building_errors_at_final():
    steps, plan = ["Evidence: 10% deposit [with conditions]"], ["A 10% deposit holds the date."]
    assert run(steps, plan)["K258"]["severity"] == "warn"
    assert run(steps, plan, final=True)["K258"]["severity"] == "error"
