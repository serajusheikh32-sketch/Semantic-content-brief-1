#!/usr/bin/env python3
"""Trust signals with proof (2026-11-30, any niche): who, how, why, first-hand work and accuracy.

Sources, read in full on 2026-11-30: developers.google.com/search/docs/fundamentals/creating-helpful-content (last updated
2026-10-05) and …/using-gen-ai-content (2026-10-01). Google: trust matters most, E-E-A-T is not a ranking factor by itself,
"any form of deception makes a page untrustworthy", AI text is fact-checked by a person before publishing, title, description,
structured data and alt text too. The rules are the registry's own (U-124, L28-02, U-03, U-40, U-119, U-199), unchanged; this
script asks for the proof behind them. It cannot see whether a person really read the page: the person's saved words and the
user's word stand for that.

trust.json (beside the draft):
  people      [{name, photo: real|none, page: {url, file: the saved page that shows them}, proof: {date, file: their saved
              message, words: their words copied, did: [written, reviewed, checked, edited, verified, approved, fact-checked]}}]
  not_people  [names of bodies a sentence says reviewed or checked something]
  ai          {used: true|false} (not_needed: reason, by: user: a page where nobody would ask)
  sheet       {file: the filled sheet (script: sheet), by: the expert's name, date, confirmed: {by: user, reason: their words}}
  schema      {file: the page's JSON-LD} or {none: reason}
  first_hand  {"<row>": {quote: 5+ words of the draft} or {left_out: reason}}
  google      {"G01": {answer, quote | note} (accepted: {by: user, reason} when the answer is the bad one)}
Usage:
  python trust_check.py template <draft.md>
  python trust_check.py sheet    <draft.md> <out.csv>      the sentences the expert reads; the script never fills a verdict
  python trust_check.py check    <draft.md> <trust.json> [--brief brief.json]      D26
"""
import csv
import datetime
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from process_checks import QUOTE_MIN, QUOTE_REUSE, norm, trace_words  # noqa: E402

ACTIONS = ("written", "reviewed", "checked", "edited", "verified", "approved", "fact-checked")
PAST = {"wrote": "written"}
_V = r"written|wrote|(?:medically |expert[- ])?reviewed|fact[- ]checked|checked|edited|verified|approved"
NAME = r"[A-Z][\w'’.-]+(?:\s+(?:of\s+)?[A-Z][\w'’.-]+)+"
BY = re.compile(rf"\b({_V})(?:,? and ({_V}))?\s+by\b(.*?)(?=\b(?:{_V})\b|[.;|·]|$)", re.I)
DID = re.compile(rf"({NAME})(?:(?!\b(?:is|are|was|were|be|been|last|{_V})\b)[^.;|·]){{0,60}}?\b({_V})\b(?:,? and ({_V})\b)?(?!\s+by\b)")
OURS = re.compile(r"\b(our|the|a|an)\b[^,]{0,30}\b(team|staff|experts?|editors?|guides?|doctors?|specialists?|writers?|authors?|reviewers?)\b", re.I)
AI = re.compile(r"\bAI\b|artificial intelligence|language model", re.I)
KINDS = (
    ("health and safety", re.compile(r"\b(medic\w*|medicines?|drugs?|dos(?:e|es|age)|symptoms?|treat(?:s|ed|ment)?|diseases?|illness\w*|sickness|infect\w+|"
                                     r"injur\w+|pain|bleed\w*|pregnan\w+|allerg\w+|vaccin\w+|surger\w+|doctors?|hospitals?|emergenc\w+|rescue\w*|"
                                     r"evacuat\w+|danger\w*|risks?|risky|safe|safety|unsafe|fatal|death|die[sd]?|oxygen|toxic)\b", re.I)),
    ("money", re.compile(r"(?:[$€£₹]|\b(?:usd|eur|gbp|inr|npr|rs\.?|aud|cad)\b)\s*\d|\b(refund\w*|deposit\w*|advance payment|fees?|tax(?:es)?|loans?|interest rate|"
                         r"cancell?ation)\b", re.I)),
    ("law and rules", re.compile(r"\b(permits?|licen[cs]\w+|visas?|passports?|laws?|legal\w*|illegal|mandatory|required|requires?|banned|prohibited|insurance|"
                                 r"regulations?)\b", re.I)))
