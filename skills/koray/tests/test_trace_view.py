"""trace_view.py (user request 2026-12-06): one offline HTML page of where every item went. No network, no key."""
import contextlib
import io
import json
import os
import sys

S = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts")
sys.path.insert(0, S)
import trace_view as T  # noqa: E402


def it(name, pl="", why="", answer="", **m):
    return {"item": name, "meta": m, "raw": {}, "placed_in": pl, "reason": why, "answer": answer}


def test_trace_page_shows_status_block_row_and_draft(tmp_path):
    (tmp_path / "research-data" / "competitor-read").mkdir(parents=True)
    (tmp_path / "research-data" / "competitor-read" / "a.com-blocks.json").write_text(json.dumps(
        {"blocks": [{"id": "B012", "text": "Night lows reach minus twenty at the camp."}]}), encoding="utf-8")
    led = tmp_path / "l.json"
    led.write_text(json.dumps({"mode": "brief", "topic": "Widget Repair", "sources": [
        {"name": "Entity & Attributes: Attributes — a.com", "kind": "attribute", "items": [
            it("Night low", "1", answer='"night lows reach minus twenty"', block="B012"),
            it("Shipping", "OTHER:/blog/shipping/"), it("Warranty", "Drop", "not about repair")]}]}), encoding="utf-8")
    (tmp_path / "brief.json").write_text(json.dumps({"rows": [{"vector": "Night temperature at camp"}]}), encoding="utf-8")
    (tmp_path / "d.md").write_text("# Intro\n\nA short opening.\n\n## Night temperature at camp\n\n"
                                   "Night lows reach minus twenty at the camp in January.\n", encoding="utf-8")
    with contextlib.redirect_stdout(io.StringIO()):
        out, got = T.build(str(led), str(tmp_path / "brief.json"), str(tmp_path / "d.md"), str(tmp_path / "t.html"))
    by = {x["item"]: x for x in got["items"]}
    assert by["Night low"]["status"] == "used" and by["Night low"]["heading"] == "Night temperature at camp"
    assert by["Night low"]["blocks"] == ["B012"] and "minus twenty" in got["blocks"]["a.com"]["B012"]
    assert got["paras"][by["Night low"]["draft"]]["h"] == "Night temperature at camp"
    assert by["Shipping"]["status"] == "other page" and by["Shipping"]["owner"] == "/blog/shipping/"
    assert by["Warranty"]["status"] == "dropped" and by["Warranty"]["reason"] == "not about repair"
    page = open(out, encoding="utf-8").read()
    assert "<script" in page and "http://" not in page and "https://" not in page     # offline: no outside link


def test_weak_draft_match_is_not_found():
    paras = [("Intro", "The private tour is a morning flight from the city.")]
    assert T.match_draft(T.words("insurance required for helicopter rescue cover"), paras, "Insurance")[0] is None
