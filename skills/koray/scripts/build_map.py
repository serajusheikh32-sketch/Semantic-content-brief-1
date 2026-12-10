#!/usr/bin/env python3
"""Build a Koray topical map .xlsx (and ownership.json for the koray brief skill) — only if validation passes.

Usage: python build_map.py map.json output.xlsx [ownership_out.json] [--rules koray_rules.txt] --ledger ledger.json
Also writes pages.json (URL → H1) and links.json (page → its links: target, anchor, position, status) next to the
ownership file. The brief workflow reads all three, so a brief can never link differently from the map (U-17).
"""
import json
import os
import sys

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from validate_map import load_rules, map_review_ids, run_checks  # noqa: E402

THIN = Side(style="thin", color="BFBFBF")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
STATUS_FILL = {"Black": ("262626", "FFFFFF"), "Orange": ("F4B183", "000000"), "Yellow": ("FFE699", "000000"),
               "Blue": ("9DC3E6", "000000"), "Green": ("A9D18E", "000000")}
SECTION_FILL = {"Core": "FFFFFF", "Outer": "F2F2F2"}


def sheet(wb, title, cols, widths, first=False):
    ws = wb.active if first else wb.create_sheet(title)
    ws.title = title
    ws.append(cols)
    for c in ws[1]:
        c.font = Font(name="Arial", bold=True, color="FFFFFF", size=10)
        c.fill = PatternFill("solid", fgColor="1F3864")
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = BORDER
    for i, w in enumerate(widths):
        ws.column_dimensions[chr(65 + i) if i < 26 else "A" + chr(39 + i)].width = w
    ws.freeze_panes = "B2"
    return ws


def put(ws, values, fill="FFFFFF"):
    from ledger import safe_cell
    ws.append([safe_cell(v) for v in values])
    for c_ in ws[ws.max_row]:
        if c_.data_type == "f":
            c_.data_type = "s"  # text from the user's data is never turned into a spreadsheet formula
    r = ws.max_row
    for c in ws[r]:
        c.font = Font(name="Arial", size=10)
        c.alignment = Alignment(vertical="top", wrap_text=True)
        c.fill = PatternFill("solid", fgColor=fill)
        c.border = BORDER
    return r


LEDGER = None


