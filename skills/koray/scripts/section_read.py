#!/usr/bin/env python3
"""Section-level competitor read (U-88): how much each competitor says per topic, matched to the brief's rows.

Usage:
  python section_read.py brief.json pages/text/*.txt [--draft draft.md] [--json] [--write]

A page-level read (U-58) gives one word count per competitor page, so a brief could plan a 100-word section for a topic
that every competitor treats in 300 words with 8 facts, and nothing flagged it (found on the EBC age-limit article,
16 October 2026). This script:

1. splits each saved competitor body text into sections (a Markdown heading, or a short title-case line / question that is
   followed by body text);
2. counts per section the words and the specific statements: a sentence or list line with a number, a proper noun or a
   quotation (the facts a reader can check, not filler);
3. gives each competitor section to the ONE brief row whose heading, section terms and attributes it shares most words
   with (at least 2 distinctive words; the central entity's own words do not count);
4. per row prints the matched sections, the largest fact count (max_facts) and a suggested word limit:
   max(current word_limit, max_facts x WORDS_PER_FACT), rounded up to 10. WORDS_PER_FACT is a skill threshold
   (one 14-word sentence for the fact plus its condition), not a Koray lecture rule.

--write stores the result as brief["section_read"] (validate_brief.py K141w reads it). With --draft the finished draft's
sections are counted the same way and every row that carries fewer specific statements than the competitors' max is
listed, so the writer adds the missing facts or keeps the row short with a written reason.
"""
import json
import math
import os
import re
import sys

WORDS_PER_FACT = 18
STOP = set("""a an the and or but of to in on for with at by from is are was were be been it its this that these those as if
then than so not no do does did can could you your we our they their them there here what which who when where why how all any
each more most some such only own same very just also into over under about after before between up down out off per vs should
will would may might must have has had i me my""".split())
MD_HEAD = re.compile(r"^#{1,6}\s+(.+?)\s*#*\s*$")
# An FAQ question saved without its '?' ("Can a 70-year-old trek to Everest Base Camp", "Can I cancel the plan anytime") is still a heading.
QUESTION = re.compile(r"^(?:what|can|is|are|how|should|do|does|who|when|why|which|will)\b[^.!]*$", re.I)
# A section longer than this was not split (a forum thread, an itinerary blob): it is listed, never used for a limit.
BLOB_WORDS = 600


def toks(s):
    return [w for w in re.findall(r"[a-z0-9]+", s.lower()) if w not in STOP and len(w) > 1]


def is_title(line):
    words = re.findall(r"[A-Za-z][A-Za-z'’-]*", line)
    content = [w for w in words if w.lower() not in STOP]
    return bool(content) and sum(1 for w in content if w[0].isupper()) / len(content) >= 0.6


def split_sections(text):
    lines = [l.rstrip() for l in text.splitlines()]
    md = any(MD_HEAD.match(l) for l in lines)
    secs, cur = [], {"heading": "(intro)", "lines": []}
    nonempty = [i for i, l in enumerate(lines) if l.strip()]
    for pos, i in enumerate(nonempty):
        s = lines[i].strip()
        nxt = lines[nonempty[pos + 1]].strip() if pos + 1 < len(nonempty) else ""
        head = None
        m = MD_HEAD.match(s)
        if m:
            head = m.group(1)
        elif not md and not re.match(r"^(?:[-*•]|\d+[.)])\s", s) and len(s.split()) <= 16 and not s.endswith((":", ",", ";")) \
                and not re.search(r"[.!?]\s+[A-Z]", s) and (s.endswith("?") or is_title(s) or QUESTION.match(s)) \
                and len(nxt.split()) >= 6:
            head = s.rstrip(".")
        if head:
            secs.append(cur)
            cur = {"heading": head, "lines": []}
        else:
            cur["lines"].append(s)
    secs.append(cur)
    out = []
    for sc in secs:
        body = "\n".join(sc["lines"]).strip()
        if not body:
            continue
        out.append({"heading": sc["heading"], "words": len(re.findall(r"[A-Za-z0-9]+", body)), "facts": count_facts(body),
                    "body": body})
    return out


