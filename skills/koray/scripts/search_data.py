#!/usr/bin/env python3
"""Search data for one brief (U-132, brief step 3.0e): what Google Search Console and Bing already show for this page's
topic on our site, which of our pages already earn impressions for it (cannibalization candidates for ownership), and
where each competitor stands in the organic results the SERP fetches saved. NEW and UPDATE briefs both run it.

It reads files, it fetches nothing: run gsc.py export, bing.py queries / pages and serp_fetch.py first (each says its
cost), then point this script at their output. A topic query is a site query that holds all of the keyword's own words
(the words that are not the Central Entity's; a plural counts), or one --also phrase word for word ("minimum age",
"how old can"). It is a word filter: read the list it prints, and give phrases specific enough not to catch other topics.

Run:  python search_data.py "<main keyword>" --entity "<Central Entity>" [--also "a phrase,another"]
          [--gsc <gsc.py query-page csv>] [--bing <bing.py queries csv>]
          [--serp <folder with serp_fetch.py -organic.txt files>] [--site <our domain>] [--out search-data]
Writes <slug>-site-search.csv (one row per source and query: source, query, page, clicks, impressions, ctr, position;
ledger.py add --kind query --col query --meta source,page,clicks,impressions,ctr,position) and <slug>-search-data.json
(existing_rankers, serp_positions, counts) for the brief's search_data field (K166).
"""
import csv
import datetime
import glob
import json
import os
import re
import sys
import urllib.parse

STOP = {"a", "an", "and", "the", "of", "for", "to", "in", "on", "at", "by", "with", "is", "are", "vs", "or", "how", "what",
        "when", "where", "which", "who", "why", "can", "do", "does", "my", "your", "best"}


def words(text):
    return [w for w in re.findall(r"[a-z0-9]+", str(text or "").lower()) if w not in STOP]


def stem(w):
    return w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w


def tokens(text):
    return [stem(w) for w in re.findall(r"[a-z0-9]+", str(text or "").lower())]


def topic_terms(keyword, entity, also=()):
    """The keyword's own words (minus the Central Entity's), plus the --also phrases. Without own words (the keyword IS
    the entity) every entity word counts."""
    ent = {stem(w) for w in words(entity)}
    own = [stem(w) for w in words(keyword) if stem(w) not in ent]
    return {"words": own or sorted(ent), "phrases": [p.strip().lower() for p in also if p.strip()]}


def is_topic(query, terms):
    """All of the keyword's own words (a plural counts: 'limits' for 'limit'), or one --also phrase word for word."""
    q = tokens(query)
    line = " " + " ".join(q) + " "
    if any(f" {' '.join(tokens(p))} " in line for p in terms["phrases"] if tokens(p)):
        return True
    return bool(terms["words"]) and all(w in q for w in terms["words"])


def num(x, kind=float):
    try:
        return kind(float(str(x).replace(",", "")))
    except (TypeError, ValueError):
        return None


def read_csv(path, source):
    """Rows of a gsc.py or bing.py CSV as {source, query, page, clicks, impressions, ctr, position}."""
    if str(path).lower().endswith(".xlsx"):
        return read_xlsx(path, source)
    try:
        f = open(path, encoding="utf-8-sig", newline="")
    except OSError:
        raise SystemExit(f"cannot read {path}")
    with f:
        return rows_from(csv.DictReader(f), path, source)


def read_xlsx(path, source):
    """Search Console's Excel export (sheets Queries, Pages, ...): every sheet with a 'query' or 'page' column is read."""
    try:
        from openpyxl import load_workbook
        wb = load_workbook(path, read_only=True, data_only=True)
    except Exception:
        raise SystemExit(f"cannot read {path}")
    out = []
    for ws in wb.worksheets:
        grid = [["" if c is None else str(c) for c in row] for row in ws.iter_rows(values_only=True)]
        if not grid:
            continue
        heads = [h.strip() for h in grid[0]]
        if not any(h.lower() in ("query", "page", "top queries", "top pages") for h in heads):
            continue
        heads = [{"top queries": "query", "top pages": "page"}.get(h.lower(), h) for h in heads]
        out += rows_from((dict(zip(heads, r)) for r in grid[1:]), path, source, heads)
    wb.close()
    if not out:
        raise SystemExit(f"{path}: no sheet with a 'query' or 'page' column")
    return out


