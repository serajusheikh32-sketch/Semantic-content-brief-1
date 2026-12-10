#!/usr/bin/env python3
"""Data Ledger for the Koray skill — nothing the user supplies may be lost (U-13, U-14, U-15, U-22).

Every data source (Autosuggest, PAA, Related Searches, GSC, AI Overview / fan-out, each Custom GPT output,
competitor headings, sitemap/crawl, the user's own data pool) is read from a FILE by this script, row by row.
Each item then gets the three filters, a type, and a placement. The gate refuses to pass while anything is open.

Custom GPT outputs and the AI Overview are never read "by eye": `split` cuts the raw file into its sections,
counts every line, and the gate refuses to pass until every section is in the ledger or skipped with a reason
(U-26, U-27). Each GPT has named components (COMPONENTS below) and each component is its own source, named
"<GPT>: <Component>" (add " — competitor.com" for per-competitor outputs).

Usage:
  python ledger.py read  FILE [--sheet NAME]
  python ledger.py split ledger.json FILE --gpt "SERP Analysis" --out DIR [--tag competitor.com] [--heading-regex RE]
  python ledger.py skip  ledger.json --section PATH[#SHEET] --reason "why this section holds no data"
  python ledger.py components
  python ledger.py place ledger.json brief.json out.csv   (a row for each open item, never a default row; check it, then set)
  python ledger.py set ledger.json decisions.csv          (source,item,field,value[,file_row]: file_row picks one of several same-text items; placements, answers, filters, drift …)
  python ledger.py missing ledger.json "<input>" "<what its absence limits>"
  python ledger.py expect ledger.json --competitors a.com,b.com   (the competitors every per-competitor GPT must cover; "none" if there are none)
  python ledger.py steps  ledger.json                             (the workflow step ids steps_done must hold)
  python ledger.py init  ledger.json --site DOMAIN --mode map|brief [--page /url/]
  python ledger.py add   ledger.json --name "Autosuggest" --kind query --file data.csv --col "Keyword"
                         [--meta "Volume,Clicks"] [--sheet NAME] [--group-col "Cluster"] [--keep-duplicates]
                         [--sentences]   (AI Overview text: one item per sentence)
                         [--type-col "Type"]   (attributes: the Root/Rare/Unique label the GPT gave → supplied_type;
                                                `type` stays yours to decide from the entity class, and a
                                                different final type needs `type_reason`)
  python ledger.py remove ledger.json --name "<source>" --reason "why"   (only a source with NO item placed; kept in removed_sources)
  python ledger.py relevance ledger.json --keyword "main keyword" [--entity "central entity"] [--also "kids,seniors,..."]
                         (U-92: per source, the share of items that name the topic — keyword words minus the entity's,
                          plus the topic's synonyms in --also; a query source of 10+ items under 20% is flagged as
                          probably off-topic — ask the user before using it)
  python ledger.py aio-import ledger.json --name "<AI Overview source>" aio.json
                         (U-108: copies aio_audit.py's per-sentence fields — cited_urls, match_type, source_format,
                          source_position, numbers_not_in_source, drift_hint — onto the items, by sentence text;
                          also citation_audit.py's JSON for an "AI answer (<engine>, <date>)" source: that engine's
                          lines only, an item holding several lines takes the strongest match)
  python ledger.py report ledger.json [--source NAME]
  python ledger.py gate  ledger.json [--rows N] [--nodes map.json]
  python ledger.py build ledger.json out.xlsx

Kinds: query, attribute (need Prominence / Popularity / Relevance; attribute also needs Root/Rare/Unique)
       heading, fact, finding, page (need a placement only)
       ngram, relationship, intent, ontology, frame, context, perspective, addition, eav (GPT components:
         placement; REF / SETUP needs a reason saying what it sets)
       aio (AI Overview sentence: needs `eav` = "entity | attribute | value" (several separated by ";") and
         `corroboration` = which cited source states the same value, "none found" or "CONFLICT: …")

placed_in values
  map mode  : <node id> | H3:<topic> | BORDER (outside the topical border) | SETUP | Drop
  brief mode: <row number> | OTHER:<owner url> | GAP (no owner page in the map — new node needed) | REF | Drop
              PAGE (n-grams only: a page-wide term, listed in the brief's pagewide_terms)
  OWN       : provisional "this page / a node, exact row or id not known yet" — allowed while data arrives,
              refused by the gate.
Drop, BORDER and GAP always need a reason.
In a brief, REF is refused for ngram, perspective (C&P angles), addition and aio items: they go to a row, PAGE (n-grams only),
OTHER:<owner url> or Drop with a reason (ISSUE-53). A competitor Context & Perspective item sent to REF / OTHER / GAP / Drop
carries its own reason that names the item; one reason repeated over many items fails the gate (ISSUE-153).
"""
import csv
import datetime
import json
import os
import re
import sys

FILTERS = ("prominence", "popularity", "relevance")
TYPES = ("Root", "Rare", "Unique")
FILTER_KINDS = ("query", "attribute")
GPT_KINDS = ("ngram", "relationship", "intent", "ontology", "frame", "context", "perspective", "addition", "eav", "aio")
KINDS = ("query", "attribute", "heading", "fact", "finding", "page") + GPT_KINDS
YES_NO = ("yes", "no")
# In a brief these must be used in a row (or sent to their owner / dropped with a reason) — never parked as REF.
NO_REF_IN_BRIEF = ("ngram", "perspective", "addition", "aio")
SEGREGATOR_LABELS = ("intent", "context", "perspective")
TYPES_L = ("root", "rare", "unique")
CORROBORATION = ("confirmed:", "none found", "conflict:")
# GPTs the user runs once per competitor: every expected competitor needs every component (U-26).
PER_COMPETITOR = {"brief": ("Context & Perspective", "Entity & Attributes", "Competitor Read"), "map": ("Context & Perspective",)}
# 2026-11-13 (the user's request): KD Terms is mandatory on the brief path, and each competitor-reader agent's "Must cover"
# decision list is its own source per competitor, so the gate refuses while any of them is unplaced. The map path has no
# competitor-reader agent and keeps KD Terms optional.
# 2026-11-13 (second order of the day): the citation-analyst's pattern and logic of what the AI Overview cited is the
# "AIO Decision" source, also brief-only.
BRIEF_ONLY_GPTS = ("KD Terms", "Competitor Read", "AIO Decision", "LLM Decision")
# Every workflow step must be recorded in steps_done by id (done true, or done false with a note saying why it does not apply).
# The last step of each workflow (review, gate, build) is the gate itself and is not listed.
EMPTY_NOTES = {"not needed", "n/a", "na", "none", "not applicable", "skip", "skipped", "no", "-", "later"}
# Kinds whose item, once placed in a row, must name the step of that row that carries it (U-42). Queries are covered by their heading
# and the three filters, n-grams by K110, AI Overview sentences by K111, competitor headings and intents by coverage of the section.
ANSWER_KINDS = {"attribute", "addition", "perspective", "context", "frame", "eav", "relationship", "fact", "finding"}
# 3.0 competitor read with the language read (U-58, U-84), 3.0b centerpiece research (U-67), 3.0c why they rank (U-83);
# map 3.13 why they rank (U-83); brief 3.0d section-level read (U-88)
REQUIRED_STEPS = {"brief": ["0", "1", "2", "3.0", "3.0a", "3.0b", "3.0c", "3.0d", "3.0e", "3.0f"] + [f"3.{i}" for i in range(1, 23)] + ["4", "5"] + [f"5.{i}" for i in range(1, 16)] + ["6"],
                  "map": ["1", "2"] + [f"3.{i}" for i in range(1, 14)] + ["4", "5", "6", "7", "8", "9"],
                  # SEO audit path (koray-audit/references/audit.md, U-133): its manifest audit.json is checked by audit_gate.py
                  # A9 (AI access) and A10 (brand SERP and AI answers) were added on 2026-10-26 (U-184 to U-196) and run before
                  # the report step A8, which keeps its id because the lock never removes a step
                  # A11 (DevTools check of the key pages, U-223) was added on 2026-11-09, also before A8
                  "audit": [f"A{i}" for i in range(1, 8)] + ["A9", "A10", "A11", "A8"]}
UPLOADS_DIR = os.environ.get("KORAY_UPLOADS", "/mnt/user-data/uploads")
AUTO_IGNORED_EXT = (".json", ".png", ".jpg", ".jpeg", ".gif", ".webp")

# Every Custom GPT output and the AI Overview is mandatory on BOTH paths (U-26). Each component is its own
# ledger source named "<GPT>: <Component>". (component, kind)
COMPONENTS = {
    "SERP Analysis": [("N-grams", "ngram"), ("Entity relationships", "relationship"), ("Intent", "intent"),
                      ("Attributes", "attribute"), ("Ontology", "ontology")],
    "Frame Semantics": [("Frame elements", "frame"), ("Contexts", "context")],
    "Context & Perspective": [("Headings", "heading"), ("Contexts", "context"), ("Angles", "perspective"),
                              ("Intents covered", "intent"), ("Additions", "addition")],
    "Semantic Triples": [("EAV", "eav")],
    "Entity & Attributes": [("Attributes", "attribute")],
    "Keyword Segregator": [("Queries", "query")],
    "AI Overview": [("Sentences", "aio"), ("Fan-out queries", "query"), ("Cited URLs", "page")],
    "KD Terms": [("Terms", "ngram")],
    "Competitor Read": [("Must cover", "addition")],
    "AIO Decision": [("Patterns", "finding")],
    "LLM Decision": [("Patterns", "finding")],  # the citation-analyst: ChatGPT, Gemini, Perplexity (2026-11-13)
}
SHORT = {"SERP Analysis": "SERP", "Frame Semantics": "Frame", "Context & Perspective": "C&P", "Semantic Triples": "Triples",
         "Entity & Attributes": "E&A", "Keyword Segregator": "Segregator", "AI Overview": "AIO",
         "KD Terms": "KD", "Competitor Read": "Read", "AIO Decision": "AIOD", "LLM Decision": "LLMD"}


def norm(s):
    return re.sub(r"\s+", " ", str(s if s is not None else "")).strip()


# ---------------------------------------------------------------- reading files
READ_INFO = {}  # facts about the last file read: physical rows, empty rows, renamed headers, extra cells, formula cells


