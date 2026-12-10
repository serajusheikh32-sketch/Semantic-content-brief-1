#!/usr/bin/env python3
"""One page, many queries: contextual domains, query variants and the answer of every query (2026-11-30, any niche).

Koray (L15, L27, L46): a query is a concrete part + a functional word + an intent. "Useful fruits for children with severe
insomnia": Knowledge Domain = useful fruits, Contextual Domain = for children with insomnia (the functional word opens it),
Contextual Layer = severe. A page ranks for a query network when every contextual domain it keeps has one home, and every query
is answered there or by its canonical query (L61). The rules are his; the thresholds below are skill thresholds.

  K74    (L27) every MC H2: KD → CD → CL, all three filled; the CD is a context, not the central entity's own name; one CD is
         not on most of the sections
  K252   (L15, L27, L46, U-30) brief.contextual_domains lists every CD with its home (row numbers, OTHER:<url>, or none with
         the reason); every row CD and every query of a row is in that table, and the query sits in its CD's home
  K253   (U-79) every query placed in a row has its variant; "none in data" is exactly the types no query has
  K254   (L61, U-42) every query of a row is answered by a quote of that row, or represented by a query that is
  K255w  (L36, L50, L68, U-104) title, H1 and URL carry the main query's words; a section term belongs to one CD; rows of one CD
         are neighbours
  K257   (ISSUE-126) every name after "Owns query:" in a row's steps is a ledger query word for word, placed in that row
         (not OTHER, Drop, GAP or another row); "none (…)" and anything in brackets are skipped

Usage:
  python query_network.py suggest <ledger.json> "<main query>"     candidate CDs read from the queries' own functional words
  python query_network.py sheet   <ledger.json> <brief.json> <out.csv>   one line per open field, to fill, then: ledger.py set
  python query_network.py check   <ledger.json> <brief.json>
The sheet never fills a label: which domain or variant a query has is a reading decision.
"""
import csv
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from process_checks import MUST_STOP, QUOTE_MIN, QUOTE_REUSE, norm, trace_words  # noqa: E402
from report_limits import cut  # noqa: E402

VARIANTS = ("equivalent", "follow-up", "generalization", "canonicalization", "translation", "entailment", "specification",
            "clarification")                                                     # US11663201B2, U-79
MACRO = ("main", "equivalent", "canonicalization", "translation", "generalization")  # these may stay in the macro context
FUNCTIONAL = ("for", "with", "without", "in", "on", "at", "during", "before", "after", "while", "from", "by", "near", "under",
              "over", "between", "per", "as", "vs", "versus", "against", "if", "when", "until", "through", "to")
CD_SHARE, CD_MIN_ROWS = 0.5, 4     # K74: one CD on at most half of the MC H2s (list items of one list are one section)
STAMP_SHARE, STAMP_MIN = 0.95, 20  # K253: one label on nearly every query is a stamp, not a reading
FIELDS = ("variant", "cd", "represented_by", "answer")
NOT_WRITTEN = ("do not", "boundar", "internal check", "already covered", "partial answer")


def _t(v):
    return norm(v) if isinstance(v, str) else ""


def _list(v):
    return v if isinstance(v, list) else []


def rows_of(data):
    return [r if isinstance(r, dict) else {} for r in _list(data.get("rows"))]


def key(q):
    return re.sub(r"[^\w ]+", "", _t(q)).strip()


def layers_of(text):
    """(KD, CD, CL) of 'KD a → CD b → CL c' (labels optional), or None."""
    parts = re.split(r"→|->", text if isinstance(text, str) else "")
    parts = [re.sub(r"^(kd|cd|cl)\b[:\s]*", "", _t(x)).strip() for x in parts]
    return tuple(parts[:3]) if len(parts) >= 3 and all(parts[:3]) else None


def mc_h2(rows):
    return [(i, r) for i, r in enumerate(rows, 1) if isinstance(r, dict) and r.get("zone") == "MC"
            and str(r.get("level") or "").split("(")[0].strip() == "H2"]


def entity_words(data):
    return trace_words((data.get("page") or {}).get("central_entity") or "")


