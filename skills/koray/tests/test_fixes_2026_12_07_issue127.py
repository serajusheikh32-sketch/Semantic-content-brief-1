"""ISSUE-127: an item placed in a row whose claim is partly dropped must show the dropped part, and check --final must fail
when a row drops a claim but no AI Overview item placed in it records the drop. No network, no key."""
import contextlib
import io
import json
import os
import sys

S = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts")
sys.path.insert(0, S)
import final_decision as FD  # noqa: E402

S5 = "Trails are quiet with minimal crowds, and Lukla flight tickets are generally easier to get than in peak seasons."
DROP_STEP = "Passage: Lukla ticket availability. Dropped after the U-90 verify round (2026-12-05): only the AI Overview says it; do not state it."


def quiet(f, *a):
    with contextlib.redirect_stdout(io.StringIO()):
        return f(*a)


def files(tmp_path, corroboration, placed="2", reason="AI Overview sentence placed in its owner row"):
    item = {"item": S5, "meta": {}, "raw": {}, "placed_in": placed, "reason": reason, "corroboration": corroboration}
    led = tmp_path / "l.json"
    led.write_text(json.dumps({"mode": "brief", "topic": "Widget Repair", "sources": [
        {"name": "AI Overview: Sentences", "kind": "aio", "items": [item]}]}), encoding="utf-8")
    brief = tmp_path / "brief.json"
    brief.write_text(json.dumps({"rows": [{"steps": ["Answer first."]}, {"steps": ["Answer first.", DROP_STEP]}]}), encoding="utf-8")
    return str(led), str(brief)


def test_partly_dropped_item_shows_dropped_part(tmp_path):
    led, brief = files(tmp_path, "confirmed: park counts; the ticket claim is dropped (U-90)")
    folder, _w = quiet(FD.build, led, brief)
    text = open(os.path.join(folder, "02 - AIO Decision.md"), encoding="utf-8").read()
    assert "| Part not used |" in text and "the ticket claim is dropped (U-90)" in text
    assert "a part named in `Part not used` is not stated" in text


def test_final_check_fails_on_unrecorded_drop_step(tmp_path):
    led, brief = files(tmp_path, "confirmed: park counts")
    quiet(FD.build, led, brief)
    assert [x for x in FD.problems(led, brief, None, True) if "row 2" in x and "Lukla ticket availability" in x]
    led, brief = files(tmp_path, "confirmed: park counts; the ticket claim is dropped (U-90)")
    quiet(FD.build, led, brief)
    assert FD.problems(led, brief, None, True) == []
    led, brief = files(tmp_path, "confirmed: park counts", placed="Drop", reason="U-90: only the AI Overview says it")
    quiet(FD.build, led, brief)
    assert FD.problems(led, brief, None, True) == []
