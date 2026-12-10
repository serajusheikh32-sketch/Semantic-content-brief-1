#!/usr/bin/env python3
"""Live SERP data for a brief or a map (U-125): the AI Overview with the links Google showed for each block, People Also
Ask, Related Searches, Autosuggest and the organic URLs, fetched through a SERP API and written as files the ledger and
aio_audit.py read. API data is real data only when this script wrote it; nothing in these files is retyped or "fixed".

Provider: the SERP_PROVIDER environment variable (default serpapi; the providers built so far are listed in PROVIDERS).
Key: SERPAPI_KEY for serpapi. The key is read on every run, so a new key needs only `setx SERPAPI_KEY "<new key>"` and a
new PowerShell window; it is never printed or written to a file.

Run:  python serp_fetch.py "<query>" [--gl us] [--hl en] [--device desktop|mobile] [--autosuggest] [--templates]
                            [--location "United States"]   (where the search is made from; --gl us sends United States)
                            [--prepositions "for,in,on,at"] [--out <folder>]
      --templates: Autosuggest for the keyword plus one preposition at its end (for, in, with, without, near, vs, to, after,
      on, at). The keyword is never changed. Writes -autosuggest-templates.csv (Suggestion, Templates, Keyword kept) and,
      for suggestions where Google changed the keyword, -autosuggest-keyword-changed.txt. +1 search per preposition.
      python serp_fetch.py "<query>" --json <saved -fetch.json>      (rebuild the files without spending a search)

Writes <query>-<device>-<date>-…:
  -aio.txt          QUERY: / AIO: / S1: … CITED: … / COMPETITORS: (aio_audit.py input; ledger.py add --kind aio --sentences)
  -aio.incomplete.txt   instead of -aio.txt when the provider dropped list items inside the AI Overview: copy the items from
                    the browser (aio_console_snippet.js gives the links) under their lead-in block, then save as -aio.txt.
                    ledger.py and aio_audit.py refuse an .incomplete. file (U-125).
  -paa.txt, -related.txt, -autosuggest.txt, -organic.txt   one item per line (ledger.py add --kind query / page)
  -fetch.json       provider, place, device, time, searches used, warnings and the raw response
Cost (serpapi): 1 search per query, 2 when Google loads the AI Overview separately, +1 for --autosuggest. An AI Overview
is a logged-out view from one place and device: capture it 2-3 times on different days before calling a sentence
uncited (U-121).
"""
import datetime
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

LOW_SEARCHES = 20


# ---------------------------------------------------------------- serpapi
def _serpapi_get(params, key):
    url = "https://serpapi.com/search.json?" + urllib.parse.urlencode({**params, "api_key": key})
    try:
        with urllib.request.urlopen(url, timeout=90) as r:
            data = json.load(r)
    except urllib.error.HTTPError as e:
        try:
            data = json.load(e)
        except Exception:
            data = {"error": f"HTTP {e.code}"}
        if e.code == 401:
            data["error"] = "the key was rejected - set a new one: setx SERPAPI_KEY \"<new key>\" (then open a new window)"
    except urllib.error.URLError as e:
        raise SystemExit(f"SerpApi not reachable ({e.reason}) - no internet here? Ask the user for the AI Overview file instead")
    if data.get("error"):
        msg = str(data["error"])
        if "run out" in msg.lower() or "limit" in msg.lower():
            msg += " - the month's searches are used up: set another key with setx SERPAPI_KEY, or use the browser snippet"
        raise SystemExit("SerpApi: " + msg)
    return data


def _inline(x):
    """snippet_links of a block or item -> real URLs (a google.com/url?...&url=<real> redirect is unwrapped)."""
    out = []
    for sl in x.get("snippet_links") or []:
        u = sl.get("link") or ""
        m = re.match(r"https?://(?:www\.)?google\.[a-z.]+/url\?", u, re.I)
        if m:
            q = urllib.parse.parse_qs(urllib.parse.urlsplit(u).query)
            u = (q.get("url") or q.get("q") or [""])[0]
        if u.startswith("http"):
            out.append(u)
    return out


