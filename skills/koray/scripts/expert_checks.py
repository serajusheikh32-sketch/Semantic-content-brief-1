"""Expert-layer rules turned into script checks (U-138 to U-197, 2026-10-27; U-197 added 2026-10-28; U-198 to U-204 2026-10-29).

The expert rules (Slawski, Barnard, Petrovic, King) sit under Koray (U-138). Each check below decides the measurable part
of one rule from what the brief, the map or the audit manifest records; the rule stays on the review list for the part
no script can judge (PARTIAL_AUTO), so a check never replaces the reading. A check ending in w is a warning because its
measure is approximate. Numbers marked "skill threshold" are the skill's, not the experts'.

Brief: K188-K229w (brief_checks; K223-K229w in citation_plan_checks). Map: A35-A50 (map_checks). Audit gate: G01-G11
(audit_checks). The draft-side checks of the citation plan (D01-D12) live in draft_check.py.
What a brief records for these checks lives in `expert` (koray-brief/references/brief.md, "Expert block"); the map records its part
in `setup` and on the nodes (koray-map/references/map.md, "Expert-layer setup"); the audit in its manifest (koray-audit/references/audit.md).
"""
import math
from report_limits import cut, more_at, whole  # noqa: E402  (full FAIL lists, 2026-11-03)
import os
import re

STOPW = set("what how why when where which who is are was were do does did can could should would will the a an of to for on "
            "in at by with from and or your you our we their they there any each it its this that these those be been than as "
            "into about after before during if then so not no very more most less much many some such own same other only also "
            "just per vs versus".split())
IMPLICIT_SLOTS = ("time frame", "audience", "level", "budget", "goal", "place", "format")
NEED_STATES = ("research", "compare", "decide", "use")
FORMATS = ("paragraph", "list", "table", "video", "tool", "download")
LENSES = ("alignment", "substance", "architecture", "style", "framing", "proof")
GROUNDING = ("likely", "memory")
LANES = ("fast", "slow")
FACTORS = ("technical access", "content relevance", "entity clarity", "credibility", "deliverability")
TEST_STATUS = ("untested", "likely", "proven")
FACT_STATUS = ("correct", "wrong", "missing", "stale", "misattributed")
PARTIES = ("first", "second", "third")
LEXICAL = ("hypernym", "hyponyms", "meronyms", "synonyms", "siblings")
LOCATIONS = ("provider", "content", "serving")
BRAND_QUESTIONS = {"what is": r"\bwhat is\b", "pricing": r"\b(pric|cost|fee|rate)", "reviews": r"\breview",
                   "alternatives": r"\b(alternative|vs\b|versus|compare)", "legit": r"\b(legit|scam|trust|safe|real)\b",
                   "book or contact": r"\b(book|contact|reach|call|order|buy|sign up)"}
BRAND_PAGES = {"about": r"\babout\b", "contact": r"\bcontact\b", "reviews": r"\b(review|testimonial)"}
SITE_TASK_RULES = ("U-150", "U-160", "U-165", "U-167", "U-169", "U-172", "U-174", "U-183", "U-190", "U-194")
FRONT_WORDS = 500          # U-145 "the first ~150-500 words": skill threshold, the upper end
LONG_PAGE_WORDS = 1500     # U-171 "long pages": skill threshold
TERMS_MAX = 10             # U-158 related terms per row when no competitor count is recorded: skill threshold (warning)
SUMMARY_WORDS = (20, 50)   # U-164
META_MAX = 165             # U-146 "about 160 characters"
COLLAPSED_SHARE = 0.3      # U-149 "a small share of the page": skill threshold
RANGE_Z = 98               # U-194: half-width of a 95% range at p = 50% is about 98/sqrt(runs) points (10 runs ±31)
PROVEN_TRIALS, PROVEN_AGREE = 6, 0.7   # U-190
REASON_MIN = 15
ADVICE_RE = re.compile(r"^(How (to|should|can|do) |Should |What should |Best (way|time)|Tips?\b|What to (do|pack|bring|eat|wear))", re.I)
COMPARE_RE = re.compile(r"\b(vs\.?|versus|compared?|comparison|difference|better|or)\b", re.I)
BEST_RE = re.compile(r"\b(best|top \d+|vs\.?|versus|alternatives?|compared?|comparison)\b", re.I)
TOOL_RE = re.compile(r"\b(cost|price|prices|pricing|fee|fees|budget|how much|compare|vs|calculat\w*|plan|planner)\b", re.I)
CRED_RE = re.compile(r"\b(licen[cs]ed?|licen[cs]e|member(ship)?|partner(ship)?|accredit\w*|certif\w*|registered|registration|award\w*|"
                     r"approved by|affiliated)\b", re.I)
COLLAPSED_RE = re.compile(r"\b(accordion|tabs?|toggle|collaps\w*|read more|expand\w*|hidden)\b", re.I)
YEAR_RE = re.compile(r"\b(19|20)\d{2}\b")
MONTH_YEAR_RE = re.compile(r"\bas of (jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.? (19|20)\d{2}\b", re.I)
DATE_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
ENGINE_RE = re.compile(r"\b(chatgpt|perplexity|gemini|ai mode|copilot|claude|deep research|ai overview|aio)\b", re.I)
AI_AREA_RE = re.compile(r"\b(ai|aio|llm|chatgpt|perplexity|gemini|copilot|citation|cited|mention|brand serp|corroborat\w*|"
                        r"knowledge panel|entity)\b", re.I)
FANOUT_NAME_RE = re.compile(r"\b(fan-?out|synthetic|qforia|generated quer)", re.I)
# ISSUE-58: the label may follow the ledger's component name ('AI Overview: Fan-out queries - synthetic (Qforia, 2026-11-29)')
FANOUT_OK_RE = re.compile(r"\b(fan-out \([^,()]+, \d{4}-\d{2}-\d{2}\)|synthetic \([^,()]+, \d{4}-\d{2}-\d{2}\))", re.I)
AI_ANSWER_RE = re.compile(r"^ai answer\b", re.I)
AI_ANSWER_OK_RE = re.compile(r"^AI answer \((ChatGPT|Perplexity|Gemini|Copilot|Claude|AI Mode)[^,()]*, \d{4}-\d{2}-\d{2}\)$")
AI_ANSWER_ENGINES = ("ChatGPT", "Perplexity", "Gemini")   # U-197: the three engines asked for
# 2026-10-29 (U-198 to U-206): the citation plan of the user's AI Citation Strategy PDF and the vaccination test
WITHHELD_ACTIONS = ("replace", "ask owner", "drop")
WITHHELD_RE = re.compile(r"\bdo not state\b|\[VERIFY\]", re.I)
RULE_HEAD_RE = re.compile(r"\b(required|requirements?|mandatory|permits?|rules?|laws?|legal|visas?|licen[cs]e[ds]?|regulations?|"
                          r"certificates?|vaccin\w*|entry)\b", re.I)
DATED_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b|\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.? (19|20)\d{2}\b|"
                      r"\blast checked\b", re.I)
SHORT_ANSWER_WORDS = 40      # U-203 "short answer up to 40 words": skill threshold from the 2026-10-28 engine test
NUMERIC_Q_RE = re.compile(r"\b(cost|price|prices|fee|fees|budget|how much|how many|how long|how far|how high|age|altitude|"
                          r"height|elevation|distance|time|days?|weeks?|hours?|rate|percent|limit)\b", re.I)
STALE_DAYS = 90              # U-201: a pattern not re-checked for three months is stale (a suggestion until re-checked)
PATTERN_STATUS = ("observed", "confirmed", "engine-specific", "contradicted", "stale")
STYLE_ANCHORS = (2, 3)       # U-204: two or three passages that show the voice


def cw(s):
    return [w for w in re.findall(r"[a-z0-9]+", str(s or "").lower()) if w not in STOPW and (len(w) > 2 or w.isdigit())]


def steps_of(r):
    return [str(s) for s in r.get("steps") or []]


def step(r, label):
    return next((s for s in steps_of(r) if s.lower().startswith(label.lower())), "")


def level(r):
    m = re.match(r"\s*(H\d)", str(r.get("level") or ""))
    return m.group(1) if m else ""


def reason_ok(s, n=REASON_MIN):
    return len(str(s or "").strip()) >= n


def row_ref(to, nrows):
    """'row 4' / 'row 4, column Price' → 4 when the row exists, else None."""
    m = re.match(r"\s*rows?\s+(\d+)\b", str(to or ""), re.I)
    return int(m.group(1)) if m and 1 <= int(m.group(1)) <= nrows else None


def _flat(s):
    return " ".join(str(s).lower().replace("\u201c", '"').replace("\u201d", '"').split())


def pattern_line(value, rows):
    """The writer-cell line that holds the quote of 'row 4: "5+ words"', else None. The row must have words to write:
    a row number alone, or a 0-word heading row, never puts a pattern in front of the writer."""
    from validate_brief import writer_cell  # late: validate_brief imports this module
    i = row_ref(value, len(rows))
    m = re.match(r'\s*rows?\s+\d+\s*:\s*["\u201c](.+)["\u201d]\s*$', str(value or ""), re.I | re.S)
    if not i or not m or len(m.group(1).split()) < 5 or str(rows[i - 1].get("word_limit")).strip() == "0":
        return None
    cell = writer_cell(rows[i - 1]) or "\n".join(steps_of(rows[i - 1]))
    return next((ln for ln in cell.split("\n") if _flat(m.group(1)) in _flat(ln)), None)


