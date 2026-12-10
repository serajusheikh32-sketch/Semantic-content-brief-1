#!/usr/bin/env python3
"""Claim cards (2026-11-30): nothing is written from memory, on any topic and from any kind of source.

A card holds words this script cut from a saved page, so a quote is never typed. A web page counts only when the koray MCP server
fetched it (its file is in the protected Evidence). Every sentence of a draft has a record: {"sentence", "cards": ["C01"]} or
{"sentence", "no_claim": true}; a sentence without one is refused, and a sentence that holds a number, a rule, a risk, a price,
a cause, a superlative or a source can never be no_claim. The sentence's numbers are in its cards' quotes, and the sentence is
about what the card is about, so a true number cannot be moved to another claim. A competitor or an AI answer alone is no
evidence (U-46). Then one blind agent reads each sentence against its page, with lies planted among them, and the script picks
the sentences the user checks.

  python claim_cards.py cut cards.json <text file> "<first words>" "<last words>" "<about, in the page's words>" <kind> <YYYY-MM-DD>
        kind: official, study, product (a maker's own page), own (the site's data or people), other, competitor, engine
  python claim_cards.py skeleton draft.md                     (the map to fill)
  python claim_cards.py check draft.md cards.json map.json
  python claim_cards.py pack cards.json map.json packet.json key.json
  python claim_cards.py merge key.json verdicts.json cards.json map.json blind.json
        verdicts: {"<id>": {"verdict": "full" | "partly" | "no", "line": "the page's line"}}
  python claim_cards.py spot cards.json map.json              (sentence, quote, link: the user checks these)
"""
import hashlib
import html as _html
import json
import os
import random
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import source_check as SRC  # noqa: E402

STOP = set("""a an the and or but of to in on for with at by from is are was were be been it its this that these those as if then than
so not no do does did can could should would will may might must you your we our they their what which who when where why how all any
each more most some such only very just also into over under after before per""".split())


def words(t):
    """The content words of a text, without their endings, so 'weeks' meets 'week'."""
    out = set()
    for w in re.findall(r"[a-z0-9]+(?:[.,][0-9]+)*", str(t or "").lower()):
        if w in STOP or (len(w) < 3 and not w.isdigit()):
            continue
        for end in ("ing", "ies", "es", "s", "ed"):
            if w.endswith(end) and len(w) - len(end) >= 3:
                w = w[:-len(end)]
                break
        out.add(w)
    return out


EVIDENCE_KINDS = ("official", "study", "product", "own", "other")
KINDS = EVIDENCE_KINDS + ("competitor", "engine")
LIES, SPOT = 5, 5
ABOUT_MIN = 2
# words that stand next to any number and so say nothing of what it is about
GENERIC = words("days weeks months years hours minutes nights times meters metres kilometers miles percent people persons takes taking "
                      "take cost costs price prices need needs needed make makes good more less than about around between daily weekly")