# ------------------------------------------------------------------------------------------------------------- K74
def layer_problems(data):
    rows, ent = rows_of(data), entity_words(data)
    p, seen, total = [], {}, 0
    for i, r in mc_h2(rows):
        got = layers_of(r.get("contextual_layer"))
        if not got:
            p.append(f"row {i}: contextual_layer needs KD → CD → CL, all three filled")
            continue
        if ent and trace_words(got[1]) <= ent:
            p.append(f"row {i}: CD '{got[1]}' is the central entity itself; a CD is the context it is processed in (for, with, "
                     f"after, in, without …)")
        elif not (trace_words(got[1]) - ent) & trace_words(f"{r.get('vector') or ''} {' '.join(map(str, _list(r.get('steps'))))}"):
            p.append(f"row {i}: CD '{got[1]}' shares no word with its heading or steps beyond the entity's name: a label, not a context")
        if not r.get("list_item"):
            total += 1
            seen.setdefault(got[1], []).append(i)
    if total >= CD_MIN_ROWS:
        p += [f"CD '{cd}' is on {len(v)} of {total} MC H2s: that is the page's topic, not a contextual domain" for cd, v in seen.items()
              if len(v) > CD_SHARE * total]
    return p


# ------------------------------------------------------------------------------------------------- the ledger's queries
def queries(ledger):
    """{key: {item, rows, variant, cd, …}}: one entry per unique kept query; a label on one copy counts for all."""
    out = {}
    for s in _list((ledger or {}).get("sources")):
        if not isinstance(s, dict) or s.get("kind") != "query":
            continue
        for it in _list(s.get("items")):
            if not isinstance(it, dict):
                continue
            k, pl = key(it.get("item")), _t(it.get("placed_in"))
            if not k or pl in ("", "drop"):
                continue
            q = out.setdefault(k, {"item": str(it.get("item")), "source": str(s.get("name")), "rows": set(), "clash": set(),
                                   "answer_why": "", **{f: "" for f in FIELDS}})
            if pl.isdigit():
                q["rows"].add(int(pl))
            for f in ("variant", "cd", "represented_by"):
                v = _t(it.get(f))
                if v and q[f] and v != q[f]:
                    q["clash"].add(f)
                q[f] = q[f] or v
            for f in ("answer", "answer_why"):
                v = it.get(f)
                q[f] = q[f] or (v.strip() if isinstance(v, str) else "")
    return out


# ------------------------------------------------------------------------------------------------------------- K252
def _table_problems(table, rows, ent):
    """(problems, {cd: set of home rows})."""
    p, home = [], {}
    for x in table:
        cd, h = _t(x.get("cd")), str(x.get("home") or "").strip()
        if cd in home:
            p.append(f"'{cd}' is listed twice")
        home.setdefault(cd, set())
        if not _t(x.get("kd")):
            p.append(f"'{cd}': kd is empty")
        if _t(x.get("functional")) and _t(x.get("functional")) not in FUNCTIONAL:
            p.append(f"'{cd}': '{x.get('functional')}' is not a functional word ({', '.join(FUNCTIONAL[:8])} …); leave it empty if "
                     f"the query has none")
        if ent and trace_words(cd) <= ent:
            p.append(f"'{cd}' is the central entity itself, not a contextual domain")
        if h.lower().startswith("other:") and h[6:].strip():
            continue
        if h.lower() == "none":
            if len(_t(x.get("reason"))) < 10:
                p.append(f"'{cd}': home none needs a reason")
            continue
        nums = [n.strip() for n in h.split(",") if n.strip()]
        if not nums:
            p.append(f"'{cd}' has no home (row numbers, OTHER:<url>, or none with the reason)")
        for n in nums:
            if not (n.isdigit() and 1 <= int(n) <= len(rows)):
                p.append(f"'{cd}': home '{n}' is not a row of this brief")
                continue
            if int(n) == 1:
                p.append(f"'{cd}': row 1 is the macro context (the H1), not a domain's home")
                continue
            home[cd].add(int(n))
            got = layers_of(rows[int(n) - 1].get("contextual_layer"))
            if got and got[1] != cd:
                p.append(f"'{cd}': row {n} is written for the CD '{got[1]}'")
    return p, home


