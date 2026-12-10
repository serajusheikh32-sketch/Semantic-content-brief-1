#!/usr/bin/env python3
"""Two separate check passes (2026-10-30, the user's request: "koray ka rules aur expert jo AIO and LLMs k liye unka alag
alag check ho, sath mein nah ho").

  koray   the lecture rules L01-L85 and the user's methodology U-01 to U-137: meaning, structure, coverage, facts
  expert  the AIO / LLM expert layer U-138 to U-207 (Slawski, Barnard, Petrovic, King, engine patterns)

Every script check belongs to exactly one layer, decided from the registry: a check is in the expert layer when every rule
that names it is an expert rule, else in the Koray layer (no check is named by rules of both layers; `check()` proves it).
Checks that no registry rule names (registry and lock checks, intake checks) are Koray-layer housekeeping.

The validators print the Koray pass first and the expert pass after it, each with its own counts. The expert pass is read
only once the Koray pass has 0 errors, because an expert rule applies only inside the Koray rules (U-138); a run that
shows expert errors while Koray errors are open says so. Nothing here changes a rule or a check: it only groups them.

Run:  python layers.py check      prove that no script check is shared by the two layers (exit 1 if one is)
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
EXPERT_FIRST, EXPERT_LAST = 138, 207  # the four experts' rules; later U rules are the user's own methodology again
LAYERS = ("koray", "expert")
TITLE = {"koray": "KORAY PASS (lectures L01-L85 + user rules U-01 to U-137)",
         "expert": "EXPERT PASS: AIO / LLM layer (U-138 to U-207: Slawski, Barnard, Petrovic, King, engines)"}
_CACHE = {}


def rule_layer(rid):
    m = re.match(r"^U-(\d+)$", str(rid))
    return "expert" if m and EXPERT_FIRST <= int(m.group(1)) <= EXPERT_LAST else "koray"


def check_rules(path=None):
    """{check id: set of rule ids that name it} from the registry's enforce field."""
    path = path or os.path.join(HERE, "koray_rules.txt")
    if path not in _CACHE:
        out = {}
        for ln in open(path, encoding="utf-8"):
            m = re.match(r"^([LU][\w-]+) \| [MBT,]+ \| (\S+) \|", ln)
            if m and m.group(2).startswith("auto:"):
                for c in m.group(2)[5:].split(","):
                    out.setdefault(c.strip(), set()).add(m.group(1))
        _CACHE[path] = out
    return _CACHE[path]


def check_layer(cid):
    rules = check_rules().get(str(cid))
    if rules and all(rule_layer(r) == "expert" for r in rules):
        return "expert"
    return "koray"


def split(results, key="id"):
    """{'koray': [...], 'expert': [...]} keeping each pass's order."""
    out = {l: [] for l in LAYERS}
    for r in results:
        out[check_layer(r[key] if isinstance(r, dict) else r)].append(r)
    return out


def print_passes(results, only=None, fail="FAIL", warn="WARN"):
    """Print the validator results as two passes; returns {layer: (errors, warnings)}."""
    counts = {}
    for layer, rs in split(results).items():
        if only and layer != only:
            continue
        print(f"\n===== {TITLE[layer]} =====")
        for r in rs:
            print(f"[{r['status']}] {r['id']}: {r['detail']}")
        e = sum(r["status"] == fail for r in rs)
        w = sum(r["status"] == warn for r in rs)
        counts[layer] = (e, w)
        print(f"-- {layer} pass: {e} error(s), {w} warning(s)")
    if not only and counts.get("koray", (0, 0))[0] and counts.get("expert", (0, 0))[0]:
        print("\nFix the Koray pass first: an expert rule applies only inside the Koray rules (U-138), so expert errors are "
              "read again after the Koray pass is clean.")
    return counts


def check():
    shared = {c: sorted(r) for c, r in check_rules().items()
              if {rule_layer(x) for x in r} == {"koray", "expert"}}
    for c, r in shared.items():
        print(f"SHARED: {c} is named by Koray and expert rules {r}: give each layer its own check")
    n = {l: sum(1 for c in check_rules() if check_layer(c) == l) for l in LAYERS}
    print(f"koray checks {n['koray']}, expert checks {n['expert']}, shared {len(shared)}")
    return shared


if __name__ == "__main__":
    if sys.argv[1:] == ["check"]:
        sys.exit(1 if check() else 0)
    print(__doc__)
    sys.exit(2)
