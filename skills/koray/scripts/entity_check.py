#!/usr/bin/env python3
"""Entity data by API (U-129): what Google's Knowledge Graph and Wikidata say about an entity. A check for the map and the
brief, never the decision: a suggested type stays a suggestion (L19), a differing fact is verified on a primary source (U-89).

  kg "<name>" [--limit 5]        Knowledge Graph: is the name an entity for Google, its types and score, and which other
                                 entities share the name (needs GOOGLE_ENTITY_KEY, read on every run, never printed)
  wiki "<name or Q-id>"          Wikidata: description, instance of, every property with its value, and the Wikipedia and
                                 Wikidata URLs for schema sameAs (no key)
  class "<name or Q-id>" [--class Q-id] [--country Q-id|any] [--limit 150]
                                 how many entities of the same class (and country) carry each property of this entity:
                                 Root (70%+ of the sample, skill threshold), Rare, Unique (no other sampled entity has it),
                                 and the class's Root properties this entity lacks in Wikidata
  facts project_facts.json       the fact register's altitude / elevation / height values against Wikidata's elevation
  salience <file.txt | folder> [--main "<entity>"] [--top 25]
                                 TextRazor: every entity a page's article text names, with its relevance score (0-1, how
                                 central the entity is to the page), confidence, mention count and Wikidata Q-id; for a
                                 folder of competitor texts also one table across pages (in how many pages, average and
                                 highest relevance). With --main, the main entity's rank on every page is printed, so a
                                 draft whose main entity is not near the top is seen. Reads only the article part
                                 (research_tools.py article_lines: first [H1] to the end marker). Needs TEXTRAZOR_KEY
                                 (read on every run, never printed). The score is TextRazor's estimate, a check and
                                 never a ranking factor or a decision.

Every run writes its result as JSON in --out (default: entities). Wikipedia asks scripts to send a User-Agent with a contact:
set WIKI_CONTACT (an email or URL) once with setx; without it a generic one is sent.
"""
import datetime
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

KG = "https://kgsearch.googleapis.com/v1/entities:search"
WIKI = "https://en.wikipedia.org/w/api.php"
WD = "https://www.wikidata.org/w/api.php"
WD_ENTITY = "https://www.wikidata.org/wiki/Special:EntityData/{}.json"
SPARQL = "https://query.wikidata.org/sparql"
ROOT_SHARE = 0.70          # skill threshold: a property most of the class carries is Root (L19 gives no number)
SKIP_TYPES = {"external-id", "commonsMedia"}          # identifiers and image files are not attributes
SKIP_PROPS = {"P31", "P279", "P373", "P910", "P935", "P1343", "P8989", "P7867"}   # class, category, gallery and catalogue links
ELEVATION = "P2044"
HEIGHT_ATTR = re.compile(r"^(altitude|elevation|height)( above sea level)?$", re.I)


def agent():
    c = os.environ.get("WIKI_CONTACT", "").strip()
    return "KoraySkill/1.0 (semantic SEO research script" + (f"; {c})" if c else ")")


def get_json(url, params=None, timeout=60, retries=2):
    if params:
        url += "?" + urllib.parse.urlencode(params)
    # no Accept header: format=json asks for JSON, and the query service rate-limited requests that sent one (2026-10-18)
    req = urllib.request.Request(url, headers={"User-Agent": agent()})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        if e.code == 429 and retries:     # Wikidata's query service limits bursts; it says how long to wait
            wait = min(int(e.headers.get("Retry-After") or 0) or 10, 60)
            print(f"{urllib.parse.urlparse(url).netloc}: too many requests, waiting {wait} s")
            time.sleep(wait)
            return get_json(url, None, timeout, retries - 1)
        if e.code == 429:
            raise SystemExit(f"{urllib.parse.urlparse(url).netloc} HTTP 429: too many requests; wait a minute"
                             + ("" if os.environ.get("WIKI_CONTACT") else ", and set WIKI_CONTACT (scripts without a contact are limited first)"))
        try:
            msg = json.load(e).get("error", {})
            msg = msg.get("message", "") if isinstance(msg, dict) else str(msg)
        except ValueError:
            msg = ""
        host = urllib.parse.urlparse(url).netloc
        raise SystemExit(f"{host} HTTP {e.code}: {re.sub(r'AIza[0-9A-Za-z_-]+', '<key>', msg)[:300]}")
    except urllib.error.URLError as e:
        raise SystemExit(f"{urllib.parse.urlparse(url).netloc} not reachable ({e.reason})")


