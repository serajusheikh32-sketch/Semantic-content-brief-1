#!/usr/bin/env python3
"""Step and data IDs (U-210, K233; the user's request of 2026-11-02: "har steps par ID lagao, koi bhi data collection ho
toh uska unique ID hona chahiye ... last mein pura ID se ek bhi data miss nahi karoge").

ids.json in the project folder lists, before the work starts:
  steps  ST-01, ST-02 … every required step of the path in phase order, then the Step 7 items, then the article steps
  data   D-01, D-02 …   every file the user supplied or a fetch saved in the project folder (work files are left out)
An ID is never renumbered or removed; a new file gets the next free ID on the next `scan`.

Each ID ends in one of three states:
  done    with evidence: the ledger's step record (brief steps, read from steps_done), or a file that exists, or a 20+
          character note (`done`)
  waived  only on the user's word: `waive … --reason "<the user's words>"` (a step the ledger records as not done counts as
          open until the user waives it)
  open    anything else
A data file is used when the Data Ledger holds it (same sha256 or file name) or brief.json / ledger.json names it; a file
that is not used needs `data <D-ID> --not-used "<reason>"`, which also needs the user's word.

Run:  python ids.py init  <folder> --ledger ledger.json [--path brief]   write ids.json and print the full list
      python ids.py scan  <folder>                                       give new files the next IDs
      python ids.py list  <folder> [--stage brief|final|article]          the list with each state
      python ids.py done  <folder> <ID> "<evidence: file or 20+ characters>"
      python ids.py waive <folder> <ID> --reason "<the user's words>"
      python ids.py data  <folder> <D-ID>[,<D-ID>...] --not-used "<the user's words>"
      python ids.py check <folder> --ledger ledger.json [--stage brief|final|article|all]   exit 1 while an ID is open
"""
import datetime
import fnmatch
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REGISTER = "ids.json"
EVIDENCE_MIN = 20
# Step 7 items and the article steps (stage, title). The brief's own steps come from workflow.PHASES.
FINAL_ITEMS = [
    ("final", "7.1 Rule review: every brief review rule recorded with a quote from this brief's own rows (K99, K145, K236)"),
    ("final", "7.2 Reviewer agent findings, each resolved (K164)"),
    ("final", "7.3 Judges, one round: packets judged, fixes applied, the rest decided by the user (K187)"),
    ("final", "7.4 Gate shown to the user and confirmed"),
    ("final", "7.5 brief-verifier agent answered the six questions from the files"),
    ("final", "7.6 Six final questions confirmed by the user (final_check_confirmed)"),
    ("article", "7.7 Fingerprint and build: Content Brief and Data Ledger .xlsx"),
]
ARTICLE_ITEMS = [
    ("article", "AR-1 Style anchors: 2-3 passages from the user, each with its source and why (writer W57)"),
    ("article", "AR-2 Plan: the writer skill's Plan step from the brief cells"),
    ("article", "AR-3 Write: the writer skill's Write step (cell, anchors, card and facts only)"),
    ("article", "AR-4 Check: draft_check.py check passes D01-D17 (writer W56)"),
    ("article", "AR-5 Reviewers and scorecard: one reviewer per expert, draft_check.py score gate (W55)"),
    ("article", "AR-6 Fix: only flagged sentences changed, fixcheck D13 (W55)"),
    ("article", "AR-7 article_check.py: ARTICLE GATE PASSED (stamp)"),
    ("article", "AR-8 Export .docx from the passed draft"),
]
# work files: written by the skill or by the builder, never data the user or a fetch supplied
WORK = ["*.py", "*.pyc", "brief*.json", "ledger*.json", REGISTER, "judge*.json", "*.validated.json", "*.passed.json",
        "*.before*", "*.bak*", "validate*.txt", "gate.txt", "next-steps.md", "writer-view.txt", "*content-brief*.xlsx",
        "*data-ledger*.xlsx", "brief_review.json", "citation-audit*", "*.list", "~$*", "desktop.ini", "thumbs.db"]
WORK_DIRS = {"__pycache__", "article", "aio-audit", "sections", "koray-handoff", "competitor-read", "cold-read", ".git"}
PROJECT = ["ownership.json", "pages.json", "links.json*", "map.json", "project_facts*.json", "*topical-map*.xlsx"]


def now():
    return datetime.datetime.now().isoformat(timespec="seconds")


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 16), b""):
            h.update(b)
    return h.hexdigest()


def kind_of(rel):
    parts = rel.replace("\\", "/").lower().split("/")
    if any(d in WORK_DIRS or d.startswith("final decision for content brief") for d in parts[:-1]):
        return "work"   # the Final Decision folder is written by final_decision.py / setup_file.py from the ledger
    name = parts[-1]
    if any(fnmatch.fnmatch(name, p) for p in WORK):
        return "work"
    if len(parts) == 1 and any(fnmatch.fnmatch(name, p) for p in PROJECT):
        return "project"
    return "data"


