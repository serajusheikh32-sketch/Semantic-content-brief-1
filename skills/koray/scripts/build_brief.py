#!/usr/bin/env python3
"""Build a Koray content brief .xlsx from JSON — only if validation passes.

Usage:
  python build_brief.py brief.json output.xlsx --ledger ledger.json [--ownership ownership.json] [--links links.json]
                        [--facts project_facts.json] [--rules koray_rules.txt]

Building is the delivery run: it needs the confirmed pre-build gate and the six final questions (K106, K107).

Sheets: Content Brief (5 columns: Contextual Vector, Headings Level, Article Methodology, Visual Semantics, Contextual Connection), Centerpiece (U-67, U-68), Writer Rules (pasted once per chat), Edit Map, Citation Placement (which writer line serves which engine), Competitor Read (with language and reading level, U-84), Why They Rank (U-83), Row Data (full steps) (every row field, for the writer skill), Link Plan, Fact Register, Claim Map, Coverage, Answer Trace, (Section Map in UPDATE mode), Reference, QA.
"""
import json
import os
import sys

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from validate_brief import brief_review_ids, load_rules, run_checks, writer_cell, visual_cell, norm  # noqa: E402
from ledger import ANSWER_KINDS  # noqa: E402
import re  # noqa: E402

# Writer Rules (U-59): the generic instructions, written once. The writer pastes them once per chat, then one row at a time.
WRITER_RULES = [
    ("How to use this brief", "Paste these Writer Rules once at the start of the chat, then paste one row at a time (heading + Article Methodology). "
     "Each row says: Max words, Answers (the one question and what the reader leaves with), Not here, Plan, Terms. The Plan is the order of "
     "ideas, not a list of sentences: one sentence may cover several Plan points."),
    ("First sentence (L43-02, L67-07, L69-04)", "Answer the heading directly. Repeat the heading's main noun and verb. No may, might, can or should "
     "in that sentence. After it: present tense for agreed facts, can/may for research findings, should + you for advice (L71-01)."),
    ("The entity after the first sentence (U-57)", "Use the short form ({short}) or a pronoun. Use the full name ({entity}) only where the sentence "
     "would be unclear without it. List items keep their head noun."),
    ("Terms", "Use each listed term once, inside the sentence where it belongs — never as a list, never tacked on. A row's terms stay in that section."),
    ("[Passage, confirmed]", "State the entity, attribute and value in one sentence that still makes sense on its own, value word for word, "
     "the statement first and the evidence second. Say it once; do not restate it in another sentence."),
    ("[Passage, with conditions]", "State the value together with its conditions (place, months, year, sample) in the same sentence, never without them."),
    ("Open slot (U-69)", "The AI Overview showed no source for this fact. Make it the clearest self-contained sentence on the page: entity, "
     "value with its unit and condition, the statement first and the evidence second. A VERIFY value stays unstated until confirmed."),
    ("Place and range (U-70, U-71)", "A condition at a place names the place and its measure in the same sentence (Gorak Shep, 5,164 m; the Leeds branch). "
     "A range is written with its reason (depending on the survey, the month or the group size), never alone."),
    ("[VERIFY]", "Do not publish this value as a definitive answer until it is confirmed. Leave it marked for the editor."),
    ("[our data]", "Put the data point inside the sentence whose claim it supports, as its evidence. Never a separate sentence that only shows "
     "experience, and never in another section."),
    ("[DATA NEEDED]", "Leave a visible placeholder. Never invent a name, credential, number, date or price."),
    ("Not here", "Those topics are explained under the named heading or page. Do not explain them here; a one-clause mention only when the Plan asks for it."),
    ("Ending (L19-04, U-93)", "The last Plan point says which fact the section ends on and which word of the next heading sits inside "
     "that fact. Write that fact as the section's last sentence. Never add a separate sentence that links, sums up or points to what "
     "comes next ('the next question is…', 'Eight highlights give…'): end on the fact, a quote, a number or a caption."),
    ("Style (U-58 targets)", "About {sent} words per sentence on average; address the reader as '{voice}'; one idea per sentence; everyday words "
     "around the entity words. No filler and no AI-sign words (delve, embark, unlock, nestled, journey of a lifetime, in today's world)."),
    ("Human voice (U-228)", "Grammar and spelling stay correct. Vary sentence length: a short plain sentence among the long ones. Name the "
     "entity once, then use a pronoun or a synonym. Name each source with its role inside the sentence ('Dr. Courtenay Moore, a urologist "
     "with the Cleveland Clinic, suggests…'), and our own people the same way. Where the evidence is thin, say so. At most one sentence "
     "in twenty opens with Moreover, Furthermore or Additionally. draft_check.py D18, D19 and D20w measure it."),
    ("Simple language — {level} (U-85)", "Write so a reader at CEFR {level} understands every sentence on the first read: common everyday "
     "words (use, start, about, many, help — not utilize, commence, approximately, numerous, facilitate), short sentences, one idea per "
     "sentence, active voice, no idioms or flowery adjectives (breathtaking, unparalleled, myriad). A term the reader needs (a permit name, "
     "acclimatization, an altitude) stays word for word: explain it once in plain words where it first appears. Simple never removes a "
     "term, an n-gram, a Passage value or the first-sentence rule above."),
    ("Never", "No links or URLs in the text (they come from the Contextual Connection column). Never name a competitor. Never repeat an "
     "explanation another section owns."),
    ("Visual Semantics (U-63 to U-66)", "Build the component in the Visual Semantics column exactly as written: its columns, its values word "
     "for word with their conditions, the sentence before and after it, the image file name and alt text. Never add a value, row or claim "
     "that is not in the cell. The visual only shows a value; its explanation stays in the value's home section (U-49, U-50)."),
    ("Sibling rows", "Rows of one kind (months, list items, questions under FAQs) share a structure, not sentences: no reused opening, "
     "verdict or closing line (L77-04, L85-04)."),
]