QUOTE_WORDS = (4, 120)
WORD_NUM = {w: str(i) for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve".split()) if i > 1}
CONSTANTS = {"3.28084", "2.20462", "1.609", "1.60934", "100", "1000", "12"}  # unit conversions and shares
NOT_SUPERLATIVE = set("rest test west east forest request interest honest guest chest nest vest pest quest modest harvest protest arrest "
                      "invest suggest digest contest latest".split()) - {"latest"}
SUPERLATIVE = set("biggest largest smallest oldest newest youngest longest shortest fastest slowest cheapest highest lowest deepest "
                  "coldest hottest warmest wettest driest greatest tallest steepest easiest hardest toughest safest busiest "
                  "quietest nearest closest finest strongest richest poorest widest earliest simplest clearest".split())  # ISSUE-157
CLAIM = re.compile(r"\d|\b(must|needs?|required?|requires|mandatory|permits?|licen[cs]es?|laws?|legal|illegal|banned|allowed|best|worst|"
                   r"most|least|only|always|never|every|all|none|nobody|everyone|causes?|caused|prevents?|cures?|treats?|reduces?|"
                   r"increases?|risks?|dangers?|dangerous|safe|safer|unsafe|infections?|symptoms?|guarantees?d?|costs?|prices?|fees?|"
                   r"free|refunds?|deposit|because of|leads? to|proven|proves?|doctors?|experts?|official)\b", re.I)
NO_SOURCE = re.compile(r"\b(no|without|lacks?|missing|undated|not)\b[^.]{0,40}\b(source|sourced|url|citation|cited|read date|register|evidence)\b", re.I)


def nw(t):
    return " ".join(re.findall(r"[a-z0-9]+(?:[.,][0-9]+)*", str(t or "").lower().replace("’", "'")))


def has(page, quote):
    return f" {nw(quote)} " in f" {nw(page)} "


def numbers(t):
    out = SRC.numbers(t)
    for w in re.findall(r"[a-z]+", str(t or "").lower()):
        if w in WORD_NUM:
            out.add(WORD_NUM[w])
    return out


def is_claim(s):
    if CLAIM.search(s) or SRC.CUE.search(s):
        return True
    # ISSUE-69/91: a capitalised word inside the sentence is a name (Everest, Budapest), not a superlative
    words = re.findall(r"[A-Za-z]+", s)
    return any(len(w) > 5 and w.lower().endswith("est") and w.lower() not in NOT_SUPERLATIVE and (w.lower() in SUPERLATIVE or not (w[0].isupper() and (i or (len(words) > 1 and words[1][0].isupper()))))
               for i, w in enumerate(words))  # a first word before a capitalised word opens a name


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def read(path):
    with open(path, encoding="utf-8-sig", errors="replace") as f:
        return f.read()


def visible(t):
    t = re.sub(r"(?is)<(script|style|noscript)\b.*?</\1>", " ", t)
    return _html.unescape(re.sub(r"(?s)<[^>]+>", " ", t))


def full(base, f):
    return f if os.path.isabs(f) else os.path.join(base, f)


def project_of(path):
    """The folder that holds the Evidence of this file."""
    d = os.path.dirname(os.path.abspath(path))
    while True:
        if os.path.isfile(os.path.join(d, ".koray", "evidence.json")):
            return d
        up = os.path.dirname(d)
        if up == d:
            return None
        d = up


def original(path):
    """The fetched file a saved text was made from: ../html/<name>.html, else the file itself."""
    stem = os.path.splitext(os.path.basename(path))[0]
    h = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(path))), "html", stem + ".html")
    return h if os.path.isfile(h) else os.path.abspath(path)


def fetched(path):
    root = project_of(path)
    if not root:
        return False
    with open(os.path.join(root, ".koray", "evidence.json"), encoding="utf-8") as f:
        recs = json.load(f).get("records") or []
    want = sha(original(path))
    return any(x.get("sha256") == want for r in recs if r.get("tool") == "ingest_page" for x in r.get("files_out") or [])


def page_problem(path, kind, quote):
    """None when the quote stands on a page that may carry it."""
    if not os.path.isfile(path):
        return "its saved page is gone"
    if kind == "own":
        first = (read(path).strip().splitlines() or [""])[0]
        if "research-data" in os.path.abspath(path).replace("\\", "/").split("/"):
            return "a fetched page is not own data"
        if not re.search(r"\b20\d\d-\d\d-\d\d\b", first) or len(first.split()) < 2:
            return "own data says in its first line who and when (Owner, chat, 2026-11-30)"
    elif kind != "engine":
        if not fetched(path):
            return "its page was not fetched by the tool, or was changed after it (ingest_page)"
        src = original(path)
        if src.lower().endswith((".html", ".htm")) and not has(visible(read(src)), quote):
            return "its quote is not on its page as fetched"
    return None if has(read(path), quote) else "its quote is not on its page"


def url_of(path):
    try:
        with open(os.path.join(os.path.dirname(original(path)), "sources.json"), encoding="utf-8") as f:
            return json.load(f).get(os.path.splitext(os.path.basename(path))[0], "")
    except (OSError, ValueError):
        return ""


