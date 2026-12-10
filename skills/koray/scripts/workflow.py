#!/usr/bin/env python3
"""One path, one step at a time (U-134): the workflow text of the chosen path (map, brief or audit) is read step by step,
each step with the registry rules it names, instead of the whole workflow file and the whole registry at once. Nothing is
left out: `check` proves that every line of each workflow file belongs to exactly one section, that every required step
(ledger.py REQUIRED_STEPS) has its text, and that every rule of the path is shown at a step or at the final rule review.

Run:  python workflow.py steps <map|brief|audit>               the required steps in order, with their titles
      python workflow.py step  <map|brief|audit> <id> [--layer koray|expert]          that step's text and its rules (ids: common, 0, 1, 3.0e, 3.14,
                                                              5, 5.8, 7, A2 …; `steps` lists them)
      python workflow.py next  <map|brief|audit> <ledger.json or audit.json>   the first required step not recorded yet
      python workflow.py check [map|brief|audit]               the proof above, for all three paths or one (exit 1 on a gap)
      python workflow.py phases <map|brief>                    the phases in order, each with its steps and its lock check
      python workflow.py close <map|brief> <ledger.json> <phase> [--brief brief.json | --map map.json]
                               [--ownership f] [--links f] [--facts f]   runs the phase's checks in code; only when they pass
                                                              is `phase:<id>` recorded in steps_done (U-209)

Phases and locks (U-209, 2026-10-30): the steps run in phases, each with its own job, and a phase is closed only by
`close`, which runs that phase's checks in code. `next` never shows a step of a later phase while an earlier phase is
open, and validate_brief.py (K232) / validate_map.py (A51) fail while any phase is not closed in order.

Rules the workflow text does not name by ID are assigned to their working step in step_rules.json, so every rule of a path
is printed at the step where it is applied, never only at the final review (2026-10-30). `next` also waits for a step's
prerequisites (AFTER): brief 3.0c Why They Rank needs the GPT outputs of 3.1 to 3.8 in the ledger first.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REF = os.path.join(os.path.dirname(HERE), "references")
# 2026-11-14 (the user's request): each path keeps its own procedure in its own skill folder, so choosing one path never
# opens the other two.
SKILLS = os.path.dirname(os.path.dirname(HERE))
DOCS = {"map": os.path.join(SKILLS, "koray-map", "references", "map.md"),
        "brief": os.path.join(SKILLS, "koray-brief", "references", "brief.md"),
        "audit": os.path.join(SKILLS, "koray-audit", "references", "audit.md")}
SCOPES = {"map": {"M"}, "brief": {"B", "T"}, "audit": set()}  # audit rules are the ones audit.md names
FINAL = {"map": "10", "brief": "7", "audit": "A8"}  # the step where every review rule of the path is recorded
REF_RE = re.compile(r"\b(L\d{2}(?:-\d{2})?|U-\d{2,3})\b")
STEP_H = re.compile(r"^## (?:Step (\d+)|(A\d+)) —")
STEP_RULES_FILE = os.path.join(HERE, "step_rules.json")
# a step that may only run once these steps are recorded (the text of the step says so)
# steps whose '### n.m' subsections are separate sections and required steps, so no one step is read as one huge block
SPLIT_SUBS = {"brief": ("5",)}
AFTER = {"brief": {"3.0c": ["3.1", "3.2", "3.3", "3.4", "3.5", "3.6", "3.7", "3.8"], "3.0b": ["3.6", "3.7"]}}

# U-209: every step belongs to one phase; each phase has one job and a lock checked in code by `close`.
PHASES = {
    "brief": [
        ("B1", "Inputs (one question at a time)", ["0", "1", "2"]),
        # 2026-11-13 (the user's 12-step order, "isko change mat karna"): each step of the user's list is its own phase or
        # part of one, in exactly that order, and each phase is locked in code until its outputs are in the ledger.
        ("B2", "Step 1. SerpApi, USA: the top 5 ranking competitors, the AI Overview with its cited sources listed, our "
               "Search Console / Bing data, the one page fetch, SERP Analysis with n-grams", ["3.0e", "3.2"]),
        ("B3", "Step 2. AI Overview citations first (aio-analyst agent): every cited source read, every AI Overview "
               "sentence traced to its source, heading, paragraph, format (bullet, table, paragraph) and place (intro under "
               "the H1, top, middle, bottom), then the pattern and the logic, into the AIO decision file; beside it the "
               "citation-analyst agent does the same for ChatGPT, Gemini and Perplexity, with each engine's strategy", ["3.8"]),
        ("B4", "Steps 3 to 6. Competitor read (one competitor-reader agent per competitor, at most 5): the main content word "
               "by word, every block accounted for, the English level, Context & Perspective, Entity & Attributes with "
               "their words, Semantic Triples, the KD terms the competitor uses, and what must be covered",
         ["3.0", "3.4", "3.5"]),
        ("B5", "Steps 7 to 9. Topic research (topic-researcher agent): Entity & Attributes from the keyword compared with the "
               "competitors' (covered, left out = gaps), Frame Semantics from the keyword only, KD Terms from the keyword "
               "merged with the competitors' (every unique term kept, a repeat written once)", ["3.6", "3.3", "3.0a"]),
        ("B6", "Step 10. Visual semantics in DevTools (the 8 parts of step 3.0f), the competitors' pages read deeply",
         ["3.0f"]),
        ("B7", "Steps 11 and 12. Keyword Segregator (intent-wise clusters of the user's keywords), every source loaded, then "
               "the centerpiece decided from every competitor's visual semantics and the top competitors' content",
         ["3.7", "3.1", "3.0b"]),
        ("B8", "Why They Rank: every competitor, every ranking system, from the data of B2 to B7", ["3.0c"]),
        ("B9", "The brief: one build; Koray decides the structure, the expert input sits in the same rows",
         [f"3.{i}" for i in range(9, 23)] + ["4", "5", "3.0d"] + [f"5.{i}" for i in range(1, 16)] + ["6"]),
    ],
    "map": [
        ("M1", "Inputs and setup", ["1", "2"]),
        ("M2", "Data collection", [f"3.{i}" for i in range(1, 9)]),
        ("M3", "Analysis: filters, types, weighting, class, Why They Rank", [f"3.{i}" for i in range(9, 14)]),
        ("M4", "The map: nodes, URLs, titles, links, priority", ["4", "5", "6", "7", "8", "9"]),
    ],
}
LOCKS = {  # what `close` checks in code, besides "every step of the phase is recorded and earlier phases are closed"
    "B1": "ids.json lists every step and data file (ids.py init, U-210); brief path: `00 - Setup and Inputs` is saved "
          "(every input answered, missing or not applicable; read back against the ledger; data rows counted) and the "
          "user confirmed that version (setup_file.py)",
    "B2": "competitors declared (ledger.py expect), at most 5, from the SerpApi organic results (USA); the AI Overview "
          "sentences and cited URLs and every SERP Analysis component in the ledger (or listed as missing with the effect); "
          "K166 our Search Console / Bing queries and the SERP positions in the brief",
    "B3": "AIO Decision: Patterns and LLM Decision: Patterns in the ledger (LLM Decision may be listed in missing_inputs "
          "when no ChatGPT, Gemini or Perplexity answer file was supplied); K142 and K143 AI Overview passages, K230 citation audit of all four "
          "engines, K235 verbatim AI answers",
    "B4": "Context & Perspective, Entity & Attributes and the Must cover list in the ledger for every competitor; K124 "
          "competitor read, K231 one read with the above-the-fold elements, K234 read by agents: every block of the main "
          "content mapped, English level, understanding, intent match, coverage, why it ranks, every research file",
    "B5": "Entity & Attributes from the keyword and merged with the gaps, Frame Semantics and KD Terms (merged) in the ledger",
    "B6": "K238 DevTools check of the ranking pages and ours (step 3.0f), K239 visual semantics read (extractor v2), K244 "
          "screenshot review of every DevTools page with centerpiece, layout, buttons, colors, icons and section boxes",
    "B7": "every GPT component in the ledger (U-26), nothing lost at intake; K134 centerpiece",
    "B8": "every step recorded",
    "B9": "validate_brief.py: the Koray pass with 0 errors, then the expert pass with 0 errors (layers.py)",
    "M1": "every setup answer recorded as a step",
    "M2": "every GPT component in the ledger (U-26) and nothing lost at intake",
    "M3": "A26 Why They Rank",
    "M4": "validate_map.py: the Koray pass with 0 errors, then the expert pass with 0 errors (layers.py)",
}
PHASE_CHECKS = {"B2": ("K166",), "M3": ("A26",), "B3": ("K142", "K143", "K230", "K235"), "B4": ("K124", "K231", "K234"),
                "B6": ("K238", "K239", "K244"), "B7": ("K134",)}
# the ledger sources each brief phase must hold before it closes (2026-11-13): (GPT, per competitor?)
PHASE_SOURCES = {"B3": (("AIO Decision", False), ("LLM Decision", False)),
                 "B4": (("Context & Perspective", True), ("Entity & Attributes", True), ("Competitor Read", True)),
                 "B5": (("Entity & Attributes", False), ("Frame Semantics", False), ("KD Terms", False))}
SKIP_AT_CLOSE = {"K232", "A51"}  # the phase record itself is what close writes


def phase_of(mode, sid):
    for pid, _t, steps in PHASES.get(mode, []):
        if sid in steps:
            return pid
    return None


def closed_phases(led):
    return {str(s.get("id"))[6:]: s for s in led.get("steps_done") or []
            if str(s.get("id")).startswith("phase:") and s.get("done") and s.get("closed_by") == "workflow.py"}


def phase_problems(led):
    """K232 / A51: every phase of the ledger's path is closed by `close`, in phase order."""
    mode = led.get("mode")
    if mode not in PHASES:
        return []
    got, p, last = closed_phases(led), [], ""
    for pid, title, _steps in PHASES[mode]:
        if pid not in got:
            p.append(f"phase {pid} ({title.split(':')[0]}) is not closed — `workflow.py close {mode} <ledger> {pid}` runs its checks")
            continue
        when = str(got[pid].get("closed") or "")
        if when < last:
            p.append(f"phase {pid} was closed before an earlier phase")
        last = max(last, when)
    return p


