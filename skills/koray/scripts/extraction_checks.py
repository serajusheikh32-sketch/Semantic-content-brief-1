"""Lecture review rules turned into decisions a script makes (U-135, 2026-10-20): "the AI extracts, Python decides".

Where a rule needs reading (does the H1 summarise this H2?), the brief records an extraction in `extractions[<rule id>]`:
the exact spans the judgment rests on, copied from the brief. The script checks every span is really there, then applies
the rule itself (shared words, positions, counts). Where a rule is measurable from the brief alone, the script decides
with no extraction. A pairing that rests on a synonym rather than a shared word is allowed but listed as a judgment, so
the judges (judges.py, K187) see it. Every rule here stays on the review list for the part no script can judge
(PARTIAL_AUTO); a check ending in w is a warning because its measure is approximate. Thresholds are skill thresholds.
"""
import re
from report_limits import cut, whole  # noqa: E402  (full FAIL lists, 2026-11-03)

STOPW = set("what how why when where which who whom is are was were do does did can could should would will shall may might "
            "the a an of to for on in at by with from and or nor but your you yours our we us their they them there here any "
            "each it its this that these those be been being than as into about over under after before during if then so "
            "not no yes very more most less much many some such own same other only also just per vs versus".split())
QUESTION_START = re.compile(r"^(Who|What|When|Where|Why|How|Which|Is|Are|Can|Could|Do|Does|Did|Should|Will|Would|Has|Have)\b", re.I)
BOOLEAN = re.compile(r"^(Is|Are|Can|Could|Do|Does|Did|Should|Will|Would|Has|Have)\b")
CANONICAL_MAX_WORDS = 14     # L20-02 "short": skill threshold
OVERVIEW_MAX_WORDS = 150     # L64-02 an H2 with H3s is an overview: skill threshold
LINK_TERM_MAX = 5            # L42-05 "1-5 times before the link"
DEMAND_KINDS = {"query", "aio", "heading", "attribute", "intent"}
SAME = ("word", "synonym")
FAQ_RE = re.compile(r"\bFAQs?\b|frequently asked", re.I)  # same as validate_brief.FAQ_RE (K23)


def stem(w):
    """A light stem so 'climbing' meets 'climb', 'youngest' meets 'young', 'limits' meets 'limit'."""
    if w.isdigit():
        return w
    for suf, add_ in (("ies", "y"), ("ing", ""), ("est", ""), ("es", ""), ("s", "")):
        if len(w) > len(suf) + 3 and w.endswith(suf) and not w.endswith("ss"):
            return w[: -len(suf)] + add_
    return w


def cw(s):
    """Content words, stemmed; numbers count at any length ('under-10' meets 'Under 10')."""
    return {stem(w) for w in re.findall(r"[a-z0-9]+", str(s or "").lower()) if w not in STOPW and (len(w) > 2 or w.isdigit())}


def synonym_entry(entries, n, left_text, right_text, left="left_span", right="right_span"):
    """An extraction that pairs two spans by meaning: both spans copied from their texts, and a note of 10+ characters."""
    for e in entries or []:
        try:
            if int(e.get("row")) != n:
                continue
        except (TypeError, ValueError):
            continue
        if has_span(e.get(left), left_text) and has_span(e.get(right), right_text) and len(str(e.get("note") or "").strip()) >= 10:
            return e
    return None


def has_span(span, text):
    span = re.sub(r"\s+", " ", str(span or "")).strip().lower().strip("\"'")
    return bool(span) and span in re.sub(r"\s+", " ", str(text or "")).lower()


def level(r):
    m = re.match(r"\s*(H\d)", str(r.get("level") or ""))
    return m.group(1) if m else ""


# ISSUE-108: steps the reader never reads (owned-query lists, internal checks, what not to say) do not name a link term.
# ISSUE-152 (the user's decision, 2026-12-08): "Sibling variation" and "Cluster context and perspective" are notes for the writer, not page text.
NOT_SAID_RE = re.compile(r"\s*(section job|internal check|do not cover|do not state|sibling variation|cluster context and perspective)\b", re.I)