def cut(base, file, start, end, about, kind, when, cid="C01"):
    if kind not in KINDS:
        raise ValueError(f"kind is one of {', '.join(KINDS)}; memory is not a source")
    path = full(base, file)
    raw = re.sub(r"\s+", " ", read(path))
    i = raw.find(start)
    j = raw.find(end, i + len(start) if i >= 0 else 0) if not (i >= 0 and start.endswith(end)) else i + len(start) - len(end)
    if i < 0 or j < 0:
        raise ValueError("the first or last words are not on the saved page")
    quote = raw[i:j + len(end)].strip()
    n = len(quote.split())
    if not QUOTE_WORDS[0] <= n <= QUOTE_WORDS[1]:
        raise ValueError(f"the quote has {n} words ({QUOTE_WORDS[0]}-{QUOTE_WORDS[1]})")
    bad = page_problem(path, kind, quote)
    if bad:
        raise ValueError(bad)
    a = words(about) - GENERIC
    a = {x for x in a if not x[0].isdigit()}
    if len(a) < ABOUT_MIN:
        raise ValueError(f"about names the subject in {ABOUT_MIN}+ words of the page, not a unit or a common verb")
    around = words(raw[max(0, i - 300):j + len(end) + 300])
    if not a or a - around:
        raise ValueError(f"about is written in the page's own words near the quote (not there: {', '.join(sorted(a - around)) or 'empty'})")
    if not re.fullmatch(r"20\d\d-\d\d-\d\d", str(when)):
        raise ValueError("the date it was read, YYYY-MM-DD")
    return {"id": cid, "file": file.replace("\\", "/"), "quote": quote, "about": about, "kind": kind, "url": url_of(path) if kind != "own" else "",
            "read": when}


def derived_ok(text, have):
    m = re.fullmatch(r"\s*([\d.,\s+\-*/()]+?)\s*=\s*([\d.,]+)\s*", text)
    if not m:
        return None
    left, right = m.group(1).replace(",", ""), m.group(2).replace(",", "")
    ops = set(re.findall(r"\d+(?:\.\d+)?", left))
    if ops - have - CONSTANTS:
        return None
    try:
        v = eval(left, {"__builtins__": {}}, {})  # only digits and + - * / ( ) reach here
    except (SyntaxError, ZeroDivisionError, TypeError):
        return None
    return right if abs(v - float(right)) <= max(0.5, abs(v) * 0.005) else None


def problems(sentences, records, cards, base):
    by = {nw(r.get("sentence")): r for r in records or []}
    cs = {c.get("id"): c for c in cards or []}
    page, p = {}, []
    for s in sentences:
        name, r = f"'{s[:70]}'", by.get(nw(s))
        if "VERIFY" in s:
            p.append(f"{name}: VERIFY is never written; find the card or leave the sentence out")
            continue
        if r is None or not (r.get("cards") or r.get("no_claim")):
            p.append(f"{name}: no card — a sentence stands on a card or is recorded as no_claim")
            continue
        if not r.get("cards"):
            if is_claim(s):
                p.append(f"{name}: is a claim (a number, rule, risk, price, cause, superlative or source): it needs a card")
            continue
        mine = [cs[i] for i in r["cards"] if i in cs]
        gone = [i for i in r["cards"] if i not in cs]
        if gone:
            p.append(f"{name}: no card {', '.join(gone)}")
        for c in mine:
            if c["id"] not in page:
                page[c["id"]] = "unknown kind" if c.get("kind") not in KINDS else page_problem(full(base, c["file"]), c["kind"], c["quote"])
            if page[c["id"]]:
                p.append(f"{name}: {c['id']}: {page[c['id']]}")
            a = {x for x in words(c.get("about")) - GENERIC if not x[0].isdigit()}
            if len(a) < ABOUT_MIN or len(a & words(s)) < (len(a) + 1) // 2:
                p.append(f"{name}: {c['id']} is about '{c.get('about')}', the sentence is not")
        if mine and not any(c.get("kind") in EVIDENCE_KINDS for c in mine):
            p.append(f"{name}: a competitor or an AI answer alone is not evidence (U-46): add an official, study, product or own card")
        have = set().union(*[numbers(c["quote"]) for c in mine]) if mine else set()
        for d in r.get("derived") or []:
            v = derived_ok(str(d), have)
            if v is None:
                p.append(f"{name}: '{d}' is not a calculation from its cards' numbers")
            else:
                have = have | {v}
        left = numbers(s) - have
        if left:
            p.append(f"{name}: {', '.join(sorted(left))} not in its cards")
    return p


