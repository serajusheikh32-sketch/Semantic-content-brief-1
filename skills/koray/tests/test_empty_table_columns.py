"""ISSUE-128: K133 passed a table whose named columns were left empty (EBC January row 12: December and February
columns 'wait for their own briefs'). Written before the fix."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "scripts"))
sys.path.insert(0, HERE)
import test_koray as TK  # noqa: E402
import validate_brief as VB  # noqa: E402


def k133(visual):
    b = TK.visual_brief()
    b["rows"][1]["visual"] = visual
    return {r["id"]: r for r in VB.run_checks(b, {}, [], None, TK.aio_ledger(), None)}["K133"]


def test_k133_table_with_empty_named_columns_fails():
    v = {"component": "table", "columns": ["", "December", "January", "February"], "values": ["-15°C", "10.6 hours"],
         "before": "x", "after": "y"}
    assert k133(v)["status"] == "FAIL"
    v = dict(v, values=["-12°C", "-15°C", "-16°C"], status="January column ready; December and February columns wait for their own briefs")
    assert k133(v)["status"] == "FAIL"


def test_k133_full_table_passes():
    cols = ["Stop", "Altitude", "Day high", "Night low", "Coldest night"]
    v = {"component": "table", "columns": cols, "values": [f"{n}°C" for n in range(24)], "before": "x", "after": "y"}
    assert k133(v)["status"] == "PASS", k133(v)