def step_rules():
    try:
        d = json.load(open(STEP_RULES_FILE, encoding="utf-8-sig"))
    except OSError:
        return {}
    return {m: v for m, v in d.items() if not m.startswith("_")}
ITEM = re.compile(r"^(\d{1,2})([a-f]?)\. \*\*")
SUB = re.compile(r"^### (\d+\.\d+)\b")


def slug(h):
    return re.sub(r"[^a-z0-9]+", "-", h.lower()).strip("-")[:40]


def sections(mode):
    """[(id, title, [lines])] partitioning the workflow file: 'common' before the first step, one section per step, Step 3's
    numbered items as 3.<n> (item 0 is 3.0, 0b is 3.0b), every other '## heading' as its own section by slug."""
    lines = open(DOCS[mode], encoding="utf-8").read().split("\n")
    out, cur, in3, in_split = [], ["common", "before the first step", []], False, False
    for ln in lines:
        m = STEP_H.match(ln)
        if m or (ln.startswith("## ") and not m):
            out.append(tuple(cur))
            sid = m.group(1) or m.group(2) if m else slug(ln[3:])
            cur, in3 = [sid, ln[3:].strip(), [ln]], (m is not None and m.group(1) == "3")
            in_split = m is not None and m.group(1) in SPLIT_SUBS.get(mode, ())
            continue
        sub = SUB.match(ln) if in_split else None
        if sub:  # a split step's '### n.m' subsection is its own section (brief Step 5, 2026-10-30)
            out.append(tuple(cur))
            cur = [sub.group(1), ln[4:].strip(), [ln]]
            continue
        it = ITEM.match(ln) if in3 else None
        if it:
            out.append(tuple(cur))
            cur = [f"3.{it.group(1)}{it.group(2)}", ln.split("**")[1].strip() if "**" in ln else ln, [ln]]
            continue
        cur[2].append(ln)
    out.append(tuple(cur))
    return [s for s in out if s[2]]


