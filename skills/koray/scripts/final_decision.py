#!/usr/bin/env python3
"""Final Decision for Content Brief (the user's request, 2026-11-13).

One main folder, `Final Decision for Content Brief - <Topic>`, holding one small file per plugin. Each small file is
written at the moment its research step is finished (workflow.py close calls `build` when a brief phase closes), and it
holds the real data of that step after the comparison: competitor-based and keyword-based items together, a repeat written
once with every place it came from, every unique item kept with every column the plugin gave. The brief is built from
these files. Nothing is typed by hand: every file is generated from the ledger (and, for three files, from brief.json),
so a file can never say something the ledger does not.

An item the filters dropped is not in the final file: it is listed in `_Removed/<same name>.md` with its reason. An item
placed OTHER:<owner page> is not removed: it is data for another page of the topical map, written to
`_For other pages/<owner page>.md` (2026-12-06, ISSUE-114), also when this page uses it in a row too. A query source no
plugin file takes (Search Console, Bing, Autosuggest, PAA, Semrush / Ahrefs …) goes to `14 - Queries` (ISSUE-115).
Nothing disappears silently. Counts in `00 - INDEX.md` always satisfy
    rows received = unique items + repeats merged      and      unique items = in the final file + dropped + for other pages.

Usage:
  python final_decision.py build   <ledger.json> [--brief brief.json] [--out <folder>] [--only B4]
  python final_decision.py check   <ledger.json> [--brief brief.json] [--out <folder>] [--final]
        check: every file whose data exists is present and fresh (same fingerprint as the ledger now). With --final (the
        brief is written): no item of any file is still open, every item of a final file names the brief row that uses
        it, and `00 - Setup and Inputs` is fresh and confirmed (ISSUE-116).
  python final_decision.py removed <ledger.json> [--brief brief.json]
        prints every dropped item (with its reason) and every item for another page (with that page), per file, to show
        the user after each close (ISSUE-112).
"""
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ledger as LG  # noqa: E402

# file name -> (ledger GPT names, the brief phase whose close writes it). Order = the user's research order.
FILES = [
    ("01 - SERP Analysis", ("SERP Analysis",), "B2"),
    ("02 - AIO Decision", ("AI Overview", "AIO Decision"), "B3"),
    ("03 - LLM Decision", ("LLM Decision", "AI answer"), "B3"),
    ("04 - Context and Perspective", ("Context & Perspective",), "B4"),
    ("05 - Entity and Attributes", ("Entity & Attributes",), "B4"),   # rewritten at B5 with the keyword list and the gaps
    ("06 - Semantic Triples", ("Semantic Triples",), "B4"),
    ("07 - Competitor Must Cover", ("Competitor Read",), "B4"),
    ("08 - Frame Semantics", ("Frame Semantics",), "B5"),
    ("09 - KD Terms", ("KD Terms",), "B5"),
    ("11 - Keyword Segregator", ("Keyword Segregator",), "B7"),
]
# files taken from brief.json (no ledger source): name -> (phase, reader)
BRIEF_FILES = [("04b - English Level", "B4"), ("10 - Visual Semantics", "B6"), ("12 - Centerpiece", "B7")]
REWRITE_AT = {"B5": ("05 - Entity and Attributes", "06 - Semantic Triples")}
QUERIES = "14 - Queries"          # every `query` source no file above takes; rewritten at every close (sources come in many phases)
OTHER_DIR = "_For other pages"
REMOVED = ("DROP", "OTHER")
MARK = "<!-- fingerprint: "
# ISSUE-127: a note saying part of an item's claim is not stated; shortcut: word match only, upgrade if notes use other wording
DROP_RE = re.compile(r"(?<!never )(?<!not )\b(?:dropped|removed|rejected)\b|\bdo not state\b", re.I)
# ISSUE-127b: a row step that drops a claim; "X. Dropped/Removed after ..." fails the final check, "Do NOT state: X" warns
STEP_DROP_RE = re.compile(r"^(.*?)\b(?:dropped|removed|rejected) after\b", re.I | re.S)
STEP_DONT_RE = re.compile(r"\bdo not state:\s*([^(;]+)", re.I)
STOP = {"with", "from", "that", "this", "than", "they", "them", "their", "there", "what", "when", "only", "also", "more", "most",
        "some", "into", "about", "after", "before", "over", "your", "will", "have", "passage", "state", "says", "said", "does"}