def build(d, out, results, rules=None):
    wb = Workbook()
    s = sheet(wb, "Setup", ["Item", "Value"], [30, 110], first=True)
    for k, v in d.get("setup", {}).items():
        put(s, [k, v])

    af = sheet(wb, "Attribute Filter", ["Attribute", "Type (Root / Rare / Unique)", "Prominence", "Prominence evidence", "Popularity",
                                        "Popularity evidence", "Relevance", "Relevance evidence", "Primary (all 3 yes)", "Decision", "Reason / lecture"],
               [34, 14, 11, 34, 11, 30, 11, 34, 10, 10, 50])
    for a in d.get("attribute_filter", []):
        prim = all(str(a.get(f, "")).lower() == "yes" for f in ("prominence", "popularity", "relevance"))
        put(af, [a.get("attribute"), a.get("type", ""), a.get("prominence", ""), a.get("prominence_evidence", ""), a.get("popularity", ""),
                 a.get("popularity_evidence", ""), a.get("relevance", ""), a.get("relevance_evidence", ""), "primary" if prim else "",
                 a.get("decision", ""), a.get("reason", "")])

    cols = ["ID", "Section", "Layer", "Parent", "Raw pair (entity + attribute)", "Processed title", "URL",
            "Macro context", "Node type", "Page type", "Owned attributes", "Meta description (heading order)",
            "Image file", "Alt text", "Quality node", "Batch", "Priority", "Status", "Rules", "YMYL / expert author",
            "Layout and function (U-72)"]
    tm = sheet(wb, "Topical Map", cols, [8, 9, 8, 8, 30, 42, 34, 34, 16, 13, 36, 55, 22, 36, 9, 7, 8, 9, 14, 14, 48])
    by_id = {n["id"]: n for n in d["nodes"]}
    owned = {}
    for o in d.get("ownership", []):
        owned.setdefault(o["owner"], []).append(o["attribute"])
    for n in d["nodes"]:
        r = put(tm, [n["id"], n["section"], n["layer"], n.get("parent", ""), n["raw_pair"], n["title"], n["url"],
                     n["macro_context"], n.get("node_type", ""), n.get("page_type", ""), "; ".join(owned.get(n["id"], [])),
                     n.get("meta_description", ""), n.get("image_file", ""), n.get("alt_text", ""),
                     "Yes" if n.get("quality_node") else "", n.get("batch", ""), n.get("priority", ""),
                     n.get("status", "Black"), n.get("rules", n.get("lectures", "")),
                     "YMYL — expert author" if n.get("expert_author_required") else "", n.get("layout", "")], SECTION_FILL.get(n["section"], "FFFFFF"))
        bg, fg = STATUS_FILL.get(n.get("status", "Black"), ("FFFFFF", "000000"))
        cell = tm.cell(r, 18)
        cell.fill = PatternFill("solid", fgColor=bg)
        cell.font = Font(name="Arial", size=10, bold=True, color=fg)

    h3 = sheet(wb, "H3-only Topics", ["Topic", "Covered as H3 on", "Reason (L9: no demand / no depth / too strong SERP)"], [40, 40, 70])
    for t in d.get("h3_topics", []):
        put(h3, [t["topic"], f"{t['parent_page']} {by_id[t['parent_page']]['url']}", t.get("reason", "")])

    ow = sheet(wb, "Ownership", ["Attribute / question", "Owner node", "Owner URL", "Other pages may only TOUCH it"], [45, 12, 40, 50])
    for o in d.get("ownership", []):
        put(ow, [o["attribute"], o["owner"], by_id[o["owner"]]["url"], o.get("touch_pages", "")])

    lk = sheet(wb, "Link Map", ["From", "To", "From URL", "To URL", "Position now (MC-H2 / MC-H3 / SC / WAIT)", "Target status",
                                "Position once target is live", "Anchor", "Reason"], [8, 8, 34, 34, 16, 12, 16, 36, 55])
    for l in d.get("links", []):
        st_ = "live" if by_id[l["to"]].get("status") == "Green" else "unwritten"
        put(lk, [l["from"], l["to"], by_id[l["from"]]["url"], by_id[l["to"]]["url"], l.get("position", ""), st_,
                 l.get("when_live", "") or l.get("position", ""), l.get("anchor", ""), l.get("reason", "")],
            "FFFFFF" if st_ == "live" else "FCE4D6")

    if d.get("existing_pages"):
        ex = sheet(wb, "Existing Pages", ["Live URL", "Action", "Mapped node", "Notes (clicks/impressions, redirect target)"], [45, 12, 12, 70])
        for e in d["existing_pages"]:
            put(ex, [e["url"], e["action"], e.get("node", ""), e.get("notes", "")])

    if d.get("why_rank"):  # U-83: why each competitor site likely ranks and what the map does about it
        import why_rank as WR

        def _hdr(ws, cols, widths):
            ws.append(cols)
            for c in ws[1]:
                c.font = Font(name="Arial", bold=True, color="FFFFFF", size=10)
                c.fill = PatternFill("solid", fgColor="1F3864")
                c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
                c.border = BORDER
            for i, w in enumerate(widths):
                ws.column_dimensions[chr(65 + i)].width = w
            ws.freeze_panes = "B2"

        def _row(ws, values, fill="FFFFFF", bold_first=False):
            r = put(ws, values, fill)
            if bold_first:
                ws.cell(r, 1).font = Font(name="Arial", size=10, bold=True)
            return r
        WR.write_sheet(wb, d["why_rank"], _hdr, _row)

    qa = sheet(wb, "QA", ["Check", "Type", "Status", "Detail"], [8, 10, 10, 110])
    colors = {"PASS": "E2EFDA", "FIXED": "E2EFDA", "N/A": "F2F2F2", "WARN": "FFE699", "FAIL": "F8CBAD"}
    for r in results:
        put(qa, [r["id"], "auto", r["status"], r["detail"]], colors.get(r["status"], "FFFFFF"))
    rv = d.get("rule_review") or {}
    pv = rv.get("PASS") or {}
    st = {i: ("PASS", str(pv.get(i) or "") if isinstance(pv, dict) else "") for i in pv}
    for k in ("FIXED", "N/A"):
        for i, n in (rv.get(k) or {}).items():
            st[i] = (k, n)
    texts = {r["id"]: r["text"] for r in rules or []}
    for i in map_review_ids(rules or []):
        s_, n = st.get(i, ("OPEN", ""))
        put(qa, [i, "review", s_, texts.get(i, "") + (f" — {n}" if n else "")], colors.get(s_, "F8CBAD"))

    sf = sheet(wb, "SERP & Frames", ["Item (from the user's GPT)", "Kind", "Mapped to", "Reason (for Drop)"], [55, 16, 20, 55])
    for x in d.get("serp_findings", []):
        put(sf, [x.get("finding", ""), "SERP finding", x.get("placed_in", ""), x.get("reason", "")])
    for x in d.get("frames", []):
        put(sf, [f"{x.get('frame', '')}: {x.get('element', '')}", "frame element", x.get("placed_in", ""), x.get("reason", "")])
    for src in (LEDGER or {}).get("sources", []):  # the GPT data now lives in the Data Ledger; show it here too
        if str(src.get("name", "")).startswith(("SERP Analysis", "Frame Semantics")):
            for it in src.get("items", []):
                put(sf, [it.get("item", ""), src.get("name"), it.get("placed_in", ""), it.get("reason", "")])

    leg = sheet(wb, "Legend", ["Item", "Meaning"], [20, 100])
    for k, v in [("Status Black", "No brief yet (L12)"), ("Status Orange", "Brief ready"), ("Status Yellow", "Writing"),
                 ("Status Blue", "Written, scheduled"), ("Status Green", "Published"),
                 ("Row white / grey", "Core section / Outer section"), ("Batch 1", "Initial launch batch (≈20, L33)")]:
        put(leg, [k, v])
    wb.save(out)