def required(mode):
    sys.path.insert(0, HERE)
    from ledger import REQUIRED_STEPS
    return REQUIRED_STEPS[mode]


def load_rules():
    rules = []
    for ln in open(os.path.join(HERE, "koray_rules.txt"), encoding="utf-8"):
        m = re.match(r"^([LU][\w-]+) \| ([MBT,]+) \| (\S+) \| (.*)$", ln.rstrip("\n"))
        if m:
            rules.append({"id": m.group(1), "scope": set(m.group(2).split(",")), "enforce": m.group(3), "text": m.group(4)})
    return rules


def in_path(rule, mode):
    return bool(rule["scope"] & SCOPES[mode])


def rules_for(text, mode, rules, sid=None):
    """The rules a step's text names: an exact ID, or a lecture (L15 = every rule of lecture 15) in the path's scope,
    plus the rules step_rules.json assigns to this step."""
    refs = set(REF_RE.findall(text)) | set(step_rules().get(mode, {}).get(str(sid), []) if sid is not None else [])
    hit = []
    for r in rules:
        lec = r["id"].split("-")[0] if r["id"].startswith("L") else None
        named = r["id"] in refs or (lec and lec in refs)
        if named and (in_path(r, mode) or mode == "audit"):
            hit.append(r)
    return hit