def placement_problem(to, nrows, fact_ids=()):
    """A slot or follow-up goes to a row, a fact, its owner page, a link, or is dropped with a reason."""
    t = str(to or "").strip()
    if row_ref(t, nrows):
        return None
    if re.match(r"(?i)^(owner|link)\s*:?\s*(/\S*|https?://\S+)", t):
        return None
    m = re.match(r"(?i)^fact\s+(\S+)", t)
    if m and (not fact_ids or m.group(1) in fact_ids):
        return None
    if re.match(r"(?i)^drop\s*:", t) and reason_ok(t.split(":", 1)[1]):
        return None
    if re.match(r"(?i)^none\s*[—-]", t) and reason_ok(t):
        return None
    return f"'{t[:40]}' is not 'row N', 'fact <id>', 'owner: /url/', 'link: /url/' or 'Drop: <reason>'"


def ledger_items(ledger):
    for s in (ledger or {}).get("sources") or []:
        for it in s.get("items") or []:
            yield s, it


def fanout_problems(ledger, nrows=None, real_rows=()):
    """U-161: fan-out sources are labelled by who made them; synthetic queries never carry a row or a node alone.
    An AI Overview sentence in a row, or a row kept from the live page (real_rows), is real evidence (ISSUE-111)."""
    p, by_row = [], {str(r): [False] for r in real_rows}
    for s in (ledger or {}).get("sources") or []:
        name = str(s.get("name") or "")
        if FANOUT_NAME_RE.search(name) and not FANOUT_OK_RE.search(name):
            p.append(f"source '{name[:50]}' must be named 'fan-out (<engine>, <YYYY-MM-DD>)' or 'synthetic (<tool>, <YYYY-MM-DD>)'")
    for s, it in ledger_items(ledger):
        where = str(it.get("placed_in") or "").strip()
        if s.get("kind") == "query" and where and not where.upper().startswith(("DROP", "OTHER", "BORDER", "SETUP", "H3:")):
            synth = bool(re.search(r"\bsynthetic \(", str(s.get("name") or ""), re.I))
            by_row.setdefault(where, []).append(synth)
        elif s.get("kind") == "aio" and where and not where.upper().startswith(("DROP", "OTHER", "BORDER", "SETUP", "H3:")):
            by_row.setdefault(where, []).append(False)
    alone = sorted(w for w, xs in by_row.items() if xs and all(xs))
    if alone:
        p.append(f"placed only from synthetic queries (real queries come first, L15, U-13): {', '.join(cut(alone, 10))}")
    return p


def why_rank_problems(wr, ledger, pairs):
    """U-176 (per-engine notes when AI engine results exist) and U-177 (pairwise rationales). Returns (k176, k177) lists."""
    wr = wr or []
    comps = sorted({str(x.get("competitor")) for x in wr if x.get("competitor")})
    engines = any(s.get("kind") == "aio" or ENGINE_RE.search(str(s.get("name") or "")) for s in (ledger or {}).get("sources") or [])
    p176 = []
    if engines and wr:
        for c in comps:
            rows = [x for x in wr if str(x.get("competitor")) == c]
            eng = next((x.get("engines") for x in rows if isinstance(x.get("engines"), dict) and x.get("engines")), None)
            if not eng:
                p176.append(f"{c}: no per-engine record {{engines: {{<engine>: {{retrieved, cited}}}}}} although AI engine results are in the ledger")
                continue
            for e, v in eng.items():
                if not isinstance(v, dict) or not {"retrieved", "cited"} <= set(v):
                    p176.append(f"{c}: engine '{e}' needs retrieved and cited")
    p177 = []
    if len(comps) >= 2:
        if not pairs:
            p177.append(f"{len(comps)} competitors but no why_rank_pairs [{{above, below, because, evidence}}] — compare them in pairs")
        for i, x in enumerate(pairs or [], 1):
            if not (x.get("above") and x.get("below") and x.get("above") != x.get("below")):
                p177.append(f"pair {i}: above and below must name two different competitors")
            if len(cw(x.get("because"))) < 4 or not reason_ok(x.get("evidence"), 6):
                p177.append(f"pair {i}: 'because' (4+ content words) and 'evidence' are required")
    return p176, p177


def tfidf_nearest(queries, docs):
    """{query: nearest doc key} by TF-IDF cosine on content words (U-175: a measure that flags, never one that decides)."""
    toks = {k: cw(v) for k, v in docs.items()}
    n = max(1, len(toks))
    df = {}
    for ws in toks.values():
        for w in set(ws):
            df[w] = df.get(w, 0) + 1
    idf = {w: math.log((n + 1) / (c + 1)) + 1 for w, c in df.items()}

    def vec(ws):
        v = {}
        for w in ws:
            v[w] = v.get(w, 0) + idf.get(w, math.log(n + 1) + 1)
        return v

    def cos(a, b):
        num = sum(a[w] * b.get(w, 0) for w in a)
        den = math.sqrt(sum(x * x for x in a.values())) * math.sqrt(sum(x * x for x in b.values()))
        return num / den if den else 0.0

    dv = {k: vec(ws) for k, ws in toks.items()}
    out = {}
    for q in queries:
        qv = vec(cw(q))
        best = max(dv, key=lambda k: cos(qv, dv[k]), default=None)
        out[q] = (best, round(cos(qv, dv[best]), 3) if best else 0.0)
    return out


def _path(u):
    u = re.sub(r"^https?://[^/]+", "", str(u or "").strip().lower()).split("#")[0].split("?")[0]
    return ("/" + u.lstrip("/")).rstrip("/") + "/"


def ownership_pairs(own):
    """The map's ownership as [(topic, owner)], from the list form ({attribute, owner}) or the dict form ({topic: url})."""
    if isinstance(own, dict):
        return [(str(k), str(v)) for k, v in own.items()]
    return [(str(x.get("attribute") or x.get("topic") or ""), str(x.get("owner") or "")) for x in own or [] if isinstance(x, dict)]