# ---------------------------------------------------------------- Knowledge Graph
def kg_summary(resp):
    out = []
    for el in resp.get("itemListElement") or []:
        r = el.get("result") or {}
        t = r.get("@type") or []
        out.append({"name": r.get("name", ""), "types": [x for x in (t if isinstance(t, list) else [t]) if x != "Thing"],
                    "description": r.get("description", ""), "score": round(el.get("resultScore") or 0, 1),
                    "kg_id": r.get("@id", ""), "wikipedia": (r.get("detailedDescription") or {}).get("url", "")})
    notes = []
    if not out:
        notes.append("Google's Knowledge Graph returns no entity for this name: it is a string, not a known entity, for Google")
    elif len(out) > 1 and out[1]["score"] >= 0.2 * max(out[0]["score"], 1):
        notes.append(f"another entity shares the name ('{out[1]['name']}', {', '.join(out[1]['types']) or 'no type'}): "
                     "the page must make clear which one it is about")
    return {"results": out, "notes": notes}


def cmd_kg(name, limit):
    key = os.environ.get("GOOGLE_ENTITY_KEY", "").strip()
    if not key:
        raise SystemExit('GOOGLE_ENTITY_KEY is not set: setx GOOGLE_ENTITY_KEY "<key>" in your own PowerShell window, then open a new one')
    s = kg_summary(get_json(KG, {"query": name, "limit": limit, "languages": "en", "key": key}))
    for r in s["results"]:
        print(f"  {r['score']:>9}  {r['name']} | {', '.join(r['types']) or '-'} | {r['description']}" + (f" | {r['wikipedia']}" if r["wikipedia"] else ""))
    for n in s["notes"]:
        print("NOTE:", n)
    return s


# ---------------------------------------------------------------- Wikidata
def resolve(name):
    """A Q-id as given; else the English Wikipedia article's Wikidata item; else Wikidata's own search."""
    if re.fullmatch(r"Q\d+", name.strip()):
        return name.strip()
    d = get_json(WIKI, {"action": "query", "format": "json", "prop": "pageprops", "redirects": 1, "titles": name})
    for p in (d.get("query") or {}).get("pages", {}).values():
        q = (p.get("pageprops") or {}).get("wikibase_item")
        if q:
            return q
    d = get_json(WD, {"action": "wbsearchentities", "format": "json", "language": "en", "type": "item", "limit": 1, "search": name})
    hits = d.get("search") or []
    if not hits:
        raise SystemExit(f"Wikidata has no entity for '{name}'")
    return hits[0]["id"]


def labels(ids):
    ids, out = sorted(set(ids)), {}
    for i in range(0, len(ids), 50):
        d = get_json(WD, {"action": "wbgetentities", "format": "json", "props": "labels", "languages": "en", "ids": "|".join(ids[i:i + 50])})
        for k, v in (d.get("entities") or {}).items():
            out[k] = ((v.get("labels") or {}).get("en") or {}).get("value", k)
    return out


def snak_value(snak):
    """(text, ids to label) for one main snak; units and items stay as ids until labelled."""
    dv = (snak.get("datavalue") or {}).get("value")
    if dv is None:
        return "", []
    if isinstance(dv, dict):
        if "amount" in dv:
            unit = dv.get("unit", "1").rsplit("/", 1)[-1]
            amt = dv["amount"].lstrip("+")
            return (amt + ("" if unit == "1" else " {" + unit + "}")), ([] if unit == "1" else [unit])
        if "id" in dv:
            return "{" + dv["id"] + "}", [dv["id"]]
        if "latitude" in dv:
            return f"{dv['latitude']:.5f}, {dv['longitude']:.5f}", []
        if "time" in dv:
            return dv["time"].lstrip("+")[:10], []
        if "text" in dv:
            return dv["text"], []
    return str(dv), []


def entity_props(ent):
    """{P-id: [values]} of the entity's attribute properties (identifiers, images and class links left out)."""
    out = {}
    for pid, claims in (ent.get("claims") or {}).items():
        if pid in SKIP_PROPS:
            continue
        vals = []
        for c in claims:
            s = c.get("mainsnak") or {}
            if s.get("datatype") in SKIP_TYPES or s.get("snaktype") != "value":
                continue
            vals.append(s)
        if vals:
            out[pid] = vals
    return out


