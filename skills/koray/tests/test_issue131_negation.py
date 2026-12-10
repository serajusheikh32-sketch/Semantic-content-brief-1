"""ISSUE-131 (plan #109, 2026-12-07): K110 counted a term named only in a "not the ..." phrase as used, and `ledger.py place`
matched words in boundary steps ("Do not cover: ..."). Written before the fix."""
import csv
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "scripts"))
sys.path.insert(0, HERE)
import ledger as L  # noqa: E402
from test_pattern_match import k110  # noqa: E402


def test_k110_term_only_after_not_the_fails():
    assert k110("itinerary", "list the January kit, not the general itinerary highlights")["status"] == "FAIL"


def test_k110_term_used_and_also_negated_passes():
    assert k110("itinerary", "plan the itinerary day by day, not the full itinerary of other months")["status"] == "PASS"


def test_k110_plain_not_keeps_term():
    assert k110("gear", "good gear lowers the cold risk but does not remove it")["status"] == "PASS"


def test_place_skips_boundary_steps(tmp_path):
    lp, bp, out = tmp_path / "ledger.json", tmp_path / "brief.json", tmp_path / "out.csv"
    json.dump({"mode": "brief", "sources": [{"name": "KD", "kind": "kd", "items": [{"item": "lukla delays", "row": 2}]}]},
              open(lp, "w", encoding="utf-8"))
    json.dump({"rows": [{"vector": "Lukla in January", "section_terms": [], "steps": ["Do not cover: delays and weather"]},
                        {"vector": "Packing List", "section_terms": [], "steps": []}]}, open(bp, "w", encoding="utf-8"))
    L.cmd_place(["ledger.py", "place", str(lp), str(bp), str(out)])
    assert [r["value"] for r in csv.DictReader(open(out, encoding="utf-8-sig", newline=""))] == [""]


# Plan #111: plan #109 cut every "not the ..." phrase and broke a fact the writer states (EBC-January row 15).
def test_k110_fact_with_is_not_keeps_term():
    assert k110("winter solstice", "Makara Sankranti falls in mid-January; it is not the winter solstice, which is in December")["status"] == "PASS"


def test_k110_instead_of_without_comma_keeps_term():
    assert k110("drinking tube", "carry a hot flask instead of a drinking tube")["status"] == "PASS"


def test_k110_bracket_not_the_fails():
    assert k110("itinerary", "list the January kit (not the itinerary highlights)")["status"] == "FAIL"