def count_facts(body):
    """Specific statements: sentences or list lines with a number, a proper noun after the first word, or a quotation."""
    body = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", body)
    units = [u.strip() for u in re.split(r"(?<=[.!?])\s+|\n+", body) if len(re.findall(r"[A-Za-z]+", u)) >= 3]
    n = 0
    for u in units:
        u2 = re.sub(r"^[-*•|\s]+", "", u)
        words = u2.split()
        proper = any(w[:1].isupper() and w.strip("“\"'(").isalpha() for w in words[1:])
        if re.search(r"\d", u2) or proper or re.search(r"[\"“][^\"”]{3,}[\"”]", u2):
            n += 1
    return n


def row_profile(row, entity_words):
    words = toks(row.get("vector", ""))
    for t in row.get("section_terms") or []:
        words += toks(str(t))
    for a in row.get("attributes") or []:
        words += toks(str(a))
    return {w for w in words if w not in entity_words}


def match(brief, comp_secs):
    page = brief.get("page") or {}
    # the entity's words and its short forms ('the trek', 'the app', 'the clinic') match every section, so they never decide
    short = page.get("entity_short") or []
    entity_words = set(toks(page.get("central_entity", ""))) | set(toks(" ".join(short if isinstance(short, list) else [str(short)])))
    rows = brief.get("rows") or []
    profiles = [row_profile(r, entity_words) for r in rows]
    per_row = {n: [] for n in range(1, len(rows) + 1)}
    unmatched = []
    for site, sec in comp_secs:
        st = set(toks(sec["heading"])) | set(toks(" ".join(sec["body"].split()[:60])))
        st -= entity_words
        head_t = set(toks(sec["heading"])) - entity_words
        # the heading itself must share a word with the row: body words alone match too loosely ('Group Size' → age table)
        scores = [(len(st & p) + len(head_t & p), n) for n, p in enumerate(profiles, 1) if head_t & p]
        best, n = max(scores) if scores else (0, 0)
        if sec["words"] > BLOB_WORDS:
            unmatched.append({"site": site, "heading": sec["heading"][:80], "words": sec["words"], "facts": sec["facts"],
                              "why": f"over {BLOB_WORDS} words: not split into sections"})
        elif best >= 3 and sum(1 for s, _ in scores if s == best) == 1:
            per_row[n].append({"site": site, "heading": sec["heading"][:80], "words": sec["words"], "facts": sec["facts"]})
        else:
            unmatched.append({"site": site, "heading": sec["heading"][:80], "words": sec["words"], "facts": sec["facts"]})
    out = []
    for n, r in enumerate(rows, 1):
        m = per_row[n]
        mx = max([x["facts"] for x in m], default=0)
        cur = r.get("word_limit") or 0
        owner = str(r.get("owner") or "self")
        # A row whose detail belongs to an owner page keeps a short answer here (U-42): competitors' long sections on that
        # topic raise the owner page's plan, never this row's limit.
        sug = cur if owner != "self" or not m else max(cur, int(math.ceil(mx * WORDS_PER_FACT / 10.0) * 10))
        out.append({"row": n, "vector": r.get("vector", ""), "word_limit": cur, "owner": owner, "matched": m, "max_facts": mx,
                    "max_words": max([x["words"] for x in m], default=0), "suggested_word_limit": sug,
                    "do_not_cover": r.get("do_not_cover") or []})
    return out, unmatched


def draft_sections(path, rows):
    text = open(path, encoding="utf-8-sig").read()
    heads = {re.sub(r"\W+", " ", r.get("vector", "")).strip().lower(): n for n, r in enumerate(rows, 1)}
    secs, cur, body = {}, None, []
    for line in text.splitlines() + ["# end"]:
        m = MD_HEAD.match(line.strip())
        if m:
            if cur:
                b = "\n".join(body)
                secs[cur] = {"words": len(re.findall(r"[A-Za-z0-9]+", b)), "facts": count_facts(b)}
            cur, body = heads.get(re.sub(r"\W+", " ", m.group(1)).strip().lower()), []
        else:
            body.append(line)
    return secs