def wd_summary(qid, ent, lab):
    def fill(t):
        return re.sub(r"\{(Q\d+)\}", lambda m: lab.get(m.group(1), m.group(1)), t)
    props = {}
    for pid, snaks in entity_props(ent).items():
        props[pid] = {"label": lab.get(pid, pid), "values": [fill(snak_value(s)[0]) for s in snaks]}
    inst = [fill("{" + c["mainsnak"]["datavalue"]["value"]["id"] + "}") for c in (ent.get("claims") or {}).get("P31", [])
            if (c.get("mainsnak") or {}).get("datavalue")]
    wp = ((ent.get("sitelinks") or {}).get("enwiki") or {}).get("title")
    same = [f"https://www.wikidata.org/wiki/{qid}"] + ([f"https://en.wikipedia.org/wiki/{wp.replace(' ', '_')}"] if wp else [])
    return {"id": qid, "label": ((ent.get("labels") or {}).get("en") or {}).get("value", qid),
            "description": ((ent.get("descriptions") or {}).get("en") or {}).get("value", ""),
            "instance_of": inst, "properties": props, "sameAs": same}


def fetch_entity(qid):
    d = get_json(WD_ENTITY.format(qid))
    ent = (d.get("entities") or {}).get(qid)
    if not ent:      # a redirected item comes back under its new id
        ent = next(iter((d.get("entities") or {}).values()), None)
    if not ent:
        raise SystemExit(f"Wikidata returned no data for {qid}")
    return ent


def cmd_wiki(name):
    qid = resolve(name)
    ent = fetch_entity(qid)
    need = set(entity_props(ent)) | {c["mainsnak"]["datavalue"]["value"]["id"] for c in (ent.get("claims") or {}).get("P31", [])
                                     if (c.get("mainsnak") or {}).get("datavalue")}
    for snaks in entity_props(ent).values():
        for s in snaks:
            need |= set(snak_value(s)[1])
    s = wd_summary(qid, ent, labels(need))
    print(f"{s['label']} ({qid}) - {s['description']}")
    print("instance of:", ", ".join(s["instance_of"]) or "-")
    for pid, p in sorted(s["properties"].items(), key=lambda x: x[1]["label"].lower()):
        print(f"  {p['label']} ({pid}): {'; '.join(p['values'])[:150]}")
    print("sameAs:", " ".join(s["sameAs"]))
    return s


# ---------------------------------------------------------------- class comparison (L19 types, suggested)
def type_properties(own, counts, members, entity_in_sample):
    """own: the entity's P-ids; counts: {P-id: sampled members that carry it}; members: sample size."""
    others = max(members - (1 if entity_in_sample else 0), 1)
    rows = []
    for pid in sorted(own):
        n = counts.get(pid, 0) - (1 if entity_in_sample else 0)
        n = max(n, 0)
        share = n / others
        t = "Root" if share >= ROOT_SHARE else ("Unique" if n == 0 else "Rare")
        rows.append({"property": pid, "others_with_it": n, "share": round(share, 2), "suggested_type": t})
    missing = sorted((p for p, n in counts.items() if p not in own and p not in SKIP_PROPS and n / max(members, 1) >= ROOT_SHARE),
                     key=lambda p: -counts[p])
    return rows, missing


def sparql(q):
    return get_json(SPARQL, {"query": q, "format": "json"}, timeout=120)["results"]["bindings"]