def read_table(path, sheet=None):
    """Return (headers, rows). Every row is a dict that also carries "__row__", its physical row number in the file.
    Nothing is dropped silently: fully empty rows are counted, repeated header names are numbered, cells beyond the
    header get their own "extra col N" header, and a formula cell without a stored result keeps its formula text."""
    ext = os.path.splitext(path)[1].lower()
    info = {"empty_rows": 0, "renamed_headers": [], "extra_cols": 0, "formula_cells": 0}
    virtual_header, points = False, {}
    if ext in (".xlsx", ".xlsm"):
        from openpyxl import load_workbook
        wb = load_workbook(path, read_only=True, data_only=True)
        ws = wb[sheet] if sheet else wb[wb.sheetnames[0]]
        cells = [list(r) for r in ws.iter_rows(values_only=True)]
        raw = [[norm(c) for c in r] for r in cells]
        for i, r in enumerate(cells):  # a cell that holds several points separated by a blank line (U-44)
            for j, c in enumerate(r):
                pts = [norm(x) for x in re.split(r"\n\s*\n", c) if norm(x)] if isinstance(c, str) else []
                if len(pts) > 1:
                    points[(i + 1, j)] = pts
        wf = load_workbook(path, read_only=True, data_only=False)
        wsf = wf[sheet] if sheet else wf[wf.sheetnames[0]]
        for i, r in enumerate(wsf.iter_rows(values_only=True)):
            for j, c in enumerate(r):
                if isinstance(c, str) and c.startswith("=") and i < len(raw) and j < len(raw[i]) and not raw[i][j]:
                    raw[i][j] = c  # the workbook holds no computed value for this formula: keep the formula text, never a blank
                    info["formula_cells"] += 1
    else:
        text = open(path, encoding="utf-8-sig", errors="replace").read()
        first = text.splitlines()[0] if text.splitlines() else ""
        if ext == ".tsv" or (ext != ".list" and ext != ".csv" and first.count("\t") >= 1):
            raw = [[norm(c) for c in r] for r in csv.reader(text.splitlines(), delimiter="\t")]
        elif ext == ".csv":
            raw = [[norm(c) for c in r] for r in csv.reader(text.splitlines())]
        else:  # .list, .txt, .md: one item per line; a comma is part of the item, never a column break
            raw = [["item"]] + [[norm(l)] for l in text.splitlines()]
            virtual_header = True
    numbered = [(i + (0 if virtual_header else 1), r) for i, r in enumerate(raw)]  # physical row / line number
    info["physical_rows"] = len(raw) - (1 if virtual_header else 0)
    hdr = next(((n, r) for n, r in numbered if any(r)), None)
    if hdr is None:
        READ_INFO.clear(); READ_INFO.update(info)
        return [], []
    body = [(n, r) for n, r in numbered if n > hdr[0] or (virtual_header and n >= 1 and r is not hdr[1])]
    width = max([len(hdr[1])] + [len([c for c in r]) - next((k for k, c in enumerate(reversed(r)) if c), len(r)) for _, r in body] or [0])
    headers, seen = [], {}
    for i in range(width):
        h = (hdr[1][i] if i < len(hdr[1]) else "") or (f"col{i + 1}" if i < len(hdr[1]) else f"extra col {i + 1}")
        if i >= len(hdr[1]):
            info["extra_cols"] += 1
        seen[h] = seen.get(h, 0) + 1
        if seen[h] > 1:
            info["renamed_headers"].append(h)
            h = f"{h} ({seen[h]})"
        headers.append(h)
    rows = []
    for n, r in body:
        if not any(r):
            info["empty_rows"] += 1
            continue
        d = {headers[i]: (r[i] if i < len(r) else "") for i in range(len(headers))}
        d["__row__"] = n
        d["__points__"] = {headers[j]: pts for (rn, j), pts in points.items() if rn == n and j < len(headers)}
        rows.append(d)
    READ_INFO.clear(); READ_INFO.update(info)
    return headers, rows


# ---------------------------------------------------------------- ledger helpers
def safe_cell(v):
    """Excel holds at most 32,767 characters in a cell; never cut text silently."""
    if isinstance(v, str) and len(v) > 32000:
        sys.exit(f"a cell would hold {len(v)} characters (Excel limit 32,767) — split this content before building: {v[:80]}…")
    return v


def sha_file(path):
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def same_workbook_cells(led, path, base):
    """An .xlsx re-saved with new bytes is unchanged when every imported sheet holds exactly the rows the ledger kept at
    import (items' raw rows, duplicates' and blank-item rows' data), row by row; anything unknown counts as changed."""
    if os.path.splitext(path)[1].lower() not in (".xlsx", ".xlsm"):
        return False
    by_name = {s.get("name"): s for s in led.get("sources") or []}
    checked = 0
    for rf in led.get("raw_files") or []:
        if rf.get("file") != base:
            continue
        for sec in rf.get("sections") or []:
            names = sec.get("added_as") or []
            if not names:
                continue  # a skipped sheet was never imported
            srcs = [by_name.get(n) for n in names]
            if any(s is None or s.get("points_mode") for s in srcs):
                return False
            sheet = str(sec.get("path") or "").partition("#")[2]
            try:
                headers, rows = read_table(path, sheet or None)
            except Exception:  # sheet gone or file unreadable: treat as changed
                return False
            now = {r.get("__row__"): {h: norm(r.get(h)) for h in headers if norm(r.get(h))} for r in rows}
            now = {k: v for k, v in now.items() if v}
            want = {}
            for s in srcs:
                one_col = (s.get("columns") or [None])[0]
                for it in s.get("items") or []:
                    want[it.get("row")] = it.get("raw") or {one_col: norm(it.get("item"))}
                for d in (s.get("duplicates") or []) + (s.get("blank_item_rows") or []):
                    want[d.get("row")] = d.get("data") or {}
            if now != want:
                return False
            checked += 1
    return checked > 0


def file_change_problems(led, ledger_path):
    """ISSUE-125: every imported file whose sha256 on disk no longer matches the one saved at import.
    Returns (problems, notes); a file that cannot be found is a note, not a problem."""
    paths = {}
    for r in led.get("raw_files") or []:
        for s in r.get("sections") or []:
            if s.get("path"):
                full = str(s["path"]).split("#")[0]
                paths.setdefault(os.path.basename(full), full)
    root = os.path.dirname(os.path.abspath(ledger_path or "ledger.json"))
    pairs = {(e.get("file"), e.get("file_sha256")) for e in (led.get("sources") or []) + (led.get("raw_files") or [])
             if e.get("file") and e.get("file_sha256")}
    probs, notes = [], []
    for name, old in sorted(pairs):
        base = os.path.basename(str(name))
        path = paths.get(base)
        if not (path and os.path.isfile(path)):
            hits = [os.path.join(d, base) for d, _, fs in os.walk(root) if base in fs]
            path = hits[0] if len(hits) == 1 else None
        if not path:
            notes.append(f"{name}: could not check for changes after import (file not found once under the brief folder)")
            continue
        new = sha_file(path)
        if new != old and same_workbook_cells(led, path, base):
            notes.append(f"{name}: saved again after import (sha256 {old[:8]} → {new[:8]}), same cells in every imported sheet")
        elif new != old:
            probs.append(f"{name}: changed after import (sha256 {old[:8]} → {new[:8]}): put back the imported version, "
                         "or `ledger.py remove` the source and `add` it again, then place its items again")
    return probs, notes


def load(path):
    with open(path, encoding="utf-8-sig") as f:
        led = json.load(f)
    if not isinstance(led, dict) or "sources" not in led or "mode" not in led:
        sys.exit(f"ERROR: {path} is not a Data Ledger (no 'sources' / 'mode') — create one with "
                 f"`ledger.py init {path} --site DOMAIN --mode map|brief [--page /url/]`")
    return led


def save(led, path):
    import safe_json
    safe_json.write(path, led)


def filt(item, source, name):
    """Filter value + evidence for an item: its own, else its group's."""
    g = (source.get("groups") or {}).get(item.get("group") or "", {})
    v = norm(item.get(name) or g.get(name)).lower()
    e = norm(item.get(name + "_evidence") or g.get(name + "_evidence"))
    return v, e


def item_type(item, source):
    g = (source.get("groups") or {}).get(item.get("group") or "", {})
    return norm(item.get("type") or g.get("type"))


def classify(pl):
    pl = norm(pl)
    if not pl:
        return "OPEN"
    if pl == "OWN":
        return "PROVISIONAL"
    if pl == "Drop":
        return "DROP"
    if pl == "GAP":
        return "GAP"
    if pl == "BORDER":
        return "BORDER"
    if pl.startswith("OTHER:"):
        return "OTHER"
    if pl.startswith("H3:"):
        return "H3"
    if pl in ("REF", "SETUP"):
        return "REF"
    if pl == "PAGE":
        return "PAGE"
    return "PLACED"


def is_gsc(name):
    n = norm(name).lower()
    return "gsc" in n or "search console" in n


def num_(v):
    try:
        return float(str(v).replace(",", "").strip() or 0)
    except ValueError:
        return 0.0


def gpt_of(name):
    """Which GPT a source name belongs to ("SERP Analysis: N-grams — site.com" → "SERP Analysis"), else None."""
    n = norm(name).lower()
    for g in COMPONENTS:
        if n == g.lower() or n.startswith(g.lower() + ":"):
            return g
    return None


def gpt_sources(led, gpt, component=None):
    pre = (f"{gpt}: {component}" if component else gpt).lower()
    return [s for s in led.get("sources", []) if norm(s.get("name")).lower().startswith(pre)]


def label_of(item, source, key):
    """A Keyword Segregator label (intent / context / perspective): from the item's meta, else its group."""
    for mk, mv in (item.get("meta") or {}).items():
        if mk.lower() == key and norm(mv):
            return norm(mv)
    g = (source.get("groups") or {}).get(item.get("group") or "", {})
    return norm(g.get(key))