FILLS = {"MC": "FFFFFF", "BORDER": "FFE699", "SC": "E2EFDA"}
HEADERS = ["Contextual Vector", "Headings Level", "Article Methodology", "Visual Semantics", "Contextual Connection"]
THIN = Side(style="thin", color="BFBFBF")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)


def header(ws, cols, widths):
    ws.append(cols)
    for c in ws[1]:
        c.font = Font(name="Arial", bold=True, color="FFFFFF", size=11)
        c.fill = PatternFill("solid", fgColor="1F3864")
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = BORDER
    for i, w in enumerate(widths):
        ws.column_dimensions[chr(65 + i)].width = w
    ws.freeze_panes = "A2"


def body_row(ws, values, fill="FFFFFF", bold_first=False):
    from ledger import safe_cell
    ws.append([safe_cell("; ".join(map(str, v)) if isinstance(v, (list, tuple)) else
                         "; ".join(f"{a}: {b}" for a, b in v.items()) if isinstance(v, dict) else v) for v in values])
    for c_ in ws[ws.max_row]:
        if c_.data_type == "f":
            c_.data_type = "s"  # text from the user's data is never turned into a spreadsheet formula
    r = ws.max_row
    for i, c in enumerate(ws[r]):
        c.font = Font(name="Arial", size=10, bold=(bold_first and i == 0))
        c.alignment = Alignment(vertical="top", wrap_text=True)
        c.fill = PatternFill("solid", fgColor=fill)
        c.border = BORDER
    return r