def cmd_class(name, cls, country, limit):
    qid = resolve(name)
    ent = fetch_entity(qid)
    claims = ent.get("claims") or {}
    if not cls:
        cl = [c["mainsnak"]["datavalue"]["value"]["id"] for c in claims.get("P31", []) if (c.get("mainsnak") or {}).get("datavalue")]
        if not cl:
            raise SystemExit(f"{qid} has no 'instance of' (P31): give the class with --class Q-id")
        cls = cl[0]
    if country is None:
        cc = [c["mainsnak"]["datavalue"]["value"]["id"] for c in claims.get("P17", []) if (c.get("mainsnak") or {}).get("datavalue")]
        country = cc[0] if cc else "any"
    where = f"?item wdt:P31 wd:{cls} ." + ("" if country == "any" else f" ?item wdt:P17 wd:{country} .")
    mem = [b["item"]["value"].rsplit("/", 1)[-1] for b in sparql(f"SELECT DISTINCT ?item WHERE {{ {where} }} LIMIT {int(limit)}")]
    if len(mem) < 5:
        raise SystemExit(f"only {len(mem)} entities of class {cls}" + ("" if country == "any" else f" in {country}") +
                         ": too few to type attributes; try --country any or another --class")
    vals = " ".join("wd:" + m for m in mem)
    q = (f"SELECT ?p (COUNT(DISTINCT ?item) AS ?n) WHERE {{ VALUES ?item {{ {vals} }} ?item ?pd ?v . "
         "?prop wikibase:directClaim ?pd ; wikibase:propertyType ?t . "
         "FILTER(?t != wikibase:ExternalId && ?t != wikibase:CommonsMedia) BIND(STRAFTER(STR(?prop), 'entity/') AS ?p) } GROUP BY ?p")
    counts = {b["p"]["value"]: int(b["n"]["value"]) for b in sparql(q)}
    own = set(entity_props(ent))
    rows, missing = type_properties(own, counts, len(mem), qid in mem)
    lab = labels([r["property"] for r in rows] + missing[:15] + [cls] + ([] if country == "any" else [country]))
    scope = lab.get(cls, cls) + ("" if country == "any" else " in " + lab.get(country, country))
    print(f"{ent.get('labels', {}).get('en', {}).get('value', qid)} ({qid}) against {len(mem)} entities of class: {scope}")
    print(f"suggested type (skill threshold: Root at {int(ROOT_SHARE * 100)}%+ of the others, Unique when none has it); "
          "the final type is decided from the class with type_reason (L19)")
    order = {"Unique": 0, "Root": 1, "Rare": 2}
    for r in sorted(rows, key=lambda r: (order[r["suggested_type"]], -r["share"])):
        r["label"] = lab.get(r["property"], r["property"])
        print(f"  {r['suggested_type']:6} {r['share']:>5.0%}  {r['label']} ({r['property']})")
    if missing:
        print("class Root properties this entity lacks in Wikidata (check the page covers them):")
        for p in missing[:15]:
            print(f"  {counts[p] / len(mem):>5.0%}  {lab.get(p, p)} ({p})")
    return {"id": qid, "class": cls, "country": country, "sample": len(mem), "properties": rows,
            "class_root_missing": [{"property": p, "label": lab.get(p, p), "share": round(counts[p] / len(mem), 2)} for p in missing[:15]]}


# ---------------------------------------------------------------- fact register against Wikidata
def first_metres(v):
    m = re.search(r"(\d[\d,]*(?:\.\d+)?)\s?(m|metres|meters)\b", str(v))
    return float(m.group(1).replace(",", "")) if m else None


def metres(text):
    """'5645 {Q11573}' -> 5645.0; a value in feet (Q3710) is converted; another unit -> None."""
    m = re.match(r"(-?[\d.]+)(?:\s*\{(Q\d+)\})?", text or "")
    if not m:
        return None
    unit = m.group(2) or "Q11573"
    return float(m.group(1)) * {"Q11573": 1.0, "Q3710": 0.3048}[unit] if unit in ("Q11573", "Q3710") else None


def compare_facts(facts, lookup):
    """lookup(entity) -> Wikidata elevation in metres or None. Only whole altitude/elevation/height attributes are compared."""
    out = []
    for f in facts:
        if not HEIGHT_ATTR.match(str(f.get("attribute") or "").strip()):
            continue
        ours = first_metres(f.get("value"))
        if ours is None:
            continue
        wd = lookup(f.get("entity", ""))
        if wd is None:
            st = "no Wikidata elevation"
        elif abs(wd - ours) <= max(5, 0.002 * ours):
            st = "agrees"
        else:
            st = f"differs: Wikidata {wd:,.0f} m - verify on a primary source; never copy Wikidata's value without one (U-89)"
        out.append({"entity": f.get("entity"), "attribute": f.get("attribute"), "ours": ours, "wikidata": wd, "status": st})
    return out


def cmd_facts(path):
    facts = json.load(open(path, encoding="utf-8-sig"))
    cache = {}

    def lookup(name):
        if name not in cache:
            try:
                qid = resolve(name)
                el = entity_props(fetch_entity(qid)).get(ELEVATION) or []
                cache[name] = metres(snak_value(el[0])[0]) if el else None
            except SystemExit:
                cache[name] = None
        return cache[name]
    res = compare_facts(facts, lookup)
    for r in res:
        print(f"  {r['entity']} | {r['attribute']} | ours {r['ours']:,.0f} m | {r['status']}")
    if not res:
        print("no altitude / elevation / height fact with a metre value in the register")
    return {"file": os.path.abspath(path), "compared": res}