def find(mode, sid):
    secs = sections(mode)
    got = [s for s in secs if s[0] == sid]
    if not got and SUB.match(f"### {sid}"):  # a subsection such as 5.8 inside its step
        parent = sid.split(".")[0]
        for s in secs:
            if s[0] == parent:
                buf, on = [], False
                for ln in s[2]:
                    m = SUB.match(ln)
                    if m:
                        on = m.group(1) == sid
                    if on:
                        buf.append(ln)
                if buf:
                    got.append((sid, buf[0][4:].strip(), buf))
    return got


EXPERT_ID = re.compile(r"\bU-(1(3[89]|[4-9]\d)|20\d)\b")
KORAY_ID = re.compile(r"\b(L\d\d(-\d\d)?|L\d{1,2}|U-(0?\d{1,2}|1[0-2]\d|13[0-7])|K\d{2,3})\b")


def show(mode, sid, rules=None, layer=None):
    """layer: None prints both rule blocks; "koray" or "expert" prints only that block (plugin passes, 2026-10-30)."""
    rules = rules or load_rules()
    layer_arg = layer
    if layer_arg not in (None, "koray", "expert"):
        raise SystemExit("--layer takes koray or expert")
    got = find(mode, sid)
    if not got:
        raise SystemExit(f"no section '{sid}' in {DOCS[mode]} — `workflow.py steps {mode}` lists them")
    for s in got:
        text = "\n".join(s[2]).strip()
        if layer_arg == "koray":  # lines that name only expert rules wait for the expert pass; mixed lines stay
            kept = [ln for ln in text.split("\n") if not (EXPERT_ID.search(ln) and not KORAY_ID.search(ln))]
            held = text.count("\n") + 1 - len(kept)
            print("\n".join(kept))
            if held:
                print(f"\n({held} expert-layer line(s) of this step are held for the expert pass: `workflow.py step {mode} {s[0]} --layer expert`)")
        else:
            print(text)
        rs = rules_for(text, mode, rules, s[0])
        if sid == FINAL[mode] and mode != "audit":
            rs = [r for r in rules if in_path(r, mode)]
            print(f"\n--- rule review: all {len(rs)} {mode} rules are recorded here; "
                  f"`validate_brief.py --review-template` / the map's rule_review lists the review ones")
            continue
        import layers
        only_layer = layer_arg
        for layer, head in (("koray", "Koray rules (lectures L01-L85 + your methodology U-01 to U-137) — apply these first; they decide meaning, structure and order"),
                            ("expert", "AIO / LLM expert rules — a separate pass after the Koray rules, inside their limits (U-138)")):
            if only_layer and layer != only_layer:
                continue
            lr = [r for r in rs if layers.rule_layer(r["id"]) == layer]
            if not lr:
                continue
            review = [r for r in lr if r["enforce"] == "review"]
            auto = [r for r in lr if r["enforce"] != "review"]
            print(f"\n--- {head}: {len(review)} review (read and apply), {len(auto)} checked by script")
            for r in review:
                print(f"{r['id']} | {','.join(sorted(r['scope']))} | review | {r['text']}")
            for r in auto:
                print(f"{r['id']} | {r['enforce']} | {r['text'][:110]}{'…' if len(r['text']) > 110 else ''}")
        pointers = sorted(set(re.findall(r"\bStep (\d+(?:\.\d+)?)", text)) - {sid})
        if pointers:
            print(f"\n--- this step points to: {', '.join('Step ' + x for x in pointers)} — print one with `workflow.py step {mode} <id>` when you need it")