# --------------------------------------------------------------------------------------------------------------- brief
def brief_checks(data, rows, ledger, add, ownership=None):
    page = data.get("page") or {}
    ex = data.get("expert") or {}
    n = len(rows)
    head = [str(r.get("vector") or "") for r in rows]
    lv = [level(r) for r in rows]
    zone = [str(r.get("zone") or "") for r in rows]
    fact_ids = {str(f.get("id")) for f in data.get("facts") or [] if f.get("id")}
    ptype = str(page.get("page_type") or "")
    commercial = ptype.lower().startswith("commercial")
    ymyl = bool(page.get("ymyl"))
    h1 = head[0] if rows else ""
    comparison_page = bool(BEST_RE.search(h1)) or bool(page.get("comparison"))
    update = str(data.get("mode") or "").lower() == "update"
    kw = str(page.get("main_keyword") or "")
    brand = str(page.get("brand") or "").strip()

    # K188 U-139: explicit and implicit slots of the main query, each placed
    slots = ex.get("slots") or []
    p = []
    if not slots:
        p.append("expert.slots missing — list the main query's explicit slots and the implicit ones "
                 f"({', '.join(IMPLICIT_SLOTS)}), each to a row, fact, owner page or Drop")
    else:
        exp_words = {w for s in slots if str(s.get("kind")) == "explicit" for w in cw(s.get("slot"))}
        miss = [w for w in cw(kw) if w not in exp_words]
        if miss:
            p.append(f"main-keyword words with no explicit slot: {', '.join(miss)}")
        types = {str(s.get("type") or "").lower() for s in slots if str(s.get("kind")) == "implicit"}
        lack = [t for t in IMPLICIT_SLOTS if t not in types]
        if lack:
            p.append(f"implicit slots not considered: {', '.join(lack)}")
        for s in slots:
            e = placement_problem(s.get("to"), n, fact_ids)
            if e:
                p.append(f"slot '{str(s.get('slot'))[:30]}': {e}")
    add("K188", not p, "; ".join(cut(p, 8)) or f"{len(slots)} slots of the main query, each placed")

    # K189 U-140: the format a router expects for each placed sub-query, offered by the row or a reason
    p, tool_rows = [], set()
    placed = {}
    for s, it in ledger_items(ledger):
        w = row_ref("row " + str(it.get("placed_in") or ""), n) if s.get("kind") == "query" else None
        if w:
            placed.setdefault(w, []).append(str(it.get("item") or ""))
    for i, qs in sorted(placed.items()):
        r = rows[i - 1]
        qf = r.get("query_format") or {}
        if not qf:
            p.append(f"row {i}: {len(qs)} placed queries but no query_format {{format, offered}}")
            continue
        fm = str(qf.get("format") or "").lower()
        if fm not in FORMATS:
            p.append(f"row {i}: query_format.format must be one of {', '.join(FORMATS)}")
        comp = str((r.get("visual") or {}).get("component") or "").lower()
        if fm in ("table", "list") and comp != fm and not reason_ok(str(qf.get("offered") or "").replace("yes", ""), 10):
            p.append(f"row {i}: the queries expect a {fm}, the row's component is '{comp or 'none'}' — offer it or say why not")
        if any(TOOL_RE.search(q) for q in qs):
            tool_rows.add(i)
    for i in sorted(tool_rows):
        txt = " ".join(steps_of(rows[i - 1]))
        if not (YEAR_RE.search(txt) or MONTH_YEAR_RE.search(txt) or re.search(r"\bfact\s+\S+|\blast_checked\b|\bdated\b", txt, re.I)):
            p.append(f"row {i}: a tool-shaped query (cost, compare, plan) needs clean dated values in the steps")
    add("K189", not p, "; ".join(cut(p, 8)) or f"{len(placed)} rows with placed queries name the format they expect")

    # K190 U-141: advice rows carry a scope sentence; on a YMYL page it is dated
    adv = [i for i, h in enumerate(head, 1) if ADVICE_RE.search(h.strip())]
    p = []
    for i in adv:
        sc = step(rows[i - 1], "Scope:")
        if not re.search(r"\b(assum\w*|if|for|when|unless|only)\b", sc, re.I):
            p.append(f"row {i}: advice without a 'Scope:' step giving its precondition")
        elif ymyl and not MONTH_YEAR_RE.search(sc):
            p.append(f"row {i}: YMYL advice scope needs 'as of <Month YYYY>'")
    if adv:
        add("K190", not p, "; ".join(cut(p, 8)) or f"{len(adv)} advice rows state their scope")

    # K191 U-142: money, comparison or YMYL page has a limits row from owner-confirmed limits
    if commercial or ymyl or comparison_page:
        lim = [i for i, r in enumerate(rows, 1) if step(r, "Limits:")]
        ok = bool(lim) and any(re.search(r"\b(owner|confirmed|our data|fact\s+\S+)", step(rows[i - 1], "Limits:"), re.I) for i in lim)
        add("K191", ok, f"limits in row {lim[0]}" if ok else
            "no row with a 'Limits:' step (who should not buy or follow it, edge cases, when it does not apply), from owner-confirmed limits")

    # K192 U-143: comparison rows state the trade-off; persona rows open with the condition
    p, cnt = [], 0
    for i, r in enumerate(rows, 1):
        if i > 1 and lv[i - 1] in ("H2", "H3") and COMPARE_RE.search(head[i - 1]) and \
                str((r.get("visual") or {}).get("component") or "").lower() == "table":
            cnt += 1
            t = step(r, "Trade-off:")
            if not (re.search(r"\bsuits?\b|\bbetter for\b|\bfits?\b", t, re.I) and re.search(r"\bbecause\b", t, re.I)):
                p.append(f"row {i}: comparison table without a 'Trade-off:' step ('X suits A, Y suits B, because …')")
        if r.get("persona"):
            cnt += 1
            if not re.match(r"(?i)\s*condition:\s*if\b", step(r, "Condition:")):
                p.append(f"row {i}: persona row needs a 'Condition: If you are … and need …' step")
    if cnt:
        add("K192", not p, "; ".join(cut(p, 8)) or f"{cnt} comparison or persona rows carry the trade-off or condition")

    # K193 U-145: main answer within the first ~500 words, one decisive sentence per MC H2
    p = []
    mi = next((i for i, r in enumerate(rows) if r.get("main_answer")), None)
    if mi is None:
        mi = next((i for i, r in enumerate(rows) if re.search(r"\bmain answer\b", step(r, "Section job:"), re.I)), None)
    if mi is None:
        p.append("mark the main answer row (main_answer: true, or 'main answer' in its Section job)")
    else:
        before = sum(whole(r.get("word_limit")) for r in rows[:mi])
        if before > FRONT_WORDS:
            p.append(f"the main answer (row {mi + 1}) starts after ~{before} planned words (front-load within {FRONT_WORDS})")
    for i, r in enumerate(rows, 1):
        if lv[i - 1] == "H2" and zone[i - 1] == "MC":
            d = step(r, "Decisive sentence:")
            if not d:
                p.append(f"row {i}: MC H2 without a 'Decisive sentence:' step")
            elif not (re.search(r"\d", d) or re.search(r"\bfact\s+\S+", d, re.I) or re.search(r"[\"“][^\"”]{6,}[\"”]", d)):
                p.append(f"row {i}: the decisive sentence names no specific fact or number")
            if brand and d.lower().count(brand.lower()) > 1:
                p.append(f"row {i}: the brand is repeated in the decisive sentence")
    add("K193", not p, "; ".join(cut(p, 8)) or "main answer front-loaded; every MC H2 has a decisive sentence with a fact")

    # K194 U-146: snippet layer — meta names the brand and the differentiator; the title leads with the query terms
    ref = {str(x[0]).upper(): str(x[1]) for x in data.get("reference") or [] if isinstance(x, (list, tuple)) and len(x) >= 2}
    meta = ref.get("META DESCRIPTION", "")
    title = ref.get("TITLE TAG", "")
    p = []
    if not brand:
        p.append("page.brand missing (the brand name the meta description states)")
    elif meta and brand.lower() not in meta.lower():
        p.append("the meta description does not name the brand")
    diff = str(page.get("differentiator") or "").strip()
    if not diff:
        p.append("page.differentiator missing (one owner-confirmed differentiator)")
    elif meta and not set(cw(diff)) & set(cw(meta)):
        p.append("the meta description does not state the differentiator")
    if len(meta) > META_MAX:
        p.append(f"meta description {len(meta)} characters (about 160)")
    if title and diff and kw:
        first_kw = min((title.lower().find(w) for w in cw(kw) if w in title.lower()), default=-1)
        first_diff = min((title.lower().find(w) for w in cw(diff) if w in title.lower() and w not in cw(kw)), default=-1)
        if first_diff != -1 and (first_kw == -1 or first_diff < first_kw):
            p.append("the title puts the differentiator before the query terms")
    add("K194", not p, "; ".join(p) or "meta description names brand and differentiator; title leads with the query terms")

    # K195 U-147: key brand facts both ways (on the Entity Home, or wherever brand facts are planned)
    bf = ex.get("brand_facts") or []
    if page.get("entity_home") or bf:
        p = []
        if not bf:
            p.append("the Entity Home brief lists no expert.brand_facts [{forward, reverse}]")
        for j, f in enumerate(bf, 1):
            fw, rv = str(f.get("forward") or ""), str(f.get("reverse") or "")
            if brand and not (fw.lower().startswith(brand.lower()) and brand.lower() in rv.lower()):
                p.append(f"brand fact {j}: forward starts with the brand, reverse names it after the need")
            if rv.lower().startswith(brand.lower()) or not re.match(r"(?i)^(for|if|when|to|need|looking)\b", rv):
                p.append(f"brand fact {j}: reverse opens with the need or category ('For <service> in <place>, …')")
        add("K195", not p, "; ".join(cut(p, 6)) or f"{len(bf)} brand facts written in both directions")

    # K196 U-148: six-lens read of every Passage row before the gate
    prow = [i for i, r in enumerate(rows, 1) if any(s.lower().startswith("passage:") for s in steps_of(r))]
    lens = ex.get("lens_read") or {}
    p = []
    for i in prow:
        e = lens.get(str(i)) or lens.get(i) or {}
        miss = [k for k in LENSES if not reason_ok(e.get(k), 2)]
        if miss:
            p.append(f"row {i}: lens {', '.join(miss)} not recorded")
        elif not re.search(r"\b(fact\s+\S+|source|our data|owner|\d{4})", str(e.get("proof")), re.I):
            p.append(f"row {i}: the proof lens names no source, fact, first-hand data point or date")
    if prow:
        add("K196", not p, "; ".join(cut(p, 8)) or f"{len(prow)} Passage rows read through the six lenses")

    # K197 U-149: key facts visible on load; collapsed blocks hold secondary detail only
    def collapsed(r):
        return bool(r.get("collapsed")) or bool(COLLAPSED_RE.search(" ".join(s for s in steps_of(r) if s.lower().startswith("format"))))
    p = []
    for i, r in enumerate(rows, 1):
        key = r.get("main_answer") or str((r.get("visual") or {}).get("component") or "").lower() == "facts box" or \
            (mi is not None and i == mi + 1)
        if collapsed(r) and key:
            p.append(f"row {i} holds the main answer or the facts box but is collapsed")
    tot = sum(whole(r.get("word_limit")) for r in rows)
    hid = sum(whole(r.get("word_limit")) for r in rows if collapsed(r))
    if tot and hid / tot > COLLAPSED_SHARE:
        p.append(f"{round(100 * hid / tot)}% of the planned words sit in collapsed blocks (skill threshold {round(100 * COLLAPSED_SHARE)}%)")
    add("K197", not p, "; ".join(p) or "key facts are visible on load")

    # K198 U-150: a brand-owned comparison or 'best' page says the brand wrote it and is one of the options
    if comparison_page:
        dis = " ".join(step(r, "Disclosure:") for r in rows)
        ok = bool(dis) and (not brand or brand.lower() in dis.lower()) and re.search(r"\b(wrote|written|one of|our own|we are)\b", dis, re.I)
        add("K198", bool(ok), "the comparison discloses who wrote it" if ok else
            "comparison or 'best' page without a 'Disclosure:' step naming the brand as author and one of the options")

    # K199 U-151: the brand's own credential claims give relationship, field, start year and evidence in one sentence
    # (a rule about customers' certificates or a licensed third party is not the brand's credential; first real run, 2026-10-27)
    p = []
    for f in list(data.get("facts") or []) + list(data.get("claims") or []):
        txt = " ".join(str(f.get(k) or "") for k in ("attribute", "value", "claim"))
        own = bool(brand) and (brand.lower() in (str(f.get("entity") or "") + " " + txt).lower()) or \
            bool(re.search(r"\b(we are|we have been|our (company|team|agency|firm))\b", txt, re.I))
        if own and CRED_RE.search(txt):
            if not YEAR_RE.search(txt):
                p.append(f"'{txt[:50]}': no start year")
            if not (re.search(r"\b(no\.?|number|#)\s*[\w-]*\d", txt, re.I) or re.search(r"https?://", txt + str(f.get("source") or ""))):
                p.append(f"'{txt[:50]}': no evidence number or link")
    add("K199", not p, "; ".join(cut(p, 6)) or "every credential claim names its year and evidence")

    # K200 U-152: persona, need state and job of the main query
    qp = ex.get("query_profile") or {}
    p = []
    if not qp.get("persona"):
        p.append("expert.query_profile.persona missing")
    if str(qp.get("need_state") or "").lower() not in NEED_STATES:
        p.append(f"need_state must be one of {', '.join(NEED_STATES)}")
    if len(cw(qp.get("job"))) < 3:
        p.append("job missing (the job the query is hired for, 3+ content words)")
    add("K200", not p, "; ".join(p) or f"persona, need state '{qp.get('need_state')}' and job recorded")

    # K201 U-153: follow-up questions after an AI answer, each to a row or its owner page
    fu = ex.get("followups") or []
    p = [] if fu else ["expert.followups missing — the questions a person asks after an AI answer, each to a row or owner page"]
    for x in fu:
        e = placement_problem(x.get("to"), n, fact_ids)
        if e or not str(x.get("question") or "").strip():
            p.append(f"follow-up '{str(x.get('question'))[:30]}': {e or 'no question'}")
    add("K201", not p, "; ".join(cut(p, 6)) or f"{len(fu)} follow-up questions placed")

    # K202 U-154: an UPDATE keeps its URL and changes the main content, never only the dates
    if update:
        upd = ex.get("update") or {}
        p = []
        if upd.get("url_kept") is not True and not reason_ok(upd.get("url_change_reason")):
            p.append("expert.update.url_kept must be true, or url_change_reason must say why the URL moves")
        if not any(r.get("update_action") in ("Rewrite", "Add", "Cut", "Move") for r in rows):
            p.append("no row is Rewrite, Add, Cut or Move: an update that changes only dates is not an update")
        add("K202", not p, "; ".join(p) or "URL kept and the main content changes")

    # K203 U-157: a page of an entity class keeps its sibling's title/H1 pattern, facts-box fields and units
    if page.get("entity_class"):
        sb = ex.get("sibling") or {}
        p = []
        if not sb.get("url"):
            p.append("expert.sibling.url missing (an existing page of the same class)")
        fb = next(((r.get("visual") or {}).get("columns") or [] for r in rows if str((r.get("visual") or {}).get("component") or "").lower() == "facts box"), [])
        if sb.get("facts_fields") is not None and [str(x).lower() for x in fb] != [str(x).lower() for x in sb.get("facts_fields")]:
            p.append(f"facts-box fields {fb} differ from the sibling's {sb.get('facts_fields')}")
        if sb.get("h1_pattern") and not re.search(sb["h1_pattern"].replace("<entity>", ".+").replace("<x>", ".+"), h1, re.I):
            p.append("the H1 does not follow the sibling pattern")
        add("K203", not p, "; ".join(p) or "the page follows its sibling's template")

    # K204w + K205 U-158: related terms within what competitors use; no keyword stuffing in alt text
    p = []
    for i, r in enumerate(rows, 1):
        t = len(r.get("section_terms") or [])
        lim = r.get("competitor_terms")
        if (lim is not None and t > int(lim)) or (lim is None and t > TERMS_MAX):
            p.append(f"row {i}: {t} related terms" + (f" > {lim} for the top three competitors" if lim is not None else f" (skill threshold {TERMS_MAX})"))
    add("K204w", not p, "; ".join(cut(p, 8)) or "related terms per row within the competitors' coverage", severity="warn")
    rep = []
    for i, r in enumerate(rows, 1):
        a = str((r.get("visual") or {}).get("alt") or "").lower()
        if kw and a.count(kw.lower()) > 1:
            rep.append(f"row {i}")
        ws = cw(a)
        if ws and max(ws.count(w) for w in set(ws)) > 2:
            rep.append(f"row {i} (a word 3+ times)")
    add("K205", not rep, ("alt text repeats the keyword: " + ", ".join(rep)) if rep else "no repeated keyword in alt text")

    # K206 U-159: grounding label of the main query, as a judgment
    g = ex.get("grounding") or {}
    p = []
    if str(g.get("label") or "").lower() not in GROUNDING:
        p.append("expert.grounding.label must be 'likely' or 'memory'")
    if "judgment" not in str(g.get("note") or "").lower():
        p.append("grounding.note must say it is a judgment (never an engine score)")
    if str(g.get("label")).lower() == "memory" and not reason_ok(g.get("corroboration")):
        p.append("a memory query also needs corroboration work (grounding.corroboration, U-168, U-192)")
    add("K206", not p, "; ".join(p) or f"grounding '{g.get('label')}' recorded as a judgment")

    # K207 U-161: fan-out labelled by source; synthetic queries never carry a row alone
    if ledger:
        # ISSUE-111: rows kept from the live page (Keep, Rewrite, Move) were not made by synthetic queries
        real = {str(x.get("new_row")) for x in data.get("existing_sections") or [] if x.get("action") in ("Keep", "Rewrite", "Move")
                and x.get("new_row")} if str(data.get("mode") or "").lower() == "update" else ()
        p = fanout_problems(ledger, n, real)
        add("K207", not p, "; ".join(cut(p, 6)) or "fan-out sources labelled; no row rests on synthetic queries alone")

    # K208 U-164, U-170 + K209 U-165: the Entity Home brief, its schema and brand images
    if page.get("entity_home"):
        eh = ex.get("entity_home") or {}
        p = []
        if len(cw(eh.get("triple"))) < 3:
            p.append("entity_home.triple missing (main activity: <Brand> <does> <category>)")
        sw = len(str(eh.get("summary") or "").split())
        if not SUMMARY_WORDS[0] <= sw <= SUMMARY_WORDS[1]:
            p.append(f"entity_home.summary is {sw} words ({SUMMARY_WORDS[0]}-{SUMMARY_WORDS[1]})")
        if not eh.get("profiles"):
            p.append("entity_home.profiles empty (link to every corroborating profile)")
        imgs = eh.get("images") or {}
        if not imgs.get("logo") or isinstance(imgs.get("logo"), list):
            p.append("entity_home.images.logo must be one file")
        add("K208", not p, "; ".join(p) or "Entity Home: triple, summary, profiles and one logo")
        sc = eh.get("schema") or {}
        p = []
        if not sc.get("@type") or str(sc.get("@type")) in ("Thing", "Organization") and page.get("local_business"):
            p.append("schema @type missing or not the most specific type")
        if _path(sc.get("url")) != _path(page.get("url")):
            p.append("schema url must be the Entity Home")
        if not sc.get("@id"):
            p.append("schema @id missing (one stable id reused on every page)")
        if not isinstance(sc.get("sameAs"), list) or not sc.get("sameAs"):
            p.append("schema sameAs empty")
        if any("ai citation" in str(v).lower() for v in sc.values()):
            p.append("schema is never sold as an AI-citation lever")
        add("K209", not p, "; ".join(p) or "entity schema: type, url, @id, sameAs")

    # K210 U-171: long pages get section ids and a table of contents; tables carry a caption and a header row
    p = []
    if tot >= LONG_PAGE_WORDS and not page.get("toc"):
        p.append(f"{tot} planned words: set page.toc (anchor table of contents, an id on every H2, main content in article/main)")
    for i, r in enumerate(rows, 1):
        v = r.get("visual") or {}
        if str(v.get("component") or "").lower() == "table" and not (v.get("caption") and v.get("columns")):
            p.append(f"row {i}: table without a caption or header columns")
    add("K210", not p, "; ".join(cut(p, 8)) or "section anchors and data-only tables planned")

    # K211 U-173: a planned video answers in 30 seconds, has chapters and a transcript
    vid = [i for i, r in enumerate(rows, 1) if step(r, "Video:")]
    if vid:
        p = [f"row {i}: the 'Video:' step needs the 30-second answer, chapters and the transcript" for i in vid
             if not all(re.search(x, step(rows[i - 1], "Video:"), re.I) for x in (r"30\s*sec", r"chapter", r"transcript"))]
        add("K211", not p, "; ".join(p) or f"{len(vid)} videos planned with answer, chapters and transcript")

    # K212 U-176 + K213 U-177: Why They Rank per engine and in pairs
    p176, p177 = why_rank_problems(data.get("why_rank"), ledger, data.get("why_rank_pairs"))
    if data.get("why_rank"):
        add("K212", not p176, "; ".join(cut(p176, 6)) or "per-engine retrieved/cited notes recorded (or no AI engine results)")
        add("K213", not p177, "; ".join(cut(p177, 6)) or "competitors compared in pairs")

    if update:
        upd = ex.get("update") or {}
        # K214 U-180: blast radius
        br = upd.get("blast_radius") or {}
        add("K214", bool(br.get("before")) and bool(br.get("compare_on")), "blast radius: whole query set saved before the edit" if br.get("before") and br.get("compare_on") else
            "expert.update.blast_radius {before: <GSC export of the URL's whole query set>, compare_on: <date>} missing")
        # K215 U-181: Search Console opportunity
        op = upd.get("opportunity") or {}
        p = []
        if op.get("brand_excluded") is not True:
            p.append("opportunity.brand_excluded must be true (a brand-excluded CTR curve)")
        if not op.get("zones"):
            p.append("opportunity.zones missing (1-3, 4-10, 11-20, 21-40, 41-100)")
        if not re.search(r"\d+\s*[-–]\s*\d+", str(op.get("projection") or "")):
            p.append("opportunity.projection must be a range ('120-180 clicks')")
        add("K215", not p, "; ".join(p) or "Search Console opportunity by rank zone with a range")
        # K216 U-182: outbound links checked
        ol = upd.get("outbound_links")
        p = [] if isinstance(ol, list) else ["expert.update.outbound_links missing (every outbound link with status and action)"]
        for x in ol or []:
            st = str(x.get("status") or "")
            act = str(x.get("action") or "").lower()
            if act not in ("keep", "replace", "remove"):
                p.append(f"{str(x.get('url'))[:40]}: action keep, replace or remove")
            elif st and not st.startswith("2") and act == "keep":
                p.append(f"{str(x.get('url'))[:40]}: status {st} kept — replace or remove it")
        add("K216", not p, "; ".join(cut(p, 6)) or f"{len(ol or [])} outbound links checked")

    # K217 U-186: the dates agree (visible, schema, sitemap)
    dt = ex.get("dates") or {}
    if update or dt:
        vals = {k: str(dt.get(k) or "")[:10] for k in ("visible_published", "schema_published")}
        mods = {k: str(dt.get(k) or "")[:10] for k in ("visible_modified", "schema_modified", "sitemap_lastmod")}
        p = []
        if not all(DATE_RE.match(v) for v in list(vals.values()) + list(mods.values())):
            p.append("expert.dates needs visible_published, schema_published, visible_modified, schema_modified, sitemap_lastmod (YYYY-MM-DD)")
        else:
            if len(set(vals.values())) > 1:
                p.append(f"published dates differ: {vals}")
            if len(set(mods.values())) > 1:
                p.append(f"modified dates differ: {mods}")
        add("K217", not p, "; ".join(p) or "visible, schema and sitemap dates agree")

    # K218 U-183: a fact change lists every place and keeps the old name
    fc = ex.get("fact_changes") or []
    if fc:
        p = []
        for x in fc:
            if not x.get("places") or len(x.get("places")) < 2:
                p.append(f"'{str(x.get('fact'))[:30]}': list every place the old fact appears (pages, bios, profiles, listings)")
            if str(x.get("fact") or "").lower() in ("name", "brand name", "company name") and not x.get("alternate_name"):
                p.append("a name change keeps the old name as alternateName")
            if not DATE_RE.match(str(x.get("publish_by") or "")):
                p.append(f"'{str(x.get('fact'))[:30]}': publish_by date missing")
        add("K218", not p, "; ".join(cut(p, 6)) or f"{len(fc)} fact changes planned everywhere at once")

    # K219 U-190: a change meant as a test
    if ex.get("test"):
        add("K219", *test_problem(ex["test"]))

    # K220 U-194: AI visibility as a rate with a range
    if ex.get("ai_visibility"):
        p = [x for v in ex["ai_visibility"] for x in visibility_problems(v)]
        add("K220", not p, "; ".join(cut(p, 6)) or "AI visibility given as a rate with runs and a range")

    # K221w U-175: the main keyword's nearest page by text similarity is this page
    pairs = ownership_pairs(ownership)
    if kw and pairs:
        docs = {}
        for t, o in pairs:
            docs.setdefault(_path(o), [o.replace("/", " ").replace("-", " ")]).append(t)  # the URL's words describe the page too
        best, score = tfidf_nearest([kw], {k: " ".join(v) for k, v in docs.items()})[kw]
        ok = best is None or best == _path(page.get("url"))
        add("K221w", ok, f"nearest owner by text similarity: {best} ({score})" + ("" if ok else
            f" — not this page {page.get('url')}: review the assignment or cannibalisation (the map decides)"), severity="warn")

    # K222w U-197: a money, YMYL, Root or UPDATE brief carries the three engines' cited answers, or says why not
    names = [str(s.get("name") or "") for s in (ledger or {}).get("sources") or []]
    answers = [x for x in names if AI_ANSWER_RE.match(x)]
    p = [f"source '{x[:50]}' must be named 'AI answer (<engine>, <YYYY-MM-DD>)'" for x in answers if not AI_ANSWER_OK_RE.match(x)]
    needs = commercial or ymyl or update or str(page.get("role") or "").lower() == "root"
    if needs and not reason_ok(ex.get("ai_answers_reason")):
        got = {e for e in AI_ANSWER_ENGINES for x in answers if AI_ANSWER_OK_RE.match(x) and x[len("AI answer ("):].startswith(e)}
        miss = [e for e in AI_ANSWER_ENGINES if e not in got]
        if miss:
            p.append(f"no cited answers from {', '.join(miss)} in the ledger — ask the user once (Step 1, item 7b) or record "
                     "expert.ai_answers_reason")
    if answers or needs:
        add("K222w", not p, "; ".join(p) or (f"{len(answers)} AI answer sources labelled" if answers
                                             else "AI answers not captured: " + str(ex.get("ai_answers_reason"))[:80]),
            severity="warn")

    citation_plan_checks(data, rows, ex, page, add, needs, fact_ids)