def serpapi_blocks(text_blocks, default=()):
    """Flatten SerpApi text blocks into [{text, idx, shared, inline, item}]; a list item keeps its label ('Title: snippet').
    ISSUE-16: Google puts one citation on a whole list (on its last cited item), so items without their own
    reference_indexes get it as `shared` (list-level); a sub-list inherits its parent item's indexes; snippet_links are `inline`."""
    out = []
    for b in text_blocks or []:
        if b.get("type") == "heading":
            continue
        if b.get("snippet"):
            out.append({"text": b["snippet"].strip(), "idx": b.get("reference_indexes") or list(default), "shared": [],
                        "inline": _inline(b), "item": False})
        items = b.get("list") or []
        shared = next((it["reference_indexes"] for it in reversed(items) if it.get("reference_indexes")),
                      b.get("reference_indexes") or list(default))
        for it in items:
            title, snip = (it.get("title") or "").strip(), (it.get("snippet") or "").strip()
            text = f"{title.rstrip(':')}: {snip}" if title and snip else (title or snip)
            own = it.get("reference_indexes") or []
            if text:
                out.append({"text": text, "idx": own, "shared": [] if own else list(shared), "inline": _inline(it), "item": True})
            if it.get("list"):
                out += [dict(x, item=True) for x in serpapi_blocks([{"type": "list", "list": it["list"]}], own or shared)]
        if b.get("text_blocks"):
            out += serpapi_blocks(b["text_blocks"], default)
    return out


def serpapi_normalize(serp, aio):
    refs = {r.get("index", n): r for n, r in enumerate(aio.get("references") or [])}
    blocks = []
    for b in serpapi_blocks(aio.get("text_blocks")):
        pick = lambda ks: [refs[k]["link"] for k in ks if k in refs and refs[k].get("link")]  # noqa: E731
        own = pick(b["idx"])
        src = {u: "list" for u in pick(b["shared"])}
        src.update({u: "inline" for u in b["inline"]})
        links = list(dict.fromkeys(own + list(src)))
        src = {u: v for u, v in src.items() if u not in own}
        blocks.append(dict({"text": b["text"], "links": links, "item": b["item"]}, **({"link_src": src} if src else {})))
    return {"aio": blocks, "references": [r["link"] for _, r in sorted(refs.items()) if r.get("link")],
            "paa": [r.get("question", "") for r in serp.get("related_questions") or [] if r.get("question")],
            "related": [r.get("query", "") for r in serp.get("related_searches") or [] if r.get("query")],
            "organic": [r.get("link") for r in serp.get("organic_results") or [] if r.get("link")]}


# 2026-11-15 (the user's request): Autosuggest by query template. The keyword itself is never changed: each template is
# the keyword, as given, plus one preposition at its end ("<keyword> for", "<keyword> in" …), and Google's suggestions
# for each are collected. `--templates` runs this list; `--prepositions "for,in"` runs another one.
PREPOSITIONS = ("for", "in", "with", "without", "near", "vs", "to", "after", "on", "at")


def template_queries(keyword, preps=PREPOSITIONS):
    kw = " ".join(str(keyword).split())
    return [(p, f"{kw} {p}") for p in dict.fromkeys(x.strip().lower() for x in preps if x.strip())]


def template_rows(keyword, results):
    """results: [(preposition, query, [suggestions])] -> rows, one per unique suggestion, with every template that gave it.
    `keyword_kept` is yes when the suggestion still starts with the keyword exactly as given; a suggestion where Google
    changed the keyword is kept apart (never mixed in, never thrown away)."""
    kw = " ".join(str(keyword).split()).lower()
    rows, seen = [], {}
    for prep, _q, sugg in results:
        for sg in sugg:
            t = " ".join(str(sg).split())
            if not t:
                continue
            k = t.lower()
            if k in seen:
                if f"keyword + {prep}" not in seen[k]["templates"]:
                    seen[k]["templates"].append(f"keyword + {prep}")
                continue
            seen[k] = {"suggestion": t, "templates": [f"keyword + {prep}"],
                       "keyword_kept": "yes" if k == kw or k.startswith(kw + " ") else "no"}
            rows.append(seen[k])
    return rows