# ---------------------------------------------------------------- TextRazor salience
TEXTRAZOR = "https://api.textrazor.com/"
TR_MAX_BYTES = 190_000          # TextRazor accepts up to 200 KB of text per request; a margin is kept
TAG_RE = re.compile(r"^\s*(\[H\d\]\s*|- |\* |\d+\.\s+)")


def article_text(path):
    """The article part of a saved page text, as research_tools.py reads it, with the block tags removed."""
    try:
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "research"))
        from research_tools import article_lines
        lines = article_lines(path)
    except ImportError:
        lines = open(path, encoding="utf-8", errors="replace").read().splitlines()
    out = []
    for ln in lines:
        if ln.startswith("TITLE:") or ln.strip() == "[[END]]":
            continue
        ln = TAG_RE.sub("", ln)
        if ln.startswith("|"):
            ln = " ; ".join(c.strip() for c in ln.strip("|").split("|") if c.strip() and not set(c.strip()) <= set("-: "))
        if ln.strip():
            out.append(ln.strip())
    return "\n".join(out)


def textrazor(text, key):
    body = urllib.parse.urlencode({"text": text, "extractors": "entities", "languageOverride": "eng"}).encode()
    req = urllib.request.Request(TEXTRAZOR, data=body, headers={"x-textrazor-key": key, "User-Agent": agent()})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        try:
            msg = json.load(e).get("error", "")
        except ValueError:
            msg = ""
        if e.code in (401, 403):
            raise SystemExit("TextRazor rejected the key - set a new one: setx TEXTRAZOR_KEY \"<key>\" (then open a new window)")
        if e.code == 429 or "limit" in str(msg).lower():
            raise SystemExit("TextRazor: the day's free requests (500) are used up, or too many at once; try again later")
        raise SystemExit(f"api.textrazor.com HTTP {e.code}: {str(msg)[:300]}")
    except urllib.error.URLError as e:
        raise SystemExit(f"api.textrazor.com not reachable ({e.reason})")


def tr_entities(resp):
    """One row per entity: TextRazor returns one item per mention, so mentions are merged by entity id."""
    rows = {}
    for e in (resp.get("response") or {}).get("entities") or []:
        eid = e.get("entityId") or e.get("matchedText") or ""
        if not eid:
            continue
        r = rows.setdefault(eid, {"entity": eid, "wikidata": e.get("wikidataId", ""), "wikipedia": e.get("wikiLink", ""),
                                  "types": sorted(set(e.get("type") or [])), "relevance": 0.0, "confidence": 0.0,
                                  "mentions": 0, "matched": []})
        r["mentions"] += 1
        r["relevance"] = max(r["relevance"], round(float(e.get("relevanceScore") or 0), 3))
        r["confidence"] = max(r["confidence"], round(float(e.get("confidenceScore") or 0), 2))
        m = e.get("matchedText", "")
        if m and m not in r["matched"]:
            r["matched"].append(m)
        if not r["wikidata"] and e.get("wikidataId"):
            r["wikidata"] = e["wikidataId"]
    return sorted(rows.values(), key=lambda r: (-r["relevance"], -r["mentions"], r["entity"]))


def main_rank(ents, main):
    m = main.lower().strip()
    for i, r in enumerate(ents, 1):
        if r["entity"].lower() == m or m in (x.lower() for x in r["matched"]) or (r["wikidata"] and r["wikidata"] == main.strip()):
            return i, r
    return None, None


