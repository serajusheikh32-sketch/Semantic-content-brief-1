#!/usr/bin/env python3
"""The SEO audit gate (U-133, koray-audit/references/audit.md): an audit is handed over only when every step A1-A11 is recorded, every
done step names the files it wrote, every SEOmator fail, every robots/sitemap note and every AI access note (A9, U-184)
became a finding (or a SEOmator fail was set aside with a reason), every finding points to one of those files, and the
report names them all.

Run:  python audit_gate.py audit.json
On a pass it writes audit.validated.json (the manifest's hash); a failed run removes it.
"""
import datetime
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ledger  # noqa: E402
import site_audit  # noqa: E402

PRIORITIES = ("P1", "P2", "P3")
# what a done step's files must include (file name ending), so a step cannot be marked done with an unrelated file
STEP_FILES = {"A2": ("-seomator.json",), "A3": (".json",), "A4": (".csv",), "A5": (".json",), "A6": ("-crawlfiles.json",),
              "A7": (".json",), "A8": (".md",),
              # 2026-10-26 (U-184 to U-196): AI access by ai_access.py; brand SERP and AI answers from fetched or supplied results
              "A9": ("-ai-access.json",), "A10": (".json", ".md", ".csv"),
              # 2026-11-09 (U-223): the DevTools check of the key pages writes devtools_signals.py's signals.json
              "A11": ("signals.json",)}
# step → the file ending whose "notes" must each become a finding
NOTE_FILES = {"A6": "-crawlfiles.json", "A9": "-ai-access.json"}


def load(path):
    try:
        return json.load(open(path, encoding="utf-8-sig"))
    except OSError:
        raise SystemExit(f"cannot read {path}")
    except ValueError:
        raise SystemExit(f"{path} is not JSON")


def devtools_problems(m, base, files, findings):
    """G12 (U-223): with A11 done, the signal table is devtools_signals.py's, read with the visual-semantics extractor (v2);
    every page has a screenshot review note in devtools_review, and every signal where the audited page is behind, and every
    problem the table lists, is a finding from that file or set aside in not_actioned."""
    p = []
    for f in files.get("A11", []):
        if not f.lower().endswith("signals.json"):
            continue
        d = load(os.path.join(base, f))
        if d.get("made_by") != "devtools_signals.py":
            p.append(f"{f} was not written by devtools_signals.py"); continue
        if d.get("extract_version") != "devtools-extract-2":
            p.append(f"{f}: extract_version {d.get('extract_version')} (run devtools_extract.js v2 for the visual-semantics read)")
        rv = m.get("devtools_review") or {}
        for pg in d.get("pages") or []:
            if not pg.get("blocked") and len(str(rv.get(pg.get("key")) or "").strip()) < 20:
                p.append(f"{pg.get('key')}: no screenshot review note in devtools_review (20+ characters)")
        src = [x for x in findings if os.path.normpath(str(x.get("source") or "")) == os.path.normpath(f)]
        aside = {str(x.get("rule") or "").strip() for x in m.get("not_actioned") or [] if len(str(x.get("reason") or "")) >= 15}
        named = " ".join(f"{x.get('rule', '')} {x.get('finding', '')}" for x in src)
        behind = [r["signal"] for r in d.get("signals") or [] if r.get("our_status") == "behind"]
        for s in behind:
            if s not in named and s not in aside:
                p.append(f"signal '{s}': the audited page is behind — a finding from {f} (rule or finding names the signal) or not_actioned")
        if d.get("problems") and not src:
            p.append(f"{f}: {len(d['problems'])} problems in the table but no finding from it")
    return p