def fetch_serpapi(query, o):
    key = os.environ.get("SERPAPI_KEY", "").strip()
    if not key:
        raise SystemExit("SERPAPI_KEY is not set: setx SERPAPI_KEY \"<key>\" in your own PowerShell window, then open a new one")
    place = {"location": o["location"]} if o.get("location") else {}
    serp = _serpapi_get({"engine": "google", "q": query, "gl": o["gl"], "hl": o["hl"], "device": o["device"], "no_cache": "true", **place}, key)
    aio, used = serp.get("ai_overview") or {}, 1
    if aio.get("page_token") and not aio.get("text_blocks"):  # the token expires within a minute: fetch it now
        aio = _serpapi_get({"engine": "google_ai_overview", "page_token": aio["page_token"]}, key).get("ai_overview") or {}
        used += 1
    res = serpapi_normalize(serp, aio)
    res["autosuggest"] = []
    if o["autosuggest"]:
        ac = _serpapi_get({"engine": "google_autocomplete", "q": query, "gl": o["gl"], "hl": o["hl"]}, key)
        res["autosuggest"] = [s.get("value", "") for s in ac.get("suggestions") or [] if s.get("value")]
        used += 1
    res["autosuggest_templates"] = []
    if o.get("templates"):
        preps = [x for x in str(o.get("prepositions") or "").split(",") if x.strip()] or PREPOSITIONS
        got = []
        for prep, q in template_queries(query, preps):
            ac = _serpapi_get({"engine": "google_autocomplete", "q": q, "gl": o["gl"], "hl": o["hl"]}, key)
            got.append((prep, q, [x.get("value", "") for x in ac.get("suggestions") or [] if x.get("value")]))
            used += 1
        res["autosuggest_template_queries"] = [{"preposition": p, "query": q, "suggestions": len(sg)} for p, q, sg in got]
        res["autosuggest_templates"] = template_rows(query, got)
    res["searches_used"] = used
    serp.pop("search_metadata", None); serp.pop("search_parameters", None)
    res["raw"] = {"serp": serp, "ai_overview": aio}
    try:  # the account call is free; it only reports what is left this month
        with urllib.request.urlopen("https://serpapi.com/account.json?" + urllib.parse.urlencode({"api_key": key}), timeout=30) as r:
            res["searches_left"] = json.load(r).get("total_searches_left")
    except Exception:
        res["searches_left"] = None
    return res


PROVIDERS = {"serpapi": fetch_serpapi}  # another provider = one fetch_<name>(query, opts) returning the same fields


# ---------------------------------------------------------------- files
def warnings_of(res):
    """The provider dropped list items when a block ends with ':' and no list item follows it; their links then belong to
    no block. Both are written down, never dropped silently."""
    a, w = res["aio"], []
    lead = [n for n, b in enumerate(a, 1) if b["text"].endswith(":") and (n == len(a) or not a[n]["item"])]
    if lead:
        w.append("list items missing after " + ", ".join(f"S{n}" for n in lead))
    tied = {u for b in a for u in b["links"]}
    loose = [u for u in res.get("references", []) if u not in tied]
    if loose:
        w.append(f"{len(loose)} cited links tied to no block (part of the AI Overview was not returned): " + " ".join(loose))
    # a link that belongs to no block means text is missing even when no lead-in shows it (vaccination query, 2026-10-18)
    return w, bool(lead or loose)


def aio_text(query, res):
    lines = [f"QUERY: {query}"]
    if res["aio"]:
        lines.append("AIO:")
        for n, b in enumerate(res["aio"], 1):
            lines.append(f"S{n}: {b['text']}")
            if b["links"]:  # a link the sentence only inherited (list-level) or got inline is marked; the sentence stays as is
                src = b.get("link_src") or {}
                lines.append("CITED: " + " ".join(u + (f" [{src[u]}-level]" if u in src and src[u] == "list" else
                                                       " [inline]" if u in src else "") for u in b["links"]))
    if res["organic"]:
        lines += ["COMPETITORS:"] + res["organic"][:10]
    return "\n".join(lines) + "\n"


VIEWER_RE = re.compile(r"^https?://(?:www\.)?google\.[a-z.]+/searchviewer/", re.I)