def rows_from(r, path, source, fieldnames=None):
    cols = {c.lower(): c for c in (fieldnames or r.fieldnames or [])}
    if not (cols.get("query") or cols.get("page")):
        raise SystemExit(f"{path}: no 'query' or 'page' column — give the CSV gsc.py or bing.py wrote")
    out = []
    for row in r:
        out.append({"source": source, "query": (row.get(cols.get("query", "")) or "").strip(),
                    "page": (row.get(cols.get("page", "")) or "").strip(),
                    "clicks": num(row.get(cols.get("clicks", "")), int) or 0,
                    "impressions": num(row.get(cols.get("impressions", "")), int) or 0,
                    "ctr": num(row.get(cols.get("ctr", ""))), "position": num(row.get(cols.get("position", "")))})
    return out


def existing_rankers(rows):
    """Our pages that already earn impressions on topic queries: the ownership step decides whether one of them owns the
    topic (then this brief is an UPDATE of it, or the new page links to it) — never two pages for the same answer."""
    pages = {}
    for r in rows:
        if not r["page"] or not r["impressions"]:
            continue
        p = pages.setdefault((r["source"], r["page"]), {"source": r["source"], "page": r["page"], "queries": 0,
                                                         "clicks": 0, "impressions": 0, "_w": 0.0})
        p["queries"] += 1
        p["clicks"] += r["clicks"]
        p["impressions"] += r["impressions"]
        p["_w"] += (r["position"] or 0) * r["impressions"]
    out = []
    for p in pages.values():
        p["position"] = round(p.pop("_w") / p["impressions"], 1) if p["impressions"] else None
        out.append(p)
    out.sort(key=lambda p: (-p["impressions"], p["page"]))
    return out


def host(u):
    h = urllib.parse.urlparse(u if "//" in u else "https://" + u).netloc.lower()
    return h[4:] if h.startswith("www.") else h


def serp_positions(folder, site="", terms=None, keyword=""):
    """Organic positions from serp_fetch.py's -organic.txt files (one URL per line, in Google's order). The query is read
    from the matching -fetch.json; the file name is the fallback. Only this topic's queries are read (the main keyword
    and the queries the topic filter keeps): a project's serp folder also holds other pages' fetches."""
    out, skipped = [], []
    for f in sorted(glob.glob(os.path.join(folder, "*-organic.txt"))):
        meta_path = f[: -len("-organic.txt")] + "-fetch.json"
        query, device, date = None, "", ""
        try:
            m = json.load(open(meta_path, encoding="utf-8-sig"))
            query, device, date = m.get("query"), m.get("device", ""), str(m.get("fetched", m.get("date", "")))[:10]
        except (OSError, ValueError):
            pass
        query = query or os.path.basename(f)[: -len("-organic.txt")]
        if terms and tokens(query) != tokens(keyword) and not is_topic(query, terms):
            skipped.append(query)
            continue
        urls = [l.strip() for l in open(f, encoding="utf-8-sig") if l.strip().startswith("http")]
        ours = next((i + 1 for i, u in enumerate(urls) if site and host(u) == host(site)), None)
        out.append({"query": query, "device": device, "date": date, "file": os.path.basename(f),
                    "results": [{"position": i + 1, "url": u, "domain": host(u)} for i, u in enumerate(urls)],
                    "our_position": ours})
    return out, skipped


def competitor_spread(positions):
    """How many of the fetched queries each domain shows up for, and its best and average position."""
    d = {}
    for p in positions:
        for r in p["results"]:
            x = d.setdefault(r["domain"], {"domain": r["domain"], "queries": 0, "best": r["position"], "_sum": 0})
            x["queries"] += 1
            x["best"] = min(x["best"], r["position"])
            x["_sum"] += r["position"]
    out = [{**{k: v for k, v in x.items() if k != "_sum"}, "average": round(x["_sum"] / x["queries"], 1)} for x in d.values()]
    out.sort(key=lambda x: (-x["queries"], x["average"], x["domain"]))
    return out


