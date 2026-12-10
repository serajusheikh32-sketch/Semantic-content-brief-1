import json

import pytest

from server import koray_server as K


def write(p, obj):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj))


def ledger(tmp_path, mode="brief"):
    sec = tmp_path / "split" / "kd-terms.md"
    sec.parent.mkdir(parents=True, exist_ok=True)
    sec.write_text("| Term |\n| AMS |\n")
    write(tmp_path / "ledger.json", {
        "site": "sherpateams.com", "mode": mode, "missing_inputs": [{"input": "PAA", "effect": "no question rows"}],
        "steps_done": [{"id": "0", "done": True}],
        "sources": [{"name": "Autosuggest", "kind": "query", "file": "autosuggest.csv", "received": 2, "items": [
            {"item": "ebc trek in march", "row": 47, "placed_in": ""},
            {"item": "ebc trek cost", "row": 3, "placed_in": "5"}]}],
        "raw_files": [{"gpt": "KD Terms", "file": "kd.md", "sections": [
            {"title": "Glossary", "path": str(sec), "rows": 1, "added_as": [], "skip_reason": ""},
            {"title": "Intro", "path": str(sec), "rows": 0, "added_as": ["KD Terms: Terms"], "skip_reason": ""}]}]})


@pytest.fixture
def brief(tmp_path):
    K.STATE.clear()
    ledger(tmp_path)
    write(tmp_path / "ids.json", {"path": "brief", "steps": [], "data": [
        {"id": "D-03", "file": "paa.csv", "status": "open"}, {"id": "D-04", "file": "aio.txt", "status": "used"}]})
    write(tmp_path / "research-data" / "competitor-read" / "x.com-blocks.json",
          {"blocks": [{"id": "B001", "type": "heading", "text": "[H1] EBC"}, {"id": "B002", "type": "paragraph",
                                                                             "text": "Lukla flights leave at 6 am."}]})
    write(tmp_path / "research-data" / "competitor-read" / "x.com.json", {"competitor_read": {"block_map": {"B001": "C&P"}}})
    write(tmp_path / "research-data" / "devtools" / "visual-evidence.json", {"pages": [
        {"page_key": "y", "url": "https://y.com/", "status": "blocked", "reason": "consent overlay", "inferred": {}},
        {"page_key": "x", "url": "https://x.com/", "status": "full", "reason": "", "inferred": {"centerpiece": "price box first"}}]})
    (tmp_path / "llm-answers").mkdir()
    (tmp_path / "llm-answers" / "gemini-ebc.txt").write_text("ENGINE: Gemini\nQUERY: ebc\nSURFACE: api\nANSWER:\nS1: x\n")
    K.start_path("brief", str(tmp_path))
    K.run("no_such_script.py", [])                     # a refused call becomes an unknown
    yield tmp_path
    K.STATE.clear()


def gaps(tmp_path):
    return json.load(open(tmp_path / ".koray" / "gaps.json"))


def test_open_item_with_its_text_and_row(brief):
    out = K.gap_check()
    g = gaps(brief)
    item = next(x for x in g["missing"] if x["kind"] == "ledger item")
    assert item["text"] == "ebc trek in march" and item["where"] == "Autosuggest row 47"
    assert "ebc trek in march" in out


def test_section_not_in_ledger_points_to_its_file(brief):
    K.gap_check()
    sec = next(x for x in gaps(brief)["missing"] if x["kind"] == "section not in the ledger")
    assert sec["text"].startswith("KD Terms: Glossary") and sec["read"].endswith("kd-terms.md")


def test_ids_blocks_and_steps(brief):
    K.gap_check()
    kinds = {(x["kind"], x["where"]) for x in gaps(brief)["missing"]}
    assert ("data file", "D-03 paa.csv") in kinds
    assert ("competitor block", "x.com B002") in kinds
    assert any(k == "step" for k, _ in kinds)


def test_unknown_and_inferred(brief):
    K.gap_check()
    g = gaps(brief)
    unk = {x["kind"] for x in g["unknown"]}
    assert {"missing input", "page not fully read", "refused or failed call"} <= unk
    inf = {x["kind"] for x in g["inferred"]}
    assert {"api answer", "devtools pattern"} <= inf


def test_placed_item_not_listed(brief):
    K.gap_check()
    assert not any(x.get("text") == "ebc trek cost" for x in gaps(brief)["missing"])


def test_complete_says_zero(tmp_path):
    K.STATE.clear()
    write(tmp_path / "ledger.json", {"mode": "map", "steps_done": [], "sources": []})
    K.start_path("map", str(tmp_path))
    out = K.gap_check()
    g = gaps(tmp_path)
    assert all(x["kind"] != "competitor block" for x in g["missing"])   # the map path never looks at brief files
    assert "missing:" in out
    K.STATE.clear()


def test_audit_path_uses_audit_gate(tmp_path):
    K.STATE.clear()
    write(tmp_path / "audit.json", {"steps_done": []})
    K.start_path("audit", str(tmp_path))
    K.gap_check()
    g = gaps(tmp_path)
    assert any(x["kind"] == "audit gate" for x in g["missing"])
    assert not (tmp_path / "audit.validated.json").exists()
    K.STATE.clear()
