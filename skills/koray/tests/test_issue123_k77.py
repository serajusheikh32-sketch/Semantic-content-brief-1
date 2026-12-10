"""ISSUE-123: K77 asked a same-page Move for `target` although K207 and the Section Map read its row from `new_row`. Written before the fix."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "scripts"))
sys.path.insert(0, HERE)
import test_koray as TK  # noqa: E402
import validate_brief as VB  # noqa: E402


def k77(section):
    b = TK.brief()
    b["mode"] = "update"
    b["existing_sections"] = [{"heading": "Old intro", "action": "Keep", "new_row": 2}, section]
    return {r["id"]: r for r in VB.run_checks(b, {}, [], None, TK.aio_ledger(), None)}["K77"]


def test_k77_move_with_row_in_new_row_passes():
    r = k77({"heading": "Old weather", "action": "Move", "new_row": 3})
    assert r["status"] == "PASS", r


def test_k77_move_without_target_or_row_fails():
    for sec in ({"heading": "Old weather", "action": "Move"}, {"heading": "Old weather", "action": "Move", "new_row": 99}):
        assert k77(sec)["status"] == "FAIL", sec
