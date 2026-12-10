"""Runs the existing scripts for the koray MCP server, unchanged, with the same arguments the workflow files name.

Guards (they add no rule; they keep U-134 and U-209 in code):
- the script is a file of scripts/ or scripts/research/ (no escape, no absolute path);
- a script that belongs to one path only is refused on another path (PATH_ONLY);
- no argument names another path's folder;
- workflow.py's path argument must be the session's path;
- rule_lock.py approve is never run by the agent (only the user approves rule changes);
- record_step.py may not record a step of a phase after the first phase not yet closed (workflow.py's own phases).
"""
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field

from .session import PATH_FOLDERS

KORAY = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(KORAY, "scripts")

PATH_ONLY = {
    "brief": {"build_brief.py", "validate_brief.py", "setup_file.py", "final_decision.py", "judges.py",
              "draft_check.py", "section_read.py", "link_check.py", "facts_live.py", "search_data.py",
              "rule_tiers.py", "trace_view.py"},
    "map": {"build_map.py", "validate_map.py"},
    "audit": {"audit_gate.py", "ai_access.py"},
}
WORKFLOW_PATH_CMDS = {"step", "next", "check", "phases", "close", "steps", "cold"}


class GuardError(Exception):
    pass


@dataclass
class RunResult:
    exit_code: int
    stdout: str
    stderr: str
    files_in: list = field(default_factory=list)
    files_out: list = field(default_factory=list)


def _norm(s):
    return str(s).replace("\\", "/").lower()


def script_path(script):
    s = _norm(script)
    if s.startswith("/") or re.match(r"^[a-z]:", s) or ".." in s.split("/") or not s.endswith(".py"):
        raise GuardError(f"'{script}' is not a script of the koray scripts folder")
    full = os.path.join(SCRIPTS, *script.replace("\\", "/").split("/"))
    if not os.path.isfile(full):
        raise GuardError(f"no script '{script}' in the koray scripts folder")
    return full


def check_call(path, script, args):
    script_path(script)
    name = os.path.basename(_norm(script))
    for other, names in PATH_ONLY.items():
        if other != path and name in names:
            raise GuardError(f"{name} belongs to the {other} path; this session is the {path} path (U-134)")
    for a in args:
        na = _norm(a)
        for other, folder in PATH_FOLDERS.items():
            if other != path and re.search(rf"(^|/){folder}(/|$)", na):
                raise GuardError(f"argument '{a}' is in the {other} path's folder; this session reads only the "
                                 f"{path} path (U-134)")
    if name == "workflow.py" and len(args) >= 2 and args[0] in WORKFLOW_PATH_CMDS:
        if args[1] != path and not (args[0] == "check" and args[1] == ""):
            raise GuardError(f"workflow.py {args[0]} {args[1]}: this session is the {path} path (U-134)")
    if name == "workflow.py" and args[:1] == ["check"] and len(args) == 1:
        raise GuardError("workflow.py check without a path checks all three paths; use workflow.py check " + path)
    if name == "rule_lock.py" and "approve" in args:
        raise GuardError("rule_lock.py approve is the user's decision; it is not run by a tool")


_PHASES = {}


def phases(path):
    """[(phase_id, [step ids])] from workflow.py phases <path>, parsed once."""
    if path not in _PHASES:
        out = subprocess.run([sys.executable, os.path.join(SCRIPTS, "workflow.py"), "phases", path],
                             capture_output=True, text=True, encoding="utf-8", errors="replace").stdout
        result, cur = [], None
        for line in out.splitlines():
            m = re.match(r"^(B\d+|M\d+)\s", line)
            if m:
                cur = (m.group(1), [])
                result.append(cur)
            elif cur and line.strip().startswith("steps:"):
                cur[1].extend(x.strip() for x in line.split(":", 1)[1].split(",") if x.strip())
        _PHASES[path] = result
    return _PHASES[path]


def check_order(path, script, args, cwd):
    if _norm(script) != "research/record_step.py" or len(args) < 4 or args[3].lower() != "true":
        return
    if path not in ("brief", "map"):
        return
    led_file = args[0] if os.path.isabs(args[0]) else os.path.join(cwd, args[0])
    if not os.path.isfile(led_file):
        return
    with open(led_file, encoding="utf-8") as f:
        led = json.load(f)
    closed = {str(s.get("id"))[6:] for s in led.get("steps_done") or []
              if str(s.get("id")).startswith("phase:") and s.get("done")}
    order = phases(path)
    first_open = next((i for i, (pid, _) in enumerate(order) if pid not in closed), None)
    if first_open is None:
        return
    step_phase = next((i for i, (_, steps) in enumerate(order) if args[1] in steps), None)
    if step_phase is not None and step_phase > first_open:
        raise GuardError(f"step {args[1]} is in phase {order[step_phase][0]}; phase {order[first_open][0]} is not "
                         f"closed yet (U-209): close it with workflow.py close first")


def _stamp(p):
    try:
        return os.path.getmtime(p), os.path.getsize(p)
    except OSError:
        return None


def _end(p):
    """End the child and its children (a taken port must not outlive a cancelled call)."""
    if p.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True)
    else:
        p.kill()
    try:
        p.wait(timeout=10)
    except subprocess.TimeoutExpired:
        p.kill()


def run(path, script, args, cwd, timeout=900):
    full = script_path(script)
    cands = [a if os.path.isabs(a) else os.path.join(cwd, a) for a in args
             if a and not a.startswith("-") and ("." in os.path.basename(a) or "/" in a or "\\" in a)]
    before = {c: _stamp(c) for c in cands}
    files_in = [c for c in cands if before[c] and os.path.isfile(c)]
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    p = subprocess.Popen([sys.executable, full, *args], cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         text=True, encoding="utf-8", errors="replace", env=env)
    try:
        out, err = p.communicate(timeout=timeout)
        code = p.returncode
    except subprocess.TimeoutExpired:
        _end(p)
        out, err = p.communicate()
        code, err = -9, f"timed out after {timeout} s"
    except BaseException:  # the MCP call was cancelled: never leave the child holding a port
        _end(p)
        raise
    files_out = [c for c in cands if os.path.isfile(c) and _stamp(c) != before[c]]
    return RunResult(code, out, err, files_in, files_out)