def clean_aio(res):
    """SerpApi's [Highlight start]/[Highlight end] marks are not Google's words, and Google's own viewer links (a map panel)
    are not a source: the marks go, the links are kept apart in google_viewer_links."""
    viewer = dict(res.get("google_viewer_links") or {})
    for n, b in enumerate(res["aio"], 1):
        t = re.sub(r"\s*\[Highlight (?:start|end)\]\s*", " ", b["text"]).strip()
        b["text"] = re.sub(r" ([,.;:!?])", r"\1", t) if t != b["text"] else t
        own = [u for u in b["links"] if VIEWER_RE.match(u)]
        if own:
            viewer[f"S{n}"] = own
            b["links"] = [u for u in b["links"] if u not in own]
    res["references"] = [u for u in res.get("references") or [] if not VIEWER_RE.match(u)]
    res["google_viewer_links"] = viewer


def write_files(query, res, o, out):
    clean_aio(res)
    stamp = res.get("fetched", datetime.datetime.now().strftime("%Y-%m-%d %H:%M"))
    slug = re.sub(r"[^a-z0-9]+", "-", query.lower()).strip("-")[:60]
    base = os.path.join(out, f"{slug}-{o['device']}-{stamp[:10]}")
    os.makedirs(out, exist_ok=True)
    if os.path.exists(base + "-fetch.json"):  # another fetch of this day keeps its files
        try:
            first = json.load(open(base + "-fetch.json", encoding="utf-8")).get("fetched")
        except (OSError, ValueError):
            first = ""
        if first != stamp:
            base += "-" + (re.sub(r"\D", "", stamp[10:]) or datetime.datetime.now().strftime("%H%M"))
    warn, incomplete = warnings_of(res)
    where = (((res.get("raw") or {}).get("serp") or {}).get("search_information") or {}).get("results_for")
    if where:
        warn.append(f"Google localised this result to '{where}': its pages and AI Overview are that place's, not the whole country's")
    written = []
    for old in (base + "-aio.txt", base + "-aio.incomplete.txt"):
        if os.path.exists(old):
            os.remove(old)
    if res["aio"]:
        p = base + ("-aio.incomplete.txt" if incomplete else "-aio.txt")
        open(p, "w", encoding="utf-8").write(aio_text(query, res))
        written.append(p)
    for part in ("paa", "related", "autosuggest", "organic"):
        if res.get(part):
            p = f"{base}-{part}.txt"
            open(p, "w", encoding="utf-8").write("\n".join(res[part]) + "\n")
            written.append(p)
    tr = res.get("autosuggest_templates") or []
    if tr:  # one CSV with every suggestion and its templates; the keyword-kept ones also as a plain list
        import csv
        p = base + "-autosuggest-templates.csv"
        with open(p, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["Suggestion", "Templates", "Keyword kept"])
            w.writerows([r["suggestion"], "; ".join(r["templates"]), r["keyword_kept"]] for r in tr)
        written.append(p)
        other = [r["suggestion"] for r in tr if r["keyword_kept"] == "no"]
        if other:
            p = base + "-autosuggest-keyword-changed.txt"
            open(p, "w", encoding="utf-8").write("\n".join(other) + "\n")
            written.append(p)
    meta = {"query": query, "provider": res.get("provider"), "fetched": stamp, "gl": o["gl"], "hl": o["hl"], "device": o["device"],
            "location": o.get("location", ""), "aio_shown": bool(res["aio"]), "searches_used": res.get("searches_used"), "searches_left": res.get("searches_left"),
            "warnings": warn, "autosuggest_templates": tr, "autosuggest_template_queries": res.get("autosuggest_template_queries") or [],
            **{k: res.get(k) for k in ("aio", "references", "google_viewer_links", "paa", "related", "autosuggest", "organic", "raw")}}
    json.dump(meta, open(base + "-fetch.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    written.append(base + "-fetch.json")
    return written, warn, incomplete, stamp


def main(argv):
    o = {"gl": "us", "hl": "en", "device": "desktop", "out": "serp", "json": "", "autosuggest": False, "templates": False,
         "prepositions": "", "location": ""}
    q, i = [], 1
    if not set(argv[1:]).isdisjoint(("--help", "-h", "help")) and len(argv) == 2:
        print(__doc__); return 2
    while i < len(argv):
        a = argv[i]
        if a == "--autosuggest":
            o["autosuggest"] = True; i += 1
        elif a == "--templates":
            o["templates"] = True; i += 1
        elif a.startswith("--") and a[2:] in o and i + 1 < len(argv):
            o[a[2:]] = argv[i + 1]; i += 2
        elif a.startswith("-"):  # never part of a paid query
            print(f"unknown option {a}; no search was made\n{__doc__}"); return 2
        else:
            q.append(a); i += 1
    query = " ".join(q).strip()
    if not query or o["device"] not in ("desktop", "mobile"):
        print(__doc__); return 2
    if o["json"]:
        try:
            res = json.load(open(o["json"], encoding="utf-8-sig"))
        except (OSError, ValueError) as e:
            raise SystemExit(f"cannot read {o['json']}: {e}")
        if "aio" not in res and "serp" in res:  # a raw serpapi save ({"serp", "ai_overview"})
            raw = res
            res = serpapi_normalize(raw["serp"], raw.get("ai_overview") or {})
            res.update(provider="serpapi", autosuggest=[], raw=raw,
                       fetched=datetime.datetime.fromtimestamp(os.path.getmtime(o["json"])).strftime("%Y-%m-%d %H:%M"))
        for k in ("gl", "hl", "device"):
            o[k] = res.get(k, o[k])
        o["location"] = res.get("location", "")
        res["searches_used"] = 0
    else:
        o["location"] = o["location"] or ("United States" if o["gl"] == "us" else "")
        name = os.environ.get("SERP_PROVIDER", "serpapi").strip().lower()
        if name not in PROVIDERS:
            raise SystemExit(f"SERP_PROVIDER '{name}' is not built; built: {sorted(PROVIDERS)}")
        res = PROVIDERS[name](query, o)
        res["provider"] = name
        res["fetched"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    written, warn, incomplete, stamp = write_files(query, res, o, os.path.abspath(o["out"]))
    a = res["aio"]
    print(f"{query} | {res.get('provider')} {o['device']} gl={o['gl']} hl={o['hl']} | {stamp} | searches used {res.get('searches_used')}"
          + (f", left this month {res['searches_left']}" if res.get("searches_left") is not None else ""))
    print("AI Overview: " + (f"{len(a)} blocks, {sum(1 for b in a if b['links'])} with links" if a else
                             "none shown for this query, place and device (write it in missing_inputs; try again another day)"))
    print(f"PAA {len(res.get('paa') or [])}, related {len(res.get('related') or [])}, autosuggest {len(res.get('autosuggest') or [])}, "
          f"organic {len(res.get('organic') or [])}")
    tr = res.get("autosuggest_templates") or []
    if tr:
        kept = sum(1 for r in tr if r["keyword_kept"] == "yes")
        print(f"Autosuggest templates (keyword + preposition, the keyword unchanged): {len(res.get('autosuggest_template_queries') or [])} "
              f"templates, {len(tr)} unique suggestions, {kept} keep the keyword, {len(tr) - kept} changed it (listed apart)")
        for t in res.get("autosuggest_template_queries") or []:
            print(f"  {t['query']}: {t['suggestions']}")
    for s, links in (res.get("google_viewer_links") or {}).items():
        print(f"{s}: {len(links)} link(s) to Google's own viewer (map panel), kept in -fetch.json, not a source"
              + ("" if a[int(s[1:]) - 1]["links"] else "; no other link, so not an uncited sentence"))
    for w in warn:
        print("WARNING:", w)
    if incomplete:
        print("The AI Overview file is .incomplete.: copy the missing list items from the browser under their lead-in block, "
              "then save it as -aio.txt. The ledger and aio_audit.py refuse it until then.")
    left = res.get("searches_left")
    if left is not None and left < LOW_SEARCHES:
        print(f"WARNING: only {left} searches left this month")
    # ISSUE-65: the query is in the name, so two searches of one day (extra buyer questions) never share a ledger source
    tag = f"{query} — {res.get('provider')} {stamp[:10]} {o['device']} {o['gl']}"
    print("files:"); [print("  " + p) for p in written]
    print(f"ledger names: \"AI Overview: Sentences — {tag}\", \"AI Overview: Cited URLs — {tag}\", \"PAA — {tag}\", "
          f"\"Related Searches — {tag}\", \"Autosuggest — {tag}\"")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