def slug(x):
    return re.sub(r"[^a-z0-9]+", "-", x.lower()).strip("-")[:60]


def main(argv):
    args = argv[1:]
    opt = {k: "" for k in ("--entity", "--also", "--gsc", "--bing", "--serp", "--site")}
    opt["--out"] = "search-data"
    for k in list(opt):
        if k in args:
            i = args.index(k)
            if i + 1 >= len(args):
                print(__doc__); return 2
            opt[k] = args[i + 1]; del args[i:i + 2]
    if len(args) != 1 or not opt["--entity"]:
        print(__doc__); return 2
    if not (opt["--gsc"] or opt["--bing"] or opt["--serp"]):
        raise SystemExit("give at least one of --gsc, --bing or --serp (run gsc.py / bing.py / serp_fetch.py first)")
    keyword = args[0]
    terms = topic_terms(keyword, opt["--entity"], opt["--also"].split(",") if opt["--also"] else [])
    site_rows, counts = [], {}
    for flag, source in (("--gsc", "GSC"), ("--bing", "Bing")):
        if opt[flag]:
            rows = read_csv(opt[flag], source)
            kept = [r for r in rows if r["query"] and is_topic(r["query"], terms)]
            counts[source] = {"rows": len(rows), "topic_rows": len(kept), "file": os.path.abspath(opt[flag])}
            site_rows += kept
    positions, skipped = serp_positions(opt["--serp"], opt["--site"], terms, keyword) if opt["--serp"] else ([], [])
    if opt["--serp"] and not positions:
        print(f"WARNING: no -organic.txt file for this topic in {opt['--serp']} (other queries there: {skipped or 'none'}) — "
              f"run serp_fetch.py for the main keyword, then this script again: K166 fails without competitor positions")
    rankers = existing_rankers(site_rows)
    result = {"keyword": keyword, "topic_terms": terms, "made": datetime.date.today().isoformat(), "counts": counts,
              "serp_files_other_topics": skipped,
              "existing_rankers": rankers, "serp_positions": positions, "competitor_spread": competitor_spread(positions)}
    os.makedirs(opt["--out"], exist_ok=True)
    base = os.path.join(os.path.abspath(opt["--out"]), slug(keyword))
    with open(base + "-site-search.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["source", "query", "page", "clicks", "impressions", "ctr", "position"])
        w.writeheader()
        w.writerows(sorted(site_rows, key=lambda r: (r["source"], -r["impressions"], r["query"])))
    json.dump(result, open(base + "-search-data.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)

    print(f"topic words: {', '.join(terms['words'])}" + (f"; phrases: {', '.join(terms['phrases'])}" if terms["phrases"] else ""))
    for s, c in counts.items():
        if "topic_rows" in c:
            print(f"{s}: {c['topic_rows']} of {c['rows']} site rows are about this topic")
    if site_rows:
        for r in sorted(site_rows, key=lambda r: -r["impressions"])[:15]:
            pos = f"{r['position']:.1f}" if r["position"] is not None else "-"
            print(f"  {r['source']:4} {r['impressions']:>6} impr {r['clicks']:>4} clicks pos {pos:>5}  {r['query']}" + (f"  ({r['page']})" if r["page"] else ""))
    print(f"our pages already shown for this topic: {len(rankers)}" + (" — the ownership step decides which page owns it" if rankers else ""))
    for p in rankers[:10]:
        print(f"  {p['source']:4} {p['impressions']:>6} impr {p['clicks']:>4} clicks pos {p['position']}  {p['page']} ({p['queries']} queries)")
    for p in positions:
        top = ", ".join(f"{r['position']}. {r['domain']}" for r in p["results"][:5])
        print(f"SERP '{p['query']}' {p['device']} {p['date']}: {top}; ours: {p['our_position'] or 'not in the results'}")
    if skipped:
        print(f"SERP files for other topics, not read: {len(skipped)}")
    if len(positions) > 1:
        print("competitors across the fetched queries: " + ", ".join(f"{x['domain']} {x['queries']}x avg {x['average']}" for x in result["competitor_spread"][:8]))
    print(f"ledger name: Site search data — {keyword} — {result['made']}")
    print("wrote", base + "-site-search.csv", "and", base + "-search-data.json")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
