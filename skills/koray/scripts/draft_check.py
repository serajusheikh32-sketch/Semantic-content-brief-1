#!/usr/bin/env python3
"""Draft checks and the expert scorecard: the Check step of Plan → Write → Check → Fix (U-199, U-200, U-203 to U-206,
2026-10-29, from the user's AI Citation Strategy plan and the vaccination engine test).

The writer writes from the brief, a short style guide and 2-3 style anchors; the rules are checked here, after the
draft exists, so the writer is not asked to hold 600 rules while writing. The script decides what can be counted; each
expert's review checks are filled in by a separate reviewer (findings only, no rewrite) and scored here. The Fix step
rewrites only the paragraphs that hold a sentence a finding names, then the draft is checked and scored again.

Usage:
  python draft_check.py check <draft.md|.txt|.docx> [--brief brief.json] [--facts project_facts.json] [--keyword "<main keyword>"]
                              [--keep "<entity names, comma separated>"] [--allow "<numbers, comma separated>"] [--cards cards.json] [--json out.json]
  python draft_check.py template                       the review checks each reviewer fills in (reviews.json)
  python draft_check.py score <draft> --brief brief.json --reviews reviews.json [--facts …] [--keep …] [--before old.json]
                              [--out scorecard.json] [--layer koray|expert|human]
      The scorecard prints as three separate passes (Koray, the AIO / LLM expert layer, the human read), each with its own
      scores; --layer prints and gates one pass only. Fix the Koray pass before reading the expert pass.
  python draft_check.py fixcheck <before draft> <after draft> --findings <reviews.json | findings.json | check --json file>

Checks (D…w = warning, its measure is approximate):
  D01 fact lock: every number in the draft is in the brief or project_facts.json (U-205) — gate
  D02 one number at most twice in the prose (intro + its own section) (U-206)
  D03 the first sentence answers: up to 40 words, the query's words, a number when the query asks one (U-203)
  D04 every table is led by a sentence that states its key numbers (U-203)
  D05 list items are 'Label: full sentence' or full sentences, never '… are included' fragments or one repeated ending (U-200)
  D06 no 5-word phrase repeated in two sentences; entity names given with --keep are allowed (U-206)
  D07 no 3 sentences in a row that start with the same word (U-206)
  D08 no announcement bridges ('the next section …', 'let's look at …'): L19-04 keeps one bridge per section, with meaning (U-206)
  D09w a rule, legal or requirement sentence has its official source and a date in its paragraph (U-199)
  D10w a section that holds a number gives one in its first two sentences (U-203)
  D11 the H1 holds the main keyword's words (U-203)
  D12 scorecard gate: fact lock passes, every expert 8/10 or more, no expert lower than the last scorecard (U-204)
  D13 fix check: the Fix step changed only flagged sentences and the rest of their paragraphs (no number lost there), and
      wrote new ones only in their sections (U-204)
  D14 the Central Entity's full name at most once in a section's prose; the short forms after it (U-214)
  D15 the brand name at most once per 300 words of prose (3 allowed on a short page) (U-214)
  D16 no two-word sentence opening more than 4 times (or 3% of the sentences) (U-214)
  D17 the main keyword per 100 words within style_targets.keyword_per_100_max (U-214)
  D18 no lone bridge endings: at most 20% of the sections end on a one-sentence paragraph that only points at the next
      heading (a word of it, no number, no new name, no source) (U-93, U-228)
  D19 no stock AI words ('pristine', 'breathtaking', 'nestled', 'embark', 'delve', 'it is worth noting' …) (U-228)
  D22w the voice of the prose against Koray's own 29 water articles: reasons, named sources, pronoun openings, varied
       sentence length, 'The / A' openings (2026-11-30). A warning only: a page that is not like Koray's can have a reason,
       and a sentence rewritten to please a count reads worse. Measured once, after the whole draft is written
  D23  (draft_check.py sources <draft> --map sources.json) a sentence that says what a source says has the source's
       whole page saved and read, the quote is on it and its numbers are in the quote (source_check.py)
  D26 one source is named in at most 3 sentences of the body text (names from the facts' source fields; the brand,
      tables and captions are not counted) (2026-12-10)
  D27 no 7 words in a row copied from a row's 'Contextual bridge:' step: the step is a hint, not a sentence (2026-12-10)
  Strategy note (score only): strategy-note.md next to the draft, 8+ own-words lines naming the five experts and four engines
  Cold read (score only): CR1-CR4, one reader who sees only the article and the strategy note; all four must pass
  D25w a row's section terms are written in their section and not across the page (L50-01, L68-05; 2026-11-30)
  D20w sentences opening with 'Moreover / Furthermore / Additionally / In addition / Overall …' at most 5% (U-228)
Thresholds are skill thresholds taken from the user's plan of 2026-10-29, never Koray's. D18-D20w (2026-11-27) are
calibrated on Koray's own 29 svalbardi.com water articles (515 sections, 5,659 sentences): lone bridge endings 1.8% of
the sections (at most 19% in one article), connector openings 1.3% (at most 4.6%), stock AI words 2 sentences.
"""
import json
import os
import re
import sys
import zipfile
from xml.etree import ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import expert_checks as EC  # noqa: E402

SHORT_ANSWER_WORDS = EC.SHORT_ANSWER_WORDS
NUMBER_MAX = 2              # D02: "ek number zyada se zyada 2 baar"
PHRASE_N = 5                # D06
SAME_OPENINGS = 3           # D07
EXPERT_MIN = 8.0            # D12: every expert 8/10 or more
CE_PER_SECTION = 1          # D14: the Central Entity's full name per section (K123 for the writer cells)
BRAND_PER_WORDS = 300       # D15: one brand mention per 300 words of prose
BRAND_MIN = 3               # D15: a short page may still name the brand 3 times
OPEN_MAX = 4                # D16: one two-word sentence opening at most 4 times …
OPEN_SHARE = 0.03           # … or 3% of the sentences on a long page
POINTS = 2.5                # four checks per expert, 2.5 points each
SOURCE_MAX = 3              # D26: a skill threshold, never Koray's
BRIDGE_COPY_N = 7           # D27
# shortcut: a source is found by an organisation word, an acronym, a Hyphen-Name or CamelCase, so a one-word plain name
# ('Britannica') or a domain is not counted; add a 'source_name' field to the facts if one slips through
ORG_WORDS = r"(?:Board|Ministry|Department|Times|Post|Authority|Council|Association|University|Institute|Organi[sz]ation|Society|Agency|Bureau|UK)"
NUM_RE = re.compile(r"(?<![\w.,])(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?(?![\w])")
YEAR_RE = re.compile(r"^(19|20)\d{2}$")
ISO_DATE_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
UNIT_AFTER_RE = re.compile(r"^\s*(%|percent|m\b|km|kg|g\b|cm|mm|ft|feet|metres?|meters?|usd|us\$|\$|npr|inr|eur|gbp|£|€|days?|"
                           r"nights?|hours?|hrs?|minutes?|mins?|weeks?|months?|years?|yrs?|doses?|times|people|persons?|users?|"
                           r"customers?|members?|kilometres?|kilometers?|miles?|litres?|liters?|units?|items?)\b", re.I)
CURRENCY_BEFORE_RE = re.compile(r"(usd|us\$|\$|npr|rs\.?|inr|eur|€|£|gbp)\s*$", re.I)
META_RE = re.compile(r"^(written by|by\s+[A-Z]|reviewed by|fact[- ]checked by|last (updated|checked|reviewed)|updated|published|"
                     r"home\s+[›>»/])", re.I)
# ISSUE-73: a role byline ("Coordinator: Jane Roe", "Author: [Jane Roe](/team/jane/)") is page meta too, not the first sentence
ROLE_BYLINE_RE = re.compile(r"^(?i:author|writer|editor|coordinator|reviewer|contributor|photographer|expert|guide)s?\s*:\s*\[?"
                            r"[A-Z][\w.'-]*(\s+[A-Z][\w.'-]*){0,3}\]?(\([^)]*\))?\s*$")


def is_meta(t):
    return bool(META_RE.match(t) or ROLE_BYLINE_RE.match(t))