def component_problems(led):
    """U-26: every GPT is supplied with every component, or the gap is written down where the user sees it."""
    problems, notes = [], []
    missing = {norm(m.get("input")).lower(): norm(m.get("effect")) for m in led.get("missing_inputs", [])}
    absent = {norm(a.get("component")).lower(): norm(a.get("note")) for a in led.get("absent_components", [])}
    for gpt, comps in COMPONENTS.items():
        if gpt in BRIEF_ONLY_GPTS and led.get("mode", "brief") != "brief":
            continue
        if gpt.lower() in missing:
            if not missing[gpt.lower()]:
                problems.append(f"{gpt}: listed as a missing input but without its effect")
            notes.append(f"MISSING INPUT: {gpt} — effect: {missing[gpt.lower()]}")
            continue
        if not gpt_sources(led, gpt):
            problems.append(f"{gpt}: not in the ledger. It is mandatory on both paths — ask the user for the file, "
                            f"or list it in missing_inputs with its effect so the user sees it in the gate")
            continue
        for comp, kind in comps:
            full = f"{gpt}: {comp}"
            srcs = gpt_sources(led, gpt, comp)
            if full.lower() in absent:
                if not absent[full.lower()]:
                    problems.append(f"{full}: recorded as not in the output but without a note")
                notes.append(f"NOT IN THE OUTPUT: {full} — {absent[full.lower()]}")
            elif not srcs:
                problems.append(f"{full}: no ledger source. Add it (`--name \"{full}\" --kind {kind}`), or if the user's "
                                f"output really has no such part record it in absent_components with a note")
            for s in srcs:
                if s.get("kind") != kind:
                    problems.append(f"{s.get('name')}: kind is '{s.get('kind')}', this component is '{kind}'")
    for rf in led.get("raw_files", []):
        for sec in rf.get("sections", []):
            if sec.get("rows") and not sec.get("added_as") and not norm(sec.get("skip_reason")):
                problems.append(f"{rf.get('gpt')} file {rf.get('file')}: section '{sec.get('title')}' ({sec.get('rows')} rows) "
                                f"is in no ledger source — add it or `ledger.py skip` it with a reason")
    return problems, notes


def gate_problems(led, nrows=None, node_ids=None):
    """Return (problems, summary). summary = one dict per source with the counts."""
    mode = led.get("mode", "brief")
    problems, summary = [], []
    if not led.get("sources"):
        problems.append("ledger has no sources — every supplied data source must be added with `ledger.py add`")
    for s in led.get("sources", []):
        name, kind, items = s.get("name"), s.get("kind"), s.get("items", [])
        cnt = {k: 0 for k in ("PLACED", "H3", "OTHER", "REF", "BORDER", "GAP", "DROP", "PROVISIONAL", "OPEN")}
        seg = gpt_of(name) == "Keyword Segregator" and kind == "query"
        seg_absent = {norm(a.get("component")).lower() for a in led.get("absent_components", [])}
        if kind not in KINDS:
            problems.append(f"{name}: kind '{kind}' must be one of {KINDS}")
        if s.get("received") != len(items):
            problems.append(f"{name}: received {s.get('received')} rows but ledger lists {len(items)}")
        for it in items:
            label = f"{name}: '{norm(it.get('item'))[:60]}'"
            pl = norm(it.get("placed_in"))
            c = classify(pl)
            if c == "PAGE":
                if not (mode == "brief" and kind == "ngram"):
                    problems.append(f"{label}: PAGE is only for n-grams in a brief (a page-wide term)")
                c = "REF"
            cnt[c] += 1
            if seg:
                for lab in SEGREGATOR_LABELS:
                    if not label_of(it, s, lab) and f"keyword segregator: {lab} label" not in seg_absent:
                        problems.append(f"{label}: no {lab} label — read it from the Segregator file with --meta, or set it on the cluster")
            if c in ("OPEN", "PROVISIONAL"):
                continue  # counted below
            if kind in GPT_KINDS and pl in ("REF", "SETUP") and not norm(it.get("reason")):
                problems.append(f"{label}: {pl} without a reason — say what it sets")
            if mode == "brief" and pl == "SETUP":
                problems.append(f"{label}: SETUP is a map placement — in a brief use a row number, PAGE (n-grams), OTHER:<url>, GAP, REF or Drop")
            if mode == "brief" and kind in NO_REF_IN_BRIEF and pl == "REF":
                problems.append(f"{label}: a {kind} item is used in a row, sent to its owner page or dropped with a reason — not REF")
            st_ = norm(it.get("supplied_type")).lower()
            if kind == "attribute" and c != "DROP" and st_ in TYPES_L and item_type(it, s).lower() in TYPES_L and st_ != item_type(it, s).lower() and not norm(it.get("type_reason")):
                problems.append(f"{label}: the GPT typed it {it.get('supplied_type')}, the review types it {item_type(it, s)} — write type_reason (the entity-class reason)")
            if kind == "aio" and c != "DROP":
                eav = [e for e in norm(it.get("eav")).split(";") if e.strip()]
                if not eav or any(len([x for x in e.split("|") if x.strip()]) != 3 for e in eav):
                    problems.append(f"{label}: eav must be 'entity | attribute | value' (several separated by ';'; a ';' inside a "
                                    "value splits the triple, so write it there as ',')")  # ISSUE-54
                cor_ = norm(it.get("corroboration"))
                if cor_.lower().startswith(("confirmed:", "conflict:")) and len(cor_.split(":", 1)[1].strip()) < 4:
                    problems.append(f"{label}: '{cor_}' names no source — write which cited source states the value")
                if not cor_.lower().startswith(CORROBORATION):
                    problems.append(f"{label}: corroboration must start with 'confirmed: <source that states the same value>', 'none found' or 'conflict: <source> says <value>'")
                if norm(it.get("cited")).lower() not in ("yes", "no"):
                    problems.append(f"{label}: cited must be yes or no — did the AI Overview show a source link for this sentence? (U-69)")
            if kind == "aio" and norm(it.get("cited")).lower() == "no" and c in ("DROP", "GAP", "REF"):
                problems.append(f"{label}: an uncited AI Overview sentence is an open slot — place it in a row or send it to its owner page, not {pl} (U-69)")
            if c in ("DROP", "BORDER", "GAP") and not norm(it.get("reason")):
                problems.append(f"{label}: {pl} without a reason")
            if c == "OTHER" and not pl[6:].strip():
                problems.append(f"{label}: OTHER needs the owner URL")
            if c == "H3" and not pl[3:].strip():
                problems.append(f"{label}: H3 needs the topic")
            if c == "PLACED":
                if mode == "brief":
                    if not pl.isdigit():
                        problems.append(f"{label}: placed_in '{pl}' is not a row number, OTHER:<url>, GAP, REF or Drop")
                    elif nrows and not 1 <= int(pl) <= nrows:
                        problems.append(f"{label}: row {pl} does not exist (brief has {nrows} rows)")
                elif node_ids is not None and pl not in node_ids:
                    problems.append(f"{label}: '{pl}' is not a node id, H3:<topic>, BORDER, SETUP or Drop")
            if mode == "brief" and c in ("H3", "BORDER"):
                problems.append(f"{label}: '{pl}' is a map placement; in a brief use a row number, OTHER:<url>, GAP, REF or Drop")
            if mode == "map" and c in ("OTHER", "GAP"):
                problems.append(f"{label}: '{pl}' is a brief placement; in a map use a node id, H3:<topic>, BORDER, SETUP or Drop")
            if kind in FILTER_KINDS:
                vals = {}
                for f in FILTERS:
                    v, e = filt(it, s, f)
                    vals[f] = v
                    if v not in YES_NO:
                        problems.append(f"{label}: {f.capitalize()} must be yes or no (found '{v}')")
                    elif not e:
                        problems.append(f"{label}: {f.capitalize()} has no evidence")
                if vals.get("relevance") == "no" and c in ("PLACED", "H3"):
                    problems.append(f"{label}: not relevant to the Source Context but kept — L16-01 says drop it (or send it to its owner / outside the border)")
            if kind == "attribute" and item_type(it, s) not in TYPES:
                problems.append(f"{label}: type must be Root, Rare or Unique (found '{item_type(it, s)}')")
            if mode == "brief" and kind in ANSWER_KINDS and c == "PLACED" and not norm(it.get("answer")):
                problems.append(f"{label}: placed in row {pl} but `answer` is empty — name the step of that row that carries it "
                                f"(e.g. 'Answer plan', 'Evidence and units', 'heading'); placed is not answered (U-42)")
            if mode == "brief" and kind == "attribute" and c == "OTHER" and not (norm(it.get("touch")) or norm(it.get("no_touch_reason"))):
                problems.append(f"{label}: sent to its owner page with no `touch` (the row of this page that gives its short answer) and no "
                                f"`no_touch_reason` — an attribute never leaves the page silently (U-45)")
        if cnt["OPEN"]:
            problems.append(f"{name}: {cnt['OPEN']} item(s) have no placement")
        if cnt["PROVISIONAL"]:
            problems.append(f"{name}: {cnt['PROVISIONAL']} item(s) still OWN (give the row number / node id)")
        summary.append({"source": name, "kind": kind, "received": s.get("received"), "listed": len(items), **cnt})
    if mode == "brief":  # ISSUE-153: one reason repeated over many competitor C&P items is no placement (the gate let it through)
        from process_checks import cp_reason_problems
        problems += cp_reason_problems(led)
    cp, _ = component_problems(led)
    problems += cp
    problems += intake_problems(led)
    problems += step_problems(led)
    return problems, summary