def main(argv):
    args = argv[1:]
    if len(args) < 2 or args[0] in ("-h", "--help"):
        sys.exit(__doc__)
    as_json = "--json" in args
    write = "--write" in args
    draft = args[args.index("--draft") + 1] if "--draft" in args else None
    files = [a for a in args[1:] if not a.startswith("--") and a != draft]
    brief_path = args[0]
    brief = json.load(open(brief_path, encoding="utf-8-sig"))
    comp = []
    files = [x for f in files for x in (sorted(os.path.join(f, n) for n in os.listdir(f) if n.lower().endswith(".txt"))
                                        if os.path.isdir(f) else [f])]
    for f in files:
        site = os.path.splitext(os.path.basename(f))[0]
        for s in split_sections(open(f, encoding="utf-8", errors="replace").read()):
            comp.append((site, s))
    rows_out, unmatched = match(brief, comp)
    gaps = []
    if draft:
        ours = draft_sections(draft, brief.get("rows") or [])
        for r in rows_out:
            o = ours.get(r["row"])
            if o is not None:
                r["draft_words"], r["draft_facts"] = o["words"], o["facts"]
                if r["matched"] and o["facts"] < r["max_facts"] and r["owner"] == "self":
                    gaps.append(r)
    result = {"files": [os.path.basename(f) for f in files], "words_per_fact": WORDS_PER_FACT, "rows": rows_out,
              "unmatched_sections": len(unmatched)}
    if write:
        brief["section_read"] = {k: v for k, v in result.items()}
        json.dump(brief, open(brief_path, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    if as_json:
        print(json.dumps({**result, "unmatched": unmatched}, indent=1, ensure_ascii=False))
        return
    print(f"== {len(files)} competitor texts, {len(comp)} sections, {len(comp) - len(unmatched)} matched to a row")
    for r in rows_out:
        flag = " ⇧" if r["suggested_word_limit"] > r["word_limit"] else ""
        d = f" | draft {r['draft_facts']} facts / {r['draft_words']} words" if "draft_facts" in r else ""
        own = f" (owner {r['owner']}: limit kept)" if r["owner"] != "self" and r["matched"] else ""
        print(f"[{r['row']}] {r['vector'][:55]} — limit {r['word_limit']} → suggested {r['suggested_word_limit']}{flag}{own}; "
              f"competitor max {r['max_facts']} facts / {r['max_words']} words in {len(r['matched'])} sections{d}")
        for x in sorted(r["matched"], key=lambda x: -x["facts"])[:3]:
            print(f"     {x['site']}: {x['heading'][:60]} ({x['facts']} facts, {x['words']} words)")
        if r["do_not_cover"] and r["suggested_word_limit"] > r["word_limit"]:
            print(f"     check: do not count a matched section that is this row's do_not_cover: {', '.join(map(str, r['do_not_cover']))}")
    if draft:
        print(f"\n-- rows where the draft carries fewer specific statements than the competitors' max ({len(gaps)})")
        print("   Read each matched heading first: a section on another page's topic (summit records, a day-by-day itinerary)")
        print("   is not a gap. For a real gap, add the missing facts (verified, U-48) or keep the row with a written reason.")
        for r in gaps:
            print(f"   [{r['row']}] {r['vector'][:55]}: draft {r['draft_facts']} < competitor {r['max_facts']}")
    if write:
        print(f"\nsection_read written to {brief_path}")


if __name__ == "__main__":
    import json as _json
    try:
        main(sys.argv)
    except FileNotFoundError as _e:
        sys.exit(f"ERROR: file not found: {_e.filename} — check the path")
    except _json.JSONDecodeError as _e:
        sys.exit(f"ERROR: not valid JSON ({_e.msg} at line {_e.lineno}, column {_e.colno}) — fix the file or rebuild it "
                 f"with the script that wrote it")