VERDICTS = ("right", "wrong", "unsure")
# Google's own questions, shortened; want = the answer that is good for the reader; quote = shown in the draft, note = about the site or the work.
GOOGLE = [(f"G{n:02d}", t, w, k) for n, (t, w, k) in enumerate((
    ("original information, reporting, research or analysis", "yes", "quote"),
    ("a substantial, complete description of the topic", "yes", "note"),
    ("insight or information beyond the obvious", "yes", "quote"),
    ("sources are not just copied or rewritten; the page adds value", "yes", "quote"),
    ("the main heading or title is a descriptive, helpful summary", "yes", "note"),
    ("the main heading or title exaggerates or shocks", "no", "note"),
    ("a page you would bookmark, share or recommend", "yes", "note"),
    ("you would expect it in a printed magazine, encyclopedia or book", "yes", "note"),
    ("substantial value compared to the other pages in the results", "yes", "quote"),
    ("spelling or style issues", "no", "note"),
    ("sloppy or hastily produced", "no", "note"),
    ("mass-produced, so single pages get little care", "no", "note"),
    ("clear sourcing, evidence of expertise, background on the author or site", "yes", "quote"),
    ("someone who researched the site would find it trusted on its topic", "yes", "note"),
    ("written or reviewed by an expert or enthusiast who knows the topic", "yes", "quote"),
    ("easily-verified factual errors", "no", "note"),
    ("an existing audience would find it useful coming directly", "yes", "note"),
    ("first-hand expertise and depth of knowledge", "yes", "quote"),
    ("the site has a primary purpose or focus", "yes", "note"),
    ("the reader learns enough to reach their goal", "yes", "note"),
    ("the reader leaves with a satisfying experience", "yes", "note"),
    ("primarily made to attract visits from search engines", "no", "note"),
    ("lots of content on many topics in hopes some performs", "no", "note"),
    ("extensive automation used to produce content on many topics", "no", "note"),
    ("mainly summarises what others say", "no", "note"),
    ("written because it trends, not for the site's own audience", "no", "note"),
    ("the reader must search again for better information", "no", "note"),
    ("written to a word count Google is said to prefer", "no", "note"),
    ("a niche entered for traffic without real expertise", "no", "note"),
    ("promises an answer that does not exist", "no", "note"),
    ("dates changed without a real change of the content", "no", "note"),
    ("content added or removed only to look fresh", "no", "note"),
    ("effort: human work went into the page or the systems behind it", "yes", "note"),
    ("accuracy: consistent with expert consensus on health, money or safety", "yes", "note"),
    ("it is clear why AI or automation was useful here", "yes", "note"),
    ("the why: made primarily to help people", "yes", "note")), 1)]
NOTE_MIN, REASON_MIN, NOTE_REUSE, PAGE_MIN = 20, 15, 3, 40   # skill thresholds


def want(q):
    return next(w for i, _t, w, _k in GOOGLE if i == q)


def _d(v):
    return v if isinstance(v, dict) else {}


def _l(v):
    return v if isinstance(v, list) else []


def _s(v):
    return v.strip() if isinstance(v, str) else ""


def _path(base, f):
    f = _s(f)
    return f if not f or os.path.isabs(f) else os.path.join(base or ".", f)


def _read(base, f):
    p = _path(base, f)
    if not p or not os.path.isfile(p):
        return None
    with open(p, encoding="utf-8-sig", errors="replace") as h:
        return h.read()


def _date(v):
    try:
        return datetime.date.fromisoformat(_s(v))
    except ValueError:
        return None


def _by_user(x):
    return _s(_d(x).get("by")).lower() == "user" and len(_s(_d(x).get("reason"))) >= REASON_MIN


def draft_sentences(path):
    import draft_check as DC
    out = []
    for b in DC.read_draft(path):
        if b["type"] in ("p", "li", "meta"):
            out += DC.sentences(b["text"])
        elif b["type"] == "table":
            out += [" | ".join(map(str, r)) for r in b.get("rows") or []]
    return [re.sub(r"\s+", " ", s).strip() for s in out if s.strip()]


def sensitive(sentences):
    """[(kind, sentence)] the expert reads: health and safety, money, law and rules."""
    out = []
    for s in dict.fromkeys(sentences):
        k = [n for n, rx in KINDS if rx.search(s)]
        if k:
            out.append((" + ".join(k), s))
    return out