def check(only=None):
    p, rules = [], load_rules()
    by_id = {r["id"]: r for r in rules}
    assigned = step_rules()
    for mode in [only] if only else DOCS:
        secs = sections(mode)
        lines = open(DOCS[mode], encoding="utf-8").read().split("\n")
        n = sum(len(s[2]) for s in secs)
        if n != len(lines):
            p.append(f"{mode}: sections hold {n} lines, {DOCS[mode]} has {len(lines)} — a line belongs to no section")
        ids = [s[0] for s in secs]
        dup = sorted({i for i in ids if ids.count(i) > 1})
        if dup:
            p.append(f"{mode}: section ids used twice: {dup}")
        for sid in required(mode):
            if sid not in ids:
                p.append(f"{mode}: required step {sid} has no section in {DOCS[mode]}")
        if FINAL[mode] not in ids:
            p.append(f"{mode}: the final review step {FINAL[mode]} has no section")
        for sid, rids in assigned.get(mode, {}).items():
            if sid not in ids:
                p.append(f"{mode}: step_rules.json names step {sid}, which has no section")
            for rid in rids:
                if rid not in by_id:
                    p.append(f"{mode}: step_rules.json names {rid}, which is not in koray_rules.txt")
                elif mode != "audit" and not in_path(by_id[rid], mode):
                    p.append(f"{mode}: step_rules.json puts {rid} at step {sid}, outside the path's scope")
        if mode in PHASES:
            flat = [x for _p, _t, st in PHASES[mode] for x in st]
            dup = sorted({x for x in flat if flat.count(x) > 1})
            if dup:
                p.append(f"{mode}: steps in two phases: {dup}")
            lost = [x for x in required(mode) if x not in flat]
            if lost:
                p.append(f"{mode}: required steps in no phase: {lost}")
            extra = [x for x in flat if x not in required(mode)]
            if extra:
                p.append(f"{mode}: phase steps that are not required steps: {extra}")
        for sid, need in AFTER.get(mode, {}).items():
            req = required(mode)
            if sid in req and any(n not in req for n in need):
                p.append(f"{mode}: step {sid} waits for a step that is not required: {need}")
        shown = {r["id"] for s in secs for r in rules_for("\n".join(s[2]), mode, rules, s[0])}
        scope = [r for r in rules if in_path(r, mode)]
        only_final = [r["id"] for r in scope if r["id"] not in shown]
        if only_final and mode != "audit":
            p.append(f"{mode}: {len(only_final)} rules are shown at the final review only, never at the step that applies them: "
                     f"{only_final} — name them in the step's text or assign them in step_rules.json")
        print(f"{mode}: {len(secs)} sections, {len(required(mode))} required steps, {len(scope) if mode != 'audit' else len(shown)} rules; "
              f"{len(shown)} named at a step" + (f", {len(only_final)} shown at the final review only" if mode != "audit" else ""))
    for x in p:
        print("GAP:", x)
    print(f"{len(p)} gap(s)")
    return p


