"""gap_check (Layer 2 over the existing checkers): one list of what is still missing, unknown or only inferred, each
with its own text and where it sits, so only that is read again and nothing important is missed.

It adds no rule: the rules that decide "missing" are the existing ones (U-15 items in = items out, U-26 every GPT
section, U-210 every step and data ID, K234 every competitor block, U-133 the audit gate). It only reads their files
and puts the open parts in one place, read-only (audit_gate.problems is called, never audit_gate.py, which would
write audit.validated.json).

missing  = must still be read, placed or recorded (the gate fails on it)
unknown  = could not be read or fetched (a missing input, a blocked page, a refused or failed call, an engine off)
inferred = a pattern or an API answer, not something seen on the page or in the app
"""
import glob
import json
import os
import sys

from server import runner

sys.path.insert(0, runner.SCRIPTS)
import ledger as LG  # noqa: E402

TEXT = 300


def _load(p):
    try:
        with open(p, encoding="utf-8-sig") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _cut(s):
    s = " ".join(str(s or "").split())
    return s if len(s) <= TEXT else s[:TEXT] + " …"


def ledger_gaps(led, out):
    for s in led.get("sources") or []:
        for it in s.get("items") or []:
            c = LG.classify(it.get("placed_in"))
            if c in ("OPEN", "PROVISIONAL"):
                out["missing"].append({"kind": "ledger item", "text": _cut(it.get("item")),
                                       "where": f"{s.get('name')} row {it.get('row', '?')}",
                                       "read": s.get("file", ""),
                                       "fix": "place it (row, H3, OTHER, GAP, BORDER, REF) or Drop with a reason"
                                       + (" (OWN is provisional)" if c == "PROVISIONAL" else "")})
    for rf in led.get("raw_files") or []:
        for sec in rf.get("sections") or []:
            if not sec.get("added_as") and not str(sec.get("skip_reason") or "").strip():
                out["missing"].append({"kind": "section not in the ledger",
                                       "text": f"{rf.get('gpt')}: {sec.get('title')} ({sec.get('rows')} rows)",
                                       "where": rf.get("file", ""), "read": sec.get("path", ""),
                                       "fix": "ledger.py add it, or ledger.py skip it with a reason"})
    for p in LG.step_problems(led):
        out["missing"].append({"kind": "step", "text": _cut(p), "where": "steps_done", "read": "",
                               "fix": "record it through run('research/record_step.py', …)"})
    try:
        probs, _ = LG.gate_problems(led)
    except Exception as e:  # a malformed ledger is itself a gap
        probs = [f"the ledger could not be checked: {e}"]
    for p in probs:
        out["missing"].append({"kind": "ledger check", "text": _cut(p), "where": "ledger.json", "read": "", "fix": ""})
    try:
        for p in LG.intake_problems(led):
            out["missing"].append({"kind": "intake", "text": _cut(p), "where": "ledger.json", "read": "", "fix": ""})
    except Exception:
        pass
    for m in led.get("missing_inputs") or []:
        out["unknown"].append({"kind": "missing input", "text": _cut(m.get("input")), "where": "ledger.json",
                               "effect": _cut(m.get("effect"))})


def ids_gaps(reg, out):
    for d in reg.get("data") or []:
        if d.get("status") == "open":
            out["missing"].append({"kind": "data file", "text": d.get("file", ""), "where": f"{d['id']} {d.get('file', '')}",
                                   "read": d.get("file", ""), "fix": "ids.py done / waive / data --not-used"})
    for st in reg.get("steps") or []:
        if st.get("status") == "open":
            out["missing"].append({"kind": "step id", "text": _cut(st.get("title") or st.get("step")),
                                   "where": st.get("id", ""), "read": "", "fix": "ids.py done when the step is done"})


def block_gaps(project, out):
    cr = os.path.join(project, "research-data", "competitor-read")
    for bf in sorted(glob.glob(os.path.join(cr, "*-blocks.json"))):
        domain = os.path.basename(bf)[:-len("-blocks.json")]
        blocks = (_load(bf) or {}).get("blocks") or []
        read = _load(os.path.join(cr, f"{domain}.json")) or {}
        bm = (read.get("competitor_read") or {}).get("block_map") or {}
        for b in blocks:
            if b["id"] not in bm:
                out["missing"].append({"kind": "competitor block", "text": _cut(b.get("text")),
                                       "where": f"{domain} {b['id']}", "read": bf,
                                       "fix": "the competitor-reader adds it to block_map"})