EMPTY_ITEM_RE = re.compile(r"\b(is|are) (included|covered|provided|available|not included|extra)\.?$", re.I)
ANNOUNCE_RE = re.compile(r"\b(the next section|in the next section|the following section|the section below|next,? we('ll| will)|"
                         r"below,? we|let'?s (now )?(look|move|turn|dive|explore)|^read on\b|\bread on[.!]?$|keep reading|we will now|"
                         r"as we('ll| will) see|the next (question|heading|decision|choice|thing to (know|decide|check))|"
                         r"(raises|leaves|brings( up)?|answers) the (last|next|final|first|remaining) questions?|"
                         r"next,? (you|\w+s) (weigh|ask|look|decide|choose|check|need)|"
                         r"\w+s next (weigh|ask|look|decide|choose|check|need)|"
                         r"(this|which) brings (us|you)|now that (you|we)('ve| have)?|moving on|turning (now )?to|comes next|"
                         r"that leaves (one|the|a) (last |final )?question)\b|"
                         r"^the next (heading|part|section|step) (is|covers|explains|looks)|"
                         r"^this (page|article|guide|post) (helps|will help|shows|explains|covers|walks|tells)", re.I)
BRIDGE_LONE_SHARE = 0.20    # D18: Koray's own articles: 1.8% overall, at most 19% in one article (2026-11-27)
CONNECTOR_SHARE = 0.05      # D20w: Koray's own articles: 1.3% overall, at most 4.6% in one article
CAPTION_RE = re.compile(r"^(this|these|the (following|below)|below|here|in (this|the) (video|podcast|chart|diagram))\b.{0,60}"
                        r"\b(diagram|chart|graphic|graph|image|picture|photo|video|infographic|table|map|illustration|podcast)s?\b", re.I)
AI_WORDS_RE = re.compile(r"\b(pristine|majestic|breathtaking|awe[- ]inspiring|nestled|embark(s|ed|ing)?|delve[sd]?|delving|"
                         r"tapestry|testament to|bustling|unforgettable|once[- ]in[- ]a[- ]lifetime|hidden gems?|bucket[- ]list|"
                         r"seamless(ly)?|unparalleled|in conclusion|it'?s worth noting|it is worth noting|look no further|"
                         r"dive (into|deep)|in today'?s (world|fast)|journey of a lifetime|meticulous(ly)?|treasure trove|"
                         r"a symphony of|game[- ]changer|unlock the|elevate your)\b", re.I)
CONNECTOR_RE = re.compile(r"^(moreover|furthermore|additionally|in addition|overall|ultimately|importantly|notably|"
                          r"in summary|to sum up)\b", re.I)
RULE_SENT_RE = re.compile(r"\b(required|requires?|requirement|mandatory|must|not allowed|banned|prohibited|laws?|legal(ly)?|"
                          r"regulations?|rules?)\b", re.I)
SOURCE_CUE_RE = re.compile(r"\b(according to|as listed by|under the|official|government|ministry|department|board|authority|"
                           r"council|municipality|act\b|regulations?)\b|\b[A-Z]{3,}\b")
STOP = EC.STOPW
SENT_SPLIT_RE = re.compile(r"(?<=[.!?])[\"”’)]?\s+(?=[A-Z0-9\"“(])")


# ------------------------------------------------------------------------------------------------------------- reading
def clean(t):
    t = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", str(t))
    t = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", t)
    t = re.sub(r"https?://\S+", " ", t)
    t = re.sub(r"[*_`]+", "", t)
    return re.sub(r"\s+", " ", t).strip()


def read_markdown(text):
    """Blocks in page order: {type: h|p|li|table|meta, level, text, rows, list}."""
    blocks, para, list_id, in_table = [], [], 0, None

    def flush():
        if para:
            t = clean(" ".join(para))
            blocks.append({"type": "meta" if is_meta(t) else "p", "text": t})
            para.clear()
    prev_li = False
    for raw in text.splitlines():
        ln = raw.rstrip()
        s = ln.strip()
        if s.startswith("<!--") or not s:
            flush()
            in_table = None
            prev_li = False
            continue
        if s.startswith("|"):
            flush()
            cells = [clean(c) for c in s.strip("|").split("|")]
            if all(re.fullmatch(r":?-{2,}:?", c.replace(" ", "")) for c in cells if c):
                continue
            if in_table is None:
                in_table = {"type": "table", "rows": []}
                blocks.append(in_table)
            in_table["rows"].append(cells)
            continue
        in_table = None
        m = re.match(r"^(#{1,6})\s+(.*)$", s)
        if m:
            flush()
            blocks.append({"type": "h", "level": len(m.group(1)), "text": clean(m.group(2))})
            prev_li = False
            continue
        m = re.match(r"^([-*+]|\d+[.)])\s+(.*)$", s)
        if m:
            flush()
            if not prev_li:
                list_id += 1
            blocks.append({"type": "li", "text": clean(m.group(2)), "list": list_id})
            prev_li = True
            continue
        prev_li = False
        para.append(s)
    flush()
    return blocks


W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def read_docx(path):
    """Headings (Heading N / Title styles), list paragraphs (numbering or a List style), paragraphs and tables of a .docx."""
    xml = zipfile.ZipFile(path).read("word/document.xml")
    body = ET.fromstring(xml).find(W + "body")
    blocks, list_id, prev_li = [], 0, False

    def ptext(p):
        return clean("".join(t.text or "" for t in p.iter(W + "t")))
    for el in body:
        if el.tag == W + "tbl":
            rows = [[ptext(tc) for tc in tr.findall(W + "tc")] for tr in el.findall(W + "tr")]
            blocks.append({"type": "table", "rows": rows})
            prev_li = False
            continue
        if el.tag != W + "p":
            continue
        t = ptext(el)
        if not t or t.startswith("<!--"):
            prev_li = False
            continue
        ppr = el.find(W + "pPr")
        style = ""
        if ppr is not None and ppr.find(W + "pStyle") is not None:
            style = ppr.find(W + "pStyle").get(W + "val") or ""
        m = re.match(r"(?i)^heading\s?(\d)$", style)
        if m or style.lower() == "title":
            blocks.append({"type": "h", "level": int(m.group(1)) if m else 1, "text": t})
            prev_li = False
        elif (ppr is not None and ppr.find(W + "numPr") is not None) or style.lower().startswith("list"):
            if not prev_li:
                list_id += 1
            blocks.append({"type": "li", "text": t, "list": list_id})
            prev_li = True
        else:
            blocks.append({"type": "meta" if is_meta(t) else "p", "text": t})
            prev_li = False
    return blocks


def read_draft(path):
    if path.lower().endswith(".docx"):
        return read_docx(path)
    return read_markdown(open(path, encoding="utf-8-sig").read())


def sentences(text):
    return [s.strip() for s in SENT_SPLIT_RE.split(text) if s.strip()]


def numbers(text):
    """[(value without commas, unit_or_currency: bool)] for every number in the text (an ISO date is not a number)."""
    text = ISO_DATE_RE.sub(" ", text)
    out = []
    for m in NUM_RE.finditer(text):
        v = (m.group(1) + (m.group(2) or "")).replace(",", "")
        unit = bool(UNIT_AFTER_RE.match(text[m.end():])) or bool(CURRENCY_BEFORE_RE.search(text[:m.start()]))
        out.append((v, unit))
    return out


def significant(v, unit):
    """A number worth locking or counting: not a bare small count ('3 steps') and not a year in a date."""
    if "." in v:
        return True
    n = int(v)
    if YEAR_RE.match(v) and not unit:
        return False
    return n > 10 or unit


def all_strings(o):
    if isinstance(o, dict):
        for k, v in o.items():
            yield str(k)
            yield from all_strings(v)
    elif isinstance(o, list):
        for v in o:
            yield from all_strings(v)
    elif o is not None:
        yield str(o)


def known_numbers(brief=None, facts=None, allow=()):
    got = set(a.replace(",", "").strip() for a in allow if a.strip())
    for src in (brief, facts):
        if src is not None:
            for s in all_strings(src):
                got |= {v for v, _ in numbers(s)}
    return got


def keyword_words(kw):
    return EC.cw(kw)


def has_word(words, w):
    return any(x == w or (len(w) > 4 and x[:5] == w[:5]) for x in words)