def close_problems(mode, led, pid, files):
    """What stops phase `pid` from closing: steps not recorded, an earlier phase open, or its code checks failing."""
    ids = [x[0] for x in PHASES[mode]]
    if pid not in ids:
        return [f"no phase {pid} on the {mode} path ({', '.join(ids)})"], []
    p, info = [], []
    shut = closed_phases(led)
    for earlier in ids[:ids.index(pid)]:
        if earlier not in shut:
            p.append(f"phase {earlier} is still open: close it first")
    steps = dict((x[0], x[2]) for x in PHASES[mode])[pid]
    done = {str(s.get("id")): s for s in led.get("steps_done") or []}
    for sid in steps:
        st = done.get(sid)
        if not st:
            p.append(f"step {sid} is not recorded")
        elif not st.get("done") and len(str(st.get("note") or "").strip()) < 20:
            p.append(f"step {sid} is recorded as not done without a 20+ character reason")
    sys.path.insert(0, HERE)
    if pid == "B2" and mode == "brief":
        comps = [c for c in led.get("competitors") or [] if str(c).strip().lower() != "none"]
        if "competitors" not in led:
            p.append("competitors not declared: choose them from the SerpApi organic results (-organic.txt), show the "
                     "user the list, then `ledger.py expect <ledger> --competitors a.com,b.com` (or none)")
        elif len(comps) > 5:
            p.append(f"{len(comps)} competitors declared; at most 5 are read in full (U-58, the top 5 USA ranking pages)")
        import ledger as LG
        missing = {str(m.get("input") or "").strip().lower() for m in led.get("missing_inputs", [])}
        for gpt in ("AI Overview", "SERP Analysis"):
            if gpt.lower() in missing:
                continue
            if gpt == "AI Overview":
                if not LG.gpt_sources(led, gpt, "Sentences"):
                    p.append("AI Overview: Sentences not in the ledger: add the serp_fetch -aio.txt (`--kind aio --sentences`), "
                             "or list 'AI Overview' in missing_inputs with its effect (no AI Overview shown for the query)")
                continue
            for comp, kind in LG.COMPONENTS[gpt]:
                if not LG.gpt_sources(led, gpt, comp) and f"{gpt}: {comp}".lower() not in \
                        {str(a.get("component") or "").strip().lower() for a in led.get("absent_components", [])}:
                    p.append(f"{gpt}: {comp} not in the ledger: SERP Analysis runs in B2, before any competitor is read")
    if mode == "brief" and pid in PHASE_SOURCES:
        import ledger as LG
        missing = {str(m.get("input") or "").strip().lower() for m in led.get("missing_inputs", [])}
        absent = {str(a.get("component") or "").strip().lower() for a in led.get("absent_components", [])}
        comps = [c for c in led.get("competitors") or [] if str(c).strip().lower() != "none"]
        for gpt, per in PHASE_SOURCES[pid]:
            if gpt.lower() in missing:
                continue
            for comp, _k in LG.COMPONENTS[gpt]:
                full = f"{gpt}: {comp}"
                if full.lower() in absent:
                    continue
                srcs = LG.gpt_sources(led, gpt, comp)
                if not srcs:
                    p.append(f"{full} not in the ledger: this phase makes it ({LOCKS[pid][:60]} …)")
                elif per:
                    for c in comps:
                        if not any(c.lower() in str(x.get("name") or "").lower() for x in srcs) and \
                                f"{full} — {c}".lower() not in absent:
                            p.append(f"{full}: nothing for competitor {c} — add \"{full} — {c}\" from its agent's file")
    # 2026-11-15: the B1 answers are saved in one checked file the user confirmed; ISSUE-116 (2026-12-06): checked again at
    # every later close, so a changed answer or a stale file is seen before the next phase builds on it
    if mode == "brief" and (pid == "B1" or led.get("b1_file")):
        import setup_file as SF
        p += SF.problems(files.get("ledger_path"), files.get("brief"))
    if pid in ("B1",):
        import ids as IDS  # U-210: every step and data file has its ID before the work starts
        reg = IDS.find_register(os.path.dirname(os.path.abspath(files.get("ledger_path") or "ledger.json")))
        if reg is None:
            p.append("ids.json missing: `ids.py init <project folder> --ledger <ledger>`, then show the user the list (U-210)")
        else:
            p += IDS.reconcile_problems(reg, led)
    if pid in ("B7", "M2"):
        import ledger as LG
        cp, _notes = LG.component_problems(led)
        p += cp + LG.intake_problems(led)
    if mode == "brief" and pid == "B9":  # the brief is built from the Final Decision files: all present, fresh, every item placed
        import final_decision as FD
        p += [f"Final Decision: {x}" for x in FD.problems(files.get("ledger_path"), files.get("brief"), None, final=True)]
        import ledger as LG  # ISSUE-125: an imported file edited after import makes the ledger stale
        fp, fn = LG.file_change_problems(led, files.get("ledger_path"))
        p += fp
        info += fn
    if mode == "brief":  # ISSUE-235: a fresh reader judged this phase's work (B2 to B9)
        import cold_read as CR
        p += CR.problems(led, pid, files.get("ledger_path"), files.get("brief"))
    if pid in PHASE_CHECKS or pid in ("B9", "M4"):
        doc = files.get("brief" if mode == "brief" else "map")
        if not doc:
            p.append(f"phase {pid} runs its checks on the {'brief' if mode == 'brief' else 'map'}: add --{'brief' if mode == 'brief' else 'map'} <file>")
            return p, info
        data = json.load(open(doc, encoding="utf-8-sig"))
        if mode == "brief":
            import validate_brief as VB
            VB.TEXT_DIR = os.path.dirname(os.path.abspath(doc))
            VB.BRIEF_PATH = os.path.abspath(doc)  # K236 must not compare the brief with itself (fix 2026-11-02, user-approved)
            load = lambda k, d: json.load(open(files[k], encoding="utf-8-sig")) if files.get(k) else d  # noqa: E731
            res = VB.run_checks(data, load("ownership", {}), load("facts", []), load("links", None), led, VB.load_rules(), False)
        else:
            import validate_map as VM
            res = VM.run_checks(data, VM.load_rules(), led)
        res = [r for r in res if r["id"] not in SKIP_AT_CLOSE]
        if pid in PHASE_CHECKS:
            want = set(PHASE_CHECKS[pid])
            got = [r for r in res if r["id"] in want]
            p += [f"{r['id']}: {r['detail']}" for r in got if r["status"] == "FAIL"]
            # ISSUE-28: say why a check did not run (most run only for a page type, role or mode the setup names)
            pg = data.get("page") or {}
            miss = ([f"page.{k}" for k in ("page_type", "role") if not pg.get(k)] + ([] if data.get("mode") else ["mode"])
                    if mode == "brief" else [])
            why = (f" — its condition reads {', '.join(miss)}, missing in this file: set them from the confirmed setup" if miss else
                   " — its condition does not hold for this file (see the check in validate_brief / expert_checks)")
            p += [f"{c}: did not run on this file{why}" for c in want - {r["id"] for r in got}]
            info.append(", ".join(f"{r['id']} {r['status']}" for r in got))
        else:
            import layers
            parts = layers.split(res)
            kor = [r for r in parts["koray"] if r["status"] == "FAIL"]
            exp = [r for r in parts["expert"] if r["status"] == "FAIL"]
            if kor:
                p += [f"Koray pass: {r['id']}: {r['detail'][:200]}" for r in kor]
                p.append("the expert pass is checked once the Koray pass has 0 errors")
            else:
                p += [f"expert pass: {r['id']}: {r['detail'][:200]}" for r in exp]
            info.append(f"Koray pass {len(kor)} errors, expert pass {len(exp)} errors")
    return p, info