def norm(s):
    return re.sub(r"\s+", " ", str(s if s is not None else "")).strip()


def key(s):
    return re.sub(r"[^a-z0-9→ ]+", "", norm(s).lower()).strip()


def cell(v):
    return norm(v).replace("|", "/") or "—"


def tag_of(name):
    return norm(name.split("—", 1)[1]) if "—" in name else "topic / all"


def sources_for(led, gpts):
    out = []
    for s in led.get("sources", []):
        n = norm(s.get("name"))
        if any(n.lower() == g.lower() or n.lower().startswith(g.lower() + ":") or n.lower().startswith(g.lower() + " ") for g in gpts):
            out.append(s)
    return out


def merged_items(srcs):
    """One entry per unique item of each component: every source it came from, every column, differing values all kept."""
    comps = {}
    for s in srcs:
        comp = norm(s.get("name")).split("—")[0].strip()
        bucket = comps.setdefault(comp, {"order": [], "items": {}, "received": 0})
        for it in s.get("items", []):
            bucket["received"] += 1
            k = key(it.get("item"))
            if k not in bucket["items"]:
                bucket["items"][k] = {"item": norm(it.get("item")), "found_in": [], "cols": {}, "placed": [], "reasons": [], "rows": 0, "dropped_part": []}
                bucket["order"].append(k)
            m = bucket["items"][k]
            m["rows"] += 1
            t = tag_of(s.get("name", ""))
            if t not in m["found_in"]:
                m["found_in"].append(t)
            cols = {**(it.get("raw") or {}), **(it.get("meta") or {})}
            if it.get("group"):
                cols["Cluster"] = it["group"]
            if it.get("type"):
                cols["Type (final)"] = it["type"]
            for c, v in cols.items():
                v = norm(v)
                if not v or c.startswith("__") or key(v) == k:
                    continue
                if c not in m["cols"]:
                    m["cols"][c] = v
                elif v.lower() not in m["cols"][c].lower():
                    m["cols"][c] += f" / {v} ({t})"
            pl = norm(it.get("placed_in"))
            if pl and pl not in m["placed"]:
                m["placed"].append(pl)
            if norm(it.get("reason")) and norm(it.get("reason")) not in m["reasons"]:
                m["reasons"].append(norm(it.get("reason")))
            for f in ("corroboration", "reason"):
                v = norm(it.get(f))
                if v and DROP_RE.search(v) and v not in m["dropped_part"]:
                    m["dropped_part"].append(v)
    return comps


def status(m):
    """final / other / dropped / open, from every placement the item's rows carry: one real use keeps it in the final
    file; otherwise one OTHER placement sends it to its owner page; only an item dropped everywhere is dropped."""
    cls = [LG.classify(p) for p in m["placed"]]
    if not cls:
        return "open"
    if not all(c in REMOVED for c in cls):
        return "final"
    return "other" if "OTHER" in cls else "dropped"


def owners(m):
    return [p[6:].strip() for p in m["placed"] if LG.classify(p) == "OTHER"]


def owner_slug(url):
    s = re.sub(r"^https?://", "", norm(url)).strip("/")
    return (re.sub(r"[^A-Za-z0-9.]+", "-", s).strip("-") or "root")[:120]


def fingerprint(payload):
    return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]


def table(rows, cols):
    out = ["| " + " | ".join(cols) + " |", "|" + "|".join("---" for _ in cols) + "|"]
    out += ["| " + " | ".join(cell(r.get(c)) for c in cols) + " |" for r in rows]
    return out