# --------------------------------------------------------------------------------------------------------------- who
def _action(v):
    v = v.lower().replace("fact checked", "fact-checked")
    v = v.split()[-1] if not v.startswith("fact") else v
    v = v.rsplit("-", 1)[-1] if v.endswith("reviewed") else v
    return PAST.get(v, v)


def claims_about_people(sentences, not_people):
    """[(action, the words that name who, sentence)]"""
    out, skip = [], [norm(x) for x in not_people if _s(x)]
    for s in sentences:
        for m in BY.finditer(s):
            out += [(_action(v), m.group(3).strip(), s) for v in (m.group(1), m.group(2)) if v]
        for m in DID.finditer(s):
            if not any(n and n in norm(m.group(1)) for n in skip):
                out += [(_action(v), m.group(1), s) for v in (m.group(2), m.group(3)) if v]
    return out


def people_problems(sentences, trust, base):
    p, people = [], {}
    for x in _l(trust.get("people")):
        x = _d(x)
        n = _s(x.get("name"))
        if len(n.split()) < 2 or "data needed" in n.lower():
            p.append(f"people: '{n}' is not a person's full name")
            continue
        people[norm(n)] = x
        page, pr = _d(x.get("page")), _d(x.get("proof"))
        text = _read(base, page.get("file"))
        if not _s(page.get("url")).startswith("http") or text is None:
            p.append(f"{n}: page needs the url of an About or author page and its saved file")
        elif norm(n) not in norm(text) or len(text.split()) < PAGE_MIN:
            p.append(f"{n}: the saved page does not show this person")
        if _s(x.get("photo")).lower() not in ("real", "none"):
            p.append(f"{n}: photo is 'real' or 'none' (an AI-made portrait is deceptive authorship)")
        words = _read(base, pr.get("file"))
        if words is None:
            p.append(f"{n}: proof.file, the person's own saved message, is missing")
        elif len(_s(pr.get("words")).split()) < QUOTE_MIN or norm(pr.get("words")) not in norm(words) or norm(n) not in norm(words):
            p.append(f"{n}: proof.words ({QUOTE_MIN}+) and the name must stand in the saved message")
        if not _date(pr.get("date")):
            p.append(f"{n}: proof.date (YYYY-MM-DD)")
    seen = set()
    for act, who, s in claims_about_people(sentences, _l(trust.get("not_people"))):
        hit = [k for k in people if k in norm(who)] or ([k for k in people if k.split()[-1] in norm(who).split()] if re.search(NAME, who) else [])
        key = (act, norm(who))
        if key in seen:
            continue
        seen.add(key)
        if hit:
            if act not in [_action(str(a)) for a in _l(_d(people[hit[0]].get("proof")).get("did"))]:
                p.append(f"'{s[:80]}': no proof that {people[hit[0]]['name']} {act} it (proof.did); without it the words go")
        elif re.search(NAME, who):
            p.append(f"'{s[:80]}': {re.search(NAME, who).group(0)} is not in people with their proof; without it the words go (a body goes in not_people)")
        elif OURS.search(who):
            p.append(f"'{s[:80]}': name the person who {act} it, with their proof, or take it out")
    top = " ".join(sentences[:12] + sentences[-12:])
    if not any(a == "written" and any(k in norm(w) for k in people) for a, w, _ in claims_about_people([top], [])):
        p.append("no byline: the page says 'Written by <a person in people>' (Google: is it self-evident who authored it)")
    return p, people


# ------------------------------------------------------------------------------------------------------- how, sheet, meta
def ai_problems(sentences, trust):
    ai = _d(trust.get("ai"))
    if not isinstance(ai.get("used"), bool):
        return ["ai.used: true or false"]
    if ai["used"] and not any(AI.search(s) and re.search(r"draft|writ|help|assist|generat|prepar", s, re.I) for s in sentences):
        if not (len(_s(ai.get("not_needed"))) >= REASON_MIN and _s(ai.get("by")).lower() == "user"):
            return ["the page does not say that AI helped to draft it (U-124), and the user has not said why nobody would ask"]
    return []


