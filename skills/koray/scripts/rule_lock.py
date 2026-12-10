#!/usr/bin/env python3
"""The one-way rule lock (koray_rules.lock, version 2).

The lock protects: the wording and scope of every rule (lecture rules L01-L85 and user rules U-xx), every rule's script
checks, the rules that are checked by script AND reviewed (PARTIAL_AUTO), and the workflow steps (ledger.REQUIRED_STEPS).
Each of these may grow freely; none may be removed, reworded or weakened unless the user approves it.

Usage:
  python rule_lock.py status            what changed since the baseline (exit 1 when something was weakened)
  python rule_lock.py update            take in additions only (new rules, new checks, new steps); refuses a weakening
  python rule_lock.py approve --reason "<what the user approved, in their words>"
                                        accept every current change, weakening included. Run it ONLY after the user
                                        said yes to the listed changes; the reason and date are kept in the lock history
  python rule_lock.py migrate           one time: turn a version-1 lock into version 2 after checking the old fingerprint
"""
import datetime
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import validate_map as VM  # noqa: E402
import ledger  # noqa: E402

LOCK = os.path.join(HERE, "koray_rules.lock")
RULES = os.path.join(HERE, "koray_rules.txt")


def load():
    return json.load(open(LOCK, encoding="utf-8-sig"))


def save(lock):
    json.dump(lock, open(LOCK, "w", encoding="utf-8"), indent=1, ensure_ascii=False)


def current():
    text = open(RULES, encoding="utf-8").read()
    return text, VM.lock_baseline(text, ledger.REQUIRED_STEPS)


def additions(old, new):
    out = []
    added = sorted(set(new["rules"]) - set(old.get("rules") or {}))
    if added:
        out.append(f"{len(added)} new rules: {', '.join(added[:12])}" + (" …" if len(added) > 12 else ""))
    for rid, r in new["rules"].items():
        more = sorted(set(r["checks"]) - set(((old.get("rules") or {}).get(rid) or {}).get("checks") or []))
        if more and rid in (old.get("rules") or {}):
            out.append(f"{rid} gained script check(s) {more}")
    pa = sorted(set(new["partial_auto"]) - set(old.get("partial_auto") or []))
    if pa:
        out.append(f"PARTIAL_AUTO gained {pa}")
    for mode, steps in new["required_steps"].items():
        more = [s for s in steps if s not in ((old.get("required_steps") or {}).get(mode) or [])]
        if more:
            out.append(f"{mode} workflow gained steps {more}")
    return out


def history(lock, action, reason, changes):
    lock.setdefault("history", []).append({"date": datetime.date.today().isoformat(), "action": action, "reason": reason,
                                           "changes": changes})


def main(argv):
    if len(argv) < 2 or argv[1] not in ("status", "update", "approve", "migrate"):
        print(__doc__); return 2
    cmd = argv[1]
    text, new = current()
    old = load()
    if cmd == "migrate":
        if old.get("version", 1) >= 2:
            print("the lock is already version 2"); return 0
        lines = [l.strip() for l in text.splitlines() if re.match(r"^L\d{2}-\d{2} \|", l.strip())]
        v1 = hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()
        if v1 != old.get("lecture_sha256") or len(lines) != old.get("lecture_lines"):
            print("the lecture lines differ from the version-1 baseline: restore them before migrating"); return 1
        new["note"] = old.get("note", "")
        history(new, "migrate", "lock version 2 (one-way): the user chose option (b) on 2026-10-18; lecture wording unchanged, "
                "enforcement column moved out of the wording fingerprint", [f"version-1 lecture fingerprint {v1[:16]} verified"])
        save(new)
        print(f"migrated: {len(new['rules'])} rules, {len(new['partial_auto'])} PARTIAL_AUTO, steps "
              + ", ".join(f"{k} {len(v)}" for k, v in new['required_steps'].items()))
        return 0
    if old.get("version", 1) < 2:
        print("version-1 lock: run `python rule_lock.py migrate` first"); return 1
    probs = VM.lock_problems(old, text, ledger.REQUIRED_STEPS)
    adds = additions(old, new)
    if cmd == "status":
        for x in probs:
            print("WEAKENED/CHANGED:", x)
        for x in adds:
            print("ADDED (not yet in the lock):", x)
        if not probs and not adds:
            print("the registry matches the lock")
        return 1 if probs else 0
    if cmd == "update":
        if probs:
            print("refused: these are not additions and need the user's approval (rule_lock.py approve --reason ...):")
            for x in probs:
                print("  -", x)
            return 1
        if not adds:
            print("nothing to add"); return 0
        new["note"], new["history"] = old.get("note", ""), old.get("history", [])
        history(new, "update", "additions only", adds)
        save(new)
        print("lock updated with additions:"); [print("  +", x) for x in adds]
        return 0
    reason = argv[argv.index("--reason") + 1].strip() if "--reason" in argv and argv.index("--reason") + 1 < len(argv) else ""
    if len(reason) < 15:
        print("approve needs --reason with the user's approval in words (15+ characters)"); return 2
    new["note"], new["history"] = old.get("note", ""), old.get("history", [])
    history(new, "approve", reason, probs + adds)
    save(new)
    print("lock re-based with the user's approval:"); [print("  *", x) for x in probs + adds]
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv))
    except FileNotFoundError as e:
        sys.exit(f"ERROR: file not found: {e.filename}")
    except json.JSONDecodeError as e:
        sys.exit(f"ERROR: koray_rules.lock is not valid JSON ({e.msg})")
