"""Approved plan #90: brief.json "mode" written in capitals ("UPDATE") must still build the Section Map and run the
update-only expert checks (build_brief.py and expert_checks.py compared it as exact lowercase). Written before the fix."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_koray import brief, aio_ledger, VM  # noqa: E402
import build_brief as BB  # noqa: E402
import expert_checks as EC  # noqa: E402


def test_uppercase_update_mode_keeps_section_map_and_update_checks(tmp_path):
    from openpyxl import load_workbook
    b = brief()
    b["mode"] = "UPDATE"
    b["existing_sections"] = [{"heading": "Old intro", "action": "Keep", "new_row": "1"}]
    out = str(tmp_path / "b.xlsx")
    BB.build(b, out, [], VM.load_rules(), aio_ledger())
    assert "Section Map" in load_workbook(out).sheetnames
    seen = {}
    EC.brief_checks(b, b["rows"], aio_ledger(), lambda cid, ok, msg, severity="error": seen.__setitem__(cid, ok))
    assert "K202" in seen and "K214" in seen