def sheet_problems(sentences, trust, base, people):
    need, sh = sensitive(sentences), _d(trust.get("sheet"))
    if not need:
        return []
    text = _read(base, sh.get("file"))
    if text is None:
        return [f"sheet: {len(need)} health, money or rule sentences; the expert's filled sheet is missing (trust_check.py sheet)"]
    p, got = [], {}
    for r in csv.DictReader(text.splitlines()):
        got[norm(r.get("sentence"))] = _s(r.get("verdict")).lower()
    if norm(sh.get("by")) not in people:
        p.append("sheet.by is a person in people")
    if not _date(sh.get("date")):
        p.append("sheet.date (YYYY-MM-DD)")
    if not _by_user(sh.get("confirmed")):
        p.append("sheet.confirmed {by: user, reason}: the user's words that the expert filled it")
    for k, s in need:
        v = got.get(norm(s))
        if v is None:
            p.append(f"'{s[:80]}' ({k}): not on the sheet the expert read")
        elif v != "right":
            p.append(f"'{s[:80]}' ({k}): the expert's verdict is '{v or 'empty'}': correct it or take it out, then it is read again")
    return p


def _numbers(t):
    return {re.sub(r"[,.]+$", "", n).replace(",", "") for n in re.findall(r"\d[\d,.]*", str(t or ""))}


def _walk(x, path=""):
    if isinstance(x, dict):
        for k, v in x.items():
            yield from _walk(v, f"{path}.{k}")
    elif isinstance(x, list):
        for v in x:
            yield from _walk(v, path)
    else:
        yield path, x


def shown_problems(raw, sentences, trust, base, people):
    """Title, description, alt text and structured data say only what the page says."""
    p = []
    import draft_check as DC
    body = _numbers(" ".join(sentences) + " " + " ".join(re.findall(r"(?m)^#+\s+(.*)$", raw)))
    shown = [(k, m.group(1)) for k in ("title", "meta") for m in re.finditer(rf"<!--\s*{k}:(.*?)-->", raw, re.S)]
    shown += [("alt text", m.group(1)) for m in re.finditer(r"!\[([^\]]*)\]", raw)]
    shown += [("alt text", m.group(1)) for m in re.finditer(r"\balt:\s*([^|>]*)", raw)]
    for k, t in shown:
        left = _numbers(DC.clean(t)) - body
        if left:
            p.append(f"{k} '{t.strip()[:60]}': {', '.join(sorted(left))} is not on the page")
    sc = _d(trust.get("schema"))
    if len(_s(sc.get("none"))) >= REASON_MIN:
        return p
    text = _read(base, sc.get("file"))
    if text is None:
        return p + ["schema: {file: the page's JSON-LD} or {none: reason}"]
    try:
        data = json.loads(text)
    except ValueError:
        return p + ["schema: the file is not JSON"]
    for path, v in _walk(data):
        if re.search(r"\.(author|reviewedBy|editor)(\.name)?$", path) and isinstance(v, str) and norm(v) not in people:
            p.append(f"schema {path}: '{v}' is not in people")
        if re.search(r"(price|lowPrice|highPrice|ratingValue|reviewCount|ratingCount)$", path) and _numbers(v) - body:
            p.append(f"schema {path}: {v} is not on the page")
    return p


# --------------------------------------------------------------------------------------------------- first-hand, Google
def first_hand_problems(flat, trust, brief):
    p, used = [], {}
    for n, r in enumerate(_l(_d(brief).get("rows")), 1):
        datum = _s(_d(r).get("non_commodity"))
        if not datum or re.match(r"(none|data needed)\b", datum, re.I):
            continue
        x = _d(_d(trust.get("first_hand")).get(str(n)))
        if "left_out" in x:
            if len(_s(x["left_out"])) < REASON_MIN:
                p.append(f"row {n}: left_out needs a reason of {REASON_MIN}+ characters")
            continue
        q = norm(x.get("quote"))
        if len(q.split()) < QUOTE_MIN or q.rstrip(".") not in flat:
            p.append(f"row {n}: first-hand data '{datum[:60]}': " + ("its quote is not in the draft" if q else "no quote from the draft and no left_out"))
            continue
        if not trace_words(datum) & trace_words(q):
            p.append(f"row {n}: the quote shares no word with '{datum[:60]}'")
        used.setdefault(q, []).append(n)
    return p + [f"one quote proves rows {v}: at most {QUOTE_REUSE}" for v in used.values() if len(v) > QUOTE_REUSE]


