"""ISSUE-126 (2026-12-07): a row's "Owns query:" must name ledger queries word for word, placed in that row (K257)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "scripts"))
sys.path.insert(0, HERE)
import query_network as QN  # noqa: E402
from test_query_network import case  # noqa: E402


def owns(data, i, text):
    data["rows"][i - 1]["steps"].append(f"Owns query: {text}; attributes: x, y")


def test_owned_query_placed_other_fails():
    data, led = case("trek")
    led["sources"][0]["items"].append({"item": "lukla flight delays in winter", "placed_in": "OTHER:/x/"})
    owns(data, 3, "lukla flight delays in winter")
    p = QN.owns_problems(data, led)
    assert len(p) == 1 and "row 3" in p[0] and "other:/x/" in p[0].lower()


def test_owned_query_drop_gap_or_other_row_fails():
    for placed in ("Drop", "GAP", "2"):
        data, led = case("trek")
        led["sources"][0]["items"].append({"item": "trek permit cost", "placed_in": placed})
        owns(data, 3, "trek permit cost")
        p = QN.owns_problems(data, led)
        assert len(p) == 1 and "row 3" in p[0], (placed, p)


def test_owned_query_placed_in_this_row_passes():
    data, led = case("trek")
    owns(data, 3, "Annapurna Circuit Trek in Winter (winter cluster, 1 query)")
    owns(data, 2, "annapurna circuit trek with children")
    assert QN.owns_problems(data, led) == []


def test_shorthand_name_not_in_ledger_fails():
    data, led = case("trek")
    led["sources"][0]["items"].append({"item": "is everest base camp open in january", "placed_in": "3"})
    owns(data, 3, "is EBC open in january, annapurna circuit trek in winter")
    p = QN.owns_problems(data, led)
    assert len(p) == 1 and "is ebc open in january" in p[0] and "word for word" in p[0]


def test_none_and_bracket_labels_are_skipped():
    data, led = case("trek")
    owns(data, 2, "none (this row is a bridge)")
    owns(data, 3, "annapurna circuit trek in winter (63)")
    data["rows"][2]["steps"].append("Owns query: annapurna circuit trek in winter (fan-out, synthetic qforia, not in data)")
    assert QN.owns_problems(data, led) == []


def test_k257_warns_while_building_errors_at_final():
    import test_koray as TK
    import validate_brief as VB
    data = TK.brief()
    data["rows"][1].setdefault("steps", []).append("Owns query: a query nobody searched")
    assert "K257" in VB.IMPLEMENTED_K
    res = {r["id"]: r for r in VB.run_checks(data, {}, [], None, TK.aio_ledger(), None, True)}
    assert res["K257"]["status"] == "FAIL"
    res = {r["id"]: r for r in VB.run_checks(data, {}, [], None, TK.aio_ledger(), None, False)}
    assert res["K257"]["status"] != "FAIL"