# -------------------------------------------------------------------------------------------------------------- checks
def check(blocks, brief=None, facts=None, keyword="", keep=(), allow=(), add=None):
    res = {}
    add = add or (lambda cid, ok, msg, severity="error": res.__setitem__(cid, (ok, msg, severity)))
    allow = [a.replace(",", "").strip() for a in allow if a.strip()]
    prose = [b for b in blocks if b["type"] in ("p", "li")]
    paras = [b for b in blocks if b["type"] == "p"]
    keyword = keyword or str(((brief or {}).get("page") or {}).get("main_keyword") or "")
    kws = keyword_words(keyword)

    # D01 U-205 fact lock
    if brief is None and facts is None:
        add("D01", False, "fact lock needs --brief and/or --facts (every number in the draft must come from them)")
    else:
        known = known_numbers(brief, facts, allow)
        missing = {}
        for b in blocks:
            texts = [" ".join(r) for r in b.get("rows") or []] or [b.get("text", "")]
            for t in texts:
                for v, unit in numbers(t):
                    if significant(v, unit) and v not in known:
                        missing.setdefault(v, t[:60])
        add("D01", not missing, ("numbers not in the brief or project facts: " + "; ".join(f"{v} ('{c}')" for v, c in
                                 list(missing.items())[:10])) if missing else "every number in the draft is in the brief or the facts")

    # D02 U-206 a number at most twice in the prose (a number inside a kept name, '… Trek 14 Days', is part of the name)
    keep_re = re.compile("|".join(re.escape(k.strip()) for k in sorted(keep, key=len, reverse=True) if k.strip()), re.I) if any(
        k.strip() for k in keep) else None
    count = {}
    for b in prose:
        t = ISO_DATE_RE.sub(" ", keep_re.sub(" kkeepp ", b["text"]) if keep_re else b["text"])
        for m in NUM_RE.finditer(t):
            v = (m.group(1) + (m.group(2) or "")).replace(",", "")
            if v in allow or not ("." in v or int(v) > 10) or YEAR_RE.match(v):
                continue  # small counts ('2 doses', '1 dose') name different facts; only values above 10 are counted
            u = UNIT_AFTER_RE.match(t[m.end():])
            key = v + (" " + u.group(1).lower().rstrip("s") if u else "")
            count[key] = count.get(key, 0) + 1
    over = {v: c for v, c in count.items() if c > NUMBER_MAX}
    add("D02", not over, ("repeated numbers: " + ", ".join(f"{v} ×{c}" for v, c in sorted(over.items(), key=lambda x: -x[1])[:10]))
        if over else f"no number more than {NUMBER_MAX} times in the prose")

    # D03 U-203 the first sentence answers
    first_p = next((b for b in blocks if b["type"] == "p"), None)
    p = []
    if not first_p:
        p.append("no paragraph found")
    else:
        s1 = sentences(first_p["text"])[0]
        if len(s1.split()) > SHORT_ANSWER_WORDS:
            p.append(f"first sentence has {len(s1.split())} words (up to {SHORT_ANSWER_WORDS})")
        have = EC.cw(s1)
        if kws and sum(has_word(have, w) for w in kws) * 2 < len(kws):
            p.append("first sentence misses the query's words (" + ", ".join(w for w in kws if not has_word(have, w)) + ")")
        if EC.NUMERIC_Q_RE.search(keyword) and not re.search(r"\d", s1):
            p.append("the query asks for a number and the first sentence gives none")
        if not kws:
            p.append("no main keyword (give --keyword or a brief with page.main_keyword)")
    add("D03", not p, "; ".join(p) or "the first sentence answers the query")

    # D04 U-203 every table led by a sentence with its key numbers
    p, nt = [], 0
    for i, b in enumerate(blocks):
        if b["type"] == "table":
            nt += 1
            prev = next((x for x in reversed(blocks[:i]) if x["type"] in ("p", "li", "h")), None)
            if not prev or prev["type"] != "p" or not re.search(r"\d", sentences(prev["text"])[-1]):
                head = " | ".join((b["rows"] or [[""]])[0])[:40]
                p.append(f"table '{head}' is not led by a sentence that states its key numbers")
    if nt:
        add("D04", not p, "; ".join(p[:6]) or f"{nt} tables led by a sentence with their key numbers")

    # D05 U-200 list shape
    p, lists = [], {}
    for b in blocks:
        if b["type"] == "li":
            lists.setdefault(b["list"], []).append(b["text"])
    for items in lists.values():
        for t in items:
            m = re.match(r"^([^:]{1,60}):\s*(.*)$", t)
            if m and len(m.group(1).split()) <= 6 and len(m.group(2).split()) < 5:
                p.append(f"'{t[:50]}': a label needs a full sentence after it ('Label: full sentence')")
            elif EMPTY_ITEM_RE.search(t) and len(t.split()) <= 10:
                p.append(f"'{t[:50]}': an empty '… are included' fragment — say what it is and what it means")
        ends = {re.sub(r"\W", "", t.split()[-1].lower()) if t.split() else "" for t in items}
        if len(items) >= 3 and len(ends) == 1:
            p.append(f"list of {len(items)} items all end with '{ends.pop()}'")
    if lists:
        add("D05", not p, "; ".join(p[:8]) or f"{len(lists)} lists, items are full sentences")

    # D06 U-206 no 5-word phrase in two sentences (3+ content words in it; entity names are allowed)
    seen, reps = {}, {}
    sents = [s for b in prose for s in sentences(b["text"])]
    for si, s in enumerate(sents):
        t = keep_re.sub(" kkeepp ", s) if keep_re else s
        toks = re.findall(r"[a-z0-9]+", t.lower())
        for j in range(len(toks) - PHRASE_N + 1):
            g = tuple(toks[j:j + PHRASE_N])
            if sum(1 for w in g if w not in STOP and w != "kkeepp" and not w.isdigit()) < 3:
                continue
            if g in seen and seen[g] != si:
                reps.setdefault(seen[g], set()).add(si)
            seen.setdefault(g, si)
    pairs = [(a, b) for a, bs in reps.items() for b in sorted(bs)]
    add("D06", not pairs, ("repeated phrases: " + "; ".join(f"'{sents[a][:45]}…' / '{sents[b][:45]}…'" for a, b in pairs[:5])
                           + (f" (+{len(pairs) - 5} more)" if len(pairs) > 5 else "")) if pairs else
        f"no {PHRASE_N}-word phrase repeated")

    # D07 U-206 no three sentences in a row with the same first word
    p = []
    for b in paras:
        ss = sentences(b["text"])
        firsts = [re.sub(r"\W", "", s.split()[0].lower()) if s.split() else "" for s in ss]
        for j in range(len(firsts) - SAME_OPENINGS + 1):
            if firsts[j] and len(set(firsts[j:j + SAME_OPENINGS])) == 1:
                p.append(f"{SAME_OPENINGS} sentences start with '{firsts[j]}': '{ss[j][:50]}'")
                break
    add("D07", not p, "; ".join(p[:6]) or "no run of sentences with the same opening")

    # D08 U-206 / L19-04 no announcement bridges
    ann = [s for b in prose for s in sentences(b["text"]) if ANNOUNCE_RE.search(s)]
    add("D08", not ann, ("announcement sentences (a bridge states a relation, it never announces): "
                         + "; ".join(f"'{s[:60]}'" for s in ann[:6])) if ann else "no announcement bridges")

    # D09w U-199 rule sentences carry the official source and a date in their paragraph
    p = []
    for b in paras:
        if any(RULE_SENT_RE.search(s) for s in sentences(b["text"])):
            if not (EC.DATED_RE.search(b["text"]) or re.search(r"\b(19|20)\d{2}\b", b["text"])) or not SOURCE_CUE_RE.search(b["text"]):
                p.append(f"'{b['text'][:60]}…': a rule without its official source and date")
    add("D09w", not p, "; ".join(p[:6]) or "rule sentences name their source and date", severity="warn")

    # D10w U-203 a number early in each section that holds one
    p, sec = [], None
    sections = []
    for b in blocks:
        if b["type"] == "h" and b["level"] in (2, 3):
            sec = {"head": b["text"], "paras": []}
            sections.append(sec)
        elif sec is not None and b["type"] in ("p", "li"):
            sec["paras"].append(b["text"])
    for s in sections:
        body = " ".join(s["paras"])
        if any(significant(v, u) for v, u in numbers(body)) and s["paras"]:
            early = " ".join(sentences(s["paras"][0])[:2])
            if not any(significant(v, u) for v, u in numbers(early)):
                p.append(f"'{s['head'][:50]}': its number comes after the first two sentences")
    add("D10w", not p, "; ".join(p[:6]) or "sections with numbers give one early", severity="warn")

    # D11 U-203 the H1 holds the main keyword's words
    h1 = next((b["text"] for b in blocks if b["type"] == "h" and b["level"] == 1), "")
    if kws:
        hw = EC.cw(h1)
        miss = [w for w in kws if not has_word(hw, w)]
        add("D11", bool(h1) and not miss, f"H1 '{h1[:60]}'" + (f" misses {', '.join(miss)}" if miss else " holds the keyword")
            if h1 else "no H1 in the draft")
    natural_checks(blocks, brief, keyword, add)
    source_repeats(blocks, brief, facts, keyword, add)
    copied_bridges(blocks, brief, keep_re, add)
    sp = term_spread(blocks, brief)
    add("D25w", not sp, "; ".join(sp[:12]) or "each section's own terms stay in their section (L50-01, L68-05)", severity="warn")
    human_checks(blocks, add)
    voice_checks(blocks, add)
    return res