def intake_problems(led):
    """Nothing the user supplied may fall out before it reaches the ledger."""
    p, mode = [], led.get("mode")
    in_split = {n for rf in led.get("raw_files", []) for sec in rf.get("sections", []) for n in (sec.get("added_as") or [])}
    for s in led.get("sources", []):
        name = s.get("name")
        if s.get("blank_item_rows") and not norm(s.get("blank_rows_note")):
            rows_ = [str(b.get("row")) for b in s["blank_item_rows"][:10]]
            p.append(f"{name}: {len(s['blank_item_rows'])} rows have data but an empty item column (file rows {', '.join(rows_)}) — "
                     f"read them from the right column, or set blank_rows_note saying what they are")
        differ = [d for d in s.get("duplicates", []) if d.get("differs")]
        if differ and not norm(s.get("duplicates_note")):
            cols = sorted({c for d in differ for c in d["differs"]})
            p.append(f"{name}: {len(differ)} rows repeat an item but differ in {cols} — read those columns with --meta (they are then kept as "
                     f"separate items), or set duplicates_note saying why they are the same item")
        if s.get("multi_point_cells") and not norm(s.get("cell_reason")):
            p.append(f"{name}: {s['multi_point_cells']} cells hold several points and were read as one item each — add the source again with --points "
                     f"so every point is placed on its own (U-44), or set cell_reason")
        if s.get("formula_cells") and not norm(s.get("formula_note")):
            p.append(f"{name}: {s['formula_cells']} formula cells came without a value — re-save the workbook with calculated values and add it again, "
                     f"or set formula_note")
        if is_gsc(name):
            for it in s.get("items", []):
                if classify(it.get("placed_in")) == "DROP" and any(num_(mv) > 0 for mk, mv in {**(it.get("raw") or {}), **(it.get("meta") or {})}.items()
                                                                     if mk.lower() in ("clicks", "impressions")):
                    p.append(f"{name}: '{it.get('item')}' earns clicks or impressions — a Search Console query that performs is never dropped")
        # ISSUE-02: step 3.0e adds the serp_fetch AI Overview files whole with `add`, which counts every line of the file
        whole_aio = gpt_of(name) == "AI Overview" and s.get("rows_in_file") == (s.get("received") or 0) + (s.get("duplicates_removed") or 0) \
            + len(s.get("blank_item_rows") or []) + (s.get("empty_rows") or 0)
        if gpt_of(name) and name not in in_split and not whole_aio:
            p.append(f"{name}: not read from a split file — run `ledger.py split` on the user's file first and add its sections (U-27)")
    # every competitor the user named, for the GPTs that are run once per competitor
    if "competitors" not in led:
        p.append("competitors not declared — run `ledger.py expect ledger.json --competitors a.com,b.com` (or --competitors none)")
    absent = {norm(a.get("component")).lower() for a in led.get("absent_components", [])}
    missing = {norm(m.get("input")).lower() for m in led.get("missing_inputs", [])}
    for comp_site in led.get("competitors") or []:
        for gpt in PER_COMPETITOR.get(mode, ()):
            if gpt.lower() in missing or f"{gpt} — {comp_site}".lower() in missing:
                continue
            for comp, _k in COMPONENTS[gpt]:
                full = f"{gpt}: {comp}"
                if not any(comp_site.lower() in norm(x.get("name")).lower() for x in gpt_sources(led, gpt, comp)) \
                        and f"{full} — {comp_site}".lower() not in absent and full.lower() not in absent:
                    p.append(f"{full}: nothing for competitor {comp_site} — add it as \"{full} — {comp_site}\", or record it in "
                             f"absent_components / missing_inputs (\"{gpt} — {comp_site}\") with a note")
    # every file the user uploaded is in the ledger, or set aside with a reason
    if os.path.isdir(UPLOADS_DIR):
        known = {norm(x.get("file")).lower() for x in led.get("sources", [])} | {norm(x.get("file")).lower() for x in led.get("raw_files", [])}
        ignored = {norm(x.get("file")).lower(): norm(x.get("reason")) for x in led.get("ignored_files", [])}
        for f in sorted(os.listdir(UPLOADS_DIR)):
            fl = norm(f).lower()  # the same normalisation as the ledger's names: a double space in a file name still matches
            if fl.endswith(AUTO_IGNORED_EXT) or fl in known:
                continue
            if not ignored.get(fl):
                p.append(f"uploaded file '{f}' is not in the ledger — read it (`split` / `add`), or list it in ignored_files with a reason")
    return p


def step_problems(led):
    """Every workflow step is recorded by id; a step that is missing from the list fails like a step that was not done."""
    p, need = [], REQUIRED_STEPS.get(led.get("mode"), [])
    done = {str(st.get("id")): st for st in led.get("steps_done", [])}
    lost = [i for i in need if i not in done]
    if lost:
        p.append(f"workflow steps not recorded in steps_done: {lost} — each needs {{id, step, done, note}} (`ledger.py steps` prints the list)")
    p += [f"step {i}: not done and no note saying why it does not apply" for i in need
          if i in done and not done[i].get("done") and not norm(done[i].get("note"))]
    p += [f"step {i}: not done, and the note '{norm(done[i].get('note'))}' does not say why the step does not apply to this page or site" for i in need
          if i in done and not done[i].get("done") and norm(done[i].get("note")) and
          (norm(done[i].get("note")).lower().strip(" .") in EMPTY_NOTES or len(norm(done[i].get("note"))) < 20)]
    return p


def gate_notes(led):
    """Things the user should look at before saying yes — not failures."""
    notes = []
    if led.get("mode") == "brief":  # placed is not answered (U-42): show both counts
        placed = [it for s in led.get("sources", []) if s.get("kind") in ANSWER_KINDS for it in s.get("items", []) if classify(it.get("placed_in")) == "PLACED"]
        if placed:
            gaps = sum(1 for it in placed if norm(it.get("answer_gap")))
            notes.append(f"ANSWER TRACE: {len(placed)} items are placed in rows; {sum(1 for it in placed if norm(it.get('answer')))} name the step that "
                         f"carries them; {gaps} of those record a part that the row does not answer (answer_gap)")
        away = [it for s in led.get("sources", []) if s.get("kind") == "attribute" for it in s.get("items", []) if classify(it.get("placed_in")) == "OTHER"]
        if away:
            notes.append(f"ATTRIBUTES SENT AWAY: {len(away)} attributes go to an owner page; {sum(1 for it in away if norm(it.get('touch')))} keep a short "
                         f"answer on this page (touch), {sum(1 for it in away if not norm(it.get('touch')))} do not (no_touch_reason)")
    for s in led.get("sources", []):
        items = s.get("items", [])
        if led.get("mode") == "brief" and len(items) >= 20:
            cnt = {}
            for it in items:
                pl = norm(it.get("placed_in"))
                if pl.isdigit():
                    cnt[pl] = cnt.get(pl, 0) + 1
            for row, n in cnt.items():
                if n > 0.4 * len(items):
                    notes.append(f"LOOK: row {row} holds {n} of the {len(items)} items of '{s.get('name')}' — check that the row really answers them all")
        if s.get("empty_rows"):
            notes.append(f"{s.get('name')}: {s['empty_rows']} fully empty rows in the file were ignored")
        if s.get("duplicates"):
            notes.append(f"{s.get('name')}: {len(s['duplicates'])} repeated rows not added again (listed on the source's sheet)")
    return notes


def is_primary(item, source):
    return all(filt(item, source, f)[0] == "yes" for f in FILTERS)


def to_brief_lists(led):
    """Derive the brief JSON's queries / attributes lists from the ledger so they are entered only once."""
    queries, attributes, qcounts, tcounts = [], [], {}, {}
    for s in led.get("sources", []):
        if s.get("kind") == "query":
            qcounts[s["name"]] = s.get("received")
            for it in s.get("items", []):
                q = {"query": it.get("item"), "source": s["name"], "placed_in": norm(it.get("placed_in")), "reason": it.get("reason", "")}
                for k in ("clicks", "impressions", "volume"):   # volume: Semrush / Ahrefs exports (ISSUE-115)
                    for mk, mv in {**(it.get("raw") or {}), **(it.get("meta") or {})}.items():
                        if mk.lower() == k:
                            q[k] = mv
                for f in FILTERS:
                    q[f], q[f + "_evidence"] = filt(it, s, f)
                queries.append(q)
        elif s.get("kind") == "attribute":
            for it in s.get("items", []):
                t = item_type(it, s)
                tcounts[t] = tcounts.get(t, 0) + 1
                a = {"attribute": it.get("item"), "type": t, "source": s["name"], "placed_in": norm(it.get("placed_in")), "reason": it.get("reason", "")}
                for f in FILTERS:
                    a[f], a[f + "_evidence"] = filt(it, s, f)
                attributes.append(a)
    return queries, attributes, qcounts, tcounts


# ---------------------------------------------------------------- raw GPT files: split into sections, lose nothing
HEAD_RES = (r"^#{1,6}\s+(.+?)\s*#*$", r"^\*\*(.+?)\*\*\s*:?$", r"^__(.+?)__\s*:?$", r"^([A-Z0-9][^|]{1,78}):$")
BULLET_RE = re.compile(r"^\s*(?:[-*•–·]|\d+[.)])\s+")
TABLE_SEP_RE = re.compile(r"^\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?$")


def docx_lines(path):
    """A .docx GPT export as markdown-like lines (headings → '# ', lists → '- ', table rows → '| a | b |')."""
    try:
        import docx
    except ImportError:
        sys.exit("reading .docx needs python-docx (pip install python-docx) — or ask the user for .md / .txt / .xlsx")
    d, out = docx.Document(path), []
    for el in d.element.body.iterchildren():
        tag = el.tag.rsplit("}", 1)[-1]
        if tag == "p":
            par = docx.text.paragraph.Paragraph(el, d)
            t, st = par.text.strip(), (par.style.name or "").lower()
            if t:
                out.append(("# " if st.startswith(("heading", "title")) else "- " if "list" in st else "") + t)
        elif tag == "tbl":
            for row in docx.table.Table(el, d).rows:
                out.append("| " + " | ".join(norm(c.text) for c in row.cells) + " |")
    return out


def split_lines(lines, heading_regex=None):
    """Return (sections, n_headings, n_separators). Every non-blank line is a heading, a table separator, or one row of one section."""
    res = [re.compile(heading_regex)] if heading_regex else [re.compile(r) for r in HEAD_RES]
    sections, cur, heads, seps = [], {"title": "(before the first heading)", "rows": [], "table": []}, 0, 0
    for raw in lines:
        line = raw.rstrip()
        if not line.strip():
            continue
        st = line.strip()
        if TABLE_SEP_RE.match(st) and "-" in st and st.replace("|", "").replace("-", "").replace(":", "").strip() == "":
            seps += 1
            continue
        title = None
        if not st.startswith("|") and not BULLET_RE.match(line):
            for r in res:
                m = r.match(st)
                if m:
                    title = norm(m.group(1) if m.groups() else st)
                    break
        if title is not None:
            heads += 1
            sections.append(cur)
            cur = {"title": title.strip("*_ ").rstrip(":"), "rows": [], "table": []}
        elif st.startswith("|"):
            cur["table"].append([norm(c) for c in st.strip("|").split("|")])
        else:
            cur["rows"].append(norm(BULLET_RE.sub("", line)))
    sections.append(cur)
    return [x for x in sections if x["rows"] or x["table"]], heads, seps