def close(mode, ledger_path, pid, rest):
    files = {}
    for k in ("brief", "map", "ownership", "links", "facts"):
        if f"--{k}" in rest:
            files[k] = rest[rest.index(f"--{k}") + 1]
    try:
        led = json.load(open(ledger_path, encoding="utf-8-sig"))
    except (OSError, ValueError):
        raise SystemExit(f"cannot read {ledger_path} as JSON")
    if led.get("mode") != mode:
        raise SystemExit(f"{ledger_path} is a {led.get('mode')} ledger, not {mode}")
    files["ledger_path"] = ledger_path
    p, info = close_problems(mode, led, pid, files)
    title = dict((x[0], x[1]) for x in PHASES[mode]).get(pid, "")
    if p:
        print(f"phase {pid} stays locked ({len(p)} problem(s)):")
        for x in p:
            print("  -", x)
        return 1
    import datetime
    led["steps_done"] = [s for s in led.get("steps_done") or [] if str(s.get("id")) != f"phase:{pid}"] + [{
        "id": f"phase:{pid}", "step": title, "done": True, "closed_by": "workflow.py",
        "closed": datetime.datetime.now().isoformat(timespec="seconds"),
        "note": "closed by workflow.py close: every step recorded" + (f"; {'; '.join(i for i in info if i)}" if any(info) else "")}]
    import safe_json
    safe_json.write(ledger_path, led)
    print(f"phase {pid} closed: {title}" + (f" ({'; '.join(i for i in info if i)})" if any(info) else ""))
    if mode == "brief" and pid != "B1":  # 2026-11-13: each step's file is written into the Final Decision folder right then
        import final_decision as FD
        FD.build(ledger_path, files.get("brief"), None, pid)
    return 0


