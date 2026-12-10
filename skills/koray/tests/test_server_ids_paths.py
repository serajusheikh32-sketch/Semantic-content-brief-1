"""3.0.1 moved the server's records from evidence/ to .koray/, but ids.json still named the old paths, so every phase close
failed with 'registered files missing'. start_path now points those entries at the moved file; status stays the user's."""
import json
import os
import sys

from server import koray_server as K

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import ids  # noqa: E402


def project(tmp_path, moved=True):
    rec = tmp_path / (".koray" if moved else "evidence")
    rec.mkdir()
    (rec / "E-0001.out.txt").write_text("log")
    (rec / "session.json").write_text(json.dumps({"path": "brief", "project_dir": str(tmp_path), "started": "x"}))
    (tmp_path / "keyword.csv").write_text("q\n")
    (tmp_path / "ids.json").write_text(json.dumps({"path": "brief", "steps": [], "data": [
        {"id": "D-01", "file": "keyword.csv", "status": "open"},
        {"id": "D-16", "file": "evidence/E-0001.out.txt", "status": "not used", "by": "user", "reason": "server log files"},
        {"id": "D-17", "file": "evidence/session.json", "status": "open"}]}))


def test_paths_follow_the_move_already_done(tmp_path):
    K.STATE.clear()
    project(tmp_path, moved=True)
    out = K.start_path("brief", str(tmp_path))
    reg = ids.find_register(str(tmp_path))
    files = {d["id"]: d for d in reg["data"]}
    assert files["D-16"]["file"] == ".koray/E-0001.out.txt" and files["D-16"]["status"] == "not used"
    assert files["D-17"]["file"] == ".koray/session.json" and files["D-17"]["status"] == "open"
    assert files["D-01"]["file"] == "keyword.csv"
    assert not [p for p in ids.reconcile_problems(reg) if "missing" in p]
    assert "D-16" in out and "not used" in out
    K.STATE.clear()


def test_paths_follow_a_fresh_move(tmp_path):
    K.STATE.clear()
    project(tmp_path, moved=False)
    K.start_path("brief", str(tmp_path))
    reg = ids.find_register(str(tmp_path))
    assert not [p for p in ids.reconcile_problems(reg) if "missing" in p]
    K.STATE.clear()


def test_nothing_to_fix_says_nothing(tmp_path):
    K.STATE.clear()
    (tmp_path / "ids.json").write_text(json.dumps({"path": "brief", "steps": [], "data": []}))
    assert "ids.json" not in K.start_path("brief", str(tmp_path))
    K.STATE.clear()