def build(data, out, results, rules=None, ledger=None):
    wb = Workbook()
    ws = wb.active
    ws.title = "Content Brief"
    header(ws, HEADERS, [42, 16, 85, 60, 48])
    for row in data["rows"]:
        steps = row.get("steps", [])
        method = writer_cell(row) or "\n".join(f"{i}. {s}" for i, s in enumerate(steps, 1))
        level = row.get("level", "")
        r = body_row(ws, [row.get("vector", ""), level, method, visual_cell(row) or None, row.get("connection") or None],
                     FILLS.get(row.get("zone", "MC"), "FFFFFF"),
                     bold_first=level.startswith(("H1", "H2")))
        ws.cell(r, 2).alignment = Alignment(horizontal="center", vertical="top", wrap_text=True)
        if row.get("unwritten"):
            ws.cell(r, 5).font = Font(name="Arial", size=10, bold=True, color="C00000")

    page, st = data.get("page") or {}, data.get("style_targets") or {}
    wr = wb.create_sheet("Writer Rules", 1)
    header(wr, ["Rule", "What the writer does"], [34, 120])
    fill = {"short": ", ".join(f"'{s}'" for s in page.get("entity_short") or []) or "the short form",
            "entity": page.get("central_entity") or "the Central Entity", "sent": st.get("avg_sentence_words", "the target number of"),
            "voice": st.get("voice", "you"), "level": st.get("reading_level") or "B1-B2"}
    for name, text in WRITER_RULES:
        body_row(wr, [name.format(**fill), text.format(**fill)], bold_first=True)

    # Edit Map (U-60): per section, what it explains, what it only mentions, what is locked, and that the rest is free to rewrite.
    em = wb.create_sheet("Edit Map")
    header(em, ["Row", "Heading", "Explains in full (only here)", "May only mention", "Locked — do not change", "Everything else"],
           [6, 40, 48, 40, 48, 18])
    claims = data.get("claims") or []
    facts = [str(f.get("value")) for f in data.get("facts", []) if str(f.get("value") or "").strip()]
    for i, row in enumerate(data["rows"], 1):
        cell = writer_cell(row).lower()
        full = [c.get("claim", "") for c in claims if str(c.get("home_row")) == str(i)]
        ment = [f"{c.get('claim', '')} ({u.get('use', '')})" for c in claims for u in c.get("uses") or [] if str(u.get("row")) == str(i)]
        lock = list(dict.fromkeys([str(t) for t in (row.get("writer") or {}).get("terms") or []] +
                                  [str(t) for t in row.get("section_terms") or []] +
                                  [m.group(1) for s in row.get("steps") or [] for m in [re.search(r"Confirmed value:\s*(.+?)\.(\s|$)", str(s))] if m] +
                                  [v for v in facts if norm(v) and norm(v) in cell] +
                                  [str(t) for t in (row.get("writer") or {}).get("fixed_text") or []]))
        body_row(em, [i, row.get("vector", ""), "; ".join(full) or "—", "; ".join(ment) or "—", "; ".join(lock) or "—", "free to rewrite"],
                 FILLS.get(row.get("zone", "MC"), "FFFFFF"))

    # Citation Placement (2026-12-10): which writer line serves which engine, for every pattern placed in a row
    from expert_checks import load_patterns, pattern_line, row_ref
    lib, n = load_patterns(), len(data["rows"])
    placed_patterns = [(pid, v, row_ref(v, n)) for pid, v in sorted(((data.get("expert") or {}).get("patterns") or {}).items())]
    if any(i for _p, _v, i in placed_patterns):
        ci = wb.create_sheet("Citation Placement")
        header(ci, ["Engine", "Pattern", "Row", "Heading", "Writer plan line"], [34, 70, 6, 40, 80])
        for pid, v, i in placed_patterns:
            if i:
                pat = lib.get(pid) or {}
                body_row(ci, [pat.get("engines", ""), f"{pid}: {pat.get('pattern', '')}", i, data["rows"][i - 1].get("vector", ""),
                              pattern_line(v, data["rows"]) or ""])

    # Competitor Read (U-58): full-body reads of the competitor pages and the style targets taken from them.
    cr = wb.create_sheet("Competitor Read")
    cols = ["url", "read", "words", "keyword_per_100", "avg_sentence_words", "openings", "repeats", "coverage_gaps",
            "robotic_words", "intent_met", "schema", "aio_passages", "language", "reading_level", "hard_words"]
    header(cr, ["Page", "Read", "Words", "Keyword /100 words", "Avg sentence", "Section openings", "Repeats and conflicts", "Coverage gaps",
                "Robotic words", "Intent met", "Schema", "AI Overview passages", "Language (U-84)", "Reading level (CEFR estimate)",
                "Advanced words they use"], [36, 9, 8, 11, 10, 30, 36, 36, 22, 16, 22, 36, 16, 14, 36])
    for x in data.get("competitor_read") or []:
        body_row(cr, [x.get(k, "") if not isinstance(x.get(k), list) else "; ".join(map(str, x.get(k))) for k in cols])
    if st:
        body_row(cr, ["STYLE TARGETS (our page; skill thresholds, not Koray rules)", "", "", st.get("keyword_per_100_max", ""),
                      st.get("avg_sentence_words", ""), "", "", "", "", "", "", f"voice: {st.get('voice', '')}", "",
                      f"OUR TARGET: {st.get('reading_level', '')} (U-85)", ""], "DDEBF7", bold_first=True)

    if data.get("why_rank"):  # Why They Rank (U-83): system by system, what likely helps each competitor and what we do
        import why_rank as WR
        WR.write_sheet(wb, data["why_rank"], header, body_row)

    cp = data.get("centerpiece") or {}
    if cp:  # Centerpiece (U-67, U-68): research and decision, read before the H1 row's visual
        cs = wb.create_sheet("Centerpiece")
        header(cs, ["Part", "Item", "Detail"], [22, 45, 90])
        body_row(cs, ["Intents (query augmentation)", "; ".join(cp.get("intents") or []), ""], "DDEBF7", bold_first=True)
        for c in cp.get("competitors") or []:
            body_row(cs, ["Competitor above the fold", c.get("url", ""), f"{c.get('method', '')}: " + "; ".join(c.get("elements") or [])])
        body_row(cs, ["Common elements", "; ".join(cp.get("common") or []), cp.get("fewer_reason") or ""], "DDEBF7", bold_first=True)
        for e in cp.get("elements") or []:
            body_row(cs, ["Centerpiece element", e.get("element", ""), f"intent: {e.get('intent', '')}; attributes: " + "; ".join(e.get("attributes") or [])], "E2EFDA")
        for d in cp.get("drop") or []:
            body_row(cs, ["Dropped element", d.get("element", ""), d.get("reason", "")])
        pl = cp.get("placement") or {}
        body_row(cs, ["Placement", pl.get("position", ""), f"centrality: {pl.get('centrality', '')}; size: {pl.get('size', '')}"], bold_first=True)
        mon = cp.get("monitor") or {}
        m = mon.get("metrics"); m = "; ".join(m) if isinstance(m, list) else (m or "")
        body_row(cs, ["Monitor (click data)", m, f"review after: {mon.get('review_after', '')}; revise when: {mon.get('trigger', '')}"], bold_first=True)

    rd = wb.create_sheet("Row Data")
    header(rd, ["Row", "Heading", "Level", "Zone", "Word limit", "Do NOT cover", "Non-commodity", "Attributes",
                "Owner", "Contextual layer", "Queries placed here", "Update action", "Section", "Section terms (stay in this section)", "List item",
                "Full steps (for the checks and the editor; the writer reads the Article Methodology cell)"],
           [6, 40, 12, 9, 10, 40, 45, 35, 25, 35, 45, 12, 14, 40, 9, 90])
    placed = {}
    for q in data.get("queries", []):
        placed.setdefault(str(q.get("placed_in", "")).strip(), []).append(str(q.get("query", "")))
    for i, row in enumerate(data["rows"], 1):
        body_row(rd, [i, row.get("vector", ""), row.get("level", ""), row.get("zone", ""), row.get("word_limit", ""),
                      "; ".join(row.get("do_not_cover", []) or []), row.get("non_commodity", ""),
                      "; ".join(row.get("attributes", []) or []), row.get("owner", ""), row.get("contextual_layer", ""),
                      "; ".join(placed.get(str(i), [])), row.get("update_action", ""), row.get("section", ""),
                      "; ".join(str(t) for t in row.get("section_terms", []) or []), "yes" if row.get("list_item") else "",
                      "\n".join(f"{k}. {s}" for k, s in enumerate(row.get("steps", []) or [], 1))],
                 FILLS.get(row.get("zone", "MC"), "FFFFFF"))

    lp = wb.create_sheet("Link Plan")
    header(lp, ["Heading", "Anchor → Target", "Annotation text (sentence around anchor)",
                "Word limit", "Do NOT cover (belongs to target)", "Target status"], [36, 40, 55, 12, 50, 14])
    for row in data["rows"]:
        if (row.get("connection") or "").strip():
            r = body_row(lp, [row.get("vector", ""), row.get("connection", ""), row.get("annotation", ""),
                              row.get("word_limit", ""), "; ".join(row.get("do_not_cover", []) or []),
                              "unwritten (red)" if row.get("unwritten") else "live"])
            if row.get("unwritten"):
                lp.cell(r, 6).font = Font(name="Arial", size=10, bold=True, color="C00000")

    fr = wb.create_sheet("Fact Register")
    header(fr, ["Entity", "Attribute", "Value", "Source / verify with", "Last checked", "Status (verified / conflict / unverified)",
                "Publish (state / with conditions / hold)", "Conditions (place, months, year, sample, definition)"], [30, 30, 30, 50, 14, 22, 22, 45])
    for f in data.get("facts", []):
        st_, pub = str(f.get("status") or "").lower(), str(f.get("publish") or "").lower()
        body_row(fr, [f.get("entity", ""), f.get("attribute", ""), f.get("value", ""),
                      f.get("source", ""), f.get("last_checked", ""), f.get("status", ""), f.get("publish", ""), f.get("conditions", "")],
                 "F8CBAD" if pub == "hold" else ("FFE699" if st_ != "verified" or pub == "with conditions" else "FFFFFF"))
    # Claim Map (U-50, U-51): the page's argument, and the one row where each claim is explained in full.
    cm = wb.create_sheet("Claim Map")
    header(cm, ["Claim", "Home row", "Home heading (explained in full here only)", "Markers (values, quotes, phrases)",
                "Other rows that may carry it (use — reason)"], [55, 9, 42, 36, 60])
    body_row(cm, ["PAGE THESIS: " + str((data.get("page") or {}).get("thesis") or ""), "", "", "", ""], "DDEBF7")
    vecs = {str(i): r.get("vector", "") for i, r in enumerate(data["rows"], 1)}
    for c in data.get("claims", []) or []:
        uses = "; ".join(f"row {u.get('row')} ({vecs.get(str(u.get('row')), '')}): {u.get('use', '')} — {u.get('reason', '')}"
                         for u in c.get("uses") or [])
        body_row(cm, [c.get("claim", ""), c.get("home_row", ""), vecs.get(str(c.get("home_row")), ""),
                      "; ".join(str(m) for m in c.get("markers") or []), uses or "none — explained only in its home row"])
    if data.get("pagewide_terms"):
        pw = wb.create_sheet("Page-wide Terms")
        header(pw, ["Term (use across the whole page, word for word)"], [60])
        for t in data["pagewide_terms"]:
            body_row(pw, [t])

    cv = wb.create_sheet("Coverage")
    header(cv, ["Item (from user's data)", "Kind / source", "Prominence", "Popularity", "Volume / clicks / impressions", "Relevance",
                "Type", "Placed in", "Heading / owner page", "Reason (Drop / gap)"], [45, 22, 11, 11, 16, 11, 9, 12, 46, 45])
    vec = {str(i): r.get("vector", "") for i, r in enumerate(data["rows"], 1)}
    for kind, items, key, src in (("query", data.get("queries", []), "query", "source"),
                                  ("attribute", data.get("attributes", []), "attribute", "type")):
        for q in items:
            pl = str(q.get("placed_in", "")).strip()
            where = vec.get(pl, pl[6:] if pl.startswith("OTHER:") else "")
            demand = " / ".join(f"{k} {q[k]}" for k in ("volume", "clicks", "impressions") if str(q.get(k) or "").strip())  # ISSUE-115
            body_row(cv, [q.get(key, ""), f"{kind} / {q.get('source', q.get(src, ''))}", q.get("prominence", ""), q.get("popularity", ""),
                          demand, q.get("relevance", ""), q.get("type", "") if kind == "attribute" else "", pl, where, q.get("reason", "")],
                     "F8CBAD" if pl == "Drop" else ("FFE699" if pl == "GAP" else ("F2F2F2" if pl.startswith("OTHER:") else "FFFFFF")))

    # Answer Trace (U-42): placed is not answered. Every placed item, the step that carries it and the part the row leaves open.
    at = wb.create_sheet("Answer Trace")
    header(at, ["Item (from user's data)", "Kind / source", "Row", "Heading", "Answered by step", "Not answered by this row"], [45, 26, 7, 42, 30, 50])
    for s in (ledger or {}).get("sources", []):
        if s.get("kind") not in ANSWER_KINDS:
            continue
        for it in s.get("items", []):
            pl = str(it.get("placed_in") or "").strip()
            if not pl.isdigit():
                continue
            ans, gap = str(it.get("answer") or ""), str(it.get("answer_gap") or "")
            body_row(at, [it.get("item", ""), f"{s.get('kind')} / {s.get('name', '')}", pl, vec.get(pl, ""), ans, gap],
                     "F8CBAD" if not ans else ("FFE699" if gap else "FFFFFF"))

    if str(data.get("mode") or "").lower() == "update":
        sm = wb.create_sheet("Section Map")
        header(sm, ["Old heading (live page)", "Action", "New row", "New heading / target", "Note"], [45, 12, 10, 50, 45])
        for sct in data.get("existing_sections", []):
            nr = str(sct.get("new_row", ""))
            body_row(sm, [sct.get("heading", ""), sct.get("action", ""), nr, vec.get(nr, sct.get("target", "")), sct.get("note", "")])

    rs = wb.create_sheet("Reference")
    rs.column_dimensions["A"].width = 34
    rs.column_dimensions["B"].width = 110
    ref = list(data.get("reference", []))
    ref.append(["ROW COLORS", "White = Main Content | Yellow = Contextual Border | Green = Supplementary Content | Red link text = target page not written yet"])
    for item in ref:
        item = list(item) + ["", ""]
        rs.append([item[0], item[1]])
        r = rs.max_row
        rs.cell(r, 1).font = Font(name="Arial", size=10, bold=True, color="1F3864")
        rs.cell(r, 2).font = Font(name="Arial", size=10)
        for c in rs[r]:
            c.alignment = Alignment(vertical="top", wrap_text=True)

    qa = wb.create_sheet("QA")
    header(qa, ["Check", "Type", "Status", "Detail"], [10, 12, 10, 110])
    colors = {"PASS": "E2EFDA", "FIXED": "E2EFDA", "N/A": "F2F2F2", "WARN": "FFE699", "FAIL": "F8CBAD"}
    for r in results:
        body_row(qa, [r["id"], "auto", r["status"], r["detail"]], colors.get(r["status"], "FFFFFF"))
    rv = data.get("rule_review") or {}
    pv = rv.get("PASS") or {}
    st = {i: ("PASS", str(pv.get(i) or "") if isinstance(pv, dict) else "") for i in pv}
    for k in ("FIXED", "N/A"):
        for i, n in (rv.get(k) or {}).items():
            st[i] = (k, n)
    texts = {r["id"]: r["text"] for r in rules or []}
    for i in brief_review_ids(rules or [], data):
        s_, n = st.get(i, ("OPEN", ""))
        body_row(qa, [i, "review", s_, texts.get(i, "") + (f" — {n}" if n else "")], colors.get(s_, "F8CBAD"))

    fc = wb.create_sheet("Final Check")
    header(fc, ["Question", "Answer", "Evidence"], [50, 40, 100])
    for x in data.get("final_check", []):
        body_row(fc, [x.get("question", ""), x.get("answer", ""), x.get("evidence", "")])
    body_row(fc, ["Confirmed by the user", "yes" if data.get("final_check_confirmed") else "no", ""])
    wb.save(out)