def load_patterns(path=None):
    """The engine pattern library (references/engine-patterns.md): {id: {pattern, engines, topics, niches, status, last_checked,
    applies}} from its Markdown table. U-201."""
    path = path or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "references", "engine-patterns.md")
    out = {}
    if not os.path.exists(path):
        return out
    for ln in open(path, encoding="utf-8-sig"):
        cells = [c.strip() for c in ln.strip().strip("|").split("|")]
        if len(cells) >= 8 and re.match(r"^P\d{2}$", cells[0]):
            out[cells[0]] = dict(zip(("pattern", "engines", "topics", "niches", "status", "last_checked", "applies"), cells[1:8]))
    return out


def pattern_required(p, today):
    """Required = confirmed (2+ topics, 2+ engines) and re-checked within STALE_DAYS; everything else is a suggestion."""
    import datetime
    if str(p.get("status")).lower() != "confirmed":
        return False
    try:
        checked = datetime.date.fromisoformat(str(p.get("last_checked")))
    except ValueError:
        return False
    return (today - checked).days <= STALE_DAYS


def citation_plan_checks(data, rows, ex, page, add, needs, fact_ids, patterns=None):
    """K223-K229w (U-198 to U-204, 2026-10-29): the brief-side part of the citation plan."""
    import datetime
    n = len(rows)
    head = [str(r.get("vector") or "") for r in rows]
    kw = str(page.get("main_keyword") or "")

    # K223 U-198: every number held back (VERIFY, 'Do not state') has our own version, an owner question or a drop reason
    held = ex.get("withheld") or []
    p, flagged = [], []
    for i, r in enumerate(rows, 1):
        if WITHHELD_RE.search(" ".join(steps_of(r)) + " " + str(r.get("writer") or "")):
            flagged.append(i)
    rows_with = {row_ref(f"row {x.get('row')}", n) for x in held}
    p += [f"row {i}: a value is held back (VERIFY / 'Do not state') with no expert.withheld entry" for i in flagged if i not in rows_with]
    for x in held:
        a = str(x.get("action") or "").lower()
        tag = f"withheld '{str(x.get('value'))[:25]}'"
        if a not in WITHHELD_ACTIONS:
            p.append(f"{tag}: action must be {', '.join(WITHHELD_ACTIONS)}")
        elif a == "replace" and str(x.get("fact")) not in fact_ids:
            p.append(f"{tag}: replace needs our own fact id from the fact register (owner or official data)")
        elif a == "ask owner" and not str(x.get("question") or "").strip().endswith("?"):
            p.append(f"{tag}: 'ask owner' needs the question for the owner")
        elif a == "drop" and not reason_ok(x.get("reason")):
            p.append(f"{tag}: drop needs a reason")
        if not str(x.get("from") or "").strip():
            p.append(f"{tag}: 'from' (whose number it was) missing")
    if flagged or held:
        add("K223", not p, "; ".join(cut(p, 8)) or f"{len(held)} held-back values each replaced, asked or dropped")

    # K224 U-199: a rule, legal or health-requirement heading names the official body with a date, plus a first-hand line
    rule_rows = [i for i, h in enumerate(head, 1) if i > 1 and RULE_HEAD_RE.search(h)]
    p = []
    for i in rule_rows:
        off = step(rows[i - 1], "Official:")
        if not (re.search(r"https?://|\b[A-Z]{2,}\b|\b(Ministry|Department|Board|Authority|Agency|Office|Government|Council|"
                          r"Centre|Center|Organization|Organisation|Commission|Municipality)\b", off) and DATED_RE.search(off)):
            p.append(f"row {i}: rule heading without an 'Official:' step naming the body (URL or name) with its date")
        fh = step(rows[i - 1], "First-hand:")
        if not fh or (re.match(r"(?i)first-hand:\s*none\b", fh) and not reason_ok(fh.split("none", 1)[-1])):
            p.append(f"row {i}: rule heading without a 'First-hand:' step (what we see on the ground) or 'First-hand: none — <reason>'")
    if rule_rows:
        add("K224", not p, "; ".join(cut(p, 8)) or f"{len(rule_rows)} rule rows name the official source with a date and our first-hand line")

    # K225 U-201 (and U-140): every confirmed, fresh engine pattern is applied in a row or answered with a reason
    lib = load_patterns() if patterns is None else patterns
    try:
        today = datetime.date.fromisoformat(str(data.get("date"))[:10])
    except ValueError:
        today = datetime.date.today()
    rec = ex.get("patterns") or {}
    p = []
    for pid, pat in sorted(lib.items()):
        if not pattern_required(pat, today):
            continue
        v = str(rec.get(pid) or "").strip()
        if pattern_line(v, rows) or (v.startswith("expert.") and ex.get(v.split(".", 1)[1])):
            continue
        if re.match(r"(?i)^n/?a\s*[—-]", v) and reason_ok(re.split(r"[—-]", v, 1)[1]):
            continue
        p.append(f"{pid} ({pat.get('pattern', '')[:40]}) is confirmed: give 'row N: \"5+ words copied from one line of that row\'s "
                 f"writer cell\"' (not a 0-word row), the expert field it lives in, or 'n/a — <reason>'")
    p += [f"{k} is not in references/engine-patterns.md" for k in rec if k not in lib]
    if lib:
        add("K225", not p, "; ".join(cut(p, 6)) or f"{sum(pattern_required(x, today) for x in lib.values())} confirmed engine patterns "
            f"applied ({len(lib)} in the library)")

    # K226 U-202: retrieval first — where this site stands for the main query, and what follows from it
    if needs or ex.get("retrieval"):
        rt = ex.get("retrieval") or {}
        p = []
        pos = rt.get("position")
        top20 = isinstance(pos, (int, float)) and 0 < pos <= 20
        if not (top20 or isinstance(pos, (int, float)) or re.match(r"(?i)^not in top \d+$", str(pos or "").strip())):
            p.append("expert.retrieval.position must be a number or 'not in top 20'")
        if not re.search(r"\b(GSC|Search Console|SERP|serp_fetch|Bing)\b", str(rt.get("source") or "")) or not DATE_RE.search(str(rt.get("source") or "")):
            p.append("expert.retrieval.source must name GSC, Bing or a SERP fetch with its date")
        if pos is not None and not top20 and not re.search(r"\bSITE:\s*\S", str(rt.get("plan") or "")):
            p.append("outside the top 20: content alone is unlikely to be cited — expert.retrieval.plan needs a 'SITE: <task>' "
                     "(trust, brand, links, indexing)")
        add("K226", not p, "; ".join(p) or f"retrieval recorded: position {pos} ({str(rt.get('source'))[:40]})")

    # K227 U-203: the short answer opens the page — one sentence, up to 40 words, the query's words, a number when it asks one
    sa_i = next((i for i, r in enumerate(rows, 1) if step(r, "Short answer:")), None)
    p = []
    if sa_i is None:
        p.append("no 'Short answer:' step (the first sentence of the page: the direct answer, up to 40 words)")
    else:
        sa = step(rows[sa_i - 1], "Short answer:").split(":", 1)[1].strip()
        main_i = next((i for i, r in enumerate(rows, 1) if r.get("main_answer")), None)
        if sa_i not in (1, main_i):
            p.append(f"the short answer is in row {sa_i}; it belongs to the H1 row or the main answer row")
        if len(sa.split()) > SHORT_ANSWER_WORDS:
            p.append(f"short answer has {len(sa.split())} words (up to {SHORT_ANSWER_WORDS})")
        kws = cw(kw)
        have = set(cw(sa))
        if kws and sum(w in have for w in kws) * 2 < len(kws):
            p.append(f"short answer misses the query's words ({', '.join(w for w in kws if w not in have)})")
        if NUMERIC_Q_RE.search(kw) and not re.search(r"\d", sa):
            p.append("the query asks for a number and the short answer gives none")
    if rows:
        add("K227", not p, "; ".join(p) or f"short answer in row {sa_i}")

    # K228w U-203: every table is led by a sentence that states its key numbers (AI Overviews did not cite tables)
    tabs = [i for i, r in enumerate(rows, 1) if str((r.get("visual") or {}).get("component") or "").lower() == "table"]
    p = [f"row {i}: table without a 'Table lead:' step that states its key numbers" for i in tabs
         if not re.search(r"\d", step(rows[i - 1], "Table lead:"))]
    if tabs:
        add("K228w", not p, "; ".join(cut(p, 6)) or f"{len(tabs)} tables led by a sentence with their key numbers", severity="warn")

    # K229w U-204: two or three style anchors travel with the brief to the writer (Write step: rules few, voice more)
    an = data.get("style_anchors") or []
    p = []
    if not STYLE_ANCHORS[0] <= len(an) <= STYLE_ANCHORS[1]:
        p.append(f"style_anchors has {len(an)} passages ({STYLE_ANCHORS[0]}-{STYLE_ANCHORS[1]} wanted)")
    for j, a in enumerate(an, 1):
        if len(str(a.get("text") or "").split()) < 25 or not str(a.get("source") or "").strip() or not reason_ok(a.get("why"), 10):
            p.append(f"anchor {j}: needs text (25+ words), source and why")
    if rows:
        add("K229w", not p, "; ".join(p) or f"{len(an)} style anchors for the writer", severity="warn")

    # K230 U-207: the citation audit of all four engines (citation_audit.py) is in the brief, every line with every field
    ca = ex.get("citation_audit") or {}
    if needs or ca:
        add("K230", *citation_audit_problems(ca))