def domain_problems(data, ledger):
    rows, qs = rows_of(data), queries(ledger)
    if not mc_h2(rows) and not qs:
        return []
    table = [x for x in _list(data.get("contextual_domains")) if isinstance(x, dict) and _t(x.get("cd"))]
    if not table:
        return ["contextual_domains missing: every contextual domain of the query network with its home "
                "[{cd, kd, functional, home: row numbers | OTHER:<url> | none, reason}] (query_network.py suggest reads candidates)"]
    p, home = _table_problems(table, rows, entity_words(data))
    for i, r in mc_h2(rows):
        got = layers_of(r.get("contextual_layer"))
        if got and i not in home.get(got[1], set()):
            p.append(f"row {i}: its CD '{got[1]}' is not in contextual_domains with this row as home")
    for q in qs.values():
        if not q["rows"]:
            continue
        name = q["item"][:60]
        if "cd" in q["clash"]:
            p.append(f"'{name}' has two cds in two sources")
        if not q["cd"]:
            p.append(f"'{name}': no cd (its contextual domain, or 'macro')")
        elif q["cd"] == "macro":
            if q["variant"] and q["variant"] not in MACRO:
                p.append(f"'{name}': a {q['variant']} is not macro; it has a contextual domain (macro is for {', '.join(MACRO)})")
            elif q["rows"] != {1}:
                p.append(f"'{name}': macro belongs to row 1 (the H1), not row {min(q['rows'] - {1})}")
        elif q["cd"] not in home:
            p.append(f"'{name}': its cd '{q['cd']}' is not in contextual_domains")
        else:
            lives = ", ".join(map(str, sorted(home[q["cd"]]))) or "no row of this page"
            p += [f"'{name}' is in row {n}, its cd '{q['cd']}' lives in row {lives}" for n in sorted(q["rows"] - home[q["cd"]])]
    return p


# ------------------------------------------------------------------------------------------------------------- K253
def variant_problems(data, ledger):
    qs = {k: q for k, q in queries(ledger).items() if q["rows"]}  # this page's rows only, like K252/K254 (ISSUE-139)
    if not qs:
        return []
    main, p, used, open_ = trace_words((data.get("page") or {}).get("main_keyword") or ""), [], {}, False
    for q in qs.values():
        v, name = q["variant"], q["item"][:60]
        if "variant" in q["clash"]:
            p.append(f"'{name}' has two variants in two sources")
        if not v:
            p.append(f"'{name}': no variant")
            open_ = True
            continue
        if v != "main" and v not in VARIANTS:
            p.append(f"'{name}': '{v}' is not a variant (main, {', '.join(VARIANTS)})")
            continue
        used.setdefault(v, []).append(name)
        new = trace_words(q["item"]) - main
        if main and v == "specification" and not new:
            p.append(f"'{name}': a specification adds no word to the main query here")
        if main and v in MACRO[1:] and new and main <= trace_words(q["item"]):
            p.append(f"'{name}': it holds the whole main query and more, so it is narrower, not {v}")
    if len(qs) >= STAMP_MIN:
        p += [f"{len(v)} of {len(qs)} queries carry the same label '{k}': read each one" for k, v in used.items()
              if len(v) >= STAMP_SHARE * len(qs) - 1]
    if not open_:
        none = {x for x in VARIANTS if x not in used}
        said = {_t(x) for x in _list(data.get("query_variants_none"))}
        if none != said:
            p.append(f"query_variants_none must be exactly the types no query has ({', '.join(sorted(none)) or 'none'}); it differs on: "
                     f"{', '.join(sorted(none ^ said))}")
    return p


# ------------------------------------------------------------------------------------------------------------- K254
def _quote(text):
    m = re.search(r'["“](.+)["”]', text)
    return norm(m.group(1)) if m else ""


def _represented(q, k, qs):
    name, rep = q["item"][:60], key(q["represented_by"])
    o = qs.get(rep)
    if rep == k:
        return f"'{name}' is represented by itself"
    if o is None:
        return f"'{name}': represented_by '{rep[:50]}' is not a query of the data"
    if o["represented_by"]:
        return f"'{name}': '{rep[:50]}' is represented by another query; name the canonical one"
    if not q["rows"] <= o["rows"] or q["cd"] != o["cd"]:
        return f"'{name}': its canonical '{rep[:50]}' has another row or contextual domain"
    return None