def source_names(brief=None, facts=None):
    """The names of the outside sources in the 'source' fields of the brief's facts and the facts file; never our brand."""
    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k == "source" and isinstance(v, str):
                    yield v
                else:
                    yield from walk(v)
        elif isinstance(o, list):
            for v in o:
                yield from walk(v)
    brand = str(((brief or {}).get("page") or {}).get("brand") or "").lower().split()[:2]
    names = set()
    for src in walk([(brief or {}).get("facts"), facts]):
        for part in re.split(r";|\band The\b", re.sub(r"\([^)]*\)?", " ", src)):
            run = re.match(r"\s*(?:The )?((?:[A-Z][\w'-]*|\+)(?: (?:of |and )?(?:[A-Z][\w'-]*|\+))*)", part)
            if not run:
                continue
            name = run.group(1)
            first = name.split()[0]
            if re.fullmatch(r"[A-Z]{3,}|[A-Z][a-z]+-[A-Z]\w+|[A-Z][a-z]+[A-Z]\w+", first):
                name = first
            elif len(name.split()) < 2 or not re.search(r"\b" + ORG_WORDS + r"\b", name):
                continue
            if brand and name.lower().split()[:len(brand)] == brand:
                continue
            names.add(name)
    return names


def body_sentences(blocks):
    """Sentences of the paragraphs and list items, without table captions and 'Source:' lines."""
    out = []
    for i, b in enumerate(blocks):
        if b["type"] not in ("p", "li"):
            continue
        t = b["text"]
        after = i > 0 and blocks[i - 1]["type"] == "table"
        before = i + 1 < len(blocks) and blocks[i + 1]["type"] == "table"
        if re.match(r"^sources?\s*:", t, re.I) or (after and re.match(r"^[^.:]{1,30}:", t)) or (
                (before or after) and not re.search(r"[.!?:]$", t)):
            continue
        out += sentences(t)
    return out


def source_repeats(blocks, brief, facts, keyword, add):
    """D26: a source is named where its claim first appears, not again every time the value comes back."""
    names = {n for n in source_names(brief, facts) if n.lower() not in keyword.lower()}
    if not names:
        return
    sents = body_sentences(blocks)
    over = {}
    for n in sorted(names):
        c = sum(bool(re.search(r"(?<!\w)" + re.escape(n) + r"(?!\w)", s)) for s in sents)
        if c > SOURCE_MAX:
            over[n] = c
    add("D26", not over, (f"a source named in more than {SOURCE_MAX} sentences — name it where its claim first appears, then state "
                          "the fact without it: " + ", ".join(f"'{n}' in {c} sentences" for n, c in over.items()))
        if over else f"no source named in more than {SOURCE_MAX} sentences")


def copied_bridges(blocks, brief, keep_re, add):
    """D27 (ISSUE-225): the bridge step tells the writer what the section ends on; the writer writes its own sentence."""
    def grams(t):
        w = re.findall(r"[a-z0-9]+", (keep_re.sub(" kkeepp ", t) if keep_re else t).lower())
        return {tuple(w[j:j + BRIDGE_COPY_N]) for j in range(len(w) - BRIDGE_COPY_N + 1)}
    hints = set()
    for r in (brief or {}).get("rows") or []:
        for x in (r.get("steps") or []) if isinstance(r, dict) else []:
            m = re.match(r"\s*contextual bridge:\s*(.*)", str(x), re.I | re.S)
            if m and not m.group(1).lower().startswith("none"):
                hints |= grams(m.group(1))
    if not hints:
        return
    got = [s for b in blocks if b["type"] in ("p", "li") for s in sentences(b["text"]) if grams(s) & hints]
    add("D27", not got, ("copied from a 'Contextual bridge:' step — say the fact in your own sentence: "
                         + "; ".join(f"'{s[:70]}'" for s in got[:8])) if got else "no bridge step copied into the page")


def _content_stems(text):
    return {w[:5] for w in re.findall(r"[a-z]+", text.lower()) if len(w) > 2 and w not in STOP}


def lone_bridges(blocks):
    """(sections with prose, [(heading, sentence)]) — a section that ends on a one-sentence paragraph which shares a word
    with the next heading and adds nothing of its own: no number, no name that the two headings do not hold, no quote,
    at most 25 words, not a list item, a table or a figure caption. Koray's articles end on the section's last fact."""
    secs, cur = [], None
    for b in blocks:
        if b["type"] == "h":
            cur = {"head": b["text"], "items": []}
            secs.append(cur)
        elif cur is not None and b["type"] in ("p", "li", "table"):
            cur["items"].append(b)
    flagged, with_prose = [], 0
    for i, s in enumerate(secs):
        if not any(b["type"] in ("p", "li") for b in s["items"]):
            continue
        with_prose += 1
        if i + 1 >= len(secs) or len(s["items"]) < 2 or s["items"][-1]["type"] != "p":
            continue
        last = s["items"][-1]["text"]
        if len(sentences(last)) != 1 or len(last.split()) > 25 or re.search(r"\d", last) or re.search(r"[\"“”]", last):
            continue
        if CAPTION_RE.search(last):
            continue
        nxt = secs[i + 1]["head"]
        known = set(re.findall(r"[A-Za-z]+", s["head"] + " " + nxt))
        if any(w not in known for w in re.findall(r"\b[A-Z][A-Za-z]+", last)[1:]):
            continue
        if _content_stems(last) & _content_stems(nxt):
            flagged.append((s["head"], last))
    return with_prose, flagged


SEQ_LEAD_RE = re.compile(r"^(after\b[^,.]{0,40},|next\b|then\b|from (there|here)\b|afterwards\b|later\b)", re.I)


def preview_lists(blocks):
    """[(heading, lead)] — ISSUE-92/93 (L60-02): an H2 that ends, right before its first H3, on a colon lead and a list whose
    items only name the H3s below. Koray's water articles: 69 of 73 H2s with H3s have no such list; the 4 that do answer a
    'What are the X?' H2 with the list itself."""
    out = []
    for i, b in enumerate(blocks):
        if b["type"] != "h":
            continue
        j = i + 1
        while j < len(blocks) and blocks[j]["type"] != "h":
            j += 1
        body = blocks[i + 1:j]
        if j >= len(blocks) or int(blocks[j].get("level") or 0) <= int(b.get("level") or 0) or not body or body[-1]["type"] != "li":
            continue
        k = len(body) - 1
        while k >= 0 and body[k]["type"] == "li":
            k -= 1
        lead = body[k]["text"].strip() if k >= 0 and body[k]["type"] == "p" else ""
        if not lead.endswith(":") or re.match(r"^(what|which) (are|is)\b", b["text"], re.I):
            continue
        kids, m = [], j
        while m < len(blocks) and not (blocks[m]["type"] == "h" and int(blocks[m].get("level") or 0) <= int(b.get("level") or 0)):
            if blocks[m]["type"] == "h":
                kids.append(_content_stems(blocks[m]["text"]))
            m += 1
        items = body[k + 1:]
        hits = sum(1 for x in items if any(_content_stems(x["text"]) & h for h in kids))
        if items and hits >= 0.6 * len(items):
            out.append((b["text"], lead))
    return out