CITATION_ENGINES = ("Google AI Overview", "ChatGPT", "Gemini", "Perplexity")   # U-207, the same as citation_audit.ENGINES


def citation_audit_problems(ca):
    """(ok, message) for expert.citation_audit = {file: <citation_audit.py JSON>, missing: {<engine>: <reason>}}."""
    import json
    import citation_audit
    p = []
    f = str(ca.get("file") or "")
    miss = ca.get("missing") or {}
    if not f and all(reason_ok(miss.get(e)) for e in CITATION_ENGINES):
        return True, "no engine answers audited: " + str(miss.get(CITATION_ENGINES[0]))[:60]
    if not f:
        return False, ("expert.citation_audit.file missing — run citation_audit.py on the answers of AI Overview, ChatGPT, "
                       "Gemini and Perplexity (U-207)")
    if not os.path.exists(f):
        return False, f"citation audit file not found: {f} (absolute, or relative to where the validator runs)"
    try:
        d = json.load(open(f, encoding="utf-8-sig"))
    except (ValueError, OSError) as e:
        return False, f"citation audit file unreadable: {e}"
    need = [x for x in citation_audit.FIELDS if x != "s_line"]  # s_line added 2026-12-07; older audits keep only 'line'
    lost = [x for x in need if x not in (d.get("fields") or [])]
    if lost:
        p.append(f"the audit lacks fields {lost} (re-run the current citation_audit.py)")
    got = {a.get("engine") for a in d.get("audits") or []}
    for e in CITATION_ENGINES:
        if e not in got and not reason_ok(miss.get(e)):
            p.append(f"{e}: no audited answer and no reason in expert.citation_audit.missing")
    for a in d.get("audits") or []:
        for x in a.get("lines") or []:
            gap = [k for k in need if k not in x]
            if gap:
                p.append(f"{a.get('engine')} line {x.get('line')}: fields {gap} missing")
                break
    n = sum(len(a.get("lines") or []) for a in d.get("audits") or [])
    return (not p), ("; ".join(cut(p, 6)) or f"{n} answer lines audited across {', '.join(sorted(got))}")