def ledger_file(led, name, gpts, srcs=None):
    """(final lines, dropped lines, stats, items for other pages) of one file, or None when it has no data."""
    srcs = sources_for(led, gpts) if srcs is None else srcs
    if not srcs:
        return None
    comps = merged_items(srcs)
    title = name[5:] if name[2:5] == " - " else name
    final, removed, stats, others = [f"# {title}", "",
                                     "Final Decision for Content Brief. Written from the ledger by final_decision.py; never edited by hand.",
                                     "Every row below is used in the brief; a part named in `Part not used` is not stated. `Brief row` is filled once the rows exist.", ""], [], [], []
    for comp, b in comps.items():
        fin, rem, oth, opn = [], [], 0, 0
        extra = []
        for k in b["order"]:
            m = b["items"][k]
            for c in m["cols"]:
                if c not in extra:
                    extra.append(c)
            row = {"Item": m["item"], "Found in": ", ".join(m["found_in"]), "Times": m["rows"],
                   "Brief row": "; ".join(m["placed"]), **m["cols"]}
            st = status(m)
            here = "; ".join(p for p in m["placed"] if LG.classify(p) not in REMOVED) or "—"
            for o in owners(m):
                others.append({"owner": o, "file": name, "component": comp, "Item": m["item"], "Found in": row["Found in"],
                               "Also used here": here, "Reason": "; ".join(m["reasons"]) or "—", "cols": m["cols"]})
            if st == "dropped":
                rem.append({**row, "Why removed": "; ".join(m["placed"] + m["reasons"])})
            elif st == "other":
                oth += 1
            else:
                opn += st == "open"
                if m["dropped_part"]:
                    row["Part not used"] = "; ".join(m["dropped_part"])
                fin.append(row)
        final += [f"## {comp}", "", f"{b['received']} rows received, {len(b['order'])} unique, {b['received'] - len(b['order'])} repeats "
                  f"written once, {len(fin)} in this file, {len(rem)} dropped, {oth} for other pages.", ""]
        part = ["Part not used"] if any("Part not used" in r for r in fin) else []
        final += table([{**r, "#": i} for i, r in enumerate(fin, 1)], ["#", "Item", "Found in", "Times", "Brief row"] + part + extra) + [""]
        if rem:
            removed += [f"## {comp}", ""] + table(rem, ["Item", "Found in", "Why removed"] + extra) + [""]
        stats.append({"component": comp, "received": b["received"], "unique": len(b["order"]), "final": len(fin),
                      "dropped": len(rem), "other": oth, "open": opn})
    return final, removed, stats, others


def brief_file(name, data):
    """English Level, Visual Semantics and Centerpiece come from brief.json (the agents' and the DevTools step's fields)."""
    lines, n = [f"# {name.split(' - ', 1)[1]}", "", "Final Decision for Content Brief. Written from brief.json by final_decision.py.", ""], 0
    if "English" in name:
        rows = [{"Page": x.get("url"), "Level": (x.get("english") or {}).get("level") or x.get("reading_level"),
                 "Words": x.get("words"), "Avg sentence": x.get("avg_sentence_words"), "Ease": (x.get("english") or {}).get("ease"),
                 "Style": (x.get("english") or {}).get("style"), "Hard words": "; ".join(map(str, x.get("hard_words") or [])) if isinstance(x.get("hard_words"), list) else x.get("hard_words"),
                 "Simpler words for us": (x.get("english") or {}).get("simpler_words")}
                for x in data.get("competitor_read") or [] if str(x.get("read")).lower() != "blocked"]
        if not rows:
            return None
        st = data.get("style_targets") or {}
        lines += table(rows, list(rows[0])) + ["", f"Our target: {st.get('reading_level', 'B1-B2')}, average sentence at most "
                                               f"{st.get('avg_sentence_words', '18')} words, voice: {st.get('voice', '')}."]
        n = len(rows)
    elif "Visual" in name:
        vs = (data.get("devtools") or {}).get("visual_semantics") or {}
        rv = (data.get("devtools") or {}).get("visual_review") or {}
        if not vs:
            return None
        rows = [{"Page": k, **{c: v.get(c) for c in ("centerpiece", "layout", "buttons", "colors", "icons", "section_boxes")},
                 "Screenshot review": rv.get(k)} for k, v in vs.items()]
        lines += table(rows, list(rows[0]))
        n = len(rows)
    else:
        cp = data.get("centerpiece") or {}
        if not cp:
            return None
        for k, v in cp.items():
            if isinstance(v, list) and v and isinstance(v[0], dict):
                cols = list(dict.fromkeys(c for r in v for c in r))
                lines += [f"## {k}", ""] + table([{c: ("; ".join(map(str, r[c])) if isinstance(r.get(c), list) else r.get(c)) for c in cols} for r in v], cols) + [""]
                n += len(v)
            else:
                lines += [f"- **{k}:** {'; '.join(map(str, v)) if isinstance(v, list) else norm(v)}"]
                n += 1
    return lines, n