def human_checks(blocks, add):
    """D18-D20w (U-93, U-228, 2026-11-27): the patterns that made a real draft read as written by a machine (26 of 26
    sections ending on a separate bridge sentence), measured against Koray's own articles."""
    n, lone = lone_bridges(blocks)
    share = len(lone) / n if n else 0.0
    seq = [(h, s) for h, s in lone if SEQ_LEAD_RE.match(s)]   # ISSUE-92: 'After X, …' only walks the reader to the next heading
    prev = preview_lists(blocks)
    if seq or prev:
        add("D18", False, "; ".join([f"'{h[:35]}' ends on a bridge that walks to the next heading: '{s[:70]}'" for h, s in seq]
                                    + [f"'{h[:35]}' ends on a list that previews its H3s ('{s[:50]}'): end on the section's own last "
                                       "fact; the H3s follow without a preview" for h, s in prev]))
    else:
        add("D18", share <= BRIDGE_LONE_SHARE,
            (f"{len(lone)} of {n} sections ({share:.0%}, at most {BRIDGE_LONE_SHARE:.0%}) end on a separate bridge sentence; end "
             "each on its own last fact, quote, number or caption, and let the next heading's word sit inside that fact: "
             + "; ".join(f"'{h[:35]}' → '{t[:70]}'" for h, t in lone)) if lone else
            f"no section ends on a separate bridge sentence ({n} sections)")
    prose = [b for b in blocks if b["type"] in ("p", "li")]
    sents = [s for b in prose for s in sentences(b["text"])]
    ai = [(m.group(0), s) for s in sents for m in [AI_WORDS_RE.search(s)] if m]
    add("D19", not ai, ("stock AI words — say the plain fact instead: " + "; ".join(f"'{w}' in '{s[:60]}'" for w, s in ai[:10]))
        if ai else "no stock AI words")
    con = [s for s in sents if CONNECTOR_RE.search(s)]
    cap = max(2, round(len(sents) * CONNECTOR_SHARE))
    add("D20w", len(con) <= cap, (f"{len(con)} sentences open with a connector (at most {cap}): "
                                  + "; ".join(f"'{s[:50]}'" for s in con[:8])) if con else "no connector openings",
        severity="warn")


# D22w: the edge of what Koray's 29 articles do (10th percentile; for 'The / A' the 90th), measured 2026-11-30. They are
# skill thresholds, never Koray's own numbers. Sentence length is read as spread / average, so a plain B1-B2 page (U-85,
# shorter sentences than Koray's 22 words) is not asked to write longer ones.
VOICE_MIN_SENTENCES = 20
VOICE = (("reasons", r"(?i)\b(because|since|which means|so that|as a result|therefore|although|while|but|however|when|if)\b", 0.13, "min",
          "sentences that say why, when or but"),
         ("named sources", r"(?i)\b(according to|says|said|suggests|explains|recommends|states|reports?|study|research|survey)\b", 0.08, "min",
          "sentences that name who says so"),
         ("pronoun openings", r"^(It|They|This|These|That|Those|He|She)\b", 0.09, "min", "sentences that go on with it / they / this"),
         ("'The / A' openings", r"^(The|A|An)\b", 0.23, "max", "sentences that open with The or A"))
VOICE_SPREAD = 0.37


def voice_checks(blocks, add):
    s = [x for b in blocks if b["type"] == "p" for x in sentences(b["text"]) if len(x.split()) >= 3]
    if len(s) < VOICE_MIN_SENTENCES:
        return add("D22w", True, f"{len(s)} sentences: too few to measure the voice", severity="warn")
    p = []
    for name, rx, edge, side, what in VOICE:
        share = sum(bool(re.search(rx, x)) for x in s) / len(s)
        if (share < edge) if side == "min" else (share > edge):
            p.append(f"{name} {share:.0%} (Koray's articles: {'at least' if side == 'min' else 'at most'} {edge:.0%}; {what})"
                     + (" — never write the same source again to raise this count (D26)" if name == "named sources" else ""))
    n = [len(x.split()) for x in s]
    mean = sum(n) / len(n)
    spread = (sum((x - mean) ** 2 for x in n) / len(n)) ** 0.5 / mean
    if spread < VOICE_SPREAD:
        p.append(f"sentence length varies too little ({spread:.2f} of the average; Koray's articles: at least {VOICE_SPREAD})")
    add("D22w", not p, "; ".join(p) or "reasons, sources, pronouns and sentence length are within Koray's own articles", severity="warn")


def _count(phrase, text):
    return len(re.findall(r"(?<![\w])" + re.escape(phrase.lower()) + r"(?![\w])", text.lower())) if phrase.strip() else 0


SPREAD_MAX = 2  # D25w: a section's own term in fewer than this many other sections (skill threshold)


def term_spread(blocks, brief):
    """D25w (L50-01, L68-01, L68-05): a row's section terms are written in that section and stay in it; only page-wide terms float."""
    rows = [r for r in (brief or {}).get("rows") or [] if isinstance(r, dict)]
    wide = {norm(t) for t in (brief or {}).get("pagewide_terms") or []}
    secs, cur = {}, None
    for b in blocks:
        if b.get("type") == "h":
            cur = norm(b.get("text"))
            secs.setdefault(cur, "")
        elif cur is not None:
            secs[cur] += " " + norm(b.get("text") or " ".join(" ".join(map(str, r)) for r in b.get("rows") or []))
    p = []
    for r in rows:
        own = norm(r.get("vector"))
        for t in (r.get("section_terms") or []) if own in secs else []:
            t = norm(t)
            if not t or t in wide:
                continue
            rx = re.compile(rf"\b{re.escape(t)}")
            others = [h for h, x in secs.items() if h != own and rx.search(x)]
            if not rx.search(secs[own] + " " + own):
                p.append(f"'{t}' is a term of '{own[:40]}' and is not written there")
            elif len(others) >= SPREAD_MAX:
                p.append(f"'{t}' belongs to '{own[:40]}' and is also in {len(others)} other sections")
    return p