def cmd_split(argv):
    led = load(argv[2])
    path = argv[3]
    opt = lambda k, d=None: argv[argv.index(k) + 1] if k in argv else d  # noqa: E731
    gpt, out, tag = opt("--gpt"), opt("--out"), opt("--tag", "")
    if gpt not in COMPONENTS or not out:
        sys.exit(f"need --gpt (one of {list(COMPONENTS)}) and --out DIR")
    os.makedirs(out, exist_ok=True)
    ext = os.path.splitext(path)[1].lower()
    entry = {"gpt": gpt, "tag": tag, "file": os.path.basename(path), "file_sha256": sha_file(path), "sections": []}
    if ext in (".xlsx", ".xlsm"):
        from openpyxl import load_workbook
        for name in load_workbook(path, read_only=True).sheetnames:
            _, rows = read_table(path, name)
            entry["sections"].append({"title": name, "path": os.path.abspath(path) + "#" + name, "rows": len(rows), "added_as": [], "skip_reason": ""})
        entry["lines"] = sum(x["rows"] for x in entry["sections"])
    elif ext in (".csv", ".tsv"):
        _, rows = read_table(path)
        entry["sections"].append({"title": os.path.basename(path), "path": os.path.abspath(path), "rows": len(rows), "added_as": [], "skip_reason": ""})
        entry["lines"] = len(rows)
    else:
        lines = docx_lines(path) if ext == ".docx" else open(path, encoding="utf-8-sig", errors="replace").read().splitlines()
        nonblank = sum(1 for l in lines if l.strip())
        secs, heads, seps = split_lines(lines, opt("--heading-regex"))
        stem = re.sub(r"[^a-z0-9]+", "-", os.path.splitext(os.path.basename(path))[0].lower()).strip("-")[:30]
        base = re.sub(r"[^a-z0-9]+", "-", (SHORT[gpt] + "-" + tag).lower()).strip("-") + f"-{stem}-{sha_file(path)[:8]}"
        n = 0
        for sec in secs:
            n += 1
            slug = re.sub(r"[^a-z0-9]+", "-", sec["title"].lower()).strip("-")[:40] or "section"
            if sec["rows"]:
                fp = os.path.join(out, f"{base}-{n:02d}-{slug}.list")
                body_ = "\n".join(sec["rows"]) + "\n"
                if os.path.exists(fp) and open(fp, encoding="utf-8").read() != body_:
                    sys.exit(f"{fp} already exists with different content — refusing to overwrite a section of another file")
                open(fp, "w", encoding="utf-8").write(body_)
                entry["sections"].append({"title": sec["title"], "path": os.path.abspath(fp), "rows": len(sec["rows"]), "added_as": [], "skip_reason": ""})
            if sec["table"]:
                fp = os.path.join(out, f"{base}-{n:02d}-{slug}.table.tsv")
                with open(fp, "w", encoding="utf-8", newline="") as f:
                    csv.writer(f, delimiter="\t").writerows(sec["table"])
                entry["sections"].append({"title": sec["title"] + " (table)", "path": os.path.abspath(fp), "rows": len(sec["table"]) - 1,
                                          "header_rows": 1, "added_as": [], "skip_reason": ""})
        accounted = heads + seps + sum(x["rows"] + x.get("header_rows", 0) for x in entry["sections"])
        entry["lines"] = nonblank
        print(f"{path}: {nonblank} non-blank lines = {heads} headings + {seps} table separators + "
              f"{sum(x.get('header_rows', 0) for x in entry['sections'])} table header rows + {sum(x['rows'] for x in entry['sections'])} data rows")
        if accounted != nonblank:
            sys.exit(f"LINE COUNT MISMATCH: {nonblank} lines in the file, {accounted} accounted for — do not continue, fix the split")
    led.setdefault("raw_files", [])
    led["raw_files"] = [r for r in led["raw_files"] if not (r.get("file") == entry["file"] and r.get("gpt") == gpt and r.get("tag") == tag)] + [entry]
    save(led, argv[2])
    print(f"{gpt}{' — ' + tag if tag else ''}: {len(entry['sections'])} sections")
    for x in entry["sections"]:
        print(f"  {x['rows']:>5} rows  {x['title'][:60]:60}  {x['path']}")
    print("Every section must now be added to the ledger (`add --file <path>`), or skipped with a reason. "
          "If two parts landed in one section, split again with --heading-regex.")
    print("Components this GPT must supply: " + ", ".join(f"{gpt}: {c} ({k})" for c, k in COMPONENTS[gpt]))


def cmd_skip(argv):
    led = load(argv[2])
    sec, reason = argv[argv.index("--section") + 1], norm(argv[argv.index("--reason") + 1])
    key = os.path.abspath(sec.split("#")[0]) + ("#" + sec.split("#", 1)[1] if "#" in sec else "")
    hit = [x for rf in led.get("raw_files", []) for x in rf.get("sections", []) if x.get("path") == key]
    if not hit or not reason:
        sys.exit(f"section '{key}' not found in raw_files, or no reason given")
    hit[0]["skip_reason"] = reason
    save(led, argv[2])
    print(f"skipped: {hit[0]['title']} — {reason}")


def cmd_expect(argv):
    led = load(argv[2])
    raw = argv[argv.index("--competitors") + 1]
    led["competitors"] = [] if raw.strip().lower() == "none" else [c.strip() for c in raw.split(",") if c.strip()]
    save(led, argv[2])
    print(f"competitors expected: {led['competitors'] or 'none'}")


def cmd_steps(argv):
    led = load(argv[2])
    have = {str(st.get("id")) for st in led.get("steps_done", [])}
    for i in REQUIRED_STEPS.get(led.get("mode"), []):
        print(f"  {i:5} {'recorded' if i in have else 'MISSING'}")


def cmd_components():
    for g, comps in COMPONENTS.items():
        print(f"{g}")
        for c, k in comps:
            print(f"    --name \"{g}: {c}\" --kind {k}")
    print(f"Keyword Segregator queries also need the labels {SEGREGATOR_LABELS} (read them with --meta or set them on the cluster).")


def sentences_of(path):
    import aio_audit
    text = open(path, encoding="utf-8-sig", errors="replace").read()
    if re.search(r"(?mi)^\s*(AIO|ANSWER):\s*$", text):  # the aio.txt form: only its sentences are items, cut as aio_audit.py cuts them
        return [norm(x) for x in aio_audit.split_sentences(aio_audit.read_input(path)["aio_text"])]
    out = []
    for line in text.splitlines():
        line = norm(BULLET_RE.sub("", line))
        if not line:
            continue
        out += [x.strip() for x in aio_audit.split_line(line) if x.strip()]  # same abbreviation list as the aio.txt path (ISSUE-156)
    return out


# ---------------------------------------------------------------- commands
def cmd_read(argv):
    sheet = argv[argv.index("--sheet") + 1] if "--sheet" in argv else None
    headers, rows = read_table(argv[2], sheet)
    print(f"{argv[2]}: {len(rows)} data rows, columns: {headers}")
    for r in rows[:5]:
        print("  ", {k: str(v)[:60] for k, v in r.items() if v and not k.startswith("__")})


def cmd_init(argv):
    if "--site" not in argv or "--mode" not in argv:
        sys.exit("usage: ledger.py init ledger.json --site DOMAIN --mode map|brief [--page /url/]")
    led = {"site": argv[argv.index("--site") + 1], "mode": argv[argv.index("--mode") + 1],
           "page": argv[argv.index("--page") + 1] if "--page" in argv else "",
           "sources": [], "missing_inputs": [], "steps_done": [], "gate": {"shown": False, "confirmed_by_user": False}}
    if led["mode"] not in ("map", "brief"):
        sys.exit("--mode must be map or brief")
    save(led, argv[2])
    print(f"ledger created: {argv[2]} ({led['mode']} mode)")