def google_problems(flat, trust):
    p, notes, got = [], {}, _d(trust.get("google"))
    for q, text, good, kind in GOOGLE:
        x = _d(got.get(q))
        a = _s(x.get("answer")).lower()
        if a not in ("yes", "no"):
            p.append(f"{q} ({text}): no answer yes or no")
            continue
        if a != good:
            if not _by_user(x.get("accepted")):
                p.append(f"{q} ({text}): the answer is {a}; change the page, or the user accepts it with a reason")
            continue
        if kind == "quote":
            qt = norm(x.get("quote"))
            if len(qt.split()) < QUOTE_MIN or qt.rstrip(".") not in flat:
                p.append(f"{q} ({text}): its quote ({QUOTE_MIN}+ words) is not in the draft")
        elif len(_s(x.get("note"))) < NOTE_MIN:
            p.append(f"{q} ({text}): note needs {NOTE_MIN}+ characters on what shows it")
        else:
            notes.setdefault(norm(x["note"]), []).append(q)
    return p + [f"the same note answers {', '.join(v[:6])} …: answer each" for v in notes.values() if len(v) > NOTE_REUSE]


def problems(draft, trust, brief, base):
    trust = _d(trust)
    sents = draft_sentences(draft)
    with open(draft, encoding="utf-8-sig", errors="replace") as h:
        raw = h.read() if not draft.lower().endswith(".docx") else ""
    flat = norm(" ".join(sents))
    p, people = people_problems(sents, trust, base)
    p += ai_problems(sents, trust) + sheet_problems(sents, trust, base, people) + shown_problems(raw, sents, trust, base, people)
    return p + first_hand_problems(flat, trust, brief) + google_problems(flat, trust)


def brief_problems(data):
    """K256 (U-124, L28-02): a real author on every page, and a named reviewer wherever the brief says one."""
    page, p = _d(data.get("page")), []
    need = re.compile(r"data needed|to be named|tbd|owner to", re.I)
    if len(_s(page.get("author")).split()) < 2 or need.search(_s(page.get("author"))):
        p.append("page.author: a real person's name (every page has a byline), not a placeholder")
    if not _s(page.get("author_page")).startswith("http"):
        p.append("page.author_page: the URL of the author's or About page")
    rv = norm(page.get("reviewer"))
    for n, r in enumerate(_l(data.get("rows")), 1):
        for s in _l(_d(r).get("steps")):
            for m in re.finditer(rf"\b(?i:reviewed by) ({NAME})", str(s)):
                if norm(m.group(1)) not in rv:
                    p.append(f"row {n}: 'reviewed by {m.group(1)}', but page.reviewer does not name that person")
    if rv and need.search(rv):
        p.append("page.reviewer is a placeholder")
    return p


def template(draft):
    return {"people": [{"name": "", "photo": "real | none", "page": {"url": "", "file": ""},
                        "proof": {"date": "", "file": "", "words": "", "did": ["written | reviewed | checked | edited"]}}],
            "not_people": [], "ai": {"used": True}, "schema": {"file": ""}, "first_hand": {},
            "sheet": {"file": "", "by": "", "date": "", "confirmed": {"by": "user", "reason": ""}},
            "google": {q: {"question": t, "answer": "", k: ""} for q, t, _w, k in GOOGLE}}


def main(argv):
    if len(argv) < 3 or argv[1] not in ("template", "sheet", "check") or (argv[1] != "template" and len(argv) < 4):
        print(__doc__)
        return 2
    if argv[1] == "template":
        print(json.dumps(template(argv[2]), indent=1, ensure_ascii=False))
        return 0
    if argv[1] == "sheet":
        got = sensitive(draft_sentences(argv[2]))
        with open(argv[3], "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(["kind", "sentence", "verdict", "note"])
            w.writerows([k, s, "", ""] for k, s in got)
        print(f"{len(got)} sentences for the expert in {argv[3]}; verdict: {' | '.join(VERDICTS)}. Only the expert fills it.")
        return 0
    trust = json.load(open(argv[3], encoding="utf-8-sig"))
    brief = json.load(open(argv[argv.index("--brief") + 1], encoding="utf-8-sig")) if "--brief" in argv else {}
    p = problems(argv[2], trust, brief, os.path.dirname(os.path.abspath(argv[3])))
    for x in p:
        print("[FAIL] D26:", x)
    print(f"{len(p)} trust signal(s) open" if p else "[PASS] D26: every trust signal has its proof")
    return 1 if p else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
