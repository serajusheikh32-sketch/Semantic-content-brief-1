"""ISSUE-03 (ISSUE-LOG.md): ledger.py remove. Written before the fix."""
import json
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "scripts"))
import ledger as L  # noqa: E402


def make(tmp_path):
    led = str(tmp_path / "l.json")
    data = tmp_path / "d.csv"
    data.write_text("Keyword\nalpha\nbeta\n", encoding="utf-8")
    L.main(["ledger.py", "init", led, "--site", "x.com", "--mode", "brief"])
    L.main(["ledger.py", "add", led, "--name", "Autosuggest", "--kind", "query", "--file", str(data), "--col", "Keyword"])
    return led, str(data)


def rm(led, *extra):
    L.main(["ledger.py", "remove", led, *extra])


def test_remove_unplaced_source(tmp_path):
    led, data = make(tmp_path)
    rm(led, "--name", "Autosuggest", "--reason", "read the wrong file")
    d = json.load(open(led, encoding="utf-8"))
    assert d["sources"] == []
    L.main(["ledger.py", "add", led, "--name", "Autosuggest", "--kind", "query", "--file", data, "--col", "Keyword"])
    assert len(json.load(open(led, encoding="utf-8"))["sources"]) == 1


def test_remove_refuses_placed_source(tmp_path):
    led, _ = make(tmp_path)
    d = json.load(open(led, encoding="utf-8"))
    d["sources"][0]["items"][0]["placed_in"] = "Drop"
    json.dump(d, open(led, "w", encoding="utf-8"))
    before = open(led, "rb").read()
    with pytest.raises(SystemExit):
        rm(led, "--name", "Autosuggest", "--reason", "read the wrong file")
    assert open(led, "rb").read() == before


def test_remove_needs_reason_and_records_it(tmp_path):
    led, _ = make(tmp_path)
    before = open(led, "rb").read()
    with pytest.raises(SystemExit):
        rm(led, "--name", "Autosuggest")
    assert open(led, "rb").read() == before
    rm(led, "--name", "Autosuggest", "--reason", "read the wrong file")
    r = json.load(open(led, encoding="utf-8"))["removed_sources"][0]
    assert r["name"] == "Autosuggest" and r["reason"] == "read the wrong file"
    assert r["items"] == 2 and r["file_sha256"] and r["date"]


# ---- ISSUE-04: Search Console login (written before the fix) ----
import socket  # noqa: E402
import subprocess  # noqa: E402
import types  # noqa: E402

import gsc  # noqa: E402


def fake_flow(monkeypatch, calls):
    class Cred:
        valid, expired, refresh_token = True, False, None

        def to_json(self):
            return "{}"

    class Flow:
        @classmethod
        def from_client_secrets_file(cls, *a, **k):
            return cls()

        def run_local_server(self, **kw):
            calls.append(kw)
            return Cred()

    m = types.ModuleType("google_auth_oauthlib.flow")
    m.InstalledAppFlow = Flow
    monkeypatch.setitem(sys.modules, "google_auth_oauthlib.flow", m)
    monkeypatch.setattr("google.auth.transport.requests.AuthorizedSession", lambda c: "S")


def keys(tmp_path, monkeypatch, kind="installed"):
    (tmp_path / "client_secret_x.json").write_text(json.dumps({kind: {}}), encoding="utf-8")
    monkeypatch.setenv("KORAY_KEYS_DIR", str(tmp_path))


def test_gsc_login_passes_hint_and_select_account(tmp_path, monkeypatch):
    keys(tmp_path, monkeypatch)
    calls = []
    fake_flow(monkeypatch, calls)
    gsc.session("a@b.com")
    assert calls[0]["login_hint"] == "a@b.com" and calls[0]["prompt"] == "select_account"


def test_gsc_token_per_account(tmp_path, monkeypatch):
    keys(tmp_path, monkeypatch)
    fake_flow(monkeypatch, [])
    gsc.session("a@b.com")
    gsc.session("c@d.com")
    gsc.session("")
    names = sorted(os.listdir(tmp_path))
    assert "gsc_token.a-b-com.json" in names and "gsc_token.c-d-com.json" in names and "gsc_token.json" in names


def test_gsc_port_taken_gives_message(tmp_path, monkeypatch):
    keys(tmp_path, monkeypatch, "web")
    fake_flow(monkeypatch, [])
    with socket.socket() as sk:
        sk.bind(("localhost", gsc.WEB_PORT))
        with pytest.raises(SystemExit) as e:
            gsc.session("a@b.com")
    assert "8765" in str(e.value) and "End that login" in str(e.value)


def test_gsc_login_has_time_limit(tmp_path, monkeypatch):
    keys(tmp_path, monkeypatch)
    calls = []
    fake_flow(monkeypatch, calls)
    gsc.session("")
    assert calls[0]["timeout_seconds"] == 120


def test_gsc_no_access_message(monkeypatch, capsys):
    calls = []
    monkeypatch.setattr(gsc, "session", lambda account="": calls.append(account) or "S")
    monkeypatch.setattr(gsc, "sites", lambda s: [("sc-domain:other.com", "siteOwner"), ("https://x.com/", "siteUnverifiedUser")])
    code = gsc.main(["gsc.py", "export", "https://x.com/a", "--account", "a@b.com"])
    assert code == 3 and calls == ["a@b.com"]
    assert "NO ACCESS to https://x.com/a with a@b.com" in capsys.readouterr().out


def test_runner_kills_child_on_cancel(tmp_path, monkeypatch):
    from server import runner
    pids = []
    real = subprocess.Popen

    def spy(*a, **k):
        p = real(*a, **k)
        pids.append(p)
        return p

    monkeypatch.setattr(runner.subprocess, "Popen", spy)
    monkeypatch.setattr(runner, "script_path", lambda s: str(tmp_path / "sleep.py"))
    (tmp_path / "sleep.py").write_text("import time\ntime.sleep(60)\n", encoding="utf-8")
    real_comm = real.communicate

    def boom(self, *a, **k):
        if self is pids[0]:
            raise KeyboardInterrupt
        return real_comm(self, *a, **k)

    monkeypatch.setattr(real, "communicate", boom)
    try:
        with pytest.raises(KeyboardInterrupt):
            runner.run("brief", "sleep.py", [], str(tmp_path))
        assert pids[0].poll() is not None
    finally:
        monkeypatch.setattr(real, "communicate", real_comm)
        if pids[0].poll() is None:
            pids[0].kill()


def test_search_data_reads_gsc_excel(tmp_path):
    import search_data as SD
    from openpyxl import Workbook
    rows = [("ebc cost", "https://x.com/a", 5, 100, 0.05, 7.5), ("ebc age", "https://x.com/b", 2, 40, 0.05, 9.0)]
    head = ["Query", "Page", "Clicks", "Impressions", "CTR", "Position"]
    wb = Workbook()
    wb.active.title = "Queries"
    wb.active.append(head)
    for r in rows:
        wb.active.append(list(r))
    wb.create_sheet("Filters").append(["Filter", "Value"])
    wb.save(tmp_path / "e.xlsx")
    csv_text = ",".join(head) + "\n" + "\n".join(",".join(map(str, r)) for r in rows)
    (tmp_path / "e.csv").write_text(csv_text, encoding="utf-8")
    assert SD.read_csv(str(tmp_path / "e.xlsx"), "gsc") == SD.read_csv(str(tmp_path / "e.csv"), "gsc")
