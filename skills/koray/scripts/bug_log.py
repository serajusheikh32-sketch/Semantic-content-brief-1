#!/usr/bin/env python3
"""The tool's own bug notes: one list for every brief, map, audit and article, on this computer only.

A crash is noted by itself (the koray MCP server's run, and watch() in the writer scripts). A wrong result that did not crash
(a check that flags correct text, a check that passes wrong text, a check that contradicts a rule) is noted with `add` or the
MCP tool note_bug. The same bug is one entry with a count. A bug is closed only with the name of the test that now catches it;
when it happens again it opens again. A failed check on the brief is not a bug of the tool and is not noted here.

Run:  python bug_log.py list [--all]
      python bug_log.py add <script or check> "<what went wrong>" "<expected>" "<got>"
      python bug_log.py close <BUG id> <test name>
The file is ~/.koray/bugs.json (or KORAY_BUGS).
"""
import datetime
import hashlib
import json
import os
import re
import sys
import tempfile
import traceback


def path():
    return os.environ.get("KORAY_BUGS") or os.path.join(os.path.expanduser("~"), ".koray", "bugs.json")


def load():
    try:
        with open(path(), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


def _save(bugs):
    p = os.path.abspath(path())
    os.makedirs(os.path.dirname(p), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(p), prefix=".tmp-", suffix=".json")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(bugs, f, indent=1, ensure_ascii=False)
    os.replace(tmp, p)


def note(script, error, expected="", got="", project="", kind="logic", key=""):
    """Add the bug or count it again. Returns its entry."""
    bid = "BUG-" + hashlib.sha1(json.dumps([script, key or error]).encode("utf-8")).hexdigest()[:6]
    now = datetime.datetime.now().isoformat(timespec="seconds")
    bugs = load()
    b = next((x for x in bugs if x["id"] == bid), None)
    if b is None:
        b = {"id": bid, "kind": kind, "script": script, "error": str(error)[:300], "expected": str(expected)[:300],
             "got": str(got)[:300], "project": str(project), "count": 0, "first": now}
        bugs.append(b)
    b.update(count=b["count"] + 1, last=now, status="open")
    _save(bugs)
    return b


def note_crash(script, stderr, project=""):
    """Note a traceback. The key is the place and the error type, so another page's values do not make a second entry."""
    lines = [x for x in str(stderr).strip().splitlines() if x.strip()]
    last = lines[-1].strip() if lines else "no error text"
    places = re.findall(r'File "([^"]+)", line (\d+)', str(stderr))
    place = os.path.basename(places[-1][0].replace("\\", "/")) + ":" + places[-1][1] if places else ""
    etype = last.split(":")[0]
    return note(script, f"{place} {last}".strip(), project=project, kind="crash", key=f"{place} {etype}")


def close(bid, test):
    if not str(test or "").strip():
        raise ValueError("name the test that catches this bug now")
    bugs = load()
    b = next((x for x in bugs if x["id"] == bid), None)
    if b is None:
        raise ValueError(f"no bug {bid}")
    b.update(status="fixed", test=str(test).strip())
    _save(bugs)
    return b


def watch(script):
    """Note an unexpected crash of this script; the traceback is shown as always."""
    def hook(et, ev, tb):
        try:
            note_crash(script, "".join(traceback.format_exception(et, ev, tb)), os.getcwd())
        except Exception:  # the note never hides the real error
            pass
        sys.__excepthook__(et, ev, tb)
    sys.excepthook = hook


def main(a):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if len(a) >= 2 and a[1] == "list":
        bugs = [b for b in load() if "--all" in a or b["status"] == "open"]
        for b in sorted(bugs, key=lambda x: -x["count"]):
            print(f"{b['id']} [{b['status']}, {b['kind']}] {b['script']} x{b['count']}, last {b['last'][:10]}: {b['error']}"
                  + (f" | expected: {b['expected']} | got: {b['got']}" if b["expected"] else ""))
        print(f"{len(bugs)} bug(s) in {path()}")
        return 0
    if len(a) == 6 and a[1] == "add":
        b = note(a[2], a[3], a[4], a[5], os.getcwd())
        print(f"{b['id']} noted (x{b['count']})")
        return 0
    if len(a) == 4 and a[1] == "close":
        try:
            print(f"{close(a[2], a[3])['id']} closed")
            return 0
        except ValueError as e:
            print(f"ERROR: {e}")
            return 1
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