def steps_of(r):
    return [str(s) for s in r.get("steps") or []]


def step(r, label):
    return next((s for s in steps_of(r) if s.lower().startswith(label.lower())), "")


def parent_index(rows, i):
    """The nearest row above with a higher heading level."""
    lv = int(level(rows[i])[1:] or 0)
    for j in range(i - 1, -1, -1):
        lj = int(level(rows[j])[1:] or 0)
        if lj and lj < lv:
            return j
    return None


def children(rows, i):
    lv = int(level(rows[i])[1:] or 0)
    out = []
    for j in range(i + 1, len(rows)):
        lj = int(level(rows[j])[1:] or 0)
        if lj <= lv:
            break
        out.append(j)
    return out


def anchors(r):
    """[(anchor, url)] of a row's Contextual Connection."""
    return re.findall(r'Anchor:\s*["“]([^"”]+)["”]\s*(?:→|->)\s*(\S+)', str(r.get("connection") or ""))


def pairing_problems(entries, rows, rule, need_rows, left, right, left_text, right_text):
    """Shared machinery for 'X summarises Y' rules: every needed row has an entry whose two spans are in the two texts
    and share a content word (same: word) or are declared a synonym pair with a note (same: synonym)."""
    p, judgments = [], []
    got = {}
    for e in entries or []:
        try:
            got[int(e.get("row"))] = e
        except (TypeError, ValueError):
            p.append(f"{rule}: an extraction without a row number")
    for i in need_rows:
        n = i + 1
        e = got.get(n)
        if not e:
            p.append(f"row {n}: no extraction (record {{row, {left}, {right}, same}})")
            continue
        a, b = e.get(left), e.get(right)
        if not has_span(a, left_text(i)):
            p.append(f"row {n}: {left} '{a}' is not in '{left_text(i)[:60]}'")
            continue
        if not has_span(b, right_text(i)):
            p.append(f"row {n}: {right} '{b}' is not in '{right_text(i)[:60]}'")
            continue
        same = str(e.get("same") or "").lower()
        if same not in SAME:
            p.append(f"row {n}: same must be 'word' or 'synonym'")
        elif same == "word" and not (cw(a) & cw(b)):
            p.append(f"row {n}: '{a}' and '{b}' share no word — say same: synonym with a note, or change the heading")
        elif same == "synonym":
            if len(str(e.get("note") or "").strip()) < 10:
                p.append(f"row {n}: a synonym pair needs a note saying why '{a}' covers '{b}'")
            else:
                judgments.append({"rule": rule, "row": n, "left": a, "right": b, "note": e.get("note")})
    return p, judgments


SET_H2_RE = re.compile(r"^(what|which) (are|were)\b|\b(types|kinds|causes|benefits|signs|symptoms|steps|stages|parts|categories|"
                       r"risks|ways|reasons|options)\b", re.I)