def answer_problems(data, ledger):
    rows, qs, p, used = rows_of(data), queries(ledger), [], {}
    page = data.get("page") or {}
    common = trace_words(f"{page.get('main_keyword') or ''} {page.get('central_entity') or ''}")
    for k, q in qs.items():
        if not q["rows"]:
            continue
        name = q["item"][:60]
        if q["represented_by"]:
            bad = _represented(q, k, qs)
            p += [bad] if bad else []
            continue
        qt = _quote(q["answer"])
        if len(qt.split()) < QUOTE_MIN:
            p.append(f"'{name}': answer needs a quote of its row (Answer plan: \"{QUOTE_MIN}+ words\"), or represented_by a query that "
                     f"has one")
            continue
        for n in sorted(q["rows"]):
            steps = _list(rows[n - 1].get("steps")) if 1 <= n <= len(rows) else []
            if any(qt in norm(x) for x in steps if not _t(x).startswith(NOT_WRITTEN)):
                used.setdefault((n, qt), []).append(name)
            else:
                p.append(f"'{name}': its quote is not in row {n}")
        want = trace_words(q["item"]) - common or trace_words(q["item"])
        if want and not want & trace_words(qt) and len(q["answer_why"]) < 10:
            p.append(f"'{name}': its quote shares no word with what it asks ({', '.join(sorted(want)[:4])}); quote the words that answer "
                     f"it, or say in answer_why how they do")
    p += [f"one quote of row {n} answers {len(v)} queries ({', '.join(v[:3])} …); at most {QUOTE_REUSE}, the others are represented_by "
          f"one of them" for (n, _q), v in used.items() if len(v) > QUOTE_REUSE]
    return p


def canonical_items(ledger):
    """The canonical queries of the rows, for the draft (D21)."""
    return [{"item": q["item"], "placed_in": str(min(q["rows"]))} for q in queries(ledger).values()
            if q["rows"] and _quote(q["answer"]) and not q["represented_by"]]


# ------------------------------------------------------------------------------------------------------------ K255w
def _agreement(data, rows):
    """Title, H1 and URL name the main query (a synthetic query is built from them, U-104)."""
    page, p = data.get("page") or {}, []
    main = trace_words(page.get("main_keyword") or "")
    if not main or not rows:
        return p
    ref = {_t(x[0]): x[1] for x in _list(data.get("reference")) if isinstance(x, list) and len(x) > 1}
    slug = re.sub(r"[-/_]+", " ", re.sub(r"^https?://[^/]+", "", str(page.get("url") or "")))
    for where, text in (("title", ref.get("title tag")), ("H1", rows[0].get("vector")), ("URL", slug)):
        miss = main - trace_words(text or "")
        if str(text or "").strip() and len(miss) * 2 > len(main):
            p.append(f"{where} misses {', '.join(sorted(miss))} of the main query")
    return p


def network_warnings(data):
    rows = rows_of(data)
    p = _agreement(data, rows)
    wide, term, where = {_t(x) for x in _list(data.get("pagewide_terms"))}, {}, {}
    own = [(i, r, layers_of(r.get("contextual_layer"))) for i, r in mc_h2(rows) if not r.get("list_item")]
    for n, (i, r, got) in enumerate(own):
        if not got:
            continue
        where.setdefault(got[1], []).append((n, i))
        for t in _list(r.get("section_terms")):
            if _t(t) and _t(t) not in wide:
                term.setdefault(_t(t), {}).setdefault(got[1], i)
    p += [f"'{t}' is a section term of {len(v)} contextual domains (rows {', '.join(map(str, v.values()))}): page-wide, or one section"
          for t, v in term.items() if len(v) > 1]
    p += [f"the rows of '{cd}' ({', '.join(str(i) for _, i in v)}) are apart: neighbours, with a bridge between domains"
          for cd, v in where.items() if v[-1][0] - v[0][0] != len(v) - 1]
    return p


# ------------------------------------------------------------------------------------------------------------- K257
def owns_problems(data, ledger):
    """Every name after 'Owns query:' in a row's steps is a ledger query, word for word, placed in that row (ISSUE-126)."""
    placed = {}                                   # every copy counts, Drop included (queries() skips Drop)
    for s in _list((ledger or {}).get("sources")):
        if isinstance(s, dict) and s.get("kind") == "query":
            for it in _list(s.get("items")):
                if isinstance(it, dict) and key(it.get("item")):
                    placed.setdefault(key(it.get("item")), set()).add(str(it.get("placed_in") or "").strip())
    p = []
    for i, r in enumerate(rows_of(data), 1):
        for x in _list(r.get("steps")):
            m = re.search(r"owns query:([^;]*)", x, re.I) if isinstance(x, str) else None
            text = re.sub(r"\([^)]*\)?", "", m.group(1)) if m else ""
            if not m or _t(m.group(1)).startswith("none"):
                continue
            for name in filter(None, (key(n) for n in text.split(","))):
                got = placed.get(name)
                if got is None:
                    p.append(f"row {i}: '{name[:60]}' is not a query of the ledger, write it word for word")
                elif str(i) not in got:
                    p.append(f"row {i}: '{name[:60]}' is placed {', '.join(sorted(got)) or 'nowhere'}, not here")
    return p