def cmd_salience(what, main, top):
    key = os.environ.get("TEXTRAZOR_KEY", "").strip()
    if not key:
        raise SystemExit('TEXTRAZOR_KEY is not set: setx TEXTRAZOR_KEY "<key>" in your own PowerShell window, then open a new one')
    files = ([os.path.join(what, f) for f in sorted(os.listdir(what)) if f.lower().endswith(".txt")]
             if os.path.isdir(what) else [what])
    if not files:
        raise SystemExit(f"no .txt page text in {what}")
    pages, notes = [], []
    for f in files:
        text = article_text(f)
        words = len(text.split())
        cut_note = ""
        raw = text.encode("utf-8")
        if len(raw) > TR_MAX_BYTES:
            text = raw[:TR_MAX_BYTES].decode("utf-8", "ignore")
            cut_note = f"text longer than {TR_MAX_BYTES:,} bytes: only the first part was sent"
            notes.append(f"{os.path.basename(f)}: {cut_note}")
        ents = tr_entities(textrazor(text, key)) if text.strip() else []
        page = {"file": os.path.abspath(f), "words_sent": len(text.split()), "words_article": words,
                "entities": len(ents), "limit_note": cut_note, "rows": ents}
        print(f"\n== {os.path.basename(f)}  ({page['words_article']:,} article words, {len(ents)} entities)")
        for r in ents[:top]:
            print(f"  {r['relevance']:.3f}  x{r['mentions']:<3} {r['entity']}" + (f" | {r['wikidata']}" if r["wikidata"] else ""))
        if len(ents) > top:
            print(f"  ... {len(ents) - top} more in the JSON")
        if main:
            rank, r = main_rank(ents, main)
            page["main_rank"] = rank
            print(f"  MAIN '{main}': " + (f"rank {rank} of {len(ents)}, relevance {r['relevance']:.3f}" if rank
                                          else "not found as an entity on this page"))
        pages.append(page)
    res = {"pages": pages, "notes": notes, "source": "TextRazor entities (relevanceScore, confidenceScore, wikidataId)"}
    if len(pages) > 1:
        agg = {}
        for p in pages:
            for r in p["rows"]:
                a = agg.setdefault(r["entity"], {"entity": r["entity"], "wikidata": r["wikidata"], "pages": 0,
                                                 "relevance_sum": 0.0, "relevance_max": 0.0, "mentions": 0, "in": []})
                a["pages"] += 1
                a["relevance_sum"] += r["relevance"]
                a["relevance_max"] = max(a["relevance_max"], r["relevance"])
                a["mentions"] += r["mentions"]
                a["in"].append(os.path.basename(p["file"]))
                a["wikidata"] = a["wikidata"] or r["wikidata"]
        across = []
        for a in agg.values():
            a["relevance_avg"] = round(a.pop("relevance_sum") / len(pages), 3)   # a page without the entity counts as 0
            across.append(a)
        across.sort(key=lambda a: (-a["pages"], -a["relevance_avg"], a["entity"]))
        res["across_pages"] = across
        print(f"\n== across {len(pages)} pages (pages | average relevance, a missing page counted as 0 | highest)")
        for a in across[:top]:
            print(f"  {a['pages']}/{len(pages)}  {a['relevance_avg']:.3f}  {a['relevance_max']:.3f}  {a['entity']}"
                  + (f" | {a['wikidata']}" if a["wikidata"] else ""))
    for n in notes:
        print("NOTE:", n)
    return res


def main(argv):
    args = argv[1:]
    opt = {"--limit": None, "--class": None, "--country": None, "--out": "entities", "--main": None, "--top": None}
    for k in list(opt):
        if k in args:
            i = args.index(k)
            if i + 1 >= len(args):
                print(__doc__); return 2
            opt[k] = args[i + 1]; del args[i:i + 2]
    if (len(args) != 2 or args[0] not in ("kg", "wiki", "class", "facts", "salience")
            or (opt["--limit"] and not opt["--limit"].isdigit()) or (opt["--top"] and not opt["--top"].isdigit())):
        print(__doc__); return 2
    cmd, what = args
    if cmd == "kg":
        res = cmd_kg(what, int(opt["--limit"] or 5))
    elif cmd == "wiki":
        res = cmd_wiki(what)
    elif cmd == "class":
        res = cmd_class(what, opt["--class"], opt["--country"], int(opt["--limit"] or 150))
    elif cmd == "salience":
        res = cmd_salience(what, opt["--main"], int(opt["--top"] or 25))
    else:
        res = cmd_facts(what)
    res = {"command": cmd, "query": what, "checked": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"), **res}
    os.makedirs(opt["--out"], exist_ok=True)
    slug = re.sub(r"[^a-z0-9]+", "-", os.path.basename(what).lower()).strip("-")[:60] or "x"
    path = os.path.join(os.path.abspath(opt["--out"]), f"{cmd}-{slug}-{datetime.date.today().isoformat()}.json")
    json.dump(res, open(path, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print("wrote", path)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