def test_problem(t):
    p = []
    for k in ("hypothesis", "control", "change"):
        if not reason_ok(t.get(k), 10):
            p.append(f"test.{k} missing")
    if str(t.get("status") or "").lower() not in TEST_STATUS:
        p.append(f"test.status must be {', '.join(TEST_STATUS)}")
    if str(t.get("status")).lower() == "proven" and not (int(t.get("trials") or 0) >= PROVEN_TRIALS and float(t.get("agreement") or 0) >= PROVEN_AGREE):
        p.append(f"'proven' needs {PROVEN_TRIALS}+ trials and {round(100 * PROVEN_AGREE)}% agreement")
    if not int(t.get("settle_days") or 0):
        p.append("test.settle_days missing")
    return (not p), ("; ".join(p) or f"test recorded as {t.get('status')}")


def visibility_problems(v):
    p = []
    if str(v.get("runs")).strip().lower() == "one sample" or v.get("one_sample"):
        return p
    for k in ("engine", "mode", "location", "date", "prompt"):
        if not str(v.get(k) or "").strip():
            p.append(f"AI visibility '{str(v.get('metric') or '')[:20]}': {k} missing")
    try:
        runs = int(v.get("runs"))
    except (TypeError, ValueError):
        return p + ["runs missing (or say 'one sample')"]
    m = re.search(r"±\s*(\d+(?:\.\d+)?)", str(v.get("range") or ""))
    if not m:
        p.append("range missing ('±31 points' for 10 runs)")
    elif runs > 0 and float(m.group(1)) < 0.9 * RANGE_Z / math.sqrt(runs):
        p.append(f"range ±{m.group(1)} is narrower than {runs} runs allow (about ±{round(RANGE_Z / math.sqrt(runs))})")
    return p


# ----------------------------------------------------------------------------------------------------------------- map
def _setup_text(setup, key):
    v = setup.get(key)
    if isinstance(v, (list, dict)):
        import json
        return json.dumps(v, ensure_ascii=False)
    return str(v or "")


