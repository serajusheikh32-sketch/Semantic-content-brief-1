import json

import pytest

from server.runner import GuardError, check_call, check_order, run


def test_other_path_script_refused():
    with pytest.raises(GuardError, match="map"):
        check_call("brief", "validate_map.py", ["map.json"])


def test_other_path_folder_in_args_refused_windows_style():
    with pytest.raises(GuardError):
        check_call("brief", "research/research_tools.py",
                   ["ngrams", r"C:\x\skills\koray-map\references\research", "o.md"])


def test_workflow_path_must_match():
    check_call("brief", "workflow.py", ["next", "brief", "ledger.json"])
    with pytest.raises(GuardError):
        check_call("brief", "workflow.py", ["step", "audit", "A2"])


def test_escape_refused():
    with pytest.raises(GuardError):
        check_call("brief", "../../evil.py", [])


def test_rule_approve_refused():
    with pytest.raises(GuardError):
        check_call("brief", "rule_lock.py", ["approve"])


def test_shared_script_allowed_on_all_paths():
    for p in ("brief", "map", "audit"):
        check_call(p, "serp_fetch.py", ["--help"])


def test_run_returns_nonzero_without_raising(tmp_path):
    r = run("brief", "workflow.py", ["step", "brief", "no-such-step"], str(tmp_path))
    assert r.exit_code != 0 and (r.stdout + r.stderr)


def _ledger(tmp_path, steps):
    p = tmp_path / "ledger.json"
    p.write_text(json.dumps({"mode": "brief", "steps_done": steps}))
    return str(p)


def test_record_later_phase_refused(tmp_path):
    led = _ledger(tmp_path, [])
    with pytest.raises(GuardError, match="B1"):
        check_order("brief", "research/record_step.py", [led, "3.2", "SERP Analysis", "true", "n"], str(tmp_path))


def test_record_current_phase_allowed(tmp_path):
    led = _ledger(tmp_path, [{"id": "phase:B1", "done": True}])
    check_order("brief", "research/record_step.py", [led, "3.2", "SERP Analysis", "true", "n"], str(tmp_path))
    check_order("brief", "research/record_step.py", [_ledger(tmp_path, []), "1", "Inputs", "true", "n"], str(tmp_path))