def out_folder(ledger_path, led, out=None):
    if out:
        return out
    topic = norm(led.get("topic") or led.get("keyword") or led.get("page") or "brief").strip("/").replace("/", "-") or "brief"
    topic = re.sub(r'[<>:"|?*\\]+', "", re.sub(r"^https?:--", "", topic)) or "brief"  # a full URL is not a folder name on Windows
    return os.path.join(os.path.dirname(os.path.abspath(ledger_path)), f"Final Decision for Content Brief - {topic}")


def plan(led, data):
    """[(name, final lines, dropped lines, stats, fingerprint, items for other pages)] for every file whose data exists."""
    out, used = [], set()
    for name, gpts, _ph in FILES:
        srcs = sources_for(led, gpts)
        used |= {id(s) for s in srcs}
        got = ledger_file(led, name, gpts, srcs)
        if got:
            fin, rem, stats, oth = got
            out.append((name, fin, rem, stats, fingerprint([fin, rem]), oth))
    rest = [s for s in led.get("sources", []) if s.get("kind") == "query" and id(s) not in used]
    got = ledger_file(led, QUERIES, (), rest) if rest else None
    if got:
        fin, rem, stats, oth = got
        out.append((QUERIES, fin, rem, stats, fingerprint([fin, rem]), oth))
    for name, _ph in BRIEF_FILES:
        got = brief_file(name, data or {})
        if got:
            lines, n = got
            out.append((name, lines, [], [{"component": name.split(" - ", 1)[1], "received": n, "unique": n, "final": n,
                                           "dropped": 0, "other": 0, "open": 0}], fingerprint(lines), []))
    return sorted(out, key=lambda x: x[0])