def natural_checks(blocks, brief, keyword, add):
    """D14-D17 (U-214, 2026-11-02): the counts that made a real draft read as mechanical (the full entity name 32 times, the
    brand 21 times, six sentences with the same two-word opening, the keyword far above the competitors)."""
    pg, st = (brief or {}).get("page") or {}, (brief or {}).get("style_targets") or {}
    ce, brand = str(pg.get("central_entity") or "").strip(), str(pg.get("brand") or "").strip()
    prose = [b for b in blocks if b["type"] in ("p", "li")]
    words = sum(len(b["text"].split()) for b in prose)
    # D14 the Central Entity's full name at most once in a section's prose; after it the short forms (U-57, K123)
    if ce:
        sec, per, heads = 0, {}, {0: "intro"}
        for b in blocks:
            if b["type"] == "h":
                sec += 1
                heads[sec] = b["text"][:40]
            elif b["type"] in ("p", "li"):
                per[sec] = per.get(sec, 0) + _count(ce, b["text"])
        over = [f"'{heads[s]}' ×{n}" for s, n in per.items() if n > CE_PER_SECTION]
        add("D14", not over, (f"'{ce}' named more than {CE_PER_SECTION}× in a section — use the short forms "
                              f"{pg.get('entity_short') or ''}: " + ", ".join(over[:8])) if over else
            f"'{ce}' at most {CE_PER_SECTION}× per section ({sum(per.values())} in all)")
    # D15 the brand name: at most one mention per BRAND_PER_WORDS words of prose (never fewer than BRAND_MIN allowed)
    if brand:
        n, cap = sum(_count(brand, b["text"]) for b in prose), max(BRAND_MIN, words // BRAND_PER_WORDS)
        add("D15", n <= cap, f"'{brand}' {n}× in {words} words (at most {cap})")
    # D16 no two-word sentence opening used more than OPEN_MAX times (or OPEN_SHARE of the sentences)
    sents = [s for b in prose for s in sentences(b["text"])]
    opens = {}
    for s in sents:
        w = re.findall(r"[A-Za-z0-9']+", s)[:2]
        if len(w) == 2:
            k = " ".join(w).lower()
            opens[k] = opens.get(k, 0) + 1
    cap = max(OPEN_MAX, round(len(sents) * OPEN_SHARE))
    over = sorted(((k, n) for k, n in opens.items() if n > cap), key=lambda x: -x[1])
    add("D16", not over, ("sentence openings repeated: " + ", ".join(f"'{k}' ×{n}" for k, n in over[:6]) + f" (at most {cap})")
        if over else f"no two-word opening more than {cap}× in {len(sents)} sentences")
    # D17 the main keyword per 100 words within the brief's style target (set from the competitors' median, U-58)
    try:
        mx = float(st.get("keyword_per_100_max"))
    except (TypeError, ValueError):
        mx = None
    if mx is not None and keyword and words:
        n = sum(_count(keyword, b["text"]) for b in blocks if b["type"] in ("p", "li", "h"))
        d = round(n * 100 / words, 2)
        add("D17", d <= mx or n <= 1, f"'{keyword}' {n}× = {d} per 100 words (target at most {mx})")


# ----------------------------------------------------------------------------------------------------------- scorecard
# (id, expert, check, rules, how: script check ids or "review", weight: required | suggestion, evidence of 2026-10-29)
SCORECARD = [
    ("KR1", "Koray", "First sentence: the query's words, the answer and a number", "lectures, U-203", ("D03",), "required", "seen: EBC cost, 4/4 engines took the intro"),
    ("KR2", "Koray", "Every heading answered in its own first sentence", "L67-07, L69-04", "review", "required", "seen: EBC cost (AIO, Gemini)"),
    ("KR3", "Koray", "Entity-attribute order and contextual flow", "lectures", "review", "required", "untested"),
    ("KR4", "Koray", "Query terms in the H1 and the first sentence", "lectures", ("D11", "D03"), "required", "untested"),
    ("SL1", "Slawski", "Each section answers the right intent", "U-152", "review", "required", "seen: AIO built a block per intent"),
    ("SL2", "Slawski", "Entity and related terms clearly related", "U-155", "review", "required", "untested"),
    ("SL3", "Slawski", "Sibling pages share one template", "U-157", ("K203",), "required", "untested"),
    ("SL4", "Slawski", "No over-coverage of related terms", "U-158", ("K204w", "K205"), "required", "untested"),
    ("BA1", "Barnard", "Author or reviewer credential in one sentence", "U-151", ("K199",), "required", "untested"),
    ("BA2", "Barnard", "Every company claim has its proof, or goes", "U-118", "review", "required", "untested"),
    ("BA3", "Barnard", "Rules and legal facts: official source and date", "U-199", ("K224", "D09w"), "required", "seen: ChatGPT, EBC cost and vaccination"),
    ("BA4", "Barnard", "The same facts everywhere (site, profiles, packages)", "U-183", ("K218",), "required", "untested"),
    ("PE1", "Petrovic", "Every passage stands alone", "U-144", "review", "required", "seen: Gemini, 9 of 16 chips under an H3"),
    ("PE2", "Petrovic", "The number in sentence 1 or 2 of its section", "U-145, U-203", ("D10w",), "suggestion", "observed: EBC cost (Gemini, AIO)"),
    ("PE3", "Petrovic", "Snippet layer: title, meta description, first line", "U-146", ("K194",), "required", "untested"),
    ("PE4", "Petrovic", "Facts dated and conditional", "U-119, U-141", ("K190",), "required", "untested"),
    ("KI1", "King", "Every fan-out sub-question has its own passage", "U-139", ("K188",), "required", "seen: AIO, one bullet per item"),
    ("KI2", "King", "Every sub-question in the format it expects", "U-140, U-201", ("K189", "K225"), "required", "seen: Perplexity lists, ChatGPT tables"),
    ("KI3", "King", "Follow-up questions answered", "U-153", ("K201",), "required", "seen: AIO and ChatGPT follow-ups"),
    ("KI4", "King", "Scope sentence on advice", "U-141", ("K190",), "required", "untested"),
    ("EN1", "Engine", "Short answer at the top (up to 40 words)", "U-203", ("D03", "K227"), "required", "confirmed: P01"),
    ("EN2", "Engine", "Each fact an engine could lift is one self-contained sentence: subject, predicate, value (EAV)", "U-144, U-207",
     "review", "required", "seen: Gemini, EBC vaccination (11-16 word sentences)"),
    ("EN3", "Engine", "A sentence with the key numbers before each table", "U-203", ("D04", "K228w"), "suggestion", "engine-specific: AIO (P08)"),
    ("EN4", "Engine", "All four engines' citations audited for this page's questions", "U-207", ("K230",), "required", "method"),
    ("HU1", "Human", "A number at most twice", "U-206", ("D02",), "required", "reader"),
    ("HU2", "Human", "No 5-word phrase repeated, no source repeated, no bridge step copied", "U-206", ("D06", "D26", "D27"), "required", "reader"),
    ("HU3", "Human", "No 3 sentences in a row with the same opening", "U-206", ("D07",), "required", "reader"),
    ("HU4", "Human", "No announcement or lone bridge sentences; each section ends on its own fact (L19-04, U-93)", "U-206, U-93, L19-04", ("D08", "D18"), "required", "reader"),
]
EXPERTS = ("Koray", "Slawski", "Barnard", "Petrovic", "King", "Engine", "Human")
# 2026-10-30: the scorecard is read as three separate passes, never one mixed list (layers.py): Koray's rules first, then
# the AIO / LLM expert layer, then the human read. Each expert is still scored on its own rows only.
PASSES = (("koray", "KORAY PASS", ("Koray",)),
          ("expert", "EXPERT PASS: AIO / LLM (Slawski, Barnard, Petrovic, King, engines)", ("Slawski", "Barnard", "Petrovic", "King", "Engine")),
          ("human", "HUMAN PASS: natural reading, no repetition", ("Human",)))
RESULT_VAL = {"pass": 1.0, "partial": 0.5, "fail": 0.0}


def norm(t):
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", str(t).lower())).strip()


def score(results, reviews, draft_text):
    """[(id, expert, result, points, note)] and {expert: score}. Script results stand; a review result needs a quote from
    the draft (5+ words) for pass or partial, and a 'missing' note for partial or fail."""
    rows, by = [], {e: 0.0 for e in EXPERTS}
    dn = norm(draft_text)
    for cid, expert, text, rules, how, weight, ev in SCORECARD:
        res, note = None, ""
        if how != "review":
            ran = [(c, results[c]) for c in how if c in results]
            if ran:
                errs = [c for c, (ok, _m, sev) in ran if not ok and sev != "warn"]
                warns = [c for c, (ok, _m, sev) in ran if not ok and sev == "warn"]
                res = "fail" if errs else "partial" if warns else "pass"
                note = "script: " + ", ".join(f"{c} {'ok' if ok else 'FAIL'}" for c, (ok, _m, _s) in ran)
        if res is None:
            r = (reviews or {}).get(cid) or {}
            res = str(r.get("result") or "").lower()
            q = norm(r.get("evidence") or "")
            if res not in RESULT_VAL:
                res, note = "fail", "not reviewed"
            elif res in ("pass", "partial") and len(q.split()) < 5:
                res, note = "fail", "review evidence is not a 5+ word quote from the draft"
            elif res in ("pass", "partial") and q not in dn:
                # ISSUE-91: an edit made the quote stale; the score stays, the gate asks to re-point it
                note = "STALE QUOTE: the draft changed; re-point this check's evidence to the edited sentence"
            elif res in ("partial", "fail") and len(str(r.get("missing") or "")) < 10:
                note = "review: 'missing' must say what is missing"
                res = "fail"
            else:
                note = "review: " + (str(r.get("missing") or "")[:60] or str(r.get("evidence"))[:60])
        v = RESULT_VAL[res]
        if weight == "suggestion":
            v = 0.5 + v / 2  # a suggestion never costs more than half its points
        pts = round(POINTS * v, 2)
        by[expert] += pts
        rows.append((cid, expert, res, pts, note))
    return rows, {e: round(s, 2) for e, s in by.items()}


def gate(results, by, before=None):
    p = []
    if not results.get("D01", (False,))[0]:
        p.append("fact lock (D01) fails")
    p += [f"{e} {s}/10 (needs {EXPERT_MIN:g})" for e, s in by.items() if s < EXPERT_MIN]
    for e, s in ((before or {}).get("scores") or {}).items():
        if e in by and by[e] < s:
            p.append(f"{e} fell from {s} to {by[e]}: raising one expert must not lower another")
    return p


def located_sentences(blocks):
    """[(section heading, sentence)] in page order; headings, paragraphs, list items and table rows."""
    out, head = [], ""
    for b in blocks:
        if b["type"] == "h":
            head = b["text"]
            out.append((head, b["text"]))
        elif b["type"] in ("p", "li", "meta"):
            out += [(head, s) for s in sentences(b["text"])]
        elif b["type"] == "table":
            out += [(head, " | ".join(r)) for r in b.get("rows") or []]
    return out


def finding_quotes(findings):
    """The sentences the Check step flagged: quotes of reviews.json (evidence of partial/fail), a findings list, or the
    quoted fragments of draft_check.py --json failures."""
    q = []
    if isinstance(findings, dict):
        for v in findings.values():
            if isinstance(v, list):  # ISSUE-85: reviews.json keeps its findings as a list too
                q += finding_quotes(v)
            elif isinstance(v, dict):
                if "msg" in v and not v.get("ok", True):
                    q += re.findall(r"'([^']{12,})'", str(v["msg"]))
                elif str(v.get("result", "fail")).lower() in ("fail", "partial"):
                    q += [str(v.get(k)) for k in ("quote", "evidence", "sentence") if v.get(k)]
    elif isinstance(findings, list):
        for v in findings:
            q += [str(v)] if isinstance(v, str) else [str(v.get(k)) for k in ("quote", "evidence", "sentence") if isinstance(v, dict) and v.get(k)]
    return [x.rstrip("….") for x in q if len(x.split()) >= 3]


def flagged(sentence, quotes):
    s = norm(sentence)
    sw = set(s.split())
    for q in quotes:
        nq = norm(q)
        if nq and (nq in s or s in nq or (sw and len(sw & set(nq.split())) >= 0.6 * len(set(nq.split())))):
            return True
    return False


def fix_check(before_blocks, after_blocks, quotes, add=None):
    """D13 (U-204): the Fix step changes only what a finding names, with the paragraph it sits in. Every removed or rewritten
    sentence was flagged or shares a paragraph with a flagged one (whose numbers stay in the section), and new sentences
    appear only in a section that held a flagged sentence."""
    res = {}
    add = add or (lambda cid, ok, msg, severity="error": res.__setitem__(cid, (ok, msg, severity)))
    old, new = located_sentences(before_blocks), located_sentences(after_blocks)
    old_set, new_set = {norm(s) for _, s in old}, {norm(s) for _, s in new}
    removed = [(h, s) for h, s in old if norm(s) not in new_set]
    added = [(h, s) for h, s in new if norm(s) not in old_set]
    same_para = set()
    for b in before_blocks:
        if b["type"] == "p":
            ss = sentences(b["text"])
            if any(flagged(s, quotes) for s in ss):
                same_para |= {norm(s) for s in ss}
    unflagged = [s for _, s in removed if not flagged(s, quotes) and norm(s) not in same_para]
    nums = lambda t: set(re.findall(r"\d+(?:[.,]\d+)*", t))
    kept = {}
    for h, s in new:
        kept.setdefault(norm(h), set()).update(nums(s))
    lost = [s for h, s in removed if norm(s) in same_para and not flagged(s, quotes)
            and nums(s) - kept.get(norm(h), set())]
    fixed_sections = {norm(h) for h, s in removed if flagged(s, quotes)} | {norm(h) for h, s in old if flagged(s, quotes)}
    stray = [s for h, s in added if norm(h) not in fixed_sections]
    p = [f"changed without a finding: '{s[:70]}'" for s in unflagged[:8]] + \
        [f"new sentence in a section with no finding: '{s[:70]}'" for s in stray[:8]] + \
        [f"number lost in a paragraph rewrite: '{s[:70]}'" for s in lost[:8]]
    add("D13", not p, "; ".join(p) or f"{len(removed)} sentences changed in flagged paragraphs, {len(added)} written in their sections; "
                                       f"nothing else touched")
    return res


# The cold read (2026-12-10): every other check counts; this one reads the whole page once, as a reader does.
COLD_READ = {
    "CR1": "No fact or source is told again as if it were new",
    "CR2": "No place reads like a template",
    "CR3": "No two statements disagree (such as '3°C' in one place and '2-3°C' in another)",
    "CR4": "The reader gets their own decision, as the strategy note says",
}


def cold_read_problems(reviews, dn):
    """All four answers are there, pass, and quote the draft (dn = the normalised draft text)."""
    p = []
    for cid, question in COLD_READ.items():
        r = (reviews or {}).get(cid) or {}
        res, q = str(r.get("result") or "").lower(), norm(r.get("evidence") or "")
        if res not in ("pass", "fail"):
            p.append(f"Human cold read {cid} is missing ({question})")
        elif res == "fail":
            p.append(f"Human cold read {cid} failed: {str(r.get('missing') or question)[:80]} — rewrite the whole paragraph it quotes")
        elif len(q.split()) < 5 or q not in dn:
            p.append(f"Human cold read {cid}: its evidence is not a 5+ word quote from this draft")
    return p


NOTE_FILE, NOTE_MIN_LINES, NOTE_COPY_N = "strategy-note.md", 8, 7
NOTE_NAMES = {n: n for n in ("Koray", "Slawski", "Petrovic", "King", "Barnard", "ChatGPT", "Gemini", "Perplexity")}
NOTE_NAMES["AI Overview"] = r"AI Overviews?|AIO"


def strategy_note_problems(draft_path, brief):
    """The writer's strategy note, next to the draft: 8+ lines, all five experts and four engines, in its own words.
    shortcut: catches a missing or copied note, not whether the writer understood it; the cold read reads the page."""
    path = os.path.join(os.path.dirname(os.path.abspath(draft_path)), NOTE_FILE)
    if not os.path.exists(path):
        return [f"Human strategy note: no {NOTE_FILE} next to the draft — write it before the draft"]
    note = open(path, encoding="utf-8-sig", errors="replace").read()
    p = []
    if len([ln for ln in note.splitlines() if ln.strip()]) < NOTE_MIN_LINES:
        p.append(f"Human strategy note: write at least {NOTE_MIN_LINES} lines")
    missing = [n for n, rx in NOTE_NAMES.items() if not re.search(rf"\b(?:{rx})\b", note, re.I)]
    if missing:
        p.append(f"Human strategy note: say what {', '.join(missing)} decides or reads")

    def grams(t):
        w = re.findall(r"[a-z0-9]+", str(t).lower())
        return {" ".join(w[j:j + NOTE_COPY_N]) for j in range(len(w) - NOTE_COPY_N + 1)}
    copied = sorted(grams(note) & set().union(*(grams(s) for s in all_strings(brief))))
    if copied:
        p.append(f"Human strategy note: copied from the brief ('{copied[0]}') — say it in your own words")
    return p


def template():
    t = {cid: {"check": text, "expert": e, "result": "pass | partial | fail", "evidence": "<5+ words copied from the draft>",
               "missing": "<what is missing, for partial or fail>"} for cid, e, text, _r, how, _w, _ev in SCORECARD if how == "review"}
    t.update({cid: {"check": q, "expert": "Cold reader", "result": "pass | fail",
                    "evidence": "<copied from the draft; for fail, the whole paragraph>", "missing": "<what is wrong, for fail>"}
              for cid, q in COLD_READ.items()})
    return t


# ----------------------------------------------------------------------------------------------------------------- main
def must_cover_problems(draft_text, ledger, traced):
    """Every must-cover item the brief kept is in the draft with its words, or left out with a reason (2026-11-30).
    traced = {item: {"quote": "5+ words of the draft"} or {"left_out": "15+ characters"}}."""
    import process_checks as PC
    import query_network as QN
    flat = PC.norm(re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", re.sub(r"[*_`#|]", " ", draft_text)))
    p, used = [], {}
    for it in PC.must_cover_items(ledger) + QN.canonical_items(ledger):
        pl, item = str(it.get("placed_in") or "").strip(), str(it.get("item") or "")
        if not pl.isdigit():
            continue
        x = (traced or {}).get(item) or {}
        if not x:
            p.append(f"'{item[:60]}' (row {pl}): not recorded — give its quote from the draft, or left_out with the reason")
        elif x.get("left_out") is not None:
            if len(str(x["left_out"]).strip()) < 15:
                p.append(f"'{item[:60]}': left_out needs a reason of 15+ characters")
        else:
            q = PC.norm(x.get("quote"))
            if len(q.split()) < PC.QUOTE_MIN or q not in flat:
                p.append(f"'{item[:60]}': its quote ({PC.QUOTE_MIN}+ words) is not in the draft")
            elif not PC.trace_words(item) & PC.trace_words(x.get("quote")) and len(str(x.get("why") or "").strip()) < 10:
                p.append(f"'{item[:60]}': its quote shares no word with it — quote the words that cover it, or say in why how they do")
            used.setdefault(q, []).append(item)
    p += [f"one quote answers {len(v)} items ({', '.join(a[:30] for a in v[:3])} …); a quote carries at most {PC.QUOTE_REUSE}"
          for q, v in used.items() if q and len(v) > PC.QUOTE_REUSE]
    return p


def arg(argv, name, default=None):
    return argv[argv.index(name) + 1] if name in argv and argv.index(name) + 1 < len(argv) else default


def load_json(path):
    return json.load(open(path, encoding="utf-8-sig")) if path else None


def main(argv):
    if len(argv) < 2 or argv[1] not in ("check", "score", "template", "fixcheck", "mustcover", "sources"):
        print(__doc__)
        return 2
    if argv[1] == "template":
        print(json.dumps(template(), indent=1, ensure_ascii=False))
        return 0
    if argv[1] == "fixcheck":
        if len(argv) < 4 or not arg(argv, "--findings"):
            print("fixcheck needs: <before draft> <after draft> --findings <reviews.json | findings.json | check.json>")
            return 2
        r = fix_check(read_draft(argv[2]), read_draft(argv[3]), finding_quotes(load_json(arg(argv, "--findings"))))
        ok, msg, _ = r["D13"]
        print(f"[{'PASS' if ok else 'FAIL'}] D13: {msg}")
        return 0 if ok else 1
    if len(argv) < 3:
        print(__doc__)
        return 2
    draft = argv[2]
    ledger = load_json(arg(argv, "--ledger"))
    if argv[1] == "sources":
        import source_check as SRC
        mp = arg(argv, "--map")
        got = [s for b in read_draft(draft) if b["type"] in ("p", "li") for s in sentences(b["text"])]
        probs = SRC.problems(got, load_json(mp) if mp else [], os.path.dirname(os.path.abspath(mp or draft)))
        for x in probs:
            print("[FAIL] D23:", x)
        print(f"{len(probs)} source sentence(s) open" if probs else "[PASS] D23: every source the draft names is read, and says it")
        return 1 if probs else 0
    if argv[1] == "mustcover":
        if ledger is None:
            print("mustcover needs: <draft> --ledger ledger.json [--map must-cover.json]; without --map it prints the map to fill")
            return 2
        import process_checks as PC
        import query_network as QN
        if not arg(argv, "--map"):
            print(json.dumps({it["item"]: {"quote": ""} for it in PC.must_cover_items(ledger) + QN.canonical_items(ledger) if str(it.get("placed_in") or "").isdigit()},
                             indent=1, ensure_ascii=False))
            return 0
        text = open(draft, encoding="utf-8-sig").read() if not draft.lower().endswith(".docx") else \
            " ".join(b.get("text", "") or " ".join(" ".join(r) for r in b.get("rows") or []) for b in read_draft(draft))
        probs = must_cover_problems(text, ledger, load_json(arg(argv, "--map")))
        for x in probs:
            print("[FAIL] D21:", x)
        print(f"{len(probs)} must-cover item(s) open" if probs else "[PASS] D21: every must-cover item is in the draft or left out with a reason")
        return 1 if probs else 0
    brief, facts = load_json(arg(argv, "--brief")), load_json(arg(argv, "--facts"))
    keep = [k for k in str(arg(argv, "--keep", "")).split(",") if k.strip()]
    if brief:
        pg = brief.get("page") or {}
        keep += [str(x) for x in [pg.get("central_entity"), pg.get("brand")] + list(pg.get("entity_short") or []) if x]
    allow = [a for a in str(arg(argv, "--allow", "")).split(",") if a.strip()]
    # ISSUE-78: a number in a claim card's saved quote is a sourced number (competitor and AI-answer cards never carry one)
    allow += [v for c in (load_json(arg(argv, "--cards")) or []) if isinstance(c, dict) and c.get("kind") not in ("competitor", "engine")
              for v, _u in numbers(str(c.get("quote") or ""))]
    blocks = read_draft(draft)
    results = check(blocks, brief, facts, arg(argv, "--keyword", ""), keep, allow)
    if argv[1] == "check":
        for cid, (ok, msg, sev) in results.items():
            print(f"[{'PASS' if ok else ('WARN' if sev == 'warn' else 'FAIL')}] {cid}: {msg}")
        if arg(argv, "--json"):
            json.dump({k: {"ok": ok, "msg": m, "severity": s} for k, (ok, m, s) in results.items()},
                      open(arg(argv, "--json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
        return 1 if any(not ok and sev != "warn" for ok, _m, sev in results.values()) else 0
    if not brief:
        print("score needs --brief brief.json")
        return 2
    kres = {}
    EC.brief_checks(brief, brief.get("rows") or [], ledger, lambda cid, ok, msg, severity="error": kres.__setitem__(cid, (ok, msg, severity)))
    allres = {**kres, **results}
    reviews = load_json(arg(argv, "--reviews")) or {}
    text = " ".join(b.get("text", "") or " ".join(" ".join(r) for r in b.get("rows") or []) for b in blocks)
    rows, by = score(allres, reviews, text)
    before = load_json(arg(argv, "--before"))
    probs = gate(results, by, before) + cold_read_problems(reviews, norm(text)) + strategy_note_problems(draft, brief)
    stale = [cid for cid, _e, _r, _p, note in rows if note.startswith("STALE QUOTE")]
    if stale:
        probs.append(f"{len(stale)} review quotes are stale after an edit, re-point them: {', '.join(stale)}")
    only = arg(argv, "--layer")
    if only and only not in [p[0] for p in PASSES]:
        print("--layer takes koray, expert or human")
        return 2
    for key, title, members in PASSES:
        if only and key != only:
            continue
        print(f"\n===== {title} =====")
        for cid, expert, res, pts, note in rows:
            if expert in members:
                print(f"{cid:4} {expert:9} {res:8} {pts:>4}  {note}")
        print("-- " + "  ".join(f"{e} {by[e]}/10" for e in members))
        if only:
            probs = [x for x in probs if x.startswith(("fact lock", f"{len(stale)} review quotes")) or x.split(" ")[0] in members]
    print()
    ok = not probs
    g = {}
    add = lambda cid, ok_, msg, severity="error": g.__setitem__(cid, (ok_, msg, severity))  # noqa: E731
    add("D12", ok, "; ".join(probs) if probs else f"every expert {EXPERT_MIN:g}+ and the fact lock passes")
    print(f"[{'PASS' if ok else 'FAIL'}] D12: {g['D12'][1]}")
    out = arg(argv, "--out")
    if out:
        json.dump({"draft": draft, "scores": by, "checks": [{"id": c, "expert": e, "result": r, "points": p, "note": n}
                                                            for c, e, r, p, n in rows], "gate": probs},
                  open(out, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    return 0 if ok else 1


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv))
    except FileNotFoundError as e:
        sys.exit(f"ERROR: file not found: {e.filename}")
    except (json.JSONDecodeError, zipfile.BadZipFile, ET.ParseError) as e:
        sys.exit(f"ERROR: cannot read the file ({e})")