def checks(data, ledger, add, final=False):
    """Called by validate_brief.run_checks (which adds K74 itself). K252-K254 and K257 warn while the brief is being built and fail at
    the final check."""
    for cid, p, ok in (("K252", domain_problems(data, ledger), "every contextual domain has a home and every query sits in its domain"),
                       ("K253", variant_problems(data, ledger), "every query has its variant type"),
                       ("K254", answer_problems(data, ledger), "every query of a row is answered or represented"),
                       ("K257", owns_problems(data, ledger), "every 'Owns query' of a row is a ledger query placed in that row")):
        add(cid, not p, "; ".join(cut(p, 20)) or ok, severity="error" if final else "warn")
    p = network_warnings(data)
    add("K255w", not p, "; ".join(cut(p, 20)) or "title, H1 and URL agree; every section term has one domain", severity="warn")


# --------------------------------------------------------------------------------------------------------------- CLI
def suggest(ledger, main):
    """Candidate CDs: what follows a functional word in the queries themselves."""
    out, skip = {}, set(key(main).split())
    for q in queries(ledger).values():
        w = key(q["item"]).split()
        for n, x in enumerate(w):
            rest = [y for y in w[n + 1:] if y not in skip]
            if n and x in FUNCTIONAL and x not in skip and any(y not in MUST_STOP for y in rest):
                cd = f"{x} {' '.join(rest)}"
                out.setdefault(cd, {"cd": cd, "functional": x, "kd": " ".join(w[:n]), "queries": []})["queries"].append(q["item"])
                break
    return sorted(out.values(), key=lambda e: -len(e["queries"]))


def write_sheet(led, out):
    n = 0
    with open(out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, ["source", "item", "field", "value", "row"])
        w.writeheader()
        for q in queries(led).values():
            for fld in FIELDS if q["rows"] else ("variant",):
                if not q[fld]:
                    w.writerow({"source": q["source"], "item": q["item"], "field": fld, "value": "", "row": ",".join(map(str, sorted(q["rows"])))})
                    n += 1
    return n


def main(argv):
    if len(argv) < 4 or argv[1] not in ("suggest", "sheet", "check") or (argv[1] == "sheet" and len(argv) < 5):
        print(__doc__)
        return 2
    led = json.load(open(argv[2], encoding="utf-8-sig"))
    if argv[1] == "suggest":
        got = suggest(led, argv[3])
        for e in got:
            print(f"{len(e['queries']):3}  CD '{e['cd']}'  ({e['functional']})  KD '{e['kd']}'  e.g. {e['queries'][0]}")
        print(f"{len(got)} candidates from functional words. They are candidates: a query without a functional word (an attribute, a type, "
              f"a place) has a contextual domain too; the Keyword Segregator's context labels name it (U-30).")
        return 0
    if argv[1] == "sheet":
        n = write_sheet(led, argv[4])
        print(f"{n} open fields of {len(queries(led))} unique queries in {argv[4]}. Fill each value by reading the query, delete the lines "
              f"you leave empty (a canonical query has answer, the others have represented_by), then: ledger.py set")
        return 0
    data, bad = json.load(open(argv[3], encoding="utf-8-sig")), 0
    for cid, p in (("K74", layer_problems(data)), ("K252", domain_problems(data, led)), ("K253", variant_problems(data, led)),
                   ("K254", answer_problems(data, led)), ("K255w", network_warnings(data)), ("K257", owns_problems(data, led))):
        warn = cid.endswith("w")
        print(f"[{'PASS' if not p else 'WARN' if warn else 'FAIL'}] {cid}: {len(p)} open")
        for x in p:
            print("   ", x)
        bad += bool(p) and not warn
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