def other_page_files(folder, plans):
    """`_For other pages/<owner>.md`: every item an owner page should get, from every file, rebuilt whole each time."""
    d = os.path.join(folder, OTHER_DIR)
    os.makedirs(d, exist_ok=True)
    for f in os.listdir(d):
        if f.endswith(".md"):
            os.remove(os.path.join(d, f))
    by = {}
    for _n, _f, _r, _s, _fp, oth in plans:
        for o in oth:
            by.setdefault(o["owner"], []).append(o)
    for owner, items in sorted(by.items()):
        lines = [f"# For {owner}", "", "Items this brief found that belong to that page (OTHER placements). Written from the ledger by "
                 "final_decision.py; never edited by hand. The brief of that page reads this file in B1.", "",
                 f"{len(items)} item(s). `Also used here` names the row of this brief that uses the item too.", ""]
        part = None
        for o in items:
            if (o["file"], o["component"]) != part:
                part = (o["file"], o["component"])
                extra = list(dict.fromkeys(c for x in items if (x["file"], x["component"]) == part for c in x["cols"]))
                rows = [{**x, **x["cols"]} for x in items if (x["file"], x["component"]) == part]
                lines += [f"## {o['file']} / {o['component']}", ""] + table(rows, ["Item", "Found in", "Also used here", "Reason"] + extra) + [""]
        open(os.path.join(d, owner_slug(owner) + ".md"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
    return by


def build(ledger_path, brief_path=None, out=None, only=None):
    led = json.load(open(ledger_path, encoding="utf-8-sig"))
    data = json.load(open(brief_path, encoding="utf-8-sig")) if brief_path and os.path.exists(brief_path) else {}
    folder = out_folder(ledger_path, led, out)
    os.makedirs(os.path.join(folder, "_Removed"), exist_ok=True)
    phase_of = {**{n: p for n, _g, p in FILES}, **dict(BRIEF_FILES)}
    index, written, plans = [], [], plan(led, data)
    for name, fin, rem, stats, fp, _oth in plans:
        wanted = only is None or name == QUERIES or phase_of.get(name) == only or name in REWRITE_AT.get(only, ())
        path = os.path.join(folder, name + ".md")
        if wanted or not os.path.exists(path):
            open(path, "w", encoding="utf-8").write("\n".join(fin + ["", f"{MARK}{fp} -->"]) + "\n")
            rp = os.path.join(folder, "_Removed", name + ".md")
            if rem:
                open(rp, "w", encoding="utf-8").write("\n".join([f"# Dropped from {name}", "", "Not used in the brief and owned by no other page; "
                                                                 "each with its reason.", ""] + rem) + "\n")
            elif os.path.exists(rp):
                os.remove(rp)
            written.append(name)
        for s in stats:
            index.append({"File": name, "Part": s["component"], "Rows received": s["received"], "Unique": s["unique"],
                          "Repeats merged": s["received"] - s["unique"], "In final file": s["final"],
                          "Dropped (with reason)": s["dropped"], "For other pages": s["other"], "Still to place": s["open"]})
    by = other_page_files(folder, plans)
    b1 = led.get("b1_file") or {}
    head = ["# Final Decision for Content Brief", "", "One small file per plugin. The brief is built from these files only.",
            f"`00 - Setup and Inputs` (phase B1): version {b1.get('version', '—')}, "
            f"{'confirmed by the user' if b1.get('confirmed_by_user') else 'not confirmed yet'}. Every phase takes the B1 answers from it.",
            "Rows received = Unique + Repeats merged. Unique = In final file + Dropped + For other pages. `Still to place` must be 0 "
            f"before delivery. Items for other pages are in `{OTHER_DIR}/`, one file per owner page.", ""]
    open(os.path.join(folder, "00 - INDEX.md"), "w", encoding="utf-8").write("\n".join(head + (table(index, list(index[0])) if index else ["(no data yet)"])) + "\n")
    dropped, other = sum(r["Dropped (with reason)"] for r in index), sum(r["For other pages"] for r in index)
    print(f"{folder}: wrote {len(written)} file(s): {', '.join(written) or 'none'}; index has {len(index)} parts; "
          f"{dropped} dropped, {other} for other pages ({len(by)} page file(s) in {OTHER_DIR}/). Show both lists to the user now: "
          f"`final_decision.py removed {ledger_path}` prints them (ISSUE-112).")
    return folder, written


def removed(ledger_path, brief_path=None):
    """ISSUE-112: what left this page, per file: every dropped item with its reason, every item with the page that owns it."""
    led = json.load(open(ledger_path, encoding="utf-8-sig"))
    data = json.load(open(brief_path, encoding="utf-8-sig")) if brief_path and os.path.exists(brief_path) else {}
    total_d = total_o = total_b = 0
    for name, _fin, _rem, _stats, _fp, oth in plan(led, data):
        srcs = sources_for(led, dict((n, g) for n, g, _p in FILES).get(name, ())) if name != QUERIES else None
        if name == QUERIES:
            used = {id(s) for _n, g, _p in FILES for s in sources_for(led, g)}
            srcs = [s for s in led.get("sources", []) if s.get("kind") == "query" and id(s) not in used]
        drops = []
        for comp, b in merged_items(srcs or []).items():
            for k in b["order"]:
                m = b["items"][k]
                if status(m) == "dropped":
                    drops.append({"Part": comp, "Item": m["item"], "Found in": ", ".join(m["found_in"]), "Reason": "; ".join(m["reasons"]) or "—"})
        if not drops and not oth:
            continue
        print(f"## {name}: {len(drops)} dropped, {len(oth)} for other pages\n")
        if drops:
            print("\n".join(table(drops, ["Part", "Item", "Found in", "Reason"])) + "\n")
        if oth:
            print("\n".join(table(oth, ["Item", "Found in", "owner", "Also used here", "Reason"])) + "\n")
        total_d, total_o = total_d + len(drops), total_o + len(oth)
        total_b += sum(1 for o in oth if o["Also used here"] != "—")
    print(f"Total: {total_d} dropped, {total_o} for other pages ({total_b} of them also used in a row here). Show this to the user; an item they want back is placed again with "
          "`ledger.py set` and the files are rebuilt.")
    return 0


def words(s):
    return {w[:-1] if w.endswith("s") else w for w in re.findall(r"[a-z]{4,}", str(s).lower())} - STOP


def drop_step_hits(led, data, rx):
    """(row, dropped thing, file, shared words) for each AI Overview / LLM item placed in a row whose step drops a claim that
    shares 2+ content words with it, while the item records no dropped part (ISSUE-127, 127b).
    shortcut: word match only, so a drop written with no shared words is missed and "dropped from the page: <reason>" is not
    checked; upgrade if steps get a fixed drop field."""
    items = [(fname, m) for fname, gpts, _p in FILES[1:3] for b in merged_items(sources_for(led, gpts)).values() for m in b["items"].values()]
    hits = []
    for n, r in enumerate(data.get("rows") or [], 1):
        for step in r.get("steps") or []:
            mt = rx.search(str(step))
            what = norm(mt.group(1)).rstrip(". ") if mt else ""
            if not what:
                continue
            for fname, m in items:
                shared = words(what) & words(m["item"])
                if str(n) in m["placed"] and not m["dropped_part"] and len(shared) >= 2:
                    hits.append((n, what, fname, ", ".join(sorted(shared))))
    return hits


def drop_step_problems(led, data):
    """ISSUE-127: a row whose step drops a claim ("X. Dropped/Removed after ...") but an item placed in it reads as fully used."""
    return [f"row {n} says '{what}' is dropped, but a {fname} item placed in row {n} (shares: {sh}) is shown as fully used: "
            "set the item to Drop with `ledger.py set` (with a reason), or record the dropped part in its corroboration"
            for n, what, fname, sh in drop_step_hits(led, data, STEP_DROP_RE)]


def drop_step_warnings(led, data):
    """ISSUE-127b: "Do NOT state: X" in a row whose item shares words with X; a warning, as the item may still be right."""
    return [f"row {n} says 'Do NOT state: {what}', and a {fname} item placed in row {n} (shares: {sh}) records no dropped part: check it"
            for n, what, fname, sh in drop_step_hits(led, data, STEP_DONT_RE)]


def problems(ledger_path, brief_path=None, out=None, final=False):
    led = json.load(open(ledger_path, encoding="utf-8-sig"))
    data = json.load(open(brief_path, encoding="utf-8-sig")) if brief_path and os.path.exists(brief_path) else {}
    folder, p = out_folder(ledger_path, led, out), []
    plans = plan(led, data)
    for name, _fin, _rem, stats, fp, _oth in plans:
        path = os.path.join(folder, name + ".md")
        if not os.path.exists(path):
            p.append(f"{name}: its data is in the ledger but the file is missing — `final_decision.py build`")
            continue
        if f"{MARK}{fp} -->" not in open(path, encoding="utf-8").read():
            p.append(f"{name}: the file is older than the ledger (or was edited by hand) — `final_decision.py build`")
        for s in stats:
            if s["unique"] != s["final"] + s["dropped"] + s["other"]:
                p.append(f"{name} / {s['component']}: the counts do not add up")
            if final and s["open"]:
                p.append(f"{name} / {s['component']}: {s['open']} item(s) of the final file have no brief row yet")
    if final:
        p += drop_step_problems(led, data)
    if final and not plans:
        p.append("no Final Decision file exists: the research phases write them when they close")
    return p


def main(a):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    opt = lambda k: a[a.index(k) + 1] if k in a else None  # noqa: E731
    if len(a) >= 3 and a[1] == "build":
        build(a[2], opt("--brief"), opt("--out"), opt("--only"))
        return 0
    if len(a) >= 3 and a[1] == "removed":
        return removed(a[2], opt("--brief"))
    if len(a) >= 3 and a[1] == "check":
        p = problems(a[2], opt("--brief"), opt("--out"), "--final" in a)
        if "--final" in a and (json.load(open(a[2], encoding="utf-8-sig")).get("b1_file")):
            import setup_file as SF  # ISSUE-116: the B1 answers the brief is built on are still the confirmed ones
            p += SF.problems(a[2], opt("--brief"), opt("--out"))
        if "--final" in a and opt("--brief") and os.path.exists(opt("--brief")):
            for w in drop_step_warnings(json.load(open(a[2], encoding="utf-8-sig")), json.load(open(opt("--brief"), encoding="utf-8-sig"))):
                print(f"  warn: {w}")
        print("\n".join(f"  - {x}" for x in p) if p else "Final Decision for Content Brief: every file present, fresh and counted")
        return 1 if p else 0
    sys.exit(__doc__)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