def digest(records, cards):
    core = [[[nw(r.get("sentence")), sorted(r.get("cards") or [])] for r in records or []], sorted([c["id"], nw(c["quote"])] for c in cards or [])]
    return hashlib.sha256(json.dumps(core).encode("utf-8")).hexdigest()


def window(base, c):
    raw = re.sub(r"\s+", " ", read(full(base, c["file"])))
    i = max(0, raw.find(c["quote"]))
    return raw[max(0, i - 600):i + len(c["quote"]) + 600]


def lie(s, k):
    m = re.search(r"\d[\d,]*", s)
    if m:
        n = int(m.group(0).replace(",", ""))
        new = n + k + 1 if n < 100 else n + (k + 1) * max(10, n // 10)
        return s[:m.start()] + (f"{new:,}" if "," in m.group(0) else str(new)) + s[m.end():]
    for a, b in ((" is ", " is not "), (" are ", " are not "), (" can ", " cannot "), (" do ", " do not ")):
        if a in s and k == 0:
            return s.replace(a, b, 1)
    return s.rstrip(".") + f", in every case, on {k + 2} occasions out of {k + 2}."


def pack(records, cards, base):
    cs, recs = {c["id"]: c for c in cards}, [r for r in records if r.get("cards")]
    seed = digest(records, cards)
    rnd = random.Random(int(seed[:8], 16))
    items, lies = [], []

    def add(i, s, r):
        x = hashlib.sha1(f"{seed}{i}".encode()).hexdigest()[:10]
        items.append({"id": x, "sentence": s, "page": " [...] ".join(window(base, cs[c]) for c in r["cards"] if c in cs)})
        return x
    for i, r in enumerate(recs):
        add(i, r["sentence"], r)
    true = [x["id"] for x in items]
    pool = sorted(recs, key=lambda r: (not re.search(r"\d", r["sentence"]), rnd.random()))
    for k in range(LIES if pool else 0):
        r = pool[k % len(pool)]
        lies.append(add(f"lie{k}", lie(r["sentence"], k // len(pool)), r))
    rnd.shuffle(items)
    return ({"items": items, "instructions": "For each item read the page text only. Does it say the whole sentence: every number, who, "
             "what it is about, and every condition? full, partly or no, and copy the page's line that decides it. A number that "
             "stands on the page for something else is no. Partly is for a sentence that says more than the page. Some items are "
             "false on purpose. Reply with JSON {id: {verdict, line}}."},
            {"digest": seed, "ids": true, "lies": lies})


def merge(key, verdicts, records, cards, base):
    p = []
    if key.get("digest") != digest(records, cards):
        p.append("the result is for another version of the sentences or cards: pack again")
    gone = [i for i in key["ids"] + key["lies"] if not str((verdicts.get(i) or {}).get("line") or "").strip()]
    if gone:
        p.append(f"{len(gone)} items have no verdict with the page's line")
    missed = [i for i in key["lies"] if (verdicts.get(i) or {}).get("verdict") == "full"]
    if missed:
        p.append(f"the reader missed {len(missed)} of {len(key['lies'])} planted lies: this reading does not count, use a fresh agent")
    recs = [r for r in records if r.get("cards")]
    for i, r in zip(key["ids"], recs):
        v = (verdicts.get(i) or {}).get("verdict")
        if v != "full":
            p.append(f"'{r['sentence'][:70]}': {v or 'no verdict'} — {str((verdicts.get(i) or {}).get('line') or '')[:120]}")
    return {"digest": key.get("digest"), "lies_found": len(key["lies"]) - len(missed), "lies": len(key["lies"]), "problems": p}


def spot(records, cards):
    cs, recs = {c["id"]: c for c in cards}, [r for r in records if r.get("cards")]
    pick = random.Random(int(digest(records, cards)[8:16], 16)).sample(recs, min(SPOT, len(recs)))
    return [{"sentence": r["sentence"], "quotes": [{"card": i, "quote": cs[i]["quote"], "where": cs[i].get("url") or cs[i]["file"],
                                                    "read": cs[i]["read"]} for i in r["cards"] if i in cs]} for r in pick]


def finding_problems(findings):
    """A reviewer's 'no source' is closed with a card, never with words (it was, and a false claim stayed)."""
    return [f"{f.get('id')}: says a claim has no source; its resolution names no card (C01 …)" for f in findings or []
            if isinstance(f, dict) and NO_SOURCE.search(str(f.get("problem") or "")) and not re.search(r"\bC\d{2,}\b", str(f.get("resolution") or ""))]


def stated(x):
    """ISSUE-60/158: a held value (U-48 VERIFY step) is not stated, so it needs no card; only its own clause is left out, a stated
    claim in the same sentence still needs one. The draft check still fails VERIFY.
    ISSUE-163: x is one sentence; a VERIFY clause runs from the word to the next ';' (brief.md:499 'VERIFY: <the competing
    values with their named sources>' holds ( ) and , inside it), so only ';' parts are cut."""
    if "VERIFY" not in x:
        return x.strip()  # unchanged, so claims_map records still match
    return "; ".join(c for c in (p.split("VERIFY")[0].strip(" ,:—–-") for p in x.split(";")) if c)


def brief_problems(data, folder):
    s = [x for r in data.get("rows") or [] for st in r.get("steps") or [] for lab in SRC.LABELS if str(st).lower().startswith(lab)
         for x in (stated(y) for y in re.split(r"\s*→\s*|(?<=[.!?])\s+", str(st)[len(lab):])) if len(x.split()) > 2 and is_claim(x)]
    cards = data.get("claim_cards") or []
    if isinstance(cards, str):
        try:
            cards = json.loads(read(full(folder or ".", cards)))
        except (OSError, ValueError):
            return [f"claim_cards: {cards} cannot be read"]
    return problems(s, data.get("claims_map"), cards, folder or ".")


def draft_sentences(path):
    import draft_check as DC
    out = []
    for b in DC.read_draft(path):
        if b["type"] in ("p", "li"):
            out += DC.sentences(b["text"])
        for row in (b.get("rows") or [])[1:]:
            out.append(" | ".join(map(str, row)))
    return [s for s in out if len(nw(s).split()) > 1]


def main(a):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    import safe_json
    load = lambda f, d=None: json.loads(read(f)) if os.path.isfile(f) else d  # noqa: E731
    cmd, r = (a[1] if len(a) > 1 else ""), a[2:]
    here = lambda f: os.path.dirname(os.path.abspath(f))  # noqa: E731
    if cmd == "cut" and len(r) == 7:
        cards = load(r[0], [])
        try:
            c = cut(here(r[0]), *r[1:], cid=f"C{len(cards) + 1:02d}")
        except (ValueError, OSError) as e:
            print(f"REFUSED: {e}")
            return 1
        safe_json.write(r[0], cards + [c])
        print(f"{c['id']}: \"{c['quote']}\"")
        return 0
    if cmd == "skeleton" and len(r) == 1:
        print(json.dumps([{"sentence": s, "cards": []} if is_claim(s) else {"sentence": s, "no_claim": True} for s in draft_sentences(r[0])],
                         indent=1, ensure_ascii=False))
        return 0
    if cmd == "check" and len(r) == 3:
        p = problems(draft_sentences(r[0]), load(r[2], []), load(r[1], []), here(r[1]))
        for x in p:
            print("[FAIL] D24:", x)
        print(f"{len(p)} sentence problem(s)" if p else "[PASS] D24: every sentence stands on a card")
        return 1 if p else 0
    if cmd == "pack" and len(r) == 4:
        packet, key = pack(load(r[1], []), load(r[0], []), here(r[0]))
        safe_json.write(r[2], packet)
        safe_json.write(r[3], key)
        print(f"{len(packet['items'])} items, {len(key['lies'])} of them lies; one fresh agent gets {r[2]} only")
        return 0
    if cmd == "merge" and len(r) == 5:
        got = merge(load(r[0], {}), load(r[1], {}), load(r[3], []), load(r[2], []), here(r[2]))
        safe_json.write(r[4], got)
        print(f"lies found {got['lies_found']} of {got['lies']}")
        for x in got["problems"]:
            print("PROBLEM:", x)
        return 1 if got["problems"] else 0
    if cmd == "spot" and len(r) == 2:
        for n, x in enumerate(spot(load(r[1], []), load(r[0], [])), 1):
            print(f"{n}. {x['sentence']}")
            for q in x["quotes"]:
                print(f"   {q['card']}: \"{q['quote']}\"\n   {q['where']} (read {q['read']})")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