def main(argv):
    a = argv[1:]
    lay = None
    if "--layer" in a:
        i = a.index("--layer")
        lay = a[i + 1] if i + 1 < len(a) else ""
        a = a[:i] + a[i + 2:]
        if a[:1] not in (["step"], ["next"]):
            print("--layer works with step and next only"); return 2
    if a == ["check"] or (len(a) == 2 and a[0] == "check" and a[1] in DOCS):
        return 1 if check(a[1] if len(a) == 2 else None) else 0
    if len(a) == 2 and a[0] == "phases" and a[1] in PHASES:
        titles = {s[0]: s[1] for s in sections(a[1])}
        for pid, title, steps in PHASES[a[1]]:
            print(f"{pid}  {title}\n    steps: {', '.join(steps)}\n    lock:  every step recorded; {LOCKS[pid]}")
        print(f"then step {FINAL[a[1]]}: {titles.get(FINAL[a[1]], '')}")
        return 0
    if len(a) >= 4 and a[:2] == ["cold", "brief"]:
        import cold_read as CR
        led = json.load(open(a[2], encoding="utf-8-sig"))
        return CR.show(led, a[3], a[2], a[a.index("--brief") + 1] if "--brief" in a else None)
    if len(a) >= 4 and a[0] == "close" and a[1] in PHASES:
        return close(a[1], a[2], a[3], a[4:])
    if len(a) < 2 or a[0] not in ("steps", "step", "next") or a[1] not in DOCS:
        print(__doc__); return 2
    mode = a[1]
    if a[0] == "steps" and len(a) == 2:
        titles = {s[0]: s[1] for s in sections(mode)}
        if mode in PHASES:  # the order the steps really run in (U-209)
            for pid, title, steps in PHASES[mode]:
                print(f"{pid} — {title}")
                for sid in steps:
                    print(f"  {sid:6} {titles.get(sid, '(no section!)')[:100]}")
            print(f"  {FINAL[mode]:6} {titles.get(FINAL[mode], '')[:100]}  (final review and build)")
            return 0
        for sid in required(mode):
            print(f"  {sid:6} {titles.get(sid, '(no section!)')[:100]}")
        print(f"  {FINAL[mode]:6} {titles.get(FINAL[mode], '')[:100]}  (final review and build)" if FINAL[mode] not in required(mode) else "")
        return 0
    if a[0] == "step" and len(a) == 3:
        show(mode, a[2], layer=lay)
        return 0
    if a[0] == "next" and len(a) == 3:
        try:
            led = json.load(open(a[2], encoding="utf-8-sig"))
        except (OSError, ValueError):
            raise SystemExit(f"cannot read {a[2]} as JSON")
        have = {str(s.get("id")) for s in led.get("steps_done") or []}
        if mode in PHASES:
            shut = closed_phases(led)
            for pid, title, steps in PHASES[mode]:
                if pid in shut:
                    continue
                left = [s for s in steps if s not in have]
                if not left:
                    print(f"every step of phase {pid} ({title}) is recorded; it is locked until its checks pass:\n"
                          f"  python workflow.py close {mode} {a[2]} {pid} --{'brief brief.json' if mode == 'brief' else 'map map.json'}\n"
                          f"  checks: {LOCKS[pid]}")
                    return 0
                print(f"phase {pid}: {title}  ({len(left)} of {len(steps)} steps left; later phases stay locked)")
                ready = [s for s in left if all(n in have for n in AFTER.get(mode, {}).get(s, []))] or left
                print(f"next step: {ready[0]} ({', '.join(left)})\n")
                show(mode, ready[0], layer=lay)
                return 0
            print(f"every {mode} phase is closed; next: step {FINAL[mode]} (review, gate, build)")
            show(mode, FINAL[mode], layer=lay)
            return 0
        todo = [s for s in required(mode) if s not in have]
        ready = [s for s in todo if all(n in have for n in AFTER.get(mode, {}).get(s, []))]
        if todo and ready and ready[0] != todo[0]:
            print(f"step {todo[0]} waits for {', '.join(n for n in AFTER[mode][todo[0]] if n not in have)} (its text needs them first)")
            todo = ready + [s for s in todo if s not in ready]
        if not todo:
            print(f"every required {mode} step is recorded; next: step {FINAL[mode]} (review, gate, build)")
            show(mode, FINAL[mode], layer=lay)
            return 0
        print(f"next step: {todo[0]} ({len(todo)} not recorded yet: {', '.join(todo)})\n")
        show(mode, todo[0], layer=lay)
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