def cmd_add(argv):
    led = load(argv[2])
    opt = lambda k, d=None: argv[argv.index(k) + 1] if k in argv else d  # noqa: E731
    name, kind, path, col = opt("--name"), opt("--kind"), opt("--file"), opt("--col")
    if not (name and kind in KINDS and path):
        sys.exit(f"need --name, --kind {KINDS} and --file")
    if any(s["name"] == name for s in led["sources"]):
        sys.exit(f"source '{name}' already in the ledger — use another name, or `ledger.py remove` it first (only if no item is placed)")
    if ".incomplete." in os.path.basename(path).lower():
        sys.exit(f"{os.path.basename(path)} is incomplete: the SERP API dropped list items in the AI Overview. Copy them from the "
                 "browser under their lead-in block and save the file as -aio.txt first (U-125)")
    g = gpt_of(name)
    if g:
        want = [k for c, k in COMPONENTS[g] if norm(name).lower().startswith(f"{g}: {c}".lower())]
        if not want:
            sys.exit(f"'{name}' is not a component of {g}. Use one of: " + ", ".join(f'"{g}: {c}" ({k})' for c, k in COMPONENTS[g]))
        if kind != want[0]:
            sys.exit(f"'{name}' must be --kind {want[0]}")
    if os.path.splitext(path)[1].lower() in (".xlsx", ".xlsm"):
        from openpyxl import load_workbook
        sheets = load_workbook(path, read_only=True).sheetnames
        ap = os.path.abspath(path)
        if not any(sec.get("path", "").startswith(ap + "#") for rf in led.get("raw_files", []) for sec in rf.get("sections", [])):
            secs = [{"title": sh, "path": ap + "#" + sh, "rows": len(read_table(path, sh)[1]), "added_as": [], "skip_reason": ""} for sh in sheets]
            led.setdefault("raw_files", []).append({"gpt": "Workbook", "tag": "", "file": os.path.basename(path), "sections": secs,
                                                    "lines": sum(x["rows"] for x in secs)})
        if len(sheets) > 1 and not opt("--sheet"):
            sys.exit(f"{os.path.basename(path)} has {len(sheets)} sheets {sheets} — add each one with --sheet (or `ledger.py skip` a sheet with a reason)")
    if "--sentences" in argv:
        headers, rows = ["item"], [{"item": x} for x in sentences_of(path)]
    else:
        headers, rows = read_table(path, opt("--sheet"))
    col = col or headers[0]
    if col not in headers:
        sys.exit(f"column '{col}' not in {headers}")
    metas = [m.strip() for m in (opt("--meta") or "").split(",") if m.strip()]
    gcol = opt("--group-col")
    read_cols = [col] + metas + ([gcol] if gcol else []) + ([opt("--type-col")] if opt("--type-col") else [])
    items, seen, dups, blank, empty = [], {}, [], [], 0
    rinfo = dict(READ_INFO) if "--sentences" not in argv else {}
    empty = rinfo.get("empty_rows", 0)
    by_points, multi_cells, rows_used = "--points" in argv, 0, set()
    for k_, r in enumerate(rows):
        n = r.get("__row__", k_ + 1)  # the physical row / line number in the user's file
        full = {h: norm(r.get(h)) for h in headers if norm(r.get(h))}
        v = norm(r.get(col))
        if not v:
            blank.append({"row": n, "data": full})
            continue
        cell_pts = (r.get("__points__") or {}).get(col) or []
        if cell_pts and not by_points:
            multi_cells += 1
        for pi, v in enumerate(cell_pts if (by_points and cell_pts) else [v], 1):
          key = tuple([v.lower()] + [norm(r.get(c)).lower() for c in read_cols[1:]])
          if key in seen and "--keep-duplicates" not in argv:
            first = seen[key]
            dups.append({"row": n, "duplicate_of_row": first["row"], "item": v,
                         "differs": sorted(h for h in headers if h != col and norm(r.get(h)) != first["raw"].get(h, "")) if by_points else
                         sorted(h for h in headers if norm(r.get(h)) != first["raw"].get(h, "")), "data": full})
            rows_used.add(n)
            continue
          rows_used.add(n)
          items.append({"item": v, "row": n, "meta": {m: r.get(m, "") for m in metas}, "group": norm(r.get(gcol)) if gcol else "",
                      "prominence": "", "prominence_evidence": "", "popularity": "", "popularity_evidence": "",
                      "relevance": "", "relevance_evidence": "", "type": "", "placed_in": "", "reason": ""})
          if len(headers) > 1:
            items[-1]["raw"] = full  # the whole original row, never edited
          if by_points and cell_pts:
            items[-1]["cell_point"] = f"{pi} of {len(cell_pts)}"
          seen.setdefault(key, {"row": n, "raw": full})
          if kind == "aio":
            items[-1].update({"eav": "", "corroboration": "", "cited": "", "drift": ""})  # cited: yes / no (U-69); drift (U-109)
          if opt("--type-col"):
            items[-1].update({"supplied_type": norm(r.get(opt("--type-col"))), "type_reason": ""})
    data_rows = len(rows) + empty  # every physical row under the header
    accounted = (len(rows_used) if by_points else len(items) + len(dups)) + len(blank) + empty
    if data_rows != accounted:
        sys.exit(f"ROW COUNT MISMATCH: {data_rows} rows in the file, {accounted} accounted for")
    dup = len(dups)
    unread = [h for h in headers if h not in read_cols]
    key = os.path.abspath(path) + ("#" + opt("--sheet") if opt("--sheet") else "")
    for rf in led.get("raw_files", []):
        for sec in rf.get("sections", []):
            if sec.get("path") in (key, os.path.abspath(path)) or (not opt("--sheet") and sec.get("path", "").startswith(os.path.abspath(path) + "#")
                                                                    and sec is rf["sections"][0]):
                sec.setdefault("added_as", []).append(name)
    led["sources"].append({"name": name, "kind": kind, "file": os.path.basename(path), "rows_in_file": data_rows,
                           "renamed_headers": rinfo.get("renamed_headers", []), "extra_cols": rinfo.get("extra_cols", 0),
                           "formula_cells": rinfo.get("formula_cells", 0), "file_sha256": sha_file(path),
                           "duplicates_removed": dup, "duplicates": dups, "blank_item_rows": blank, "empty_rows": empty,
                           "columns": headers, "columns_not_read": unread, "points_mode": by_points,
                           "multi_point_cells": multi_cells, "cell_reason": norm(opt("--cell-reason")),
                           "received": len(items), "groups": {}, "items": items,
                           "added": datetime.date.today().isoformat()})  # ISSUE-165
    save(led, argv[2])
    if by_points:
        print(f"{name}: {data_rows} rows in file = {len(rows_used)} rows read as {len(items)} points (+ {dup} repeated points) + {len(blank)} rows with an empty item column + {empty} empty rows")
    else:
        print(f"{name}: {data_rows} rows in file = {len(items)} items + {dup} repeated rows + {len(blank)} rows with an empty item column + {empty} empty rows")
    if multi_cells:
        print(f"  {multi_cells} cell(s) of '{col}' hold several points separated by a blank line — add the source with --points so each point "
              f"gets its own placement (U-44), or pass --cell-reason saying why one item per cell is right (gate)")
    if rinfo.get("renamed_headers"):
        print(f"  repeated column names were numbered so no column overwrites another: {rinfo['renamed_headers']}")
    if rinfo.get("extra_cols"):
        print(f"  {rinfo['extra_cols']} column(s) had data beyond the header row — kept as 'extra col N'")
    if rinfo.get("formula_cells"):
        print(f"  {rinfo['formula_cells']} formula cell(s) have no stored value — the formula text was kept; open the file, let it calculate, save, and add it again (gate)")
    if unread:
        print(f"  columns not read as item / meta / group / type (kept untouched in each item's raw row): {unread}")
    dated = date_converted(headers, rows)
    if dated:
        led["sources"][-1]["date_converted_cols"] = dated
        save(led, argv[2])
        print(f"  WARNING (U-92): column(s) {dated} should hold numbers but hold dates — the spreadsheet converted them. Ask the user "
              f"for the original values (export as CSV, or format the column as text) before using them")
    if blank:
        print(f"  ROWS WITH DATA BUT NO ITEM (file rows {[b['row'] for b in blank[:15]]}) — the gate stays closed until they are read or explained")
    if any(d["differs"] for d in dups):
        print(f"  {sum(1 for d in dups if d['differs'])} repeated rows differ in other columns — read those columns with --meta or explain (gate)")


REL_STOP = set("a an the and or of to in on for with at by from is are what how can does do which who when why".split())
OFF_TOPIC_SHARE = 0.2  # skill threshold: under 20% of items naming the topic, the source is probably about something else


def topic_words(keyword, entity=""):
    kw = [w for w in re.findall(r"[a-z0-9]+", keyword.lower()) if w not in REL_STOP]
    ent = set(re.findall(r"[a-z0-9]+", entity.lower()))
    return [w for w in kw if w not in ent] or kw


QUERY_KINDS = ("query",)


def relevance_rows(led, keyword, entity="", also=()):
    """Per source: how many items name the topic — a keyword word that is not the central entity's own word, or one of the
    `also` words (the topic's synonyms: for an age page kids, children, seniors, minimum ...). Only query sources are flagged:
    a query list about another topic (all 'elevation' queries for an age page) is the case that slipped through; GPT
    components legitimately hold attributes and relations that never repeat the keyword."""
    tw = topic_words(keyword, entity) + [w.strip().lower() for w in also if w.strip()]
    out = []
    for s in led.get("sources", []):
        items = s.get("items") or []
        if not items:
            continue
        hit = sum(1 for it in items if any(re.search(rf"\b{re.escape(w)}", norm(it.get("item")).lower()) for w in tw))
        out.append({"source": s.get("name"), "kind": s.get("kind"), "items": len(items), "on_topic": hit, "share": hit / len(items),
                    "flag": s.get("kind") in QUERY_KINDS and len(items) >= 10 and hit / len(items) < OFF_TOPIC_SHARE})
    return tw, out


AIO_AUDIT_FIELDS = ("cited_urls", "match_type", "source_format", "source_position", "numbers_not_in_source", "drift_hint")
MATCH_STRENGTH = ("copy", "close", "paraphrase", "abstract", "blocked", "none")  # strongest first


def sent_key(s):
    return " ".join(re.findall(r"[a-z0-9]+", str(s).lower()))


def urls_of(s):
    """The links in a Cited URLs value, without '#' and a trailing '/', so the item's and the audit's forms compare."""
    return {u.rstrip("/") for u in re.findall(r"https?://\S+", str(s or "").replace("#", ""))}


def cmd_aio_import(argv):
    """U-108: copy aio_audit.py's per-sentence fields onto the AI Overview items of one ledger source. An item is matched
    by its text (the same sentence); an item the audit does not hold, or an audit sentence no item holds, is reported."""
    led = load(argv[2])
    name = argv[argv.index("--name") + 1] if "--name" in argv else sys.exit("--name \"<AI Overview source>\" is required")
    src = next((s for s in led["sources"] if s["name"] == name), None)
    if not src or src.get("kind") != "aio":
        sys.exit(f"no AI Overview source (kind aio) named '{name}' in the ledger")
    with open(argv[-1], encoding="utf-8-sig") as f:
        audit = json.load(f)
    llm = isinstance(audit, dict) and "audits" in audit and "sentences" not in audit
    if llm:
        # ISSUE-24: citation_audit.py's JSON (LLM answers) holds the same values under other names; only this engine's lines
        m = re.match(r"\s*AI answer \(([^,)]+)", name)
        eng = m.group(1).strip().lower() if m else sys.exit(f"'{name}' is not named 'AI answer (<engine>, <date>)'; "
                                                            f"the engine of a citation_audit.py JSON comes from that name")
        rows = [x for a in audit["audits"] if str(a.get("engine", "")).lower() == eng for x in a.get("lines", [])]
        audit = {"sentences": [{**x, "sentence": x.get("answer_line"), "source_format": x.get("format", ""),
                                "source_position": x.get("position", ""), "drift_hint": x.get("verdict", "")} for x in rows],
                 "per_sentence_citations": True,
                 "pattern": next((v for k, v in (audit.get("patterns") or {}).items() if str(k).lower() == eng), {})}
    if not isinstance(audit, dict) or "sentences" not in audit:
        sys.exit(f"{argv[-1]} is not an aio_audit.py or citation_audit.py JSON (no 'sentences' or 'audits')")
    # ISSUE-27: several audit rows may share one text (e.g. four "View tour and booking" links); keep them all, each used once
    by = {}
    for r in audit["sentences"]:
        by.setdefault(sent_key(r.get("sentence")), []).append(r)
    full, parts = {k: v[0] for k, v in by.items()}, set()
    hit, miss = 0, []
    for it in src.get("items", []):
        key = sent_key(it.get("item"))
        rows = by.get(key)
        r = None
        if rows:
            mine = urls_of(it.get("cited_urls") or (it.get("meta") or {}).get("Cited URLs")
                           or (it.get("raw") or {}).get("Cited URLs"))
            r = next((x for x in rows if mine & urls_of(x.get("cited_urls"))), rows[0])  # the same link, else the next in order
            rows.remove(r)
        elif llm:
            # an LLM item may hold several answer lines: take the strongest match among the unused lines it contains
            inside = [k for k in by if k and by[k] and f" {k} " in f" {key} "]
            cand = [by[k].pop(0) for k in inside]
            r = min(cand, default=None,
                    key=lambda x: MATCH_STRENGTH.index(x.get("match_type")) if x.get("match_type") in MATCH_STRENGTH else 99)
        if r is None and not llm and key and str(src.get("added") or "") < "2026-12-08":
            # ISSUE-156: a ledger imported before 2026-12-08 holds 'X vs.' / 'Here is how it works:' as items of their own;
            # the audit now holds them inside one sentence: that sentence's fields go to every part
            # ISSUE-165: a source added from 2026-12-08 on (stamped `added`) is cut like the audit, so a part is a fault
            whole = [k for k in full if f" {key} " in f" {k} "]
            if len(whole) == 1:
                r = full[whole[0]]
                parts.add(whole[0])
                print(f"  {it.get('id') or it.get('item')} matched as part of: {whole[0][:60]}")
        if r is None:
            miss.append(str(it.get("item"))[:60])
            continue
        hit += 1
        for k in AIO_AUDIT_FIELDS:
            it[k] = r.get(k, "")
        if audit.get("per_sentence_citations") and not norm(it.get("cited")):
            it["cited"] = r.get("cited", "")
        it.setdefault("drift", "")
    src["aio_pattern"] = audit.get("pattern") or {}
    src["aio_audit_file"] = os.path.basename(argv[-1])
    save(led, argv[2])
    for k in parts:  # a sentence matched part by part is used
        by[k] = by[k][1:]
    left = [k for k, rows in by.items() for _ in rows]
    print(f"{name}: {hit} items matched to the audit; {len(miss)} items not in the audit; {len(left)} audit sentences without an item")
    for m in miss[:10]:
        print("  item not in the audit: " + m)
    for k in left[:10]:
        print("  audit sentence without an item: " + k[:60])
    print("next: write `drift` on every item with `ledger.py set` (none, or what Google or the LLM changed — U-109) and copy the "
          "pattern to the brief's aio_pattern" + (" (read from citation_audit.py's JSON for this engine)" if llm else ""))


