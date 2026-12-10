#!/usr/bin/env python3
"""Coverage check for the Koray skill: one registry, no lecture left out, no rule pointing at a missing check.

Usage: python check_coverage.py [--rules koray_rules.txt]

Checks (exit 1 on any error):
  C01 registry lines are well-formed, IDs unique, version line present
  C02 every lecture 1–85 has at least one rule
  C03 every rule belongs to the map (M), the brief (B) or the text audit (T)
  C04 every automatic check a rule names exists in the scripts (A → validate_map.py, K → validate_brief.py and
      extraction_checks.py, G → audit_gate.py; expert_checks.py holds the expert-layer A, K and G checks; D → draft_check.py)
  C05 every map rule is either checked by script or on the map's review list; same for the brief
  C06 one-way lock (koray_rules.lock v2): lecture wording unchanged; no rule, wording, script check, PARTIAL_AUTO rule or
      workflow step removed or weakened (rule_lock.py status / update / approve)
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LINE_RE = re.compile(r"^(L\d{2}-\d{2}|U-\d{2,3}) \| ([MBT](?:,[MBT])*) \| (auto:[A-Z0-9w,]+|review) \| (\S.*)$")


PATENT_RE = re.compile(r"\bUS\d{7,11}[AB]\d\b")


def source_problems(rule_ids, ref_dir=None, map_path=None):
    """C07: nothing the skill learned from a source is left without a rule, and no rule is without a source."""
    import json
    ref_dir = ref_dir or os.path.join(os.path.dirname(HERE), "references")
    map_path = map_path or os.path.join(ref_dir, "source_map.json")
    if not os.path.exists(map_path):
        return ["references/source_map.json missing — every source needs its rules traced"]
    sm = json.load(open(map_path, encoding="utf-8-sig"))
    entries = {e["id"]: e for e in sm.get("sources", [])}
    p = []
    for e in entries.values():
        rs = list(e.get("rules") or []) + [r for pt in e.get("points") or [] for r in pt.get("rules") or []]
        bad = [r for r in rs if r not in rule_ids]
        if bad:
            p.append(f"{e['id']} names unknown rules {bad}")
        if not rs and not str(e.get("background") or "").strip() and not e.get("checked_by"):
            p.append(f"{e['id']} has no rules and no background reason")
        for pt in e.get("points") or []:
            if not pt.get("rules"):
                p.append(f"{e['id']}: point '{pt.get('point', '')[:40]}' has no rule")
    patents = set()
    for f in os.listdir(ref_dir):
        if f.endswith(".md"):
            patents |= set(PATENT_RE.findall(open(os.path.join(ref_dir, f), encoding="utf-8").read()))
    p += [f"patent {x} is named in references but not traced in source_map.json" for x in sorted(patents) if f"patent:{x}" not in entries]
    sys.path.insert(0, HERE)
    import why_rank
    import ledger
    p += [f"ranking system '{k}' (why_rank.py) is not traced" for k in why_rank.SYSTEMS if f"ranking:{k}" not in entries]
    p += [f"Custom GPT component '{g}: {c}' (ledger.py) is not traced" for g, comps in ledger.COMPONENTS.items() for c, _ in comps
          if f"gpt:{g}: {c}" not in entries]
    traced = {r for e in entries.values() for r in list(e.get("rules") or []) + [r for pt in e.get("points") or [] for r in pt.get("rules") or []]}
    p += [f"rule {r} has no source in source_map.json" for r in sorted(rule_ids) if r.startswith("U-") and r not in traced]
    return p


def main(argv):
    path = argv[argv.index("--rules") + 1] if "--rules" in argv else os.path.join(HERE, "koray_rules.txt")
    text = open(path, encoding="utf-8").read()
    rules, bad = [], []
    for n, line in enumerate(text.splitlines(), 1):
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        m = LINE_RE.match(s)
        if not m:
            bad.append(f"line {n}: {s[:70]}")
            continue
        rid, scope, enf, txt = m.groups()
        rules.append({"id": rid, "scope": set(scope.split(",")), "auto": enf[5:].split(",") if enf.startswith("auto:") else []})
    errors = []
    ids = [r["id"] for r in rules]
    dup = sorted({i for i in ids if ids.count(i) > 1})
    c01 = bad + ([f"duplicate IDs {dup}"] if dup else []) + ([] if "REGISTRY VERSION:" in text else ["no REGISTRY VERSION line"])
    print(f"[{'FAIL' if c01 else 'PASS'}] C01: {len(rules)} rules" + (": " + "; ".join(c01[:10]) if c01 else ", well-formed, versioned"))
    errors += c01

    lectures = {int(r["id"][1:3]) for r in rules if r["id"].startswith("L")}
    missing = [n for n in range(1, 86) if n not in lectures]
    print(f"[{'FAIL' if missing else 'PASS'}] C02: lectures 1–85 " + (f"missing {missing}" if missing else "all present"))
    errors += missing

    noscope = [r["id"] for r in rules if not r["scope"] & {"M", "B", "T"}]
    print(f"[{'FAIL' if noscope else 'PASS'}] C03: " + (f"rules without scope {noscope}" if noscope else "every rule has a scope"))
    errors += noscope

    # K checks live in validate_brief.py and in the module it runs for the extraction checks (U-135)
    # A, K and G (audit gate) checks of the expert layer live in expert_checks.py (2026-10-27)
    read = lambda *fs: "\n".join(open(os.path.join(HERE, f), encoding="utf-8").read() for f in fs)  # noqa: E731
    code = {"A": read("validate_map.py", "expert_checks.py"),
            "K": read("validate_brief.py", "extraction_checks.py", "expert_checks.py", "process_checks.py"),
            "G": read("audit_gate.py", "expert_checks.py"),
            "D": read("draft_check.py")}  # the draft checks of the Check step (U-199 to U-206, 2026-10-29)
    absent = []
    for r in rules:
        for a in r["auto"]:
            src = code.get(a[0], "")
            direct = f'add("{a}"' in src
            looped = bool(re.search(r'for cid[^\n]*"' + re.escape(a) + '"', src)) or bool(re.search(r'\("' + re.escape(a) + r'",', src))
            if not (direct or looped):  # the id must be passed to add(), not merely appear somewhere in the file
                absent.append(f"{r['id']}→{a}")
    print(f"[{'FAIL' if absent else 'PASS'}] C04: automatic checks " + (f"named but not in the scripts: {absent}" if absent else "all exist in the scripts"))
    errors += absent

    sys.path.insert(0, HERE)
    from validate_map import load_rules, map_review_ids
    from validate_brief import brief_review_ids
    lr = load_rules(path)
    m_auto = sum(1 for r in lr if "M" in r["scope"] and any(a.startswith("A") for a in r["auto"]))
    m_rev = len(map_review_ids(lr))
    m_all = sum(1 for r in lr if "M" in r["scope"])
    b_rev = len(brief_review_ids(lr))
    b_all = sum(1 for r in lr if "B" in r["scope"])
    from validate_map import PARTIAL_AUTO, registry_problems
    m_both = sum(1 for r in lr if "M" in r["scope"] and r["id"] in PARTIAL_AUTO and any(a.startswith("A") for a in r["auto"]))
    ok = m_auto + m_rev - m_both == m_all
    print(f"[{'PASS' if ok else 'FAIL'}] C05: map {m_all} rules = {m_auto} by script + {m_rev} by review; brief {b_all} rules = {b_all - b_rev} by script + {b_rev} by review")
    if not ok:
        errors.append("C05")
    print(f"       {len(PARTIAL_AUTO)} rules are checked by script and also reviewed, because the script covers only part of them: {sorted(PARTIAL_AUTO)}")
    rp = registry_problems(path)
    print(f"[{'FAIL' if rp else 'PASS'}] C06: " + ("; ".join(rp) if rp else "lecture wording unchanged; no rule, check, review-and-script rule or step removed or weakened (koray_rules.lock v2)"))
    errors += rp
    c07 = source_problems(set(ids))
    print(f"[{'FAIL' if c07 else 'PASS'}] C07: " + ("; ".join(c07[:12]) if c07 else
          "every patent, ranking system, Custom GPT component and U rule is traced to a source with its rules (references/source_map.json)"))
    errors += c07
    import source_ledger as SL
    sl_path = os.path.join(os.path.dirname(HERE), "references", "source_ledger.json")
    sl = SL.load(sl_path)
    c08 = SL.problems(sl, path)
    n_par = sum(len(s["paragraphs"]) for s in sl.get("sources", []))
    print(f"[{'FAIL' if c08 else 'PASS'}] C08: " + ("; ".join(c08[:8]) + (f" (+{len(c08) - 8} more)" if len(c08) > 8 else "") if c08 else
          f"{len(sl.get('sources', []))} sources read paragraph by paragraph, {n_par} paragraphs, each carried by a rule or skipped with a reason"))
    errors += c08
    if sl.get("to_read"):
        print(f"[TODO] C08: {len(sl['to_read'])} named sources not read paragraph by paragraph yet (source_ledger.json to_read): "
              + ", ".join(x["id"] for x in sl["to_read"][:6]) + (" …" if len(sl["to_read"]) > 6 else ""))
    t_only = sum(1 for r in lr if r["scope"] == {"T"})
    print(f"\n{len(rules)} rules in total; {t_only} writer-only rules belong to the article audit (not built by this skill)")
    print(f"{len(errors)} problem(s)")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    import json as _json
    try:
        main(sys.argv)
    except FileNotFoundError as _e:
        sys.exit(f"ERROR: file not found: {_e.filename} — check the path")
    except _json.JSONDecodeError as _e:
        sys.exit(f"ERROR: not valid JSON ({_e.msg} at line {_e.lineno}, column {_e.colno}) — fix the file or rebuild it "
                 f"with the script that wrote it")
