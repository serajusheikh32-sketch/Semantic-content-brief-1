import asyncio
import json
import os
import subprocess
import sys

import pytest

from server import koray_server as K
from server.evidence import Evidence


@pytest.fixture(autouse=True)
def fresh():
    K.STATE.clear()
    yield
    K.STATE.clear()


def _eid(out):
    return out.rsplit("evidence: ", 1)[1].strip()


def test_start_path_is_evidence(tmp_path):
    assert _eid(K.start_path("brief", str(tmp_path))) == "E-0001"


def test_run_before_start_refused():
    assert "start_path first" in K.run("workflow.py", ["steps", "brief"])


def test_run_records_evidence(tmp_path):
    K.start_path("brief", str(tmp_path))
    out = K.run("workflow.py", ["steps", "brief"])
    assert Evidence(str(tmp_path)).get(_eid(out))["tool"] == "run"


def test_refusal_is_evidence(tmp_path):
    K.start_path("brief", str(tmp_path))
    out = K.run("validate_map.py", ["m.json"])
    assert out.startswith("REFUSED")
    assert Evidence(str(tmp_path)).get(_eid(out))["exit_code"] == -1


def test_nonzero_exit_returned(tmp_path):
    K.start_path("brief", str(tmp_path))
    out = K.run("workflow.py", ["step", "brief", "no-such-step"])
    rec = Evidence(str(tmp_path)).get(_eid(out))
    assert rec["exit_code"] != 0 and "exit" in out


def test_server_lists_tools():
    names = {t.name for t in asyncio.run(K.mcp.list_tools())}
    assert {"start_path", "status", "run", "evidence_view"} <= names


def test_stdio_handshake():
    msg = {"jsonrpc": "2.0", "id": 1, "method": "initialize",
           "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                      "clientInfo": {"name": "t", "version": "1"}}}
    p = subprocess.run([sys.executable, os.path.join(os.path.dirname(K.__file__), "koray_server.py")],
                       input=json.dumps(msg) + "\n", capture_output=True, text=True, timeout=30)
    first = json.loads(p.stdout.splitlines()[0])
    assert first["id"] == 1 and first["result"]["serverInfo"]["name"] == "koray"