def data_files(folder):
    out = []
    for d, dirs, files in os.walk(folder):
        dirs[:] = sorted(x for x in dirs if x not in WORK_DIRS and not x.startswith(".")
                         and not x.lower().startswith("final decision for content brief"))
        for f in sorted(files):
            rel = os.path.relpath(os.path.join(d, f), folder).replace("\\", "/")
            if kind_of(rel) == "data":
                out.append(rel)
    return out


def find_register(folder):
    if not folder:
        return None
    p = os.path.join(folder, REGISTER)
    if not os.path.exists(p):
        return None
    try:
        reg = json.load(open(p, encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None
    reg["_folder"] = folder
    return reg


def save(reg):
    folder = reg.pop("_folder")
    import safe_json
    safe_json.write(os.path.join(folder, REGISTER), reg)
    reg["_folder"] = folder


def path_steps(path):
    sys.path.insert(0, HERE)
    import workflow as WF
    titles = {s[0]: s[1] for s in WF.sections(path)}
    out = []
    for pid, _t, steps in WF.PHASES.get(path, []):
        for sid in steps:
            out.append({"stage": "brief", "phase": pid, "step": sid, "title": titles.get(sid, "")[:100]})
        out.append({"stage": "brief", "phase": pid, "step": f"phase:{pid}", "title": f"close phase {pid} (workflow.py close)"})
    for stage, title in FINAL_ITEMS + ARTICLE_ITEMS:
        out.append({"stage": stage, "phase": "7" if stage != "article" or title.startswith("7.") else "AR", "step": title.split(" ")[0],
                    "title": title})
    return out


def init(folder, ledger_path, path="brief"):
    if os.path.exists(os.path.join(folder, REGISTER)):
        raise SystemExit(f"{REGISTER} already exists in {folder}: use scan (IDs are never renumbered)")
    steps = [dict(id=f"ST-{i:02d}", status="open", **s) for i, s in enumerate(path_steps(path), 1)]
    reg = {"path": path, "ledger": ledger_path, "created": now(), "steps": steps, "data": [], "_folder": folder}
    scan(reg)
    save(reg)
    return reg


def scan(reg):
    folder = reg["_folder"]
    have = {d["file"] for d in reg["data"]}
    n = max([int(d["id"][2:]) for d in reg["data"]] or [0])
    new = []
    for rel in data_files(folder):
        if rel in have:
            continue
        n += 1
        reg["data"].append({"id": f"D-{n:02d}", "file": rel, "sha256": sha(os.path.join(folder, rel)), "status": "open",
                            "added": now()})
        new.append(f"D-{n:02d}")
    return new


def _ledger(reg, ledger=None):
    if ledger is not None:
        return ledger
    p = os.path.join(reg["_folder"], reg.get("ledger") or "")
    try:
        return json.load(open(p, encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None


def evidence_ok(folder, ev):
    ev = str(ev or "").strip()
    if not ev:
        return False
    if os.path.splitext(ev)[1] and " " not in ev:
        return os.path.exists(ev if os.path.isabs(ev) else os.path.join(folder, ev))
    return len(ev) >= EVIDENCE_MIN


def state(reg, ledger=None):
    """[(entry, state, evidence)] for every step and data ID."""
    folder = reg["_folder"]
    led = _ledger(reg, ledger) or {}
    done = {str(s.get("id")): s for s in led.get("steps_done") or []}
    out = []
    for s in reg["steps"]:
        if s.get("status") == "waived" and str(s.get("by")) == "user":
            out.append((s, "waived", s.get("reason")))
            continue
        if s["stage"] == "brief":
            r = done.get(s["step"])
            if r and r.get("done"):
                out.append((s, "done", str(r.get("note") or r.get("closed_by") or "")[:120]))
            else:
                out.append((s, "open", "recorded as not done: needs the user's waiver" if r else "not recorded"))
            continue
        ok = s.get("status") == "done" and evidence_ok(folder, s.get("evidence"))
        out.append((s, "done" if ok else "open", s.get("evidence") or ""))
    names = " ".join(os.path.basename(str(x.get("file") or "")).lower() for x in led.get("sources") or [])
    shas = {x.get("file_sha256") for x in led.get("sources") or []}
    blob = ""
    for f in ("brief.json", reg.get("ledger") or ""):
        try:
            blob += open(os.path.join(folder, f), encoding="utf-8", errors="replace").read().lower()
        except OSError:
            pass
    for d in reg["data"]:
        if d.get("status") == "not used" and str(d.get("by")) == "user":
            out.append((d, "waived", d.get("reason")))
            continue
        base = os.path.basename(d["file"]).lower()
        if d.get("sha256") in shas or base in names:
            out.append((d, "done", "in the Data Ledger"))
        elif base in blob or d["file"].lower() in blob:
            out.append((d, "done", "named in brief.json / the ledger"))
        else:
            out.append((d, "open", "not in the ledger or the brief"))
    return out


STAGES = {"brief": ("brief",), "final": ("brief", "final"), "article": ("brief", "final", "article"),
          "all": ("brief", "final", "article")}


def reconcile_problems(reg, ledger=None, final=False, stage=None):
    stage = stage or ("final" if final else None)
    p = []
    folder = reg["_folder"]
    have = {d["file"] for d in reg["data"]}
    new = [f for f in data_files(folder) if f not in have]
    if new:
        p.append(f"{len(new)} file(s) have no ID: {', '.join(new[:6])} — `ids.py scan`")
    gone = [d["id"] for d in reg["data"] if not os.path.exists(os.path.join(folder, d["file"]))]
    if gone:
        p.append(f"registered files missing from the folder: {', '.join(gone[:8])}")
    if stage is None:
        return p
    want = STAGES[stage]
    for e, st, ev in state(reg, ledger):
        if st != "open":
            continue
        if "step" in e and e["stage"] in want:
            p.append(f"{e['id']} {e['step']} open ({ev})")
        elif "file" in e and stage in ("final", "article", "all"):
            p.append(f"{e['id']} {e['file']} open ({ev})")
    return p


def show(reg, ledger=None, stage=None):
    rows = state(reg, ledger)
    want = STAGES.get(stage) if stage else None
    for e, st, ev in rows:
        if "step" in e:
            if want and e["stage"] not in want:
                continue
            print(f"{e['id']:6} [{st:6}] {e['phase']:3} {e['step']:9} {e['title'][:70]}" + (f"  — {str(ev)[:60]}" if st != "open" else ""))
    for e, st, ev in rows:
        if "file" in e:
            print(f"{e['id']:6} [{st:6}] {e['file'][:80]}  — {str(ev)[:50]}")
    c = {}
    for _e, st, _v in rows:
        c[st] = c.get(st, 0) + 1
    print(f"\n{len(rows)} IDs: " + ", ".join(f"{v} {k}" for k, v in sorted(c.items())))


def _get(reg, i):
    for e in reg["steps"] + reg["data"]:
        if e["id"] == i:
            return e
    raise SystemExit(f"no ID {i} in {REGISTER}")


def opt(a, k):
    if k in a:
        i = a.index(k)
        v = a[i + 1] if i + 1 < len(a) else ""
        del a[i:i + 2]
        return v
    return None


def main(argv):
    a = argv[1:]
    led_path, stage = opt(a, "--ledger"), opt(a, "--stage")
    reason, not_used, path = opt(a, "--reason"), opt(a, "--not-used"), opt(a, "--path") or "brief"
    if len(a) < 2:
        print(__doc__)
        return 2
    cmd, folder = a[0], a[1]
    if cmd == "init":
        if not led_path:
            raise SystemExit("init needs --ledger <ledger.json>")
        reg = init(folder, led_path, path)
        show(reg)
        return 0
    reg = find_register(folder)
    if reg is None:
        raise SystemExit(f"no {REGISTER} in {folder}: run `ids.py init {folder} --ledger <ledger.json>` first")
    ledger = None
    if led_path:
        ledger = json.load(open(led_path if os.path.isabs(led_path) else os.path.join(folder, led_path), encoding="utf-8-sig"))
    if cmd == "scan":
        new = scan(reg)
        save(reg)
        print(f"{len(new)} new ID(s): {', '.join(new) or 'none'}")
        return 0
    if cmd == "list":
        show(reg, ledger, stage)
        return 0
    if cmd == "done" and len(a) >= 4:
        e = _get(reg, a[2])
        if "step" in e and e["stage"] == "brief":
            raise SystemExit(f"{a[2]} is a brief step: its state comes from the ledger (record_step.py / workflow.py close)")
        if not evidence_ok(folder, a[3]):
            raise SystemExit("evidence must be a file that exists in the project folder or a note of 20+ characters")
        e.update(status="done", evidence=a[3], when=now())
        save(reg)
        print(f"{a[2]} done: {a[3]}")
        return 0
    if cmd == "waive" and len(a) >= 3 and reason:
        if len(reason.strip()) < 15:
            raise SystemExit("the reason is the user's own words, 15+ characters")
        _get(reg, a[2]).update(status="waived", by="user", reason=reason, when=now())
        save(reg)
        print(f"{a[2]} waived by the user: {reason}")
        return 0
    if cmd == "data" and len(a) >= 3 and not_used:
        ids_ = [x.strip() for x in a[2].split(",") if x.strip()]  # ISSUE-71: several D-IDs in one call, all checked before any is saved
        es = [_get(reg, i) for i in ids_]
        if not es or any("file" not in e for e in es) or len(not_used.strip()) < 15:
            raise SystemExit("data takes D-IDs (comma-separated) and the user's reason (15+ characters)")
        for e in es:
            e.update(status="not used", by="user", reason=not_used, when=now())
        save(reg)
        print(f"{', '.join(ids_)} not used (user): {not_used}")
        return 0
    if cmd == "check":
        p = reconcile_problems(reg, ledger, stage=stage or "final")
        for x in p:
            print("OPEN:", x)
        print(f"{len(p)} open" if p else "every ID is done with evidence or waived by the user")
        return 1 if p else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv))
    except (OSError, ValueError) as e:
        sys.exit(f"ERROR: {e}")