def content_nodes(nodes):
    return [x for x in nodes if str(x.get("page_type") or "") in ("Commercial", "Informational")]


def map_checks(data, ledger, add):
    setup = data.get("setup") or {}
    nodes = data.get("nodes") or []
    ids = {str(x.get("id")) for x in nodes}
    h3 = {str(t.get("topic") or "").lower() for t in data.get("h3_topics") or []}
    content = content_nodes(nodes)

    def placed(to):
        t = str(to or "").strip()
        if t in ids:
            return True
        if t.upper().startswith("H3:") and t[3:].strip().lower() in h3:
            return True
        return bool(re.match(r"(?i)^(border|outside the border|not served)\s*[—:-]", t)) and reason_ok(t)

    # A35 U-152: audiences, their tasks, and each content node's persona, need state and job
    p = []
    aud = setup.get("Audiences")
    if not isinstance(aud, list) or not aud:
        p.append("setup 'Audiences' missing: [{audience, tasks: [{task, to: <node id> | H3:<topic> | 'not served — reason'}]}]")
    for a in aud or []:
        for t in a.get("tasks") or []:
            if not placed(t.get("to")):
                p.append(f"{a.get('audience')}: task '{str(t.get('task'))[:30]}' ends nowhere")
    noprof = [x["id"] for x in content if not (x.get("persona") and str(x.get("need_state") or "").lower() in NEED_STATES and len(cw(x.get("job"))) >= 3)]
    if noprof:
        p.append("content nodes without persona, need_state and job: " + ", ".join(cut(noprof, 15)) + (" …" if len(noprof) > more_at(15) else ""))
    add("A35", not p, "; ".join(cut(p, 6)) or f"{len(aud or [])} audiences with their tasks; every content node has persona, need state and job")

    # A36 U-153: follow-up questions after an AI answer, for each content node
    p = []
    for x in content:
        fu = x.get("followups")
        if not fu:
            p.append(x["id"])
            continue
        if isinstance(fu, str):
            if not (fu.lower().startswith("none") and reason_ok(fu)):
                p.append(x["id"])
            continue
        if any(not placed(f.get("to")) for f in fu):
            p.append(f"{x['id']} (a follow-up placed nowhere)")
    add("A36", not p, ("content nodes without placed follow-up questions: " + ", ".join(cut(p, 15))) if p else "every content node lists its follow-up questions")

    # A37 U-154: permanent URLs (no year in a URL), and an established URL never moves to an unrelated topic
    p = [f"{x['id']} {x.get('url')}" for x in nodes if YEAR_RE.search(str(x.get("url") or ""))]
    by_id = {str(x.get("id")): x for x in nodes}
    for e in data.get("existing_pages") or []:
        if e.get("action") in ("Move", "Redirect", "Merge"):
            tgt = by_id.get(str(e.get("node")))
            if not tgt:
                p.append(f"{e.get('url')}: {e.get('action')} without a target node")
            elif not set(cw(e.get("url"))) & set(cw(str(tgt.get("url")) + " " + str(tgt.get("title")))):
                p.append(f"{e.get('url')} → {tgt.get('url')}: the target shares no topic word (U-187: the target covers the source's topic)")
            elif _path(tgt.get("url")) == "/":
                p.append(f"{e.get('url')}: sent to the homepage")
    add("A37", not p, "; ".join(cut(p, 8)) or "URLs are permanent; moved and redirected pages land on their own topic")

    # A38 U-155: lexical relations of the Central Entity, each placed
    lex = setup.get("Lexical relations") or {}
    p = [k for k in LEXICAL if k not in lex]
    bad = [f"{k}: {str(v.get('term'))[:25]}" for k in LEXICAL for v in (lex.get(k) or []) if isinstance(v, dict) and not placed(v.get("to"))]
    add("A38", not p and not bad, ("lexical relations missing: " + ", ".join(p)) if p else ("; ".join(cut(bad, 8)) + " — place each as a node, H3 or 'border — reason'") if bad else
        "hypernym, hyponyms, meronyms, synonyms and siblings placed")

    # A39 U-156: three locations
    loc = setup.get("Locations") or {}
    p = [k for k in LOCATIONS if not str(loc.get(k) or "").strip()]
    add("A39", not p, ("setup 'Locations' missing: " + ", ".join(p)) if p else "provider, content and serving locations recorded")

    # A40 U-157: siblings of one class share facts-box fields
    cls = {}
    for x in nodes:
        if x.get("class") and x.get("facts_fields"):
            cls.setdefault(str(x["class"]), []).append(x)
    p = []
    for c, xs in cls.items():
        f0 = [str(f).lower() for f in xs[0]["facts_fields"]]
        p += [f"{x['id']} ({c})" for x in xs[1:] if [str(f).lower() for f in x["facts_fields"]] != f0]
    if cls:
        add("A40", not p, ("siblings with other facts-box fields than their class: " + ", ".join(p)) if p else f"{len(cls)} classes share one template")

    # A41 U-159: grounding label on every content node
    p = [x["id"] for x in content if str(x.get("grounding") or "").lower() not in GROUNDING]
    add("A41", not p, ("content nodes without grounding likely/memory: " + ", ".join(cut(p, 15))) if p else "every content node has its grounding label")

    # A42 U-161: fan-out labels in the map's ledger
    if ledger:
        p = fanout_problems(ledger)
        add("A42", not p, "; ".join(cut(p, 6)) or "fan-out sources labelled; no node rests on synthetic queries alone")

    # A43 U-162: the brand's own questions have owner pages
    bq = setup.get("Brand questions") or []
    got = " ".join(str(q.get("question") or "") for q in bq).lower()
    miss = [k for k, rx in BRAND_QUESTIONS.items() if not re.search(rx, got)]
    bad = [str(q.get("question"))[:30] for q in bq if not placed(q.get("to"))]
    add("A43", not miss and not bad, ("brand questions missing: " + ", ".join(miss)) if miss else
        ("brand questions without an owner node or H3: " + "; ".join(bad)) if bad else f"{len(bq)} brand questions with owners")

    # A44 U-163 + U-146: brand pages exist, with distinct titles and descriptions that name the brand
    brand = str(setup.get("Brand") or "").strip()
    # a cluster map of a larger site names the live brand pages in setup 'Brand pages' {about, contact, reviews: url}
    live = {str(k).lower(): str(v) for k, v in (setup.get("Brand pages") or {}).items() if str(v or "").startswith(("/", "http"))}
    p = []
    for k, rx in BRAND_PAGES.items():
        if k not in live and not any(re.search(rx, str(x.get("url")) + " " + str(x.get("title")), re.I) for x in nodes):
            p.append(f"no {k} page (a node, or setup 'Brand pages' {{{k}: <live url>}})")
    seen = {}
    for x in nodes:
        for f in ("title", "meta_description"):
            v = str(x.get(f) or "").strip().lower()
            if v:
                if (f, v) in seen:
                    p.append(f"{x['id']} and {seen[(f, v)]} share one {f}")
                seen[(f, v)] = x["id"]
    if not brand:
        p.append("setup 'Brand' missing (the brand name the descriptions state)")
    else:
        nob = [x["id"] for x in nodes if any(re.search(rx, str(x.get("url")) + " " + str(x.get("title")), re.I) for rx in BRAND_PAGES.values())
               and str(x.get("meta_description") or "") and brand.lower() not in str(x.get("meta_description")).lower()]
        if nob:
            p.append("brand pages whose description does not name the brand: " + ", ".join(nob))
    add("A44", not p, "; ".join(cut(p, 8)) or "brand pages exist with distinct titles and descriptions")

    # A45 U-164 + U-166: one Entity Home; separate entities with home, @id and relation
    p = []
    eh = str(setup.get("Entity Home") or "").strip()
    known = {_path(x.get("url")) for x in nodes} | {_path(v) for v in live.values()} | {"/"}
    if not eh or _path(eh) not in known:
        p.append("setup 'Entity Home' must be one page of the map or of setup 'Brand pages' (About preferred, or the homepage)")
    ents = setup.get("Entities") or []
    if not ents:
        p.append("setup 'Entities' missing: [{name, type, home, @id, relation}]")
    names = {}
    for e in ents:
        miss = [k for k in ("name", "home", "@id", "relation") if not str(e.get(k) or "").strip()]
        if miss:
            p.append(f"entity '{e.get('name')}': {', '.join(miss)} missing")
        names.setdefault(str(e.get("name") or "").lower(), []).append(e)
    for nm, es in names.items():
        if len(es) > 1 and len({str(e.get("qualifier") or "") for e in es}) < len(es):
            p.append(f"entities share the name '{nm}' without a qualifier")
    add("A45", not p, "; ".join(cut(p, 8)) or f"Entity Home {eh}; {len(ents)} entities separated")

    # A46 U-168: positioning sentence and the claim-type corroboration map
    p = []
    if len(cw(setup.get("Positioning"))) < 5:
        p.append("setup 'Positioning' missing (one owner-approved sentence)")
    cm = setup.get("Corroboration map") or {}
    for k in ("subjective", "category", "location", "objective"):
        if not str(cm.get(k) or "").strip():
            p.append(f"Corroboration map: '{k}' missing")
    add("A46", not p, "; ".join(p) or "positioning and corroboration map recorded")

    # A47 U-150, U-160, U-165, U-167, U-169, U-172, U-174, U-183, U-190, U-194: the expert site tasks are listed
    tasks = setup.get("Site tasks") or []
    txt = _setup_text(setup, "Site tasks")
    miss = [r for r in SITE_TASK_RULES if not re.search(rf"\b{re.escape(r)}\b", txt)]
    nolane = []
    for t in tasks if isinstance(tasks, list) else []:
        s = t if isinstance(t, str) else " ".join(str(v) for v in t.values())
        if AI_AREA_RE.search(s) and not re.search(r"\b(fast|slow) lane\b", s, re.I):
            nolane.append(s[:40])
    add("A47", not miss and not nolane, ("setup 'Site tasks' does not name " + ", ".join(miss)) if miss else
        ("AI-visibility tasks without fast or slow lane (U-160): " + "; ".join(cut(nolane, 5))) if nolane else
        f"{len(SITE_TASK_RULES)} expert site tasks listed, AI tasks routed by lane")

    # A48w U-175: each ownership topic's nearest page by text similarity is its owner
    pairs = [(t, o) for t, o in ownership_pairs(data.get("ownership")) if t and o]
    if pairs and nodes:
        def owner_url(o):
            return _path(by_id[o]["url"]) if o in by_id else _path(o)
        docs = {_path(x.get("url")): " ".join(str(x.get(k) or "") for k in ("title", "h1", "macro_context", "_owned")) + " " +
                str(x.get("url") or "").replace("/", " ").replace("-", " ") for x in nodes}
        near = tfidf_nearest([t for t, _ in pairs], docs)
        off = [f"'{t[:30]}' → {near[t][0]} (owner {owner_url(o)})" for t, o in pairs if near[t][0] and near[t][1] > 0 and near[t][0] != owner_url(o)]
        far = [x["id"] for x in content if not any(owner_url(o) == _path(x.get("url")) for _, o in pairs)]
        msg = []
        if off:
            msg.append(f"{len(off)} topics sit nearer another page than their owner: " + "; ".join(cut(off, 6)))
        if far:
            msg.append("content nodes that own no topic (prune-or-merge review): " + ", ".join(cut(far, 10)))
        add("A48w", not msg, " | ".join(msg) or "every topic's nearest page is its owner", "warn")

    # A49 U-176 + U-177: Why They Rank per engine and in pairs (map level)
    if data.get("why_rank"):
        p176, p177 = why_rank_problems(data.get("why_rank"), ledger, data.get("why_rank_pairs"))
        add("A49", not (p176 or p177), "; ".join((p176 + p177)[:6]) or "per-engine notes and pairwise rationales recorded")

    # A50 U-170: one logo file for the brand
    imgs = setup.get("Brand images") or {}
    ok = bool(imgs.get("logo")) and not isinstance(imgs.get("logo"), list)
    add("A50", ok, "one logo file recorded" if ok else "setup 'Brand images' {logo: <one file>, people: {<name>: <photo>}} missing")