def cmd_relevance(argv):
    led = load(argv[2])
    kw = argv[argv.index("--keyword") + 1] if "--keyword" in argv else sys.exit("--keyword \"main keyword\" is required")
    ent = argv[argv.index("--entity") + 1] if "--entity" in argv else ""
    also = argv[argv.index("--also") + 1].split(",") if "--also" in argv else []
    tw, rows = relevance_rows(led, kw, ent, also)
    print(f"topic words: {', '.join(tw)} (from '{kw}'" + (f", minus the entity '{ent}')" if ent else ")"))
    for r in rows:
        mark = "  ← PROBABLY OFF-TOPIC: ask the user before using it (U-92)" if r["flag"] else ""
        print(f"{r['source'][:50]:50} {r['on_topic']:>4}/{r['items']:<4} {100 * r['share']:5.1f}%{mark}")


NUMERIC_HEADER = re.compile(r"score|volume|importance|count|kd\b|cpc|impressions|clicks|position|rank|frequency|weight|%", re.I)
DATE_VALUE = re.compile(r"^\d{4}-\d{2}-\d{2}(?: 00:00:00)?$")


def date_converted(headers, rows):
    """Columns whose name says number but whose values are mostly dates: a spreadsheet turned '5' or '5-3' into a date."""
    bad = []
    for h in headers:
        if not NUMERIC_HEADER.search(str(h)):
            continue
        vals = [norm(r.get(h)) for r in rows if norm(r.get(h))]
        if vals and sum(1 for v in vals if DATE_VALUE.match(v)) / len(vals) >= 0.5:
            bad.append(h)
    return bad


def cmd_report(argv, gate=False):
    led = load(argv[2])
    nrows = int(argv[argv.index("--rows") + 1]) if "--rows" in argv else None
    node_ids = None
    if "--nodes" in argv:
        node_ids = {n.get("id") for n in load(argv[argv.index("--nodes") + 1]).get("nodes", [])}
    problems, summary = gate_problems(led, nrows, node_ids)
    only = argv[argv.index("--source") + 1] if "--source" in argv else None
    print(f"DATA LEDGER — {led.get('site')} — {led.get('mode')} mode {led.get('page', '')}")
    print(f"{'Source':46} {'kind':12} {'recv':>5} {'placed':>6} {'H3':>4} {'other':>5} {'ref':>4} {'border':>6} {'gap':>4} {'drop':>5} {'open':>5}")
    for s in summary:
        if only and s["source"] != only:
            continue
        print(f"{s['source'][:46]:46} {str(s['kind']):12} {s['received']:>5} {s['PLACED']:>6} {s['H3']:>4} {s['OTHER']:>5} "
              f"{s['REF']:>4} {s['BORDER']:>6} {s['GAP']:>4} {s['DROP']:>5} {s['OPEN'] + s['PROVISIONAL']:>5}")
    for m in led.get("missing_inputs", []):
        print(f"MISSING INPUT: {m.get('input')} — effect: {m.get('effect')}")
    for a in led.get("absent_components", []):
        print(f"NOT IN THE OUTPUT: {a.get('component')} — {a.get('note')}")
    for rf in led.get("raw_files", []):
        secs = rf.get("sections", [])
        print(f"RAW FILE {rf.get('gpt')}{' — ' + rf['tag'] if rf.get('tag') else ''}: {rf.get('file')} — {rf.get('lines')} lines, {len(secs)} sections, "
              f"{sum(1 for x in secs if x.get('added_as'))} in the ledger, {sum(1 for x in secs if x.get('skip_reason'))} skipped")
        for x in secs:
            if x.get("skip_reason"):
                print(f"    skipped section '{x.get('title')}' ({x.get('rows')} rows): {x.get('skip_reason')}")
    if not gate:
        return
    print(f"COMPETITORS EXPECTED: {led.get('competitors', 'not declared')}")
    for x in led.get("ignored_files", []):
        print(f"FILE SET ASIDE: {x.get('file')} — {x.get('reason')}")
    for st in led.get("steps_done", []):
        print(f"STEP {st.get('id')} {'done' if st.get('done') else 'NOT DONE'}: {st.get('step')} {st.get('note', '')}")
    for n in gate_notes(led):
        print(n)
    if problems:
        print(f"\nGATE CLOSED — {len(problems)} problem(s):")
        for p in problems[:60]:
            print("  -", p)
        if len(problems) > 60:
            print(f"  … and {len(problems) - 60} more")
        sys.exit(1)
    print("\nGATE OPEN — every item is accounted for. Show this block to the user and wait for their yes; "
          "then set gate.shown and gate.confirmed_by_user to true.")


def cmd_build(argv):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    led = load(argv[2])
    _, summary = gate_problems(led)
    thin = Side(style="thin", color="BFBFBF")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    fills = {"PLACED": "FFFFFF", "H3": "FFFFFF", "REF": "FFFFFF", "OTHER": "F2F2F2", "BORDER": "F2F2F2",
             "GAP": "FFE699", "DROP": "F8CBAD", "OPEN": "FF9999", "PROVISIONAL": "FFE699"}
    wb = Workbook()

    used = set()

    def safe(title):
        for g, sh in SHORT.items():
            if title.lower().startswith(g.lower()):
                title = sh + title[len(g):]
        t = re.sub(r"[:\\/?*\[\]]", " -", title)
        t = re.sub(r"\s+", " ", t).strip()[:31] or "Source"
        base, i = t, 2
        while t.lower() in used:
            t = f"{base[:28]} {i}"
            i += 1
        used.add(t.lower())
        return t

    def sheet(title, cols, widths, first=False):
        title = safe(title)
        ws = wb.active if first else wb.create_sheet(title)
        ws.title = title
        ws.append(cols)
        for c in ws[1]:
            c.font = Font(name="Arial", bold=True, color="FFFFFF", size=10)
            c.fill = PatternFill("solid", fgColor="1F3864")
            c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            c.border = border
        for i, w in enumerate(widths):
            ws.cell(1, i + 1)
            ws.column_dimensions[ws.cell(1, i + 1).column_letter].width = w
        ws.freeze_panes = "B2"
        return ws

    def put(ws, values, fill="FFFFFF"):
        ws.append([safe_cell(v) for v in values])
        for c in ws[ws.max_row]:
            if c.data_type == "f":
                c.data_type = "s"  # the user's text is never turned into a spreadsheet formula
            c.font = Font(name="Arial", size=10)
            c.alignment = Alignment(vertical="top", wrap_text=True)
            c.fill = PatternFill("solid", fgColor=fill)
            c.border = border

    sm = sheet("Summary", ["Source", "Kind", "Received", "Placed here", "H3 topic", "Other page", "Reference / setup",
                           "Outside border", "Map gap", "Dropped", "Open"], [34, 12, 10, 12, 10, 12, 16, 14, 10, 10, 8], first=True)
    for s in summary:
        put(sm, [s["source"], s["kind"], s["received"], s["PLACED"], s["H3"], s["OTHER"], s["REF"], s["BORDER"], s["GAP"],
                 s["DROP"], s["OPEN"] + s["PROVISIONAL"]], "FFFFFF" if not (s["OPEN"] + s["PROVISIONAL"]) else "FF9999")
    for m in led.get("missing_inputs", []):
        put(sm, [f"MISSING: {m.get('input')}", "", "", "", "", "", "", "", "", "", m.get("effect", "")], "FFE699")
    for a in led.get("absent_components", []):
        put(sm, [f"NOT IN THE OUTPUT: {a.get('component')}", "", "", "", "", "", "", "", "", "", a.get("note", "")], "FFE699")
    rf_all = led.get("raw_files", [])
    if rf_all:
        rw = sheet("Raw files", ["GPT", "Competitor / tag", "File", "Section", "Rows", "Ledger source(s)", "Skipped — reason"], [22, 22, 30, 40, 8, 50, 44])
        for rf in rf_all:
            for x in rf.get("sections", []):
                put(rw, [rf.get("gpt"), rf.get("tag", ""), rf.get("file"), x.get("title"), x.get("rows"), "; ".join(x.get("added_as") or []),
                         x.get("skip_reason", "")], "FFFFFF" if (x.get("added_as") or x.get("skip_reason") or not x.get("rows")) else "FF9999")

    left = [(s["name"], "repeated row", d.get("row"), d.get("item"), f"same as file row {d.get('duplicate_of_row')}" +
             (f"; differs in {d['differs']}" if d.get("differs") else ""), json.dumps(d.get("data", {}), ensure_ascii=False))
            for s in led.get("sources", []) for d in s.get("duplicates", [])]
    left += [(s["name"], "no item in the item column", b.get("row"), "", s.get("blank_rows_note", ""), json.dumps(b.get("data", {}), ensure_ascii=False))
             for s in led.get("sources", []) for b in s.get("blank_item_rows", [])]
    if left:
        lw = sheet("Rows not added", ["Source", "Why", "File row", "Item", "Note", "The whole row"], [40, 26, 10, 40, 44, 70])
        for row in left:
            put(lw, list(row), "FFE699")

    for s in led.get("sources", []):
        metas = sorted({k for it in s.get("items", []) for k in (it.get("meta") or {})})
        needs = s.get("kind") in FILTER_KINDS
        cols = ["Item", "Group / cluster"] + metas
        widths = [50, 22] + [12] * len(metas)
        if needs:
            cols += ["Prominence", "Prominence evidence", "Popularity", "Popularity evidence", "Relevance", "Relevance evidence", "Primary (all 3 yes)"]
            widths += [11, 34, 11, 30, 11, 34, 10]
        if s.get("kind") == "attribute":
            cols += ["Type the GPT gave", "Type (Root / Rare / Unique)", "Why the type differs"]
            widths += [14, 14, 30]
        if s.get("kind") == "aio":
            cols += ["EAV (entity | attribute | value)", "Corroboration (cited source)"]
            widths += [44, 40]
        cols += ["Where it is used", "Reason (Drop / border / gap / what it sets)"]
        widths += [26, 50]
        ws = sheet(s["name"], cols, widths)
        for it in s.get("items", []):
            row = [it.get("item"), it.get("group", "")] + [(it.get("meta") or {}).get(m, "") for m in metas]
            if needs:
                for f in FILTERS:
                    v, e = filt(it, s, f)
                    row += [v, e]
                row += ["primary" if is_primary(it, s) else ""]
            if s.get("kind") == "attribute":
                row += [it.get("supplied_type", ""), item_type(it, s), it.get("type_reason", "")]
            if s.get("kind") == "aio":
                row += [it.get("eav", ""), it.get("corroboration", "")]
            row += [it.get("placed_in", ""), it.get("reason", "")]
            put(ws, row, fills.get(classify(it.get("placed_in")), "FFFFFF"))
    wb.save(argv[3])
    print(f"Saved {argv[3]} — Summary + {len(led.get('sources', []))} source sheets")


