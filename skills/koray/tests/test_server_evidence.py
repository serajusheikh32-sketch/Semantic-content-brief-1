import hashlib
import json

from server.evidence import Evidence


def test_ids_increase_and_persist(tmp_path):
    ev = Evidence(str(tmp_path))
    a = ev.record("run", {"script": "x.py"}, [], [], 0, "ok", "", "brief")
    b = Evidence(str(tmp_path)).record("run", {}, [], [], 0, "", "", "brief")
    assert (a, b) == ("E-0001", "E-0002")


def test_file_hashes_recorded(tmp_path):
    f = tmp_path / "in.txt"
    f.write_text("abc")
    Evidence(str(tmp_path)).record("run", {}, [str(f)], [], 0, "", "", "brief")
    rec = json.load(open(tmp_path / ".koray" / "evidence.json"))["records"][0]
    assert rec["files_in"][0]["sha256"] == hashlib.sha256(b"abc").hexdigest()


def test_missing_file_is_recorded_not_raised(tmp_path):
    Evidence(str(tmp_path)).record("run", {}, [str(tmp_path / "nope.txt")], [], 1, "", "err", "brief")
    rec = json.load(open(tmp_path / ".koray" / "evidence.json"))["records"][0]
    assert rec["files_in"][0]["sha256"] is None and rec["files_in"][0]["exists"] is False


def test_summary_and_paging(tmp_path):
    ev = Evidence(str(tmp_path))
    eid = ev.record("run", {}, [], [], 0, "a" * 5000, "", "brief")
    assert "evidence_view('E-0001', offset=2000)" in ev.summary(eid)
    page = ev.view(eid, offset=2000, limit=2000)
    assert page["total_chars"] == 5000 and page["next_offset"] == 4000


def test_keys_never_stored(tmp_path, monkeypatch):
    monkeypatch.setenv("TEXTRAZOR_KEY", "secret123")
    ev = Evidence(str(tmp_path))
    ev.record("run", {"args": ["secret123"]}, [], [], 0, "key secret123", "", "brief")
    assert "secret123" not in (tmp_path / ".koray" / "evidence.json").read_text()
    assert "secret123" not in (tmp_path / ".koray" / "E-0001.out.txt").read_text()