def devtools_gaps(project, out):
    data = _load(os.path.join(project, "research-data", "devtools", "visual-evidence.json")) or {}
    for p in data.get("pages") or []:
        if p.get("status") != "full":
            out["unknown"].append({"kind": "page not fully read", "text": f"{p.get('url')} ({p.get('status')})",
                                   "where": "devtools", "effect": _cut(p.get("reason"))})
        for k, v in (p.get("inferred") or {}).items():
            out["inferred"].append({"kind": "devtools pattern", "text": _cut(f"{k}: {v}"), "where": p.get("page_key", "")})


def llm_gaps(project, out):
    for f in sorted(glob.glob(os.path.join(project, "llm-answers", "*.txt"))):
        head = open(f, encoding="utf-8", errors="replace").read(600)
        if "SURFACE: api" in head:
            out["inferred"].append({"kind": "api answer", "text": os.path.basename(f), "where": "llm-answers",
                                    "note": "an API answer, not what a user sees in the app"})


def evidence_gaps(ev, out):
    try:
        recs = ev._load()["records"]
    except (OSError, ValueError, KeyError):
        return
    for r in recs:
        if r.get("tool") in ("block_check", "gap_check"):
            continue
        if r.get("exit_code") not in (0, None):
            what = (r.get("inputs") or {}).get("script") or r.get("tool")
            out["unknown"].append({"kind": "refused or failed call", "text": f"{what} (exit {r['exit_code']})",
                                   "where": r["id"], "effect": _cut(r.get("note") or "see evidence_view(id, part='stderr')")})
        elif str(r.get("note", "")).startswith(("fallback", "not fetched")):
            out["unknown"].append({"kind": "engine fallback", "text": _cut(r.get("note")), "where": r["id"], "effect": ""})


def audit_gaps(project, audit_file, out):
    sys.path.insert(0, runner.SCRIPTS)
    import audit_gate as AG
    p = audit_file if os.path.isabs(audit_file) else os.path.join(project, audit_file)
    if not os.path.isfile(p):
        out["missing"].append({"kind": "audit gate", "text": f"no {audit_file} yet", "where": audit_file, "read": "", "fix": ""})
        return
    try:
        probs = AG.problems(AG.load(p), os.path.dirname(p))
    except SystemExit as e:
        probs = [f"audit.json could not be read: {e}"]
    for pr in probs:
        out["missing"].append({"kind": "audit gate", "text": _cut(pr), "where": audit_file, "read": "", "fix": ""})


def collect(path, project, ev, ledger_file="ledger.json", audit_file="audit.json"):
    out = {"path": path, "missing": [], "unknown": [], "inferred": []}
    if path in ("brief", "map"):
        led = _load(ledger_file if os.path.isabs(ledger_file) else os.path.join(project, ledger_file))
        if led is None:
            out["missing"].append({"kind": "ledger check", "text": f"no {ledger_file} yet", "where": ledger_file,
                                   "read": "", "fix": "ledger.py init"})
        else:
            ledger_gaps(led, out)
    if path == "brief":
        reg = _load(os.path.join(project, "ids.json"))
        if reg:
            ids_gaps(reg, out)
        block_gaps(project, out)
        devtools_gaps(project, out)
        llm_gaps(project, out)
    if path == "audit":
        audit_gaps(project, audit_file, out)
    evidence_gaps(ev, out)
    return out


def summary(g, limit=40):
    lines = [f"missing: {len(g['missing'])} · unknown: {len(g['unknown'])} · inferred: {len(g['inferred'])}"]
    if g["missing"] and g.get("path") in ("brief", "map"):
        lines.append("before a phase close: clear this phase's own entries (its steps, sections not in the ledger, competitor "
                     "blocks); unplaced items, data IDs and later steps stay until they are due, 0 is needed at the pre-build gate")
    if not g["missing"]:
        lines.append("nothing missing: every item, section, block, step and data file is accounted for")
    by = {}
    for x in g["missing"]:
        by.setdefault(x["kind"], []).append(x)
    shown, each = 0, max(1, limit // max(1, len(by)))  # every kind shows some; a long one does not hide the rest
    for kind, xs in by.items():
        lines.append(f"\n{kind} ({len(xs)}):")
        for x in xs[:each]:
            lines.append(f"  {x['where']}: {x['text']}" + (f"  → read {x['read']}" if x.get("read") else ""))
            shown += 1
    if len(g["missing"]) > shown:
        lines.append(f"… {len(g['missing']) - shown} more in gaps.json")
    if g["unknown"]:
        lines.append(f"\nunknown ({len(g['unknown'])}):")
        lines += [f"  {x['kind']}: {x['text']}" for x in g["unknown"][:15]]
    return "\n".join(lines)
