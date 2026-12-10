"""The server's own files (evidence log, session, gap list) are not data: ids.py must never give them a data ID."""
import os
import sys

from server import koray_server as K

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import ids  # noqa: E402


def test_server_files_are_not_data_files(tmp_path):
    K.STATE.clear()
    (tmp_path / "keyword.csv").write_text("q\nebc trek\n")
    K.start_path("brief", str(tmp_path))
    K.run("workflow.py", ["steps", "brief"])
    K.gap_check()
    files = [f for f in ids.data_files(str(tmp_path))]
    names = " ".join(str(f) for f in files)
    assert "keyword.csv" in names
    assert "evidence" not in names and "session.json" not in names and "gaps.json" not in names and "E-0001" not in names
    K.STATE.clear()


def test_old_evidence_folder_is_moved(tmp_path):
    K.STATE.clear()
    old = tmp_path / "evidence"
    old.mkdir()
    (old / "session.json").write_text('{"path": "brief", "project_dir": "%s", "started": "x"}' % str(tmp_path).replace("\\", "/"))
    (old / "evidence.json").write_text('{"records": []}')
    out = K.start_path("brief", str(tmp_path))
    assert not old.exists() and (tmp_path / ".koray" / "evidence.json").exists()
    assert "moved" in out
    K.STATE.clear()