# The fields a decision may set on an item. The item's own text, its raw columns and its counts are never set.
SET_FIELDS = {"placed_in", "reason", "answer", "answer_gap", "answer_why", "touch", "no_touch_reason", "type", "type_reason", "cited",
              "drift", "eav", "corroboration", "match_type", "variant", "cd", "represented_by"} | {f for x in FILTERS for f in (x, x + "_evidence")}


def cmd_set(argv):
    """ledger.py set <ledger> <decisions.csv>  (columns source,item,field,value): all the lines are right or nothing is written."""
    import csv
    led = load(argv[2])
    bad, todo = [], []
    by = {}
    for s in led.get("sources", []):
        for it in s.get("items", []):
            by.setdefault(norm(s.get("name")), {}).setdefault(norm(it.get("item")), []).append(it)
    with open(argv[3], encoding="utf-8-sig", newline="") as f:
        for n, r in enumerate(csv.DictReader(f), 2):
            src, item, field = norm(r.get("source")), norm(r.get("item")), norm(r.get("field"))
            if field not in SET_FIELDS:
                bad.append(f"line {n}: '{field}' is not a field a decision may set ({', '.join(sorted(SET_FIELDS))})")
            elif src not in by:
                bad.append(f"line {n}: no source '{src}'")
            elif item not in by[src]:
                bad.append(f"line {n}: no item '{item[:60]}' in '{src}'")
            else:
                # ISSUE-27: a `file_row` column (the item's own "row") picks one of several items with the same text.
                # Never read `row`: query_network.py writes brief rows ("2,4") there.
                fr, its = norm(r.get("file_row")), by[src][item]
                if fr:
                    its = [it for it in its if str(it.get("row")) == fr]
                    if not its:
                        bad.append(f"line {n}: no item '{item[:60]}' at file_row {fr} in '{src}'")
                elif len(its) > 1:
                    print(f"note: line {n} writes to all {len(its)} items with the text '{item[:60]}' (add a file_row column for one)")
                todo += [(it, field, str(r.get("value") or "").strip()) for it in its]
    if bad:
        sys.exit("ERROR: nothing was written\n  " + "\n  ".join(bad))
    for it, field, value in todo:
        it[field] = value
    save(led, argv[2])
    print(f"{len(todo)} field(s) set")


def cmd_missing(argv):
    """ledger.py missing <ledger> "<input>" "<what it limits>": an input the user does not have, recorded once.
    ledger.py missing <ledger> "<input>" --remove: the input arrived; its entry is removed."""
    led = load(argv[2])
    name, effect = norm(argv[3]), norm(argv[4])
    if effect == "--remove":  # ISSUE-118: the input came after all; its stale entry goes
        before = len(led.get("missing_inputs") or [])
        led["missing_inputs"] = [m for m in led.get("missing_inputs") or [] if norm(m.get("input")).lower() != name.lower()]
        save(led, argv[2])
        print(f"no longer missing: {name}" if len(led["missing_inputs"]) < before else f"'{name}' was not in missing_inputs")
        return
    if not name or len(effect) < 5:
        sys.exit("ERROR: missing needs the input's name and what its absence limits")
    led["missing_inputs"] = [m for m in led.get("missing_inputs") or [] if norm(m.get("input")).lower() != name.lower()] + [
        {"input": name, "effect": effect}]
    save(led, argv[2])
    print(f"recorded as missing: {name}")


PLACE_MIN, PLACE_LEAD = 0.75, 0.1  # skill thresholds: an item is offered a row only when the row clearly names it


def cmd_place(argv):
    """ledger.py place <ledger> <brief.json> <out.csv>: the row whose heading, terms and steps hold each open item's words, as
    decisions for `set`. An item no row clearly names stays empty: it is read and placed by a person, never sent to row 1."""
    import csv
    from process_checks import trace_words
    from validate_brief import NEGATED_RE, positive_steps
    led, rows = load(argv[2]), json.load(open(argv[3], encoding="utf-8-sig")).get("rows") or []
    prof = [(trace_words(f"{r.get('vector', '')} {' '.join(map(str, r.get('section_terms') or []))}"),
             trace_words(NEGATED_RE.sub(" ", " ".join(positive_steps(r))))) for r in rows]
    out, empty = [], 0
    for s in led.get("sources", []):
        for it in s.get("items", []):
            if classify(it.get("placed_in")) not in ("OPEN", "PROVISIONAL"):
                continue
            w = trace_words(it.get("item"))
            sc = sorted(((len(w & a) + 0.5 * len(w & b)) / len(w), -i) for i, (a, b) in enumerate(prof)) if w else []
            row = ""
            if sc and sc[-1][0] >= PLACE_MIN and (len(sc) < 2 or sc[-1][0] - sc[-2][0] >= PLACE_LEAD):
                row = str(1 - sc[-1][1])
            empty += not row
            # ISSUE-153: a competitor C&P item belongs to the row that covers its heading's paragraph intent, so its heading is shown
            out.append({"source": s.get("name"), "item": it.get("item"), "field": "placed_in", "value": row,
                        "file_row": it.get("row", ""), "competitor_heading": (it.get("meta") or {}).get("Heading", "")})
    with open(argv[4], "w", encoding="utf-8-sig", newline="") as f:
        w_ = csv.DictWriter(f, ["source", "item", "field", "value", "file_row", "competitor_heading"])
        w_.writeheader()
        w_.writerows(out)
    print(f"{len(out)} open items: {len(out) - empty} offered a row, {empty} left empty for you to read and place; check every line "
          f"of {argv[4]}, then: ledger.py set")


def cmd_remove(argv):
    """ledger.py remove <ledger> --name "<source>" --reason "<text>": drops a source none of whose items is placed (Drop counts as placed)."""
    import datetime
    led = load(argv[2])
    opt = lambda k: argv[argv.index(k) + 1] if k in argv and argv.index(k) + 1 < len(argv) else ""  # noqa: E731
    name, reason = norm(opt("--name")), norm(opt("--reason"))
    src = next((s for s in led["sources"] if s.get("name") == name), None)
    if not src:
        sys.exit(f"no source named '{name}' in the ledger")
    if len(reason) < 5:
        sys.exit("remove needs --reason (at least 5 characters): why this source goes")
    placed = [it.get("item") for it in src.get("items", []) if norm(it.get("placed_in"))]
    if placed:
        sys.exit(f"'{name}' has {len(placed)} placed item(s) (e.g. '{placed[0]}'); remove only works on a source with no placement")
    led["sources"].remove(src)
    for rf in led.get("raw_files", []):
        for sec in rf.get("sections", []):
            if name in (sec.get("added_as") or []):
                sec["added_as"].remove(name)
    led.setdefault("removed_sources", []).append({"name": name, "reason": reason, "date": datetime.date.today().isoformat(),
                                                  "items": len(src.get("items", [])), "file": src.get("file"),
                                                  "file_sha256": src.get("file_sha256")})
    save(led, argv[2])
    print(f"removed source '{name}' ({len(src.get('items', []))} items); recorded in removed_sources")


def main(argv):
    if len(argv) > 1 and argv[1] == "components":
        return cmd_components()
    if len(argv) < 3:
        sys.exit(__doc__)
    cmd = argv[1]
    argv = [argv[0]] + argv[1:]
    if cmd == "read":
        cmd_read(argv)
    elif cmd == "init":
        cmd_init(argv)
    elif cmd == "add":
        cmd_add(argv)
    elif cmd == "remove":
        cmd_remove(argv)
    elif cmd == "split":
        cmd_split(argv)
    elif cmd == "skip":
        cmd_skip(argv)
    elif cmd == "expect":
        cmd_expect(argv)
    elif cmd in ("set", "missing", "place"):
        if len(argv) < {"set": 4, "missing": 5, "place": 5}[cmd]:
            sys.exit({"set": cmd_set, "missing": cmd_missing, "place": cmd_place}[cmd].__doc__)
        {"set": cmd_set, "missing": cmd_missing, "place": cmd_place}[cmd](argv)
    elif cmd == "steps":
        cmd_steps(argv)
    elif cmd == "relevance":
        cmd_relevance(argv)
    elif cmd == "aio-import":
        cmd_aio_import(argv)
    elif cmd == "report":
        cmd_report(argv)
    elif cmd == "gate":
        cmd_report(argv, gate=True)
    elif cmd == "build":
        cmd_build(argv)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    import json as _json
    try:
        main(sys.argv)
    except FileNotFoundError as _e:
        sys.exit(f"ERROR: file not found: {_e.filename} — check the path")
    except _json.JSONDecodeError as _e:
        sys.exit(f"ERROR: not valid JSON ({_e.msg} at line {_e.lineno}, column {_e.colno}) — fix the file or rebuild it "
                 f"with the script that wrote it")
