"""ISSUE-27 (2026-12-07): AI answer lines with the same text keep their own audit fields (matched by Cited URLs, then
in order), and `ledger.py set` with a `file_row` column writes only that item. The `row` column stays query_network.py's
brief rows and is never read by set."""
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "scripts"))
import ledger as L  # noqa: E402

SRC = "AI answer (ChatGPT, 2026-12-02)"
TXT = "View tour and booking"


def _line(mt, url):
    return {"engine": "ChatGPT", "answer_line": TXT, "cited": "yes", "cited_urls": url, "match_type": mt,
            "format": "link", "position": "bottom", "verdict": "", "numbers_not_in_source": ""}


def _run(items, lines):
    d = tempfile.mkdtemp()
    try:
        lp, ap = os.path.join(d, "ledger.json"), os.path.join(d, "citation-audit.json")
        json.dump({"mode": "brief", "sources": [{"name": SRC, "kind": "aio", "items": items}]}, open(lp, "w", encoding="utf-8"))
        json.dump({"audits": [{"engine": "ChatGPT", "lines": lines}]}, open(ap, "w", encoding="utf-8"))
        L.cmd_aio_import(["ledger.py", "aio-import", lp, "--name", SRC, ap])
        return json.load(open(lp, encoding="utf-8"))["sources"][0]["items"]
    finally:
        shutil.rmtree(d, ignore_errors=True)


def _items(lp):
    return json.load(open(lp, encoding="utf-8"))["sources"][0]["items"]


def test_same_text_lines_keep_their_own_audit_fields():
    items = [{"item": TXT, "row": 6, "meta": {"Cited URLs": "#https://a.test/"}},
             {"item": TXT, "row": 7, "meta": {"Cited URLs": "https://b.test"}}]
    # audit rows in the other order: only the URL can pair them right
    out = _run(items, [_line("close", "https://b.test/"), _line("abstract", "https://a.test/")])
    assert [(i["match_type"], i["cited_urls"]) for i in out] == [("abstract", "https://a.test/"), ("close", "https://b.test/")]


def test_same_text_lines_match_in_order_without_urls():
    out = _run([{"item": TXT, "row": 1}, {"item": TXT, "row": 2}], [_line("copy", ""), _line("none", "")])
    assert [i["match_type"] for i in out] == ["copy", "none"]


def test_set_file_row_column_writes_one_item(tmp_path):
    lp = tmp_path / "ledger.json"
    json.dump({"mode": "brief", "sources": [{"name": SRC, "kind": "aio", "items": [
        {"item": TXT, "row": 6}, {"item": TXT, "row": 7}]}]}, open(lp, "w", encoding="utf-8"))
    csv1 = tmp_path / "d1.csv"
    csv1.write_text(f"source,item,field,value,file_row\n\"{SRC}\",{TXT},drift,S18,7\n", encoding="utf-8")
    L.cmd_set(["ledger.py", "set", str(lp), str(csv1)])
    assert [i.get("drift") for i in _items(lp)] == [None, "S18"]
    # a file_row no item has: nothing is written
    csv2 = tmp_path / "d2.csv"
    csv2.write_text(f"source,item,field,value,file_row\n\"{SRC}\",{TXT},drift,X,9\n", encoding="utf-8")
    try:
        L.cmd_set(["ledger.py", "set", str(lp), str(csv2)])
        assert False, "set must refuse a file_row no item has"
    except SystemExit:
        pass
    assert [i.get("drift") for i in _items(lp)] == [None, "S18"]
    # no file_row column: every item with that text, as before
    csv3 = tmp_path / "d3.csv"
    csv3.write_text(f"source,item,field,value\n\"{SRC}\",{TXT},drift,none\n", encoding="utf-8")
    L.cmd_set(["ledger.py", "set", str(lp), str(csv3)])
    assert [i.get("drift") for i in _items(lp)] == ["none", "none"]


def test_set_ignores_query_network_row_column(tmp_path):
    # query_network.py writes `row` = brief rows ("2,4"), not the item's file row: set must not read it
    lp = tmp_path / "ledger.json"
    json.dump({"mode": "brief", "sources": [{"name": "Queries", "kind": "query", "items": [
        {"item": "ebc heli price", "row": 3}]}]}, open(lp, "w", encoding="utf-8"))
    csv1 = tmp_path / "qn.csv"
    csv1.write_text("source,item,field,value,row\nQueries,ebc heli price,placed_in,\"2,4\",\"2,4\"\n", encoding="utf-8")
    L.cmd_set(["ledger.py", "set", str(lp), str(csv1)])
    assert _items(lp)[0]["placed_in"] == "2,4"


def test_place_writes_file_row(tmp_path):
    lp, bp, out = tmp_path / "ledger.json", tmp_path / "brief.json", tmp_path / "out.csv"
    json.dump({"mode": "brief", "sources": [{"name": SRC, "kind": "aio", "items": [
        {"item": TXT, "row": 6}, {"item": TXT, "row": 7}]}]}, open(lp, "w", encoding="utf-8"))
    json.dump({"rows": [{"vector": "Tour booking", "section_terms": [], "steps": []}]}, open(bp, "w", encoding="utf-8"))
    L.cmd_place(["ledger.py", "place", str(lp), str(bp), str(out)])
    import csv
    rows = list(csv.DictReader(open(out, encoding="utf-8-sig", newline="")))
    assert [r["file_row"] for r in rows] == ["6", "7"] and "row" not in rows[0]