def problems(m, base):
    p = []
    if m.get("mode") != "audit":
        p.append(f"mode is '{m.get('mode')}', an audit manifest needs \"mode\": \"audit\"")
    if m.get("target") not in ("ours", "competitor"):
        p.append("target must be 'ours' or 'competitor'")
    p += ledger.step_problems({**m, "mode": "audit"})
    steps = {str(s.get("id")): s for s in m.get("steps_done") or []}
    files = {}
    for sid, s in steps.items():
        if not s.get("done"):
            continue
        fs = [str(f) for f in s.get("files") or []]
        if not fs:
            p.append(f"step {sid} is done but names no file it wrote")
        for f in fs:
            if not os.path.exists(os.path.join(base, f)):
                p.append(f"step {sid}: file '{f}' not found")
        need = STEP_FILES.get(sid)
        if need and fs and not any(f.lower().endswith(need) for f in fs):
            p.append(f"step {sid}: none of its files ends in {' / '.join(need)}")
        files[sid] = [f for f in fs if os.path.exists(os.path.join(base, f))]
    all_files = {os.path.normpath(f) for fs in files.values() for f in fs}

    findings = m.get("findings") or []
    if steps.get("A8", {}).get("done") and not findings:
        p.append("A8 is done but the manifest has no findings")
    for i, f in enumerate(findings, 1):
        tag = f"finding {i}"
        if f.get("priority") not in PRIORITIES:
            p.append(f"{tag}: priority must be P1, P2 or P3")
        for k, n in (("finding", 10), ("action", 10), ("area", 3)):
            if len(str(f.get(k) or "").strip()) < n:
                p.append(f"{tag}: '{k}' missing or too short")
        if os.path.normpath(str(f.get("source") or "")) not in all_files:
            p.append(f"{tag}: source '{f.get('source')}' is not a file of a done step")

    # every SEOmator fail is a finding or set aside with a reason
    named = {str(f.get("rule") or "").strip() for f in findings}
    aside = {str(x.get("rule") or "").strip(): str(x.get("reason") or "").strip() for x in m.get("not_actioned") or []}
    for f in files.get("A2", []):
        if not f.lower().endswith("-seomator.json"):
            continue
        s = site_audit.summarize(load(os.path.join(base, f)))
        for x in s["findings"]:
            if x["status"] != "fail" or x["false_alarm"]:
                continue
            if x["rule"] not in named and len(aside.get(x["rule"], "")) < 15:
                p.append(f"SEOmator fail '{x['rule']}' ({x['message'][:80]}) has no finding and no not_actioned reason")
    for x, why in aside.items():
        if len(why) < 15:
            p.append(f"not_actioned '{x}': the reason must say why (15+ characters)")

    # every robots/sitemap note (A6) and every AI access note (A9) is a finding
    for sid, ending in NOTE_FILES.items():
        for f in files.get(sid, []):
            if not f.lower().endswith(ending):
                continue
            notes = load(os.path.join(base, f)).get("notes") or []
            got = sum(1 for x in findings if os.path.normpath(str(x.get("source") or "")) == os.path.normpath(f))
            if got < len(notes):
                p.append(f"{f}: {len(notes)} notes but {got} findings from it — every note becomes a finding")

    # U-138 to U-196: the measurable part of the expert-layer audit rules (G01-G11)
    import expert_checks

    def add(cid, ok, msg):
        if not ok:
            p.append(f"{cid}: {msg}")
    expert_checks.audit_checks(m, base, files, add)
    for x in devtools_problems(m, base, files, findings):  # U-223, step A11 (2026-11-09)
        add("G12", False, x)

    rep = str(m.get("report") or "")
    rp = os.path.join(base, rep)
    if steps.get("A8", {}).get("done"):
        if not rep or not os.path.exists(rp):
            p.append(f"report '{rep}' not found")
        else:
            text = open(rp, encoding="utf-8-sig").read()
            for sid, fs in files.items():
                for f in fs:
                    if sid != "A8" and os.path.basename(f) not in text:
                        p.append(f"the report does not name {os.path.basename(f)} (step {sid})")
    return p


def main(argv):
    if len(argv) != 2 or not argv[1].endswith(".json"):
        print(__doc__); return 2
    path = os.path.abspath(argv[1])
    m = load(path)
    p = problems(m, os.path.dirname(path))
    stamp = os.path.splitext(path)[0] + ".validated.json"
    import layers
    exp = [x for x in p if layers.check_layer(x.split(":")[0]) == "expert"]
    kor = [x for x in p if x not in exp]
    for title, xs in (("AUDIT PASS (steps, files, findings)", kor), (layers.TITLE["expert"], exp)):
        print(f"===== {title} =====")
        for x in xs:
            print("FAIL:", x)
        print(f"-- {len(xs)} problem(s)\n")
    if p:
        if os.path.exists(stamp):
            os.remove(stamp)
        print(f"\n{len(p)} problem(s): the audit is not complete")
        return 1
    json.dump({"manifest": path, "sha256": hashlib.sha256(open(path, "rb").read()).hexdigest(),
               "validated": datetime.datetime.now().isoformat(timespec="seconds")}, open(stamp, "w", encoding="utf-8"), indent=1)
    print(f"audit complete: {len(m.get('findings') or [])} findings, every step recorded; stamp written: {stamp}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
