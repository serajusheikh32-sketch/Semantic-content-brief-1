#!/usr/bin/env python3
"""Turn a built-in research skill's Markdown output into the GPT-component workbook the ledger reads (U-137).

The research skills (koray-brief/references/research/ and koray-map/references/research/) replace the user's Custom GPTs. Their Markdown is written for people; the ledger
needs each GPT component as its own list (U-26, U-27). This script cuts the Markdown into one sheet per component, named
exactly as ledger.py COMPONENTS names it, with the item in column "Item" and every other column kept. It never invents or
rewrites an item: every row comes from a table row or list line of the file.

Usage:
  python koray_handoff.py <output.md> --gpt "<GPT>" --out <handoff.xlsx> [--tag <competitor.com | topic>]

GPTs: "Context & Perspective", "Entity & Attributes", "Semantic Triples", "Keyword Segregator", "SERP Analysis",
"Frame Semantics", "KD Terms" (every row of a table with a Term column) "Competitor Read" (the competitor-reader
agent's "Must cover" table, tag = the competitor's domain) and "AIO Decision" (the citation-analyst's "Patterns" table). "Entity & Attributes" and "Semantic Triples" are both read from
the attributes-triples output.

It prints the ledger commands to run next (split, then one add per sheet). A component with no rows is printed as absent:
record it in absent_components with a note, never skip it silently.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
from md_to_xlsx import clean, parse  # noqa: E402
from ledger import COMPONENTS  # noqa: E402

GAPS_RX = r"^(\d+[.)]\s*)?gaps\b"
# component → (heading regex, item column regex or None for the first column) — for section-based outputs
SECTION_SPECS = {
    "SERP Analysis": {
        "N-grams": (r"n-?grams?", r"n-?gram"),
        "Entity relationships": (r"relationship", None),
        "Intent": (r"user intents?", r"intent"),
        "Attributes": (r"\battributes?$", r"attribute"),
        "Ontology": (r"ontology", None),
    },
    "LLM Decision": {  # the citation-analyst's pattern, logic and strategy table for the three LLMs (2026-11-13)
        "Patterns": (r"pattern", r"^pattern$"),
    },
    "AIO Decision": {  # the aio-analyst's pattern and logic table (2026-11-13)
        "Patterns": (r"pattern", r"^pattern$"),
    },
    "Competitor Read": {  # the competitor-reader agent's decision table (2026-11-13)
        "Must cover": (r"must cover", r"^item$"),
    },
    "Frame Semantics": {
        "Frame elements": (r"frame.{0,3}role|focus on the predicate|semantic table", r"^(role|frame element)$"),
        "Contexts": (r"modifier|additional (possible )?contexts|related frames|seo implication|ontology|example sentence|predicate / lexical", None),
    },
}
# ISSUE-05/25: sections the file must hand over but that are no ledger component. They go in as ONE `finding` source
# ("<GPT> findings"), so COMPONENTS (and the intake gates of live briefs) stay as they are.
FINDING_SPECS = {
    "SERP Analysis": {
        "SERP composition": (r"serp composition", None),
        "Topic clusters": (r"topic.{0,8}subtopic clusters|topic clusters", None),
        "Gaps": (r"^(\d+[.)]\s*)?gaps", None),
    },
    # ISSUE-103: the topic-researcher's Merged file has a "## Gaps" table with an Attribute column; it is a finding, not attributes
    "Entity & Attributes": {
        "Gaps": (GAPS_RX, None),
    },
    # ISSUE-195: aio-import holds the sentences only, so the cited sources table goes in here
    "AIO Decision": {
        "Cited sources": (r"cited sources", r"url"),
    },
    "LLM Decision": {
        "Conflicts": (r"conflict", None),
        "Not cited": (r"not cited", r"^page$"),
        "Engines compared": (r"engines compared", None),
    },
}
# ISSUE-19: sections the ledger already holds from `ledger.py aio-import`; named as kept there, never added twice (user, 2026-12-02)
KEPT_BY_IMPORT = {"AIO Decision": r"sentences|mobile capture"}
CP_FIELDS = {  # Context & Perspective: Field | Analysis rows (old layout) or plugin table columns → component
    "Contexts": r"^contexts?\b",
    "Angles": r"aspects|perspectives|angles",
    "Intents covered": r"intents satisfied",
    "Additions": r"additional ideas|enrichment",
}


# 2026-11-13: the user's plugins' own table columns (Attributes & Triple Engine, Knowledge Domain Terms Extractor) must be
# in the output, so a run that dropped a plugin column is stopped here instead of reaching the ledger short.
_EA = ["Entity", "Attribute", "Attribute Type", "Semantic Triple", "Context", "Search Intent", "Content Recommendation",
       "Design Recommendation", "Class"]
PLUGIN_COLUMNS = {"Entity & Attributes": _EA, "Semantic Triples": _EA,
                  "KD Terms": ["Term", "Definition", "Importance", "Adjacent Contexts", "Named Entities", "Predicates"]}


def plugin_column_problems(blocks, gpt):
    want = PLUGIN_COLUMNS.get(gpt)
    if not want:
        return []
    tables = [[clean(h).lower() for h in b[2]] for b in blocks if b[0] == "table"]
    best = max(tables, key=lambda hs: sum(any(w.lower() in h for h in hs) for w in want), default=[])
    return [w for w in want if not any(w.lower() in h for h in best)]


def points(cell):
    """Split one analysis cell into its points: on ';', else on sentence ends. '—' alone means none."""
    raw = str(cell or "")
    if re.search(r"<br\s*/?>|(^|\s)•", raw):  # the plugin table: one point per "<br>•" bullet (2026-11-13)
        bits = [clean(b) for b in re.split(r"<br\s*/?>|(?:^|\s)•\s", raw)]
        return [b.strip(" .•") for b in bits if b.strip(" .•") and b.strip(" .•") not in ("—", "-", "n/a", "none")]
    cell = clean(cell)
    if not cell or cell.strip() in ("—", "-", "n/a", "none"):
        return []
    parts = [p.strip() for p in cell.split(";")] if ";" in cell else re.split(r"(?<=[.)])\s+(?=[A-Z])", cell)
    return [p.strip(" .") for p in parts if p.strip(" .") and not p.strip().startswith("—")]


def heading_text(path):
    keys = sorted(path)
    return re.sub(r"^H\d\s*:\s*", "", path[keys[-1]]) if keys else ""


def context_perspective(blocks):
    sheets = {"Headings": [], "Contexts": [], "Angles": [], "Intents covered": [], "Additions": []}
    plugin = [b for b in blocks if b[0] == "table" and b[2] and re.match(r"^\s*heading\s*$", clean(b[2][0]), re.I)
              and any(re.match(r"^contexts?\b", clean(h), re.I) for h in b[2])]
    for _kind, _path, header, rows in plugin:  # Part 0: the user's plugin table, one row per heading (2026-11-13)
        cols = {comp: next((i for i, h in enumerate(header) if re.search(rx, clean(h), re.I)), None) for comp, rx in CP_FIELDS.items()}
        if cols.get("Contexts") is not None and cols.get("Angles") == cols["Contexts"]:
            cols["Angles"] = next((i for i, h in enumerate(header) if re.search(r"aspects|angles", clean(h), re.I)), None)
        for r in rows:
            r = (r + [""] * len(header))[: len(header)]
            h = clean(r[0])
            if not h:
                continue
            m = re.match(r"^\**\s*(H\d)\s*:\s*(.*)$", h)
            sheets["Headings"].append({"Item": m.group(2).strip("* ") if m else h.strip("* "), "Level": m.group(1) if m else ""})
            for comp, i in cols.items():
                if i is not None:
                    sheets[comp] += [{"Item": p, "Heading": h} for p in points(r[i])]
    if plugin:
        return sheets
    for kind, path, header, rows in (b for b in blocks if b[0] == "table"):
        if [h.lower() for h in header] != ["field", "analysis"]:
            continue
        h = heading_text(path)
        level = (re.match(r"^(H\d)", path[sorted(path)[-1]]) or [None, ""])[1] if path else ""
        sheets["Headings"].append({"Item": h, "Level": level})
        for r in rows:
            if len(r) < 2:
                continue
            for comp, rx in CP_FIELDS.items():
                if re.search(rx, r[0], re.I):
                    sheets[comp] += [{"Item": p, "Heading": h} for p in points(r[1])]
    return sheets


def attribute_rows(blocks):
    out = []
    for kind, path, header, rows in (b for b in blocks if b[0] == "table"):
        low = [h.lower() for h in header]
        if "attribute" not in low or re.search(GAPS_RX, heading_text(path), re.I):  # ISSUE-103: Gaps rows are not attributes
            continue
        for r in rows:
            r = (r + [""] * len(header))[: len(header)]
            out.append({**dict(zip(header, r)), "Section": heading_text(path)})
    return out


def entity_attributes(blocks):
    rows = []
    for r in attribute_rows(blocks):
        typ = next((v for k, v in r.items() if re.match(r"class|root", k, re.I)), "")
        rows.append({"Item": r.get("Attribute", ""), "Type": typ.split()[0] if typ else "",
                     **{k: v for k, v in r.items() if k != "Attribute"}})
    return {"Attributes": [r for r in rows if r["Item"]]}


def semantic_triples(blocks):
    rows = []
    for r in attribute_rows(blocks):
        tcol = next((k for k in r if re.search(r"triple", k, re.I)), None)
        if tcol and r[tcol]:
            keep = {k: v for k, v in r.items() if re.search(r"words on the page|block|context|value|intent", k, re.I)}
            rows.append({"Item": r[tcol], "Entity": r.get("Entity", ""), "Attribute": r.get("Attribute", ""), **keep, "Section": r["Section"]})
    return {"EAV": rows}


def keyword_segregator(md):
    rows, cluster, labels, decision = [], "", {}, ""
    for line in md.splitlines():
        s = line.strip()
        m = re.match(r"^#{2,4}\s+(.*)", s)
        if m:
            cluster, labels, decision = clean(m.group(1)), {}, ""
            continue
        if re.match(r"^intent\s*:", s, re.I):
            for part in re.split(r"\s*[·|]\s*", clean(s)):
                k, _, v = part.partition(":")
                if v:
                    labels[k.strip().lower()] = v.strip()
            continue
        if re.match(r"^heading decision\s*:", s, re.I):
            decision = clean(s.split(":", 1)[1])
            continue
        m = re.match(r"^[-*]\s+(.+?)(?:\s+\(([\d,.]+)\))?$", s)
        if m and cluster and labels:
            rows.append({"Item": clean(m.group(1)), "Volume": (m.group(2) or "").replace(",", ""), "Cluster": cluster,
                         "intent": labels.get("intent", ""), "context": labels.get("context", ""),
                         "perspective": labels.get("perspective", ""), "Heading decision": decision})
    return {"Queries": rows}


def kd_terms(blocks):
    """KD Terms (2026-11-13): every row of every table with a Term column is one item, whatever sub-domain heading it sits
    under; the sub-domain is kept in Section and every other column (Definition, Importance, Pages …) as meta."""
    rows_out = []
    for b in blocks:
        if b[0] != "table":
            continue
        header, rows = b[2], b[3]
        ci = next((i for i, h in enumerate(header) if re.fullmatch(r"\s*term\s*", h, re.I)), None)
        if ci is None:
            continue
        # ISSUE-133: a row with no Definition and no Importance is a group header, not a term; later rows keep it as Group
        di = [i for i, h in enumerate(header) if re.fullmatch(r"\s*(definition|importance)\s*(\(.*\))?\s*", h, re.I)]
        group = ""
        for r in rows:
            r = (r + [""] * len(header))[: len(header)]
            if r[ci] and len(di) == 2 and not any(r[i].strip() for i in di):
                group = r[ci]
                continue
            if r[ci]:
                rows_out.append({"Item": r[ci], **{h: v for i, (h, v) in enumerate(zip(header, r)) if i != ci},
                                 **({"Group": group} if group else {}),
                                 "Section": heading_text(b[1]) if b[1] else ""})
    return {"Terms": rows_out}


def by_sections(blocks, specs):
    sheets = {c: [] for c in specs}
    for comp, (hrx, colrx) in specs.items():
        for b in blocks:
            path = b[1]
            if not path or not re.search(hrx, heading_text(path), re.I):  # the section's own heading
                continue
            sec = heading_text(path)
            if b[0] == "table":
                header, rows = b[2], b[3]
                ci = next((i for i, h in enumerate(header) if colrx and re.search(colrx, h, re.I)), 0)
                # 2026-11-13: a frame's sub-role, and a section idea of the SEO implication table, is the item itself, so
                # each one gets its own placement instead of hiding in a side column of its role
                ci = next((i for i, h in enumerate(header) if re.fullmatch(r"\s*(sub-?role|section|content section.*)\s*", clean(h), re.I)), ci)
                for r in rows:
                    r = (r + [""] * len(header))[: len(header)]
                    if r[ci]:
                        sheets[comp].append({"Item": r[ci], **{h: v for i, (h, v) in enumerate(zip(header, r)) if i != ci}, "Section": sec})
            elif b[2] == 0 and re.match(r"^([-*]|\d+[.)])\s+|^[│├└]", b[3]):
                sheets[comp].append({"Item": re.sub(r"^([-*]|\d+[.)])\s+", "", b[3]).strip(), "Section": sec})
    return sheets


def write(sheets, out):
    from openpyxl import Workbook
    from openpyxl.styles import Font
    wb = Workbook()
    wb.remove(wb.active)
    for comp, rows in sheets.items():
        if not rows:
            continue
        ws = wb.create_sheet(comp[:31])
        cols = ["Item"] + [k for k in dict.fromkeys(k for r in rows for k in r) if k != "Item"]
        ws.append(cols)
        for c in ws[1]:
            c.font = Font(bold=True)
        for r in rows:
            ws.append([r.get(c, "") for c in cols])
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    wb.save(out)


def main(a):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    opt = lambda k, d=None: a[a.index(k) + 1] if k in a else d  # noqa: E731
    src, gpt, out, tag = a[1], opt("--gpt"), opt("--out"), opt("--tag", "")
    if gpt not in COMPONENTS or gpt == "AI Overview" or not out:
        sys.exit(__doc__)
    md = open(src, encoding="utf-8-sig", errors="replace").read()
    blocks = parse(md)
    miss = plugin_column_problems(blocks, gpt)
    if miss:
        sys.exit(f"{src}: the {gpt} plugin table is missing column(s) {miss} - rerun the step with the plugin's full table")
    if gpt == "Context & Perspective":
        sheets = context_perspective(blocks)
    elif gpt == "Entity & Attributes":
        sheets = entity_attributes(blocks)
    elif gpt == "Semantic Triples":
        sheets = semantic_triples(blocks)
    elif gpt == "Keyword Segregator":
        sheets = keyword_segregator(md)
    elif gpt == "KD Terms":
        sheets = kd_terms(blocks)
    else:
        sheets = by_sections(blocks, SECTION_SPECS[gpt])
    if gpt in FINDING_SPECS:
        sheets["Findings"] = [{**r, "Part": comp} for comp, rows in by_sections(blocks, FINDING_SPECS[gpt]).items() for r in rows]
    # --meta takes a comma-separated list, so a column name may not hold a comma
    sheets = {c: [{k.replace(",", " /"): v for k, v in r.items()} for r in rows] for c, rows in sheets.items()}
    write(sheets, out)
    # 2026-11-13: nothing outside the captured tables may vanish silently: name every section of the file that holds
    # table rows or list lines and gave the ledger nothing
    if gpt != "Context & Perspective":
        # ISSUE-104: Keyword Segregator rows name their heading in Cluster, not Section
        got = {clean(str(r.get(c) or "")) for rows in sheets.values() for r in rows for c in ("Section", "Cluster")}
        lost = {}
        for b in blocks:
            sec = heading_text(b[1]) if b[1] else ""
            n = len(b[3]) if b[0] == "table" else int(bool(b[0] != "table" and b[2] == 0 and re.match(r"^([-*]|\d+[.)])\s+", str(b[3]))))
            if n and sec not in got and clean(sec) not in got:
                if gpt == "Semantic Triples" and re.search(GAPS_RX, sec, re.I):  # ISSUE-37: the E&A hand-off of this file takes them
                    print(f"  TAKEN BY THE Entity & Attributes HAND-OFF: section '{sec}' ({n} row(s)) is its Findings sheet")
                    continue
                if gpt in KEPT_BY_IMPORT and re.search(KEPT_BY_IMPORT[gpt], sec, re.I):
                    print(f"  KEPT BY THE IMPORT: section '{sec}' ({n} row(s)) is in the ledger from `ledger.py aio-import`; not added twice")
                    continue
                lost[sec] = lost.get(sec, 0) + n
        for sec, n in lost.items():
            print(f"  NOT IN THE LEDGER: section '{sec or '(top)'}' has {n} row(s) or list line(s) that no sheet took - "
                  f"move them into the plugin table, or add them as a `finding` source")
    kinds = dict(COMPONENTS[gpt])
    suffix = f" — {tag}" if tag else ""
    print(f"{out}: " + ", ".join(f"{c} {len(r)} rows" for c, r in sheets.items()))
    print("Next, from the koray scripts folder:")
    print(f'  python ledger.py split ledger.json "{out}" --gpt "{gpt}" --out sections' + (f" --tag {tag}" if tag else ""))
    for comp, rows in sheets.items():
        if comp == "Findings":  # not a component: its own source name, so gpt_of() does not hold it to COMPONENTS
            if rows:
                extra = [k for k in dict.fromkeys(k for r in rows for k in r) if k != "Item"]
                print(f'  python ledger.py add ledger.json --name "{gpt} findings{suffix}" --kind finding --file "{out}" '
                      f'--sheet "Findings" --col "Item" --meta "{",".join(extra)}"')
            continue
        if not rows:
            print(f'  ABSENT: "{gpt}: {comp}{suffix}" has no rows — record it in absent_components with a note')
            continue
        extra = [k for k in dict.fromkeys(k for r in rows for k in r) if k not in ("Item",)]
        flags = ""
        if comp == "Attributes" and gpt == "Entity & Attributes":
            flags = ' --type-col "Type"'
            extra = [k for k in extra if k != "Type"]
        if comp == "Queries":
            flags = ' --group-col "Cluster"'
            extra = [k for k in extra if k != "Cluster"]
        meta = f' --meta "{",".join(extra)}"' if extra else ""
        print(f'  python ledger.py add ledger.json --name "{gpt}: {comp}{suffix}" --kind {kinds[comp]} --file "{out}" '
              f'--sheet "{comp[:31]}" --col "Item"{flags}{meta}')


if __name__ == "__main__":
    main(sys.argv)
