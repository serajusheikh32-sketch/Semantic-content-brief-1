"""ISSUE-125: B9 must not close when a file imported into the ledger changed on disk after import."""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import ledger as LG  # noqa: E402
import workflow as W  # noqa: E402


def _setup(tmp_path, with_sha=True, make_file=True):
    rd = tmp_path / "research-data"
    rd.mkdir()
    f = rd / "h.csv"
    f.write_text("a,b\n1,2\n", encoding="utf-8")
    sha = LG.sha_file(str(f))
    src = {"id": "S-1", "file": "h.csv"}
    raw = {"file": "h.csv", "sections": [{"path": str(f)}]}
    if with_sha:
        src["file_sha256"] = sha
        raw["file_sha256"] = sha
    led = {"sources": [src] if with_sha else [], "raw_files": [raw]}
    p = tmp_path / "ledger.json"
    p.write_text(json.dumps(led), encoding="utf-8")
    if not make_file:
        f.unlink()
    return f, led, str(p)


def _sha_problems(res):
    p, info = res
    return [x for x in p if "changed after import" in x], info


def test_issue125_b9_close_fails_when_imported_file_changed(tmp_path):
    f, led, p = _setup(tmp_path)
    f.write_text("a,b\n1,3\n", encoding="utf-8")
    probs, _ = _sha_problems(W.close_problems("brief", led, "B9", {"ledger_path": p}))
    assert len(probs) == 1 and "h.csv" in probs[0]


def test_issue125_unchanged_file_passes(tmp_path):
    _f, led, p = _setup(tmp_path)
    probs, _ = _sha_problems(W.close_problems("brief", led, "B9", {"ledger_path": p}))
    assert probs == []


def test_issue125_entry_without_sha_ignored(tmp_path):
    f, led, p = _setup(tmp_path, with_sha=False)
    f.write_text("changed", encoding="utf-8")
    probs, _ = _sha_problems(W.close_problems("brief", led, "B9", {"ledger_path": p}))
    assert probs == []


def test_issue125_missing_file_not_fatal(tmp_path):
    _f, led, p = _setup(tmp_path, make_file=False)
    probs, info = _sha_problems(W.close_problems("brief", led, "B9", {"ledger_path": p}))
    assert probs == []
    assert any("could not check" in i and "h.csv" in i for i in info)


def _xlsx_setup(tmp_path):
    """A one-sheet workbook imported with ledger.py add, then the ledger as saved."""
    from openpyxl import Workbook
    rd = tmp_path / "research-data"
    rd.mkdir()
    f = rd / "h.xlsx"
    wb = Workbook()
    ws = wb.active
    ws.title = "Terms"
    ws.append(["Item", "Section"])
    ws.append(["alpha", "One"])
    ws.append(["beta", "Two"])
    wb.save(f)
    p = tmp_path / "ledger.json"
    p.write_text(json.dumps({"sources": [], "raw_files": [], "mode": "brief"}), encoding="utf-8")
    LG.main(["ledger.py", "add", str(p), "--name", "Terms list", "--kind", "ngram", "--file", str(f), "--sheet", "Terms"])
    return f, str(p)


def _resave(f, change=None):
    from openpyxl import load_workbook
    wb = load_workbook(f)
    wb.properties.title = "saved again"  # new bytes, same cells
    if change:
        wb["Terms"][change[0]] = change[1]
    wb.save(f)


def test_issue125_resaved_xlsx_with_same_cells_passes(tmp_path):
    f, p = _xlsx_setup(tmp_path)
    old = LG.sha_file(str(f))
    _resave(f)
    assert LG.sha_file(str(f)) != old
    led = json.loads(open(p, encoding="utf-8").read())
    probs, notes = LG.file_change_problems(led, p)
    assert probs == []
    assert any("same cells" in n for n in notes)


def test_issue125_xlsx_with_a_changed_cell_fails(tmp_path):
    f, p = _xlsx_setup(tmp_path)
    _resave(f, ("B3", "Three"))
    led = json.loads(open(p, encoding="utf-8").read())
    probs, _ = LG.file_change_problems(led, p)
    assert len(probs) == 1 and "h.xlsx" in probs[0]


def test_issue125_xlsx_with_a_new_row_fails(tmp_path):
    f, p = _xlsx_setup(tmp_path)
    _resave(f, ("A4", "gamma"))
    led = json.loads(open(p, encoding="utf-8").read())
    probs, _ = LG.file_change_problems(led, p)
    assert len(probs) == 1