def main(argv):
    if len(argv) < 3:
        sys.exit(__doc__)
    data = json.load(open(argv[1], encoding="utf-8-sig"))
    import validate_brief as VBm
    VBm.TEXT_DIR = argv[argv.index("--texts") + 1] if "--texts" in argv else os.path.dirname(os.path.abspath(argv[1]))
    VBm.BRIEF_PATH = os.path.abspath(argv[1])  # 1.4.1: K236 must know which brief is this one, or it compares the brief with itself
    rules = load_rules(argv[argv.index("--rules") + 1] if "--rules" in argv else None)

    def opt(k, default):
        return json.load(open(argv[argv.index(k) + 1], encoding="utf-8-sig")) if k in argv else default
    led = opt("--ledger", None)
    results = run_checks(data, opt("--ownership", {}), opt("--facts", []), opt("--links", None), led, rules, final=True)
    errors = [r for r in results if r["status"] == "FAIL"]
    for r in results:
        print(f"[{r['status']}] {r['id']}: {r['detail']}")
    if errors:
        sys.exit(f"\nNOT BUILT — fix {len(errors)} error(s) above and run again.")
    build(data, argv[2], results, rules, led)
    print(f"\nSaved {argv[2]}")


if __name__ == "__main__":
    import json as _json
    try:
        main(sys.argv)
    except FileNotFoundError as _e:
        sys.exit(f"ERROR: file not found: {_e.filename} — check the path")
    except _json.JSONDecodeError as _e:
        sys.exit(f"ERROR: not valid JSON ({_e.msg} at line {_e.lineno}, column {_e.colno}) — fix the file or rebuild it "
                 f"with the script that wrote it")