def main(argv):
    if len(argv) < 3:
        sys.exit(__doc__)
    rules = load_rules(argv[argv.index("--rules") + 1] if "--rules" in argv else None)
    ledger = json.load(open(argv[argv.index("--ledger") + 1], encoding="utf-8-sig")) if "--ledger" in argv else None
    argv = [a for i, a in enumerate(argv) if a not in ("--rules", "--ledger") and (i == 0 or argv[i - 1] not in ("--rules", "--ledger"))]
    d = json.load(open(argv[1], encoding="utf-8-sig"))
    global LEDGER
    LEDGER = ledger
    res = run_checks(d, rules, ledger)
    for r in res:
        print(f"[{r['status']}] {r['id']}: {r['detail']}")
    errs = [r for r in res if r["status"] == "FAIL"]
    if errs:
        sys.exit(f"\nNOT BUILT — fix {len(errs)} error(s) above and run again.")
    build(d, argv[2], res, rules)
    by_id = {n["id"]: n for n in d["nodes"]}
    own_out = argv[3] if len(argv) > 3 else os.path.splitext(argv[2])[0] + "-ownership.json"
    json.dump({o["attribute"]: by_id[o["owner"]]["url"] for o in d.get("ownership", [])},
              open(own_out, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    pages_out = os.path.join(os.path.dirname(own_out) or ".", "pages.json")
    json.dump({n["url"]: n.get("h1") or n["title"] for n in d["nodes"]}, open(pages_out, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    links_out = os.path.join(os.path.dirname(own_out) or ".", "links.json")
    out_links = {n["url"]: [] for n in d["nodes"]}  # every page is listed, also one with no links yet
    for l in d.get("links", []):
        out_links.setdefault(by_id[l["from"]]["url"], []).append({
            "to": by_id[l["to"]]["url"], "anchor": l.get("anchor", ""), "position": l.get("position", ""),
            "when_live": l.get("when_live", "") or l.get("position", ""),
            "status": "live" if by_id[l["to"]].get("status") == "Green" else "unwritten", "reason": l.get("reason", "")})
    json.dump(out_links, open(links_out, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print(f"\nSaved {argv[2]}, {own_out}, {pages_out} and {links_out}")


if __name__ == "__main__":
    import json as _json
    try:
        main(sys.argv)
    except FileNotFoundError as _e:
        sys.exit(f"ERROR: file not found: {_e.filename} — check the path")
    except _json.JSONDecodeError as _e:
        sys.exit(f"ERROR: not valid JSON ({_e.msg} at line {_e.lineno}, column {_e.colno}) — fix the file or rebuild it "
                 f"with the script that wrote it")