# --------------------------------------------------------------------------------------------------------------- audit
def audit_checks(m, base, files, add):
    """Expert-layer checks on the audit manifest and its A10 file. `files` maps step id → its existing files."""
    import json
    findings = m.get("findings") or []

    # G01 U-160: every AI-visibility finding goes to the fast or slow lane, with the reason
    bad = [i for i, f in enumerate(findings, 1) if AI_AREA_RE.search(f"{f.get('area')} {f.get('finding')}")
           and (str(f.get("lane") or "").lower() not in LANES or not reason_ok(f.get("lane_reason"), 10))]
    add("G01", not bad, f"AI-visibility findings without lane fast/slow and lane_reason: {cut(bad, 12)}" if bad else "AI findings routed by lane")

    # G02 U-189: every fix is a user story with acceptance criteria; an update response waits and checks the change log
    bad = [i for i, f in enumerate(findings, 1) if not reason_ok(f.get("acceptance"), 15)]
    p = [f"findings without acceptance criteria: {cut(bad, 12)}"] if bad else []
    ur = m.get("update_response")
    if ur:
        if int(ur.get("waited_days") or 0) < 14:
            p.append("update_response.waited_days under 14 (wait about two weeks)")
        if not reason_ok(ur.get("change_log_checked"), 10):
            p.append("update_response.change_log_checked missing (the site's own changes first)")
    add("G02", not p, "; ".join(p) or "every fix has acceptance criteria")

    # G03 U-195: findings grouped by factor, the weakest group named first in the report
    p = []
    nofac = [i for i, f in enumerate(findings, 1) if str(f.get("factor") or "").lower() not in FACTORS]
    if nofac:
        p.append(f"findings without a factor ({', '.join(FACTORS)}): {cut(nofac, 12)}")
    elif findings:
        w = {"P1": 3, "P2": 2, "P3": 1}
        score = {}
        for f in findings:
            score[str(f["factor"]).lower()] = score.get(str(f["factor"]).lower(), 0) + w.get(f.get("priority"), 1)
        weakest = max(score, key=score.get)
        rp = os.path.join(base, str(m.get("report") or ""))
        if m.get("report") and os.path.exists(rp):
            text = open(rp, encoding="utf-8-sig").read().lower()
            mm = re.search(r"weakest factor:\s*([a-z ]+)", text)
            if not mm or mm.group(1).strip() != weakest:
                p.append(f"the report must say 'Weakest factor: {weakest}' (most weight in P1/P2/P3 findings)")
    add("G03", not p, "; ".join(p) or "findings grouped by factor, weakest first")

    a10 = [f for f in files.get("A10", []) if f.lower().endswith(".json")]
    doc = {}
    if a10:
        try:
            doc = json.load(open(os.path.join(base, a10[0]), encoding="utf-8-sig"))
        except (OSError, ValueError):
            doc = {}
    if a10:
        # G04 U-191: brand SERP fields
        bs = doc.get("brand_serp") or {}
        need = ("queries", "devices", "markets", "owned_share", "rich_elements", "knowledge_panel", "namesakes", "deep_pages", "branded_impressions")
        miss = [k for k in need if k not in bs]
        add("G04", not miss, ("brand_serp missing: " + ", ".join(miss)) if miss else "brand SERP read on every query, device and market")
        # G05 U-192: corroboration inventory and citation gaps
        inv = doc.get("inventory") or []
        p = [] if inv else ["inventory empty (real results for brand, about, reviews, address and phone)"]
        p += [f"inventory item {i}: party must be first/second/third" for i, x in enumerate(inv, 1) if str(x.get("party")).lower() not in PARTIES]
        if "citation_gaps" not in doc:
            p.append("citation_gaps missing (domains cited for competitors but not for us)")
        add("G05", not p, "; ".join(cut(p, 6)) or f"{len(inv)} corroboration items tagged; citation gaps listed")
        # G06 U-193: AI fact audit
        fa = doc.get("fact_audit")
        if fa is not None:
            p = []
            for i, x in enumerate(fa, 1):
                if str(x.get("status")).lower() not in FACT_STATUS:
                    p.append(f"fact {i}: status {', '.join(FACT_STATUS)}")
                if str(x.get("status")).lower() in ("wrong", "stale", "misattributed") and not (x.get("cause_source") and x.get("fix")):
                    p.append(f"fact {i}: a wrong fact needs cause_source and fix (fix the source first, then the site, then the form)")
                if str(x.get("lane") or "").lower() not in LANES:
                    p.append(f"fact {i}: lane fast/slow (U-160)")
            add("G06", not p, "; ".join(cut(p, 6)) or f"{len(fa)} AI facts audited")
        # G07 U-194: AI visibility as a rate with a range
        vis = doc.get("visibility") or []
        if vis:
            p = [x for v in vis for x in visibility_problems(v)]
            add("G07", not p, "; ".join(cut(p, 6)) or "AI visibility given as rates with ranges")
        # G09 U-196: reputation plan when a negative result is on page one
        if doc.get("negative_on_page_one"):
            rp_ = doc.get("reputation_plan") or {}
            miss = [k for k in ("pages_1_6", "candidates", "needed", "contact") if not rp_.get(k)]
            add("G09", not miss, ("reputation_plan missing: " + ", ".join(miss)) if miss else "reputation plan recorded")

    # G08 U-181: Search Console opportunity when A4 ran
    if files.get("A4"):
        op = m.get("opportunity") or {}
        p = []
        if op.get("brand_excluded") is not True:
            p.append("opportunity.brand_excluded must be true")
        if not op.get("zones"):
            p.append("opportunity.zones missing")
        if not re.search(r"\d+\s*[-–]\s*\d+", str(op.get("projection") or "")):
            p.append("opportunity.projection must be a range")
        add("G08", not p, "; ".join(p) or "Search Console opportunity by rank zone")

    # G10 U-190: findings meant as a test
    bad = [f"finding {i}: {test_problem(f['test'])[1]}" for i, f in enumerate(findings, 1) if f.get("test") and not test_problem(f["test"])[0]]
    if any(f.get("test") for f in findings):
        add("G10", not bad, "; ".join(cut(bad, 6)) or "tests recorded with hypothesis and control")

    # G11 U-182, U-187, U-188: the extra A9 checks are recorded with a file or a reason
    if files.get("A9"):
        ex = m.get("a9_checks") or {}
        p = [k for k in ("duplicates", "redirects", "outbound_links") if not reason_ok(ex.get(k), 10)]
        add("G11", not p, ("a9_checks missing: " + ", ".join(p)) if p else "duplicates, redirects and outbound links checked")