def run(data, rows, ledger, add):
    """Adds K167-K186 to the results and returns the synonym judgments for the judges."""
    page = data.get("page") or {}
    ex = data.get("extractions") or {}
    head = [str(r.get("vector") or "") for r in rows]
    lv = [level(r) for r in rows]
    zone = [str(r.get("zone") or "") for r in rows]
    ent = cw(page.get("central_entity") or "") | cw(page.get("entity_short") or "")
    judgments = []
    if not rows:
        return judgments

    # K167 L19-03: the H1 is a unified summary of all H2s — every H2 names a span of the H1
    h2 = [i for i, l in enumerate(lv) if l == "H2"]
    p, j = pairing_problems(ex.get("L19-03"), rows, "L19-03", h2, "h1_span", "h2_span", lambda i: head[0], lambda i: head[i])
    judgments += j
    add("K167", not p, "; ".join(cut(p, 10)) or f"the H1 covers all {len(h2)} H2s ({len(j)} through a synonym)")

    # K168 L49-04: each subheading summarises its parent — every H3/H4 shares a span with its parent heading
    subs = [i for i, l in enumerate(lv) if l in ("H3", "H4", "H5") and parent_index(rows, i) is not None]
    # ISSUE-68: K20 forces supplementary H3s under the border H2, so after the border the H1 counts as a parent too
    to_h1 = {i for i in subs if zone[parent_index(rows, i)] == "BORDER"}
    p, j = pairing_problems(ex.get("L49-04"), rows, "L49-04", subs, "parent_span", "child_span",
                            lambda i: head[parent_index(rows, i)] + (" | " + head[0] if i in to_h1 else ""), lambda i: head[i])
    for x in j:
        if x["row"] - 1 in to_h1 and not has_span(x["left"], head[parent_index(rows, x["row"] - 1)]):
            x["note"] = "parent is the H1 (supplementary heading after the border, K20): " + str(x.get("note") or "")
    judgments += j
    add("K168", not p, "; ".join(cut(p, 10)) or f"all {len(subs)} subheadings tie to their parent ({len(j)} through a synonym)")

    # K169 L17-03, L76-04: each heading hints at the next — the bridge step names a word of the next heading, or an
    # extraction pairs a bridge span with a next-heading span by meaning (a judgment the judges see)
    p, nsyn = [], 0
    for i in range(1, len(rows) - 1):
        br = step(rows[i], "Contextual bridge")
        if not br:
            continue
        nxt = cw(head[i + 1]) - ent
        par = parent_index(rows, i)
        # ISSUE-68: sibling FAQ answers carry no bridge (Step 5.10); the FAQs H3 naming the next question ties them
        if lv[i] == lv[i + 1] == "H4" and par is not None and par == parent_index(rows, i + 1) and FAQ_RE.search(head[par]) \
                and cw(head[par]) & nxt:
            continue
        if nxt and not (cw(br) & nxt):
            e = synonym_entry(ex.get("L17-03"), i + 1, br, head[i + 1], "bridge_span", "next_span")
            if e:
                nsyn += 1
                judgments.append({"rule": "L17-03", "row": i + 1, "left": e["bridge_span"], "right": e["next_span"], "note": e["note"]})
            else:
                p.append(f"row {i + 1}: the bridge names no word of the next heading '{head[i + 1][:50]}' (reword it, or record "
                         f"extractions L17-03 {{row, bridge_span, next_span, note}})")
    # ISSUE-93 (L76-04 as approved 2026-12-03): a hint fits about half of Koray's sections and is never forced, so a warning
    add("K169", not p, "; ".join(cut(p, 10)) or f"every bridge names the next heading ({nsyn} by meaning, for the judges)",
        severity="warn")

    # K170w L49-01: explicit secondary questions get low weight (H3/H4, short or boolean)
    p = [f"row {i + 1}" for i, r in enumerate(rows) if lv[i] == "H2" and zone[i] == "MC"
         and step(r, "Question type").upper().startswith("QUESTION TYPE: EXPLICIT") and not str(r.get("explicit_h2_reason") or "").strip()]
    add("K170w", not p, ("explicit questions as main-content H2s (move to H3/H4, or record explicit_h2_reason): " + ", ".join(p)) if p
        else "explicit questions sit low", severity="warn")

    # K171 L45-03, L46-04, L21-05: a definition (definitional question or sentence) comes before an incremental list
    items = [i for i, r in enumerate(rows) if r.get("list_item")]
    p, seen = [], set()
    for i in items:
        par = parent_index(rows, i)
        if par is None or par in seen:
            continue
        seen.add(par)
        r = rows[par]
        txt = " ".join([head[par], step(r, "Answer plan"), step(r, "First sentence")]).lower()
        if not (re.match(r"(?i)\s*what (is|are)\b", head[par]) or "defin" in txt):
            p.append(f"row {par + 1}: its list items follow no definition (definitional question, or a definition in the answer plan)")
    if items:
        add("K171", not p, "; ".join(p) or "every incremental list follows a definition")

    # K172 L58-01: noun-first headings for list items
    p = [f"row {i + 1}" for i in items if QUESTION_START.match(head[i].strip())]
    if items:
        add("K172", not p, ("list-item headings that start with a question word (noun first): " + ", ".join(p)) if p else
            "list-item headings start with their noun")

    # K173 L54-03: broad H3 -> specific H4: the H4 repeats a word of its H3
    p = []
    for i, l in enumerate(lv):
        if l == "H4":
            par = parent_index(rows, i)
            if par is not None and lv[par] == "H3" and not ((cw(head[i]) & cw(head[par])) - ent):
                p.append(f"row {i + 1}")
    if "H4" in lv:
        add("K173", not p, ("H4s that repeat no word of their H3 (broad -> specific): " + ", ".join(p)) if p else
            "every H4 narrows its H3")

    # K174 L63-02: the triple that answers a row is in its heading or first sentence (subject word + object word)
    if ledger:
        by_row = {}
        for s in ledger.get("sources") or []:
            if s.get("kind") != "eav":
                continue
            for it in s.get("items") or []:
                pl = str(it.get("placed_in") or "")
                obj = (it.get("meta") or {}).get("Object") or (it.get("raw") or {}).get("Object")
                if pl.isdigit() and obj:
                    by_row.setdefault(int(pl), []).append((it.get("item"), obj))
        p = []
        none_ok = {}
        for e in ex.get("L63-02") or []:
            try:
                if str(e.get("answering") or "").lower() == "none" and len(str(e.get("reason") or "").strip()) >= 15:
                    none_ok[int(e.get("row"))] = e
            except (TypeError, ValueError):
                pass
        for n, trs in sorted(by_row.items()):
            if not 1 <= n <= len(rows):
                continue
            r = rows[n - 1]
            txt = head[n - 1] + " " + step(r, "First sentence")
            words = cw(txt)
            if not any((cw(s) & words) and (cw(o) & words) for s, o in trs):
                if n in none_ok:
                    judgments.append({"rule": "L63-02", "row": n, "left": "no placed triple answers the heading",
                                      "right": head[n - 1], "note": none_ok[n]["reason"]})
                    continue
                p.append(f"row {n}: none of its {len(trs)} triples has subject and object words in the heading or first sentence "
                         f"(word the answering triple there, or record extractions L63-02 {{row, answering: none, reason}})")
        if by_row:
            add("K174", not p, "; ".join(cut(p, 10)) or f"{len(by_row)} rows state an answering triple in heading or first sentence")

    # K175 L35-03: commercial and transactional headings are predicate + noun statements
    com = [i for i, r in enumerate(rows) if str(r.get("section") or "") in ("Commercial", "Transactional") and lv[i] in ("H2", "H3")]
    if com:
        p, got = [], {}
        for e in ex.get("L35-03") or []:
            try:
                got[int(e.get("row"))] = e
            except (TypeError, ValueError):
                pass
        for i in com:
            e = got.get(i + 1) or {}
            if head[i].strip().endswith("?"):
                p.append(f"row {i + 1}: a {rows[i].get('section')} heading is a question, not predicate + noun")
            elif not (has_span(e.get("predicate"), head[i]) and has_span(e.get("noun"), head[i])):
                p.append(f"row {i + 1}: record extractions L35-03 {{row, predicate, noun}} copied from the heading")
        add("K175", not p, "; ".join(cut(p, 10)) or f"{len(com)} commercial/transactional headings are predicate + noun")

    # K176w L20-02: canonical questions are short, one question each
    p = [f"row {i + 1}" for i, h in enumerate(head) if h.strip().endswith("?") and (len(h.split()) > CANONICAL_MAX_WORDS or h.count("?") > 1)]
    add("K176w", not p, (f"question headings over {CANONICAL_MAX_WORDS} words or with two questions: " + ", ".join(p)) if p else
        "question headings are short and single", severity="warn")

    links = [(i, a, u) for i, r in enumerate(rows) for a, u in anchors(r)]
    # K177 L18-02: the heading above a link carries a word of the link's anchor
    def carries(i, a):
        shared, key = cw(head[i]) & cw(a), cw(a) - ent
        return bool(shared & key) if key else bool(shared)  # an anchor that is only the entity name needs the entity word
    p = [f"row {i + 1} ('{a}')" for i, a, u in links if not carries(i, a)]
    if links:
        add("K177", not p, ("headings that carry no word of the link below them: " + ", ".join(p)) if p else
            "every linked heading carries a word of its anchor")

    # K178 L38-07: human test — the anchor shares a word with the target URL
    p = [f"row {i + 1} ('{a}' -> {u})" for i, a, u in links if not (cw(a) & cw(u.replace("-", " ").replace("/", " ")))]
    if links:
        add("K178", not p, ("anchors that share no word with their URL (a reader cannot guess the target): " + ", ".join(p)) if p else
            "every anchor shares a word with its URL")

    # K179 L42-05: the link term is named 1-5 times in the rows before the link
    p = []
    # the link term is the anchor's own words: the entity and the page's main-keyword words are on every row of the page
    main_kw = cw(page.get("main_keyword") or "")
    for i, a, u in links:
        term = (cw(a) - ent - main_kw) or (cw(a) - ent)
        if not term:
            continue
        hits = sum(1 for k in range(i) if term & cw(head[k] + " " + " ".join(x for x in steps_of(rows[k]) if not NOT_SAID_RE.match(x))))
        if hits == 0:
            p.append(f"row {i + 1}: '{a}' — its words ({', '.join(sorted(term))}) appear in no earlier row")
        elif hits > LINK_TERM_MAX and i > 0:
            p.append(f"row {i + 1}: '{a}' — named in {hits} earlier rows (at most {LINK_TERM_MAX})")
    if links:
        add("K179", not p, "; ".join(cut(p, 10)) or "every link term is introduced before its link")

    # K180 L48-03, L41-04: link terms are introduced in the intro (the H1 row's steps)
    intro = cw(head[0] + " " + " ".join(steps_of(rows[0])))
    p = [f"'{a}'" for i, a, u in links if i > 0 and (cw(a) - ent) and not ((cw(a) - ent) & intro)]
    if links:
        add("K180", not p, ("link terms the intro plan never names: " + ", ".join(p)) if p else "the intro names every link term")

    # K181 L60-02 (as approved 2026-12-03, ISSUE-93): an H2 that asks for a set its H3s explain may answer with a short list;
    # no other H2 with H3s plans a list that only previews them. Koray's water articles: 69 of 73 H2s with H3s have no list,
    # and only 4 of 13 set questions answer with one.
    overview = [i for i in h2 if zone[i] != "BORDER" and any(lv[j] == "H3" for j in children(rows, i))]  # the border's H3s are SC
    p = []
    for i in overview:
        fmt = (step(rows[i], "Format") + " " + step(rows[i], "Answer plan") + " " +
               str((rows[i].get("visual") or {}).get("component") or "")).lower()
        if not SET_H2_RE.search(head[i]) and re.search(r"\bsummary list\b", fmt):
            p.append(f"row {i + 1} plans a summary list that previews its H3s")
    add("K181", not p, "; ".join(p) if p else "no list only previews the H3s")

    # K182 L43-03: a list or table is introduced by a complete sentence
    p = []
    for i, r in enumerate(rows):
        fmt = (step(r, "Format") + " " + str((r.get("visual") or {}).get("component") or "")).lower()
        if re.search(r"\b(list|table|bullets?)\b", fmt):
            plan = (step(r, "Answer plan") + " " + step(r, "First sentence") + " " + step(r, "Format")).lower()
            if not re.search(r"\bsentence\b", plan):
                p.append(f"row {i + 1}")
    add("K182", not p, ("lists or tables with no introducing sentence in the plan: " + ", ".join(p)) if p else
        "every list and table is introduced by a sentence")

    # K183w L37-04: boolean condition questions sit at the bottom of the supplementary content
    sc = [i for i, z in enumerate(zone) if z == "SC" and not rows[i].get("outro")]
    first_bool = next((k for k, i in enumerate(sc) if BOOLEAN.match(head[i].strip())), None)
    p = [f"row {sc[k] + 1}" for k in range(first_bool + 1, len(sc)) if not BOOLEAN.match(head[sc[k]].strip())] if first_bool is not None else []
    add("K183w", not p, ("non-boolean SC questions below a boolean one (booleans and antonyms go to the bottom): " + ", ".join(p)) if p
        else "SC booleans sit at the bottom", severity="warn")

    # K184 L27-02: a contextual layer becomes an H3 only with demand — at least one demand item is placed in the H3
    if ledger:
        demand = {}
        for s in ledger.get("sources") or []:
            if s.get("kind") in DEMAND_KINDS:
                for it in s.get("items") or []:
                    pl = str(it.get("placed_in") or "")
                    if pl.isdigit():
                        demand[int(pl)] = demand.get(int(pl), 0) + 1
        p = [f"row {i + 1}" for i, l in enumerate(lv) if l == "H3" and zone[i] == "MC" and not demand.get(i + 1)
             and not str(rows[i].get("demand_reason") or "").strip()]
        add("K184", not p, ("main-content H3s with no query, AI Overview, competitor heading, attribute or intent placed in them "
                            "(make them a preceding question, or record demand_reason): " + ", ".join(p)) if p else
            "every main-content H3 has demand placed in it")

    # K186w L64-02: an overview (an H2 with H3s) stays short and summative
    p = []
    for i in overview:
        try:
            wl = whole(rows[i].get("word_limit"))
        except (TypeError, ValueError):
            wl = 0
        if wl > OVERVIEW_MAX_WORDS and not str(rows[i].get("word_limit_reason") or "").strip():
            p.append(f"row {i + 1} ({wl} words)")
    add("K186w", not p, (f"overview H2s over {OVERVIEW_MAX_WORDS} words: " + ", ".join(p)) if p else "overview H2s stay short",
        severity="warn")

    # K185 L09-02: one macro context from node to title to headings — the H1 and the title tag share the entity
    ref = data.get("reference")
    title = ""
    if isinstance(ref, list):
        title = next((str(x[1]) for x in ref if isinstance(x, (list, tuple)) and len(x) > 1 and str(x[0]).upper() == "TITLE TAG"), "")
    elif isinstance(ref, dict):
        title = str(ref.get("TITLE TAG") or "")
    if title and ent:
        ok = bool(cw(title) & ent) and bool(cw(head[0]) & ent)
        add("K185", ok, "the title tag and the H1 keep the Central Entity" if ok else
            "the title tag or the H1 drops the Central Entity (one macro context, node -> title -> headings)")
    return judgments


IDS = {"K167", "K168", "K169", "K170w", "K171", "K172", "K173", "K174", "K175", "K176w", "K177", "K178", "K179", "K180",
       "K181", "K182", "K183w", "K184", "K185", "K186w"}
RULES = {"K167": ["L19-03"], "K168": ["L49-04"], "K169": ["L17-03", "L76-04"], "K170w": ["L49-01"],
         "K171": ["L45-03", "L46-04", "L21-05"], "K172": ["L58-01"], "K173": ["L54-03"], "K174": ["L63-02"], "K175": ["L35-03"],
         "K176w": ["L20-02"], "K177": ["L18-02"], "K178": ["L38-07"], "K179": ["L42-05"], "K180": ["L48-03", "L41-04"],
         "K181": ["L60-02"], "K182": ["L43-03"], "K183w": ["L37-04"], "K184": ["L27-02"], "K185": ["L09-02"], "K186w": ["L64-02"]}
