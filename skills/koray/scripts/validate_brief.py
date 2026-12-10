#!/usr/bin/env python3
"""Hard checks for a Koray content brief JSON.

Usage:
  python validate_brief.py brief.json --ledger ledger.json [--ownership ownership.json] [--links links.json]
                           [--facts project_facts.json] [--rules koray_rules.txt] [--final]
  python validate_brief.py brief.json --ledger ledger.json --fingerprint   (the value to store as approved_fingerprint after the user's yes)
  python validate_brief.py --review-template [--rules koray_rules.txt]   (prints the rule IDs a brief must record)

--links    links.json written by build_map.py; the brief must carry exactly the map's links for this page (U-17).
           Without it the brief runs in brief-only mode and the link check is a warning.
--final    the delivery run: the five final questions must be answered and confirmed by the user (U-23).
--layer    koray | expert: run one pass only (no stamp). Without it both passes print, Koray first, each with its own count
           (layers.py: the Koray rules and the AIO / LLM expert layer are checked separately, never mixed in one list).
--short    print only the first problems of each check (the full list of every FAIL is the default, 2026-11-03).
--texts    the folder holding the competitors' saved body texts (`text_file` of each competitor read, U-84); default: the brief's folder.
           The language values are measured again from these files, so a typed or guessed value fails K124.

Exit code 0 = no errors (warnings allowed), 1 = errors found.
Also importable: run_checks(data, ownership, project_facts, links, ledger, rules, final) -> list of result dicts.
"""
import json
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from report_limits import cut, more_at, whole  # noqa: E402  (full FAIL lists, 2026-11-03; after the path, ISSUE-56: python -I)
from validate_map import load_rules, registry_problems, content_fingerprint, PARTIAL_AUTO  # noqa: E402  (one registry, one loader)

HEADING_LEVELS = ("H2", "H3", "H4", "H5")
CONN_RE = re.compile(r'^Anchor: "[^"]+" → (/\S*|https?://\S+)$')
URL_IN_STEP_RE = re.compile(r'(https?://|→\s*/|\bhref\b|\blink (to|it|this)\b|\badd (an? )?(internal )?link\b)', re.I)
REQUIRED_REF = [
    "IMPLICIT vs EXPLICIT MAP",
    "CONTEXTUAL LAYERS MAP",
    "SEMANTIC DISTANCE MAP",
    "OWNERSHIP MAP",
    "TITLE TAG",
    "META DESCRIPTION",
    "FEATURED IMAGE",
    "EXTRACTIVE SUMMARY",
    "TOPICS NOT COVERED",
]
UPDATE_ACTIONS = {"Keep", "Rewrite", "Cut", "Move", "Add"}
FILTERS = ("prominence", "popularity", "relevance")
TYPES = ("Root", "Rare", "Unique")
MAX_MC_H2_LINKS = 5  # skill threshold built on L23-02; the lectures give no number (U-19)
BOOLEAN_RE = re.compile(r"^(Is|Are|Can|Could|Do|Does|Did|Should|Will|Would|Has|Have)\b")
# Every K check this file implements. A registry rule may only name one of these (check_coverage.py C04).
IMPLEMENTED_K = {"K10", "K11", "K12", "K13", "K14", "K20", "K21", "K22", "K23", "K30", "K31", "K40", "K50", "K60", "K70",
                 "K71", "K72", "K73", "K74", "K75", "K76", "K77", "K78w", "K81", "K82", "K84", "K85", "K86", "K87",
                 "K89", "K90", "K92", "K93", "K95", "K96", "K97", "K98", "K99", "K103", "K104", "K105", "K106", "K107",
                 "K108", "K109", "K110", "K111", "K112", "K113", "K114", "K115", "K116", "K117", "K118", "K119", "K120", "K121",
                 "K122", "K122w", "K123", "K124", "K125", "K126", "K127", "K128", "K128w", "K129", "K130", "K131", "K132", "K133", "K134", "K135", "K136", "K137", "K138",
                 "K139", "K140", "K141w", "K142", "K143", "K144", "K145",
                 "K146w", "K147", "K148w", "K149", "K150w", "K151", "K152w", "K154", "K155", "K158w", "K159w", "K160w", "K161w",
                 "K162w", "K163", "K164", "K165", "K166",
                 "K167", "K168", "K169", "K170w", "K171", "K172", "K173", "K174", "K175", "K176w", "K177", "K178", "K179",
                 "K180", "K181", "K182", "K183w", "K184", "K185", "K186w", "K187",
                 # expert layer (expert_checks.py, 2026-10-27)
                 "K188", "K189", "K190", "K191", "K192", "K193", "K194", "K195", "K196", "K197", "K198", "K199", "K200",
                 "K201", "K202", "K203", "K204w", "K205", "K206", "K207", "K208", "K209", "K210", "K211", "K212", "K213",
                 "K214", "K215", "K216", "K217", "K218", "K219", "K220", "K221w",
                 "K222w",  # U-197 LLM citation capture (2026-10-28)
                 "K223", "K224", "K225", "K226", "K227", "K228w", "K229w",  # U-198 to U-204 citation plan (2026-10-29)
                 "K230",  # U-207 citation audit of all four engines (2026-10-29)
                 "K231", "K232",  # U-208 one read pass, U-209 phases closed in order (2026-10-30)
                 "K233", "K234", "K235", "K236", "K237w",  # U-210 to U-213 process checks (process_checks.py, 2026-11-02)
                 "K238",  # U-215 DevTools check of the ranking pages, step 3.0f (process_checks.py, 2026-11-08)
                 # U-216 to U-227 (process_checks.py, 2026-11-09): visual semantics, live links and facts, claim method, section
                 # value table, screenshots, YMYL gate, monitor, unknowns register, page-type fit, mock-up
                 "K239", "K240", "K241", "K242", "K243", "K244", "K245", "K246", "K247", "K248", "K249w", "K250", "K251",
                 "K252", "K253", "K254", "K255w", "K256",  # query_network.py (2026-11-30)
                 "K257",  # query_network.py owns_problems, ISSUE-126 (2026-12-07)
                 "K258", "K258w",  # [with conditions] tags and writer-cell conditions, ISSUE-129 (2026-12-07)
                 "K259",  # extractive summary = the rows' first sentences, ISSUE-146 (2026-12-08)
                 "K260", "K261", "K262"}  # process_checks.py: competitor C&P placed or own reason, U-137 by script, cluster C&P in the plan (ISSUE-153, 151b, 154)
PAGE_TYPES = ("Commercial", "Informational")
# Publication decision on every fact (U-48): verified says a source agrees; publish says whether and how the article may state it.
PUBLISH = ("state", "with conditions", "hold")
SECTIONS = ("Commercial", "Transactional", "Informational")  # package-page H2 order (U-25); FAQs follow as an H3 block in SC
FAQ_RE = re.compile(r"\bFAQs?\b|frequently asked", re.I)
QUESTION_RE = re.compile(r"^(Who|What|When|Where|Why|How|Which|Is|Are|Can|Could|Do|Does|Did|Should|Will|Would|Has|Have)\b", re.I)
FINAL_QUESTIONS = 6
# Writer cell (U-59): the short Article Methodology the writer reads. Skill thresholds, not lecture rules.
WRITER_MIN_LIMIT = 70        # a writer cell may always be this long, even under a small section word limit
QUOTE_MAX_WORDS = 8          # a quoted span longer than this is a model sentence (K129) unless it is fixed text
SENT_NEAR = 0.8              # word overlap at which two writer sentences in different rows count as the same sentence (K128w)
DATA_NEAR = 0.6              # word overlap at which two rows' non-commodity entries count as the same data point (K130)
WRITER_TAGS = ("[Passage, confirmed]", "[Passage, with conditions]", "[VERIFY]", "[our data]", "[DATA NEEDED]")
# Competitor read (U-58): what every full-body read of a competitor page records.
COMP_READ_FIELDS = ("url", "read", "words", "keyword_per_100", "avg_sentence_words", "openings", "repeats", "coverage_gaps",
                    "robotic_words", "intent_met", "schema", "aio_passages",
                    "language", "reading_level", "hard_words")  # U-84: the language read, measured with language_level.py
STYLE_FIELDS = ("avg_sentence_words", "keyword_per_100_max", "voice", "reading_level")
# Simple language (U-85): our page is written at B1–B2 unless the user chose another level. Skill thresholds, not CEFR standards:
# the longest average sentence each target band allows (the same numbers as language_level.py TARGETS).
READING_TARGETS = {"A2-B1": 14, "B1": 16, "B1-B2": 18, "B2": 20}
# Natural wording (U-49): a bare list of query verbs is not wording a reader uses; a row asks for at most this many quoted terms.
VERB_LIST_RE = re.compile(r"\b(visit|go|hike|trek|do|travel|walk|buy|get|use|try|order|book|hire|make|download|install|choose|find)\b\s*(,|/|or)\s*\b(visit|go|hike|trek|do|travel|walk|buy|get|use|try|order|book|hire|make|download|install|choose|find)\b\s*(,|/|or)\s*\b(visit|go|hike|trek|do|travel|walk|buy|get|use|try|order|book|hire|make|download|install|choose|find)\b", re.I)
MAX_REQUIRED_TERMS = 4
# Claim ownership (U-50): the ways a claim may appear outside its home row, each with a reason.
CLAIM_USES = ("reminder", "table", "passage", "comparison", "summary")
# Same-question rows (U-52): share of Section job words above which two rows are flagged (skill threshold, warning only).
JOB_OVERLAP = 0.6
JOB_STOP = {"a", "an", "the", "of", "and", "or", "in", "on", "for", "to", "with", "at", "by", "from", "is", "are", "how", "what",
            "this", "that", "it", "its", "which", "who", "whether", "reader", "readers", "section", "explain", "explains", "say", "says",
            "tell", "tells", "can", "do", "does", "be", "they", "their", "after", "before", "about", "newly", "knows", "decide", "know"}
# Writer-facing entries every section row carries in its steps (U-35). A row is often pasted alone into a chat, so they live in the steps.
BOUNDARY_STEPS = ("Section job:", "Already covered above:", "Do not repeat:", "Do not pre-answer:")
# Steps that only name what the section must NOT do: a word such as "table" inside them is not a format request (K97).
BOUNDARY_PREFIXES = ("already covered above:", "do not repeat:", "do not pre-answer:", "do not cover:", "boundaries:", "partial answer only:")
# A contrast phrase after a comma / semicolon / dash / bracket names what the row leaves out ("the January kit, not the itinerary
# highlights"); "it is not the winter solstice" (after a verb) is a fact and stays (ISSUE-131).
NEGATED_RE = re.compile(r"(?:^|[,;(—–])\s*(?:not|rather than|instead of)\s+(?:the|a|an|any|our|their)\b[^.;:,()—–]*", re.I)
# A step that only records how a value was checked. A competitor may be named here and nowhere else in the steps (U-46).
INTERNAL_PREFIX = "internal check:"


BRIEF_SHEETS = ["Content Brief", "Writer Rules", "Edit Map", "Competitor Read", "Why They Rank", "Centerpiece", "Row Data", "Link Plan",
                "Fact Register", "Claim Map", "Page-wide Terms", "Coverage", "Answer Trace", "Section Map", "Reference", "QA", "Final Check",
                "Data Ledger"]
# U-84 proof: the folder that holds the competitors' saved body texts (`text_file` of each read). Set by --texts, else the brief's folder.
TEXT_DIR = None
BRIEF_PATH = None  # the brief file being checked (process_checks K236 compares sibling briefs)
LAST_JUDGMENTS = []  # the synonym pairings extraction_checks accepted on the last run (judges.py packs them, K187)


BRIDGE_ANNOUNCE_RE = re.compile(r"next (heading|section|row|part) (takes up|covers|explains|answers|opens|picks up)|"
                                r"(leads?|hands? over|moves?|points?) (in)?to the next|sets? up the next|introduc\w* the next|"
                                r"walks? (the reader )?to the next|"
                                r"(heading|h[2-6]|section|row|part) (below|next) (says|answers|explains|covers|takes up|opens)|"
                                r"is the next stop", re.I)

# ISSUE-34 (the user's decision, 2026-12-08): a page no engine cites is a stated fact, not a failure: "not cited" (a competitor)
# or "no citation anywhere" (our own page). A placeholder such as "none taken" never stands in for it.
NOT_CITED_RE = re.compile(r"^\s*(not cited|no citation anywhere)\b", re.I)
PLACEHOLDER_RE = re.compile(r"^\s*(none\b|n/?a\b|nil\b|nothing\b|no passages?\b|-+\s*$|—)", re.I)


def aio_passages_problems(x):
    """K124: aio_passages holds the passages an engine took from the page, or says the page is not cited."""
    v, url = x.get("aio_passages"), str(x.get("url") or "")[:50]
    texts = [v] if isinstance(v, str) else [(e.get("passage") or e.get("note") or "") if isinstance(e, dict) else e
                                             for e in (v if isinstance(v, list) else [])]
    bad = [str(t) for t in texts if isinstance(t, str) and PLACEHOLDER_RE.match(t) and not NOT_CITED_RE.match(t)]
    return [f"{url}: aio_passages '{bad[0][:40]}' is a placeholder — write 'not cited' (a competitor) or 'no citation anywhere' "
            f"(our own page), or the passages an engine took"] if bad else []


def language_proof_problems(reads, st):
    """The language values of a full or partial read must be what language_level.py measures on the saved page text, so they
    cannot be typed or guessed. A blocked page records 'not available — <reason>' instead."""
    import language_level as LL
    p, keep = [], [str(k) for k in st.get("keep_terms") or []]
    for x in reads:
        tag = str(x.get("url"))[:50]
        if str(x.get("read") or "").lower() == "blocked":
            continue
        tf = str(x.get("text_file") or "").strip()
        if not tf:
            p.append(f"{tag}: text_file missing — save the page's body text and run language_level.py on it (U-84)")
            continue
        path = tf if os.path.isabs(tf) else os.path.join(TEXT_DIR or os.getcwd(), tf)
        if not os.path.exists(path):
            p.append(f"{tag}: text_file '{tf}' not found (pass --texts <folder>)")
            continue
        m = LL.analyse(open(path, encoding="utf-8", errors="replace").read(), keep)
        if str(x.get("language") or "").strip() != m["language"]:
            p.append(f"{tag}: language '{x.get('language')}' ≠ script '{m['language']}'")
        if str(x.get("reading_level") or "").split(" ")[0] != m["reading_level"].split(" ")[0]:
            p.append(f"{tag}: reading_level '{x.get('reading_level')}' ≠ script '{m['reading_level']}'")
        hw = [str(w).lower() for w in x.get("hard_words") or []]
        typed = [w for w in hw if w not in m["hard_words"]]
        missed = [w for w in m["hard_words"][:5] if w not in hw]
        if typed or missed:
            p.append(f"{tag}: hard_words differ from the script" + (f" — not on the page's list: {cut(typed, 5)}" if typed else "")
                     + (f" — the script's top words missing: {missed}" if missed else ""))
        try:
            ok_w = abs(int(x.get("words")) - m["words"]) <= max(5, m["words"] // 100)
        except (TypeError, ValueError):
            ok_w = False
        if not ok_w:
            p.append(f"{tag}: words {x.get('words')} ≠ script count {m['words']}")
    return p


ROWS_MAX = 3  # K257w: a skill threshold


def repeat_across_rows(data, rows, add):
    """K257w (ISSUE-226): a source or a fact's number in the steps of many rows is written again in every one of them."""
    import draft_check as DC
    texts = [" ".join(positive_steps(r)) for r in rows]
    nums = [{v for v, _u in DC.numbers(t)} for t in texts]
    over = []
    for n in sorted(DC.source_names(data)):
        hit = sum(bool(re.search(r"(?<!\w)" + re.escape(n) + r"(?!\w)", t)) for t in texts)
        if hit > ROWS_MAX:
            over.append(f"source '{n}' in {hit} rows")
    values = {v for f in data.get("facts") or [] if isinstance(f, dict)
              for v, u in DC.numbers(str(f.get("value") or "")) if float(v) > 10 and DC.significant(v, u)}  # small counts name different facts (D02)
    for v in sorted(values):
        hit = sum(v in x for x in nums)
        if hit > ROWS_MAX:
            over.append(f"value {v} in {hit} rows")
    if over:
        add("K257w", False, f"in more than {ROWS_MAX} rows — write it in full in one home row; the other rows get a reminder without "
                            "the number or the source: " + "; ".join(cut(over, 20)), severity="warn")


def positive_steps(row):
    """The steps that tell the writer what to write. A term named only inside a boundary or prohibition is not placed (Step 5.6, U-43),
    and an 'Internal check:' step records our own verification, so it never places or answers anything (U-46)."""
    return [str(x) for x in row.get("steps") or [] if not str(x).strip().lower().startswith(BOUNDARY_PREFIXES + (INTERNAL_PREFIX,))]


def has_term(term, hay):
    """A term is used when it appears as whole words, a plural ending (s / es) allowed: 'frost' is not in 'frostbite' (ISSUE-130)."""
    return bool(re.search(r"(?<!\w)" + re.escape(term) + r"(?:e?s)?(?!\w)", hay))


def term_forms(term):
    """The written forms of a KD term (ISSUE-132): the whole term, each '/' part without its brackets, and a bracket's text only
    when it starts with a capital ('(AMS)', '(Gorak Shep)'); a lowercase bracket like '(good)' is a qualifier, not another name."""
    t = re.sub(r"\s+", " ", str(term or "")).strip()
    forms = [t] + re.sub(r"\([^)]*\)", " ", t).split("/")
    forms += [p for inner in re.findall(r"\(([^)]*)\)", t) for p in inner.split("/") if p.strip()[:1].isupper()]
    return {f.strip().lower() for f in forms if f.strip()}


_T = r"([-−]?\d+(?:\.\d+)?)\s*°\s*"
TEMP_PAIR_RE = re.compile(_T + r"C(?:\s*(?:to|–)\s*" + _T + r"C)?\s*\(\s*" + _T + r"F(?:\s*(?:to|–)\s*" + _T + r"F)?\s*\)")


def temp_pair_problems(text):
    """Each written °F equals the written °C × 9/5 + 32, rounded half up (ISSUE-135): '-19°C (-3°F)' is wrong, -19°C is -2°F."""
    p = []
    for m in TEMP_PAIR_RE.finditer(str(text)):
        c1, c2, f1, f2 = m.groups()
        for c, f in ((c1, f1), (c2, f2)):
            if c is None or f is None:
                continue
            d = len(f.split(".")[1]) if "." in f else 0
            want = math.floor((float(c.replace("−", "-")) * 9 / 5 + 32) * 10 ** d + 0.5) / 10 ** d
            if abs(want - float(f.replace("−", "-"))) > 1e-9:
                p.append(f"{m.group(0)}: {c}°C is {want:.{d}f}°F")
    return p


COND_TAG_RE = re.compile(r"([^:;\[\]]*)\[with conditions([^\]]*)\]", re.I)
COND_STOP = {"the", "and", "for", "not", "can", "are", "was", "but", "its", "with", "from", "this", "that", "only", "all", "any"}


def words_near(cond, hay):
    """A paraphrase keeps the conditions when at least half of their content words are in the writer cell (ISSUE-129).
    shortcut: 50% word overlap, no stemming or synonyms; upgrade if K258w warns on real paraphrases."""
    w = {x for x in re.findall(r"\w+", cond.lower()) if len(x) > 2 and x not in COND_STOP}
    return bool(w) and sum(x in hay for x in w) * 2 >= len(w)


def is_faq_container(row):
    return base_level(row.get("level")) == "H3" and bool(FAQ_RE.search(str(row.get("vector") or ""))) and row.get("zone") == "SC"


def writer_cell(row):
    """The Article Methodology cell the writer reads (U-59): this section's decisions only, in plain language.
    The full `steps` stay in the brief for the checks and go to the Row Data sheet; the generic rules are on the Writer Rules sheet."""
    w = row.get("writer") or {}
    if not w:
        return ""
    out = []
    if row.get("word_limit") not in (None, ""):
        out.append(f"Max {row.get('word_limit')} words.")
    if str(w.get("answers") or "").strip():
        out.append("Answers: " + str(w["answers"]).strip())
    if str(w.get("not_here") or "").strip():
        out.append("Not here: " + str(w["not_here"]).strip())
    plan = [str(p).strip() for p in w.get("plan") or [] if str(p).strip()]
    if plan:
        out.append("Plan:")
        out += [f"{i}. {p}" for i, p in enumerate(plan, 1)]
    terms = [str(t).strip() for t in w.get("terms") or [] if str(t).strip()]
    if terms:
        out.append("Terms: " + ", ".join(terms))
    return "\n".join(out)


VISUAL_KINDS = ("facts box", "table", "list", "image", "chart", "none")
FACTS_BOX_FIELDS = ("duration", "altitude", "season", "price", "group", "start", "end")  # a trek's Root attributes (the first project)
# U-64 (2026-10-21, universal): with a ledger the facts box columns are the entity class's Root attributes; without Root
# attributes in the data, a column counts when it names one of these common facts of any niche
FACTS_BOX_COMMON = FACTS_BOX_FIELDS + ("cost", "time", "size", "weight", "capacity", "warranty", "guarantee", "delivery", "users",
                                       "storage", "rating", "location", "visits", "trial", "version", "material", "dimensions",
                                       "speed", "battery", "coverage", "length", "distance", "plan", "fee", "hours")
FACTS_BOX_MIN = 4


def facts_box_columns(columns, attributes, entity_words=()):
    """(matched columns, Root attributes, basis) for U-64: a column counts when it shares a word with a Root attribute of the
    entity class (from the ledger), or, without Root attributes, when it names a common fact (FACTS_BOX_COMMON)."""
    def cw(s):
        return {w[:-1] if len(w) > 4 and w.endswith("s") else w for w in re.findall(r"[a-z0-9]+", str(s).lower())
                if w not in STOP_WORDS and len(w) > 2} - set(entity_words)
    roots = [str(a.get("attribute") or a.get("item") or "") for a in attributes or [] if str(a.get("type") or "").lower() == "root"]
    cols = [str(c) for c in columns or [] if str(c).strip()]
    if roots:
        rw = [cw(r) for r in roots]
        return [c for c in cols if any(cw(c) & x for x in rw)], roots, "root"
    common = {w[:-1] if w.endswith("s") and len(w) > 4 else w for w in FACTS_BOX_COMMON}
    return [c for c in cols if cw(c) & common or any(f in c.lower() for f in FACTS_BOX_COMMON)], [], "common"
STOP_WORDS = {"a", "an", "the", "of", "to", "in", "on", "for", "and", "or", "at", "by", "with", "from", "is", "are"}


def visual_cell(row):
    """The Visual Semantics cell (U-63 to U-66): one component per row, built from the row's `visual` field."""
    v = row.get("visual") or {}
    if not v:
        return ""
    kind = str(v.get("component") or "").strip().lower()
    if kind == "none":
        return "None: " + str(v.get("none_reason") or "").strip()
    out = [f"{kind.capitalize()}: {str(v.get('purpose') or '').strip()}".rstrip()]
    cols = [str(c).strip() for c in v.get("columns") or [] if str(c).strip()]
    if cols:
        out.append("Columns: " + " | ".join(cols))
    if str(v.get("spec") or "").strip():
        out.append("Rows / items: " + str(v["spec"]).strip())
    vals = [str(x).strip() for x in v.get("values") or [] if str(x).strip()]
    if vals:
        out.append("Values (from the Fact Register, word for word): " + "; ".join(vals))
    if str(v.get("before") or "").strip():
        out.append("Sentence before: " + str(v["before"]).strip())
    if str(v.get("after") or "").strip():
        out.append("Sentence after: " + str(v["after"]).strip())
    img = _image(v)
    if img:
        out.append(f"Image file: {str(img.get('file') or '').strip()} | Alt: {str(img.get('alt') or '').strip()}")
        if str(img.get("qualified_by") or "").strip():
            out.append("Qualified by: " + str(img["qualified_by"]).strip())
    if str(v.get("placement") or "").strip():
        out.append("Placement: " + str(v["placement"]).strip())
    return "\n".join(out)


def _image(v):
    return v["image"] if isinstance(v.get("image"), dict) else {}


def _visual_strings(v):
    out = []
    for k, x in (v or {}).items():
        if isinstance(x, dict):
            out += _visual_strings(x)
        elif isinstance(x, list):
            out += [str(y) for y in x]
        else:
            out.append(str(x))
    return out


def visual_checks(data, rows, add):
    """U-63 to U-66: the Visual Semantics column. User methodology on top of the lectures; it changes no lecture rule."""
    page = data.get("page") or {}
    facts = data.get("facts") or []
    showable = {norm(str(f.get("value") or "")) for f in facts if str(f.get("publish") or "") in ("state", "with conditions")}
    held = {norm(str(f.get("value") or "")) for f in facts if str(f.get("publish") or "") == "hold" or str(f.get("status") or "") != "verified"}

    # K131 (U-63): one component per row, none with a reason, SC without tables, no links, no restated Plan point.
    p = []
    for i, r in enumerate(rows):
        lab = f"row {i+1} ({str(r.get('vector') or '')[:40]})"
        v = r.get("visual")
        if not isinstance(v, dict) or not v:
            p.append(f"{lab}: no `visual` field")
            continue
        kind = str(v.get("component") or "").strip().lower()
        if kind not in VISUAL_KINDS:
            p.append(f"{lab}: component '{kind}' is not one of {VISUAL_KINDS}")
            continue
        if kind == "none" and not str(v.get("none_reason") or "").strip():
            p.append(f"{lab}: component none needs `none_reason`")
        if is_faq_container(r) and kind != "none":
            p.append(f"{lab}: the FAQs container carries no visual")
        if r.get("zone") == "SC" and kind in ("table", "facts box"):
            p.append(f"{lab}: supplementary rows use paragraphs, not a {kind} (L43-05)")
        if any(URL_IN_STEP_RE.search(x) for x in _visual_strings(v)):
            p.append(f"{lab}: a link or URL in the visual cell")
        plan = [str(x) for x in ((r.get("writer") or {}).get("plan") or [])]
        for line in visual_cell(r).splitlines():
            body = line.split(":", 1)[-1]
            if len(_words(body)) >= 6 and any(_overlap(_words(body), _words(pl)) >= 0.7 for pl in plan):
                p.append(f"{lab}: visual restates a Plan point of the Article Methodology: '{body.strip()[:60]}'")
    add("K131", not p, "; ".join(cut(p, 20)) + (f" … {len(p) - 20} more" if len(p) > more_at(20) else "") if p else
        f"{len(rows)} rows carry one visual component each, none restating its Article Methodology")

    # K132 (U-64): facts box on the package / head-term H1; shown values only from publishable facts.
    p = []
    needs_box = str(page.get("page_type") or "") == "Commercial" or bool(page.get("owns_head_term"))
    h1 = next((r for r in rows if base_level(r.get("level")) == "H1"), None)
    if needs_box and h1 is not None:
        v = h1.get("visual") or {}
        if str(v.get("component") or "").lower() != "facts box":
            p.append("the H1 row of a package page or head-term owner page needs a facts box")
        else:
            ent = re.findall(r"[a-z0-9]+", str(page.get("central_entity") or "").lower())
            have, roots, basis = facts_box_columns(v.get("columns") or [], data.get("attributes") or [], ent)
            if len(have) < FACTS_BOX_MIN:
                if basis == "root":
                    p.append(f"facts box columns name {len(have)} of the entity class's Root attributes (need at least "
                             f"{FACTS_BOX_MIN}; Root attributes in the ledger: {', '.join(roots[:12])})")
                else:
                    p.append(f"facts box columns name {len(have)} common facts (need at least {FACTS_BOX_MIN}; no Root attributes "
                             f"in the data, so a column counts when it names a fact such as {', '.join(FACTS_BOX_COMMON[:10])} …)")
    cond = {norm(str(f.get("value") or "")): str(f.get("conditions") or "").strip() for f in facts
            if str(f.get("publish") or "") == "with conditions"}
    homes = []  # U-50: a claim's value appears outside its home row only as a declared use
    for c in data.get("claims") or []:
        allowed = {str(c.get("home_row"))} | {str(u.get("row")) for u in c.get("uses") or []
                                               if str(u.get("use") or "").strip().lower() in ("table", "summary")}
        homes.append(([norm(str(m)) for m in c.get("markers") or [] if str(m).strip()], allowed, str(c.get("claim") or "")[:40]))
    for i, r in enumerate(rows):
        v = r.get("visual") or {}
        text = norm(visual_cell(r))
        for val in v.get("values") or []:
            nv = norm(str(val))
            if nv in held and nv not in showable:
                p.append(f"row {i+1}: '{val}' is a hold or unverified fact and is never shown in a visual")
                continue
            if nv not in showable:
                p.append(f"row {i+1}: '{val}' is not a publishable value in `facts`")
                continue
            if cond.get(nv) and norm(cond[nv]) not in text:
                p.append(f"row {i+1}: '{val}' is a 'with conditions' fact; its conditions ({cond[nv][:40]}) appear in the visual too (U-48)")
            for markers, allowed, claim in homes:
                if nv in markers and str(i + 1) not in allowed:
                    p.append(f"row {i+1}: '{val}' belongs to claim '{claim}'; declare this row as its 'table' or 'summary' use (U-50)")
    add("K132", not p, "; ".join(cut(p, 20)) or ("facts box present; every visual value is a publishable fact" if needs_box else
                                              "every visual value is a publishable fact"))

    # K133 (U-65, U-66): units, lecture structure of each component, no repeated component on neighbouring H2s.
    p, warn = [], []
    prev_h2 = None
    for i, r in enumerate(rows):
        v = r.get("visual") or {}
        kind = str(v.get("component") or "").strip().lower()
        lab = f"row {i+1}"
        for val in v.get("values") or []:
            sv = str(val)
            if re.search(r"\d", sv) and not re.search(r"[A-Za-z$€£₹%°]", sv):
                p.append(f"{lab}: value '{sv}' has no unit or currency")
        if kind in ("table", "facts box"):
            if len([c for c in v.get("columns") or [] if str(c).strip()]) < 2:
                p.append(f"{lab}: a {kind} names its columns (L14-02)")
            for side in ("before", "after"):
                if not str(v.get(side) or "").strip():
                    p.append(f"{lab}: a {kind} names the sentence {side} it (L14-02)")
            if re.search(r"\bwait|data needed", str(v.get("status") or ""), re.I):
                p.append(f"{lab}: the {kind} is not ready (status: {str(v.get('status'))[:60]})")
            # shortcut: counts values only, so a table with one value per column but missing rows still passes; upgrade to a cell grid if that bites.
            data_cols = [c for c in (v.get("columns") or [])[1:] if str(c).strip()]
            if kind == "table" and v.get("values") and len(v["values"]) < len(data_cols):
                p.append(f"{lab}: the table names {len(data_cols)} data columns but has {len(v['values'])} values; a named column is left empty")
        if kind in ("list", "chart") and not str(v.get("before") or "").strip():
            p.append(f"{lab}: a {kind} names the complete sentence that introduces it (L43-03)")
        if kind in ("image", "chart"):
            img = _image(v)
            if v.get("image") and not img:
                p.append(f"{lab}: image is written as {{'file', 'alt', 'qualified_by'}}, not as {type(v['image']).__name__}")
            fn = [w for w in re.split(r"[-_\s.]+", re.sub(r"\.(jpe?g|png|webp|svg)$", "", str(img.get("file") or "").lower())) if w]
            if not fn:
                p.append(f"{lab}: image file name missing (L10-02)")
            elif len(fn) > 3 or any(w in STOP_WORDS for w in fn):
                p.append(f"{lab}: image file name '{img.get('file')}' needs at most three words and no stop words (L10-02, L32-01)")
            if not str(img.get("alt") or "").strip():
                p.append(f"{lab}: image alt text missing (L10-03, L32-02)")
            if not str(img.get("qualified_by") or "").strip():
                p.append(f"{lab}: the adjacent sentence that qualifies the image is missing (L67-03)")
        if base_level(r.get("level")) == "H2":
            if prev_h2 and kind not in ("none", "") and kind == prev_h2:
                warn.append(f"{lab}: same component ({kind}) as the previous H2 (L47-01)")
            prev_h2 = kind
    # L21-03 exact units: a °F written next to a °C is that °C converted (ISSUE-135). Competitor reads are quotes, not checked.
    for i, r in enumerate(rows):
        p += [f"row {i+1}: {x}" for x in dict.fromkeys(temp_pair_problems(_strings(r)))]
    for f in data.get("facts") or []:
        if str(f.get("status") or "") == "verified":
            p += [f"fact '{f.get('entity')} | {f.get('attribute')}': {x}"
                  for x in dict.fromkeys(temp_pair_problems(f"{f.get('value') or ''} {f.get('conditions') or ''}"))]
    chart_q = [str(q.get("query")) for q in data.get("queries") or [] if "chart" in str(q.get("query") or "").lower()
               and not str(q.get("placed_in") or "").strip().upper().startswith(("DROP", "OTHER"))]  # ISSUE-110: placed elsewhere
    if chart_q and not any(str((r.get("visual") or {}).get("component") or "").lower() == "chart" for r in rows):
        p.append(f"queries with 'chart' ({', '.join(chart_q[:3])}) need a chart image (L63-03)")
    add("K133", not p, "; ".join(cut(p, 20)) or "every visual names its units, columns, surrounding sentences and image details")
    if warn:
        add("K133w", False, "; ".join(warn), severity="warn")


CP_METHODS = ("screenshot", "browser", "fetch order", "competitor read")  # "competitor read": taken from step 3.0, never fetched again (U-208)
MAX_FULL_READ_COMPETITORS = 5  # U-58: the user's limit (2026-11-13, was 4 from 2026-10-30): the top 5 USA ranking competitors read in full
CP_MIN_COMPETITORS = 8  # Koray: 8 to 10 ranking competitors (skill threshold from the podcast, not a lecture rule)


def _cp_norm(x):
    return re.sub(r"\s+", " ", str(x or "").strip().lower())


def centerpiece_checks(data, rows, add):
    """U-67, U-68: centerpiece research and decision. User methodology on top of the lectures; it changes no lecture rule."""
    page = data.get("page") or {}
    cp = data.get("centerpiece") or {}
    # K134 (U-67): intents from the ledger, 8-10 competitors read above the fold, common elements listed.
    p = []
    if not cp:
        add("K134", False, "no `centerpiece` — run the centerpiece research (Step 3, 0b)")
        add("K135", False, "no `centerpiece` decision")
        return
    intents = [_cp_norm(i) for i in cp.get("intents") or [] if _cp_norm(i)]
    if not intents:
        p.append("centerpiece.intents is empty (query augmentation)")
    pool = " ".join(_cp_norm(q.get("query")) for q in data.get("queries") or []) + " " + \
        " ".join(_cp_norm(a.get("attribute") or a.get("name")) for a in data.get("attributes") or [])
    if pool.strip():
        for i in intents:
            if not all(w in pool for w in i.split() if len(w) > 2):
                p.append(f"intent '{i}' is not traceable to a ledger query or attribute")
    comps = cp.get("competitors") or []
    if len(comps) < CP_MIN_COMPETITORS and not str(cp.get("fewer_reason") or "").strip():
        p.append(f"{len(comps)} competitors read above the fold; need {CP_MIN_COMPETITORS} to 10 or a `fewer_reason`")
    counts = {}
    for c in comps:
        u = str(c.get("url") or "")
        if not u:
            p.append("a centerpiece competitor has no url"); continue
        if _cp_norm(c.get("method")) not in CP_METHODS:
            p.append(f"{u[:50]}: method must be one of {CP_METHODS}")
        els = {_cp_norm(e) for e in c.get("elements") or [] if _cp_norm(e)}
        if not els:
            p.append(f"{u[:50]}: no above-the-fold elements recorded")
        for e in els:
            counts[e] = counts.get(e, 0) + 1
    common = {_cp_norm(e) for e in cp.get("common") or []}
    need = sorted(e for e, n in counts.items() if comps and n * 2 >= len(comps))
    miss = [e for e in need if e not in common]
    if miss:
        p.append(f"elements shown by at least half the competitors but not in centerpiece.common: {', '.join(miss)}")
    add("K134", not p, "; ".join(cut(p, 15)) or f"{len(intents)} intents; {len(comps)} competitors read above the fold; {len(common)} common elements")

    # K135 (U-68): the decision.
    p = []
    els = cp.get("elements") or []
    used = {_cp_norm(e.get("element")) for e in els}
    dropped = {_cp_norm(d.get("element")) for d in cp.get("drop") or [] if str(d.get("reason") or "").strip()}
    if not els:
        p.append("centerpiece.elements is empty")
    for e in els:
        if _cp_norm(e.get("intent")) not in intents:
            p.append(f"element '{e.get('element')}' serves no listed intent")
    covered = set(used) | {_cp_norm(c) for e in els for c in e.get("covers") or []}
    for e in sorted(common):
        hit = e in covered or any(set(e.split()) <= set(u.split()) for u in used)
        if not hit and e not in dropped:
            p.append(f"common element '{e}' is neither used nor dropped with a reason")
    pl = cp.get("placement") or {}
    for f in ("position", "centrality", "size"):
        if not str(pl.get(f) or "").strip():
            p.append(f"placement.{f} is missing")
    if str(pl.get("position") or "") and "above the fold" not in _cp_norm(pl.get("position")):
        p.append("placement.position must be above the fold")
    needs_box = str(page.get("page_type") or "") == "Commercial" or bool(page.get("owns_head_term"))
    if needs_box and "facts box" not in used:
        p.append("this page carries the H1 facts box (U-64); the centerpiece includes it")
    mon = cp.get("monitor") or {}
    for f in ("metrics", "review_after", "trigger"):
        if mon.get(f) in (None, "", []):
            p.append(f"monitor.{f} is missing")
    if any(URL_IN_STEP_RE.search(x) for x in _visual_strings({k: v for k, v in cp.items() if k not in ("competitors",)})):
        p.append("a link or URL in the centerpiece decision")
    add("K135", not p, "; ".join(cut(p, 15)) or f"centerpiece of {len(els)} elements above the fold; every common element used or dropped; monitor set")


PLACE_ATTRS = ("temperature", "rainfall", "snowfall", "weather", "visibility", "oxygen", "wind")
# U-108: the values aio_audit.py writes per sentence (ledger.py aio-import copies them onto the items)
AIO_MATCH_TYPES = ("copy", "close", "paraphrase", "abstract", "none", "blocked")
AIO_FORMATS = ("paragraph", "list item", "table cell", "none", "blocked")
AIO_POSITIONS = ("top", "middle", "bottom", "none", "blocked")
# U-109: a fact source that is the AI Overview itself ("AI Overview", "Google AI Overview text", "AIO")
AIO_ONLY_SOURCE_RE = re.compile(r"^\s*(the\s+)?(google'?s?\s+)?(ai\s+overviews?|aio)(\s+(text|answer|sentence|summary|says))?\s*[.:]?\s*$", re.I)
RANGE_RE = re.compile(r"\d[\d,.]*\s*(?:[A-Za-z°%$€£₹]+\s*)?(?:to|–|-)\s*[A-Za-z$€£₹]*\s*\d")
# U-119: attributes whose value changes over time (a fee, a rule, a departure); the page prints when each was last checked
CHANGING_ATTR_RE = re.compile(r"\b(fees?|prices?|costs?|permits?|rules?|regulations?|requirements?|departures?|opening|closing|"
                              r"visas?|schedules?|timetables?|rates?|tariffs?)\b", re.I)
CHECKED_DATE_RE = re.compile(r"^\s*(\d{4}-\d{2}(-\d{2})?|(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.? \d{4})\s*$", re.I)


def aio_citation_checks(data, rows, add, ledger=None):
    """U-69 to U-71: AI Overview citation methodology. User methodology on top of the lectures; it changes no lecture rule."""
    def low(x):
        return re.sub(r"\s+", " ", str(x or "")).strip().lower()
    passages = [(i + 1, low(x)) for i, r in enumerate(rows) for x in passage_parts(r)]

    # K136 (U-69): every AI Overview sentence says whether it was cited; an uncited one is an open slot in its owner row.
    p, nopen = [], 0
    for src in (ledger or {}).get("sources", []):
        if src.get("kind") != "aio":
            continue
        for it in src.get("items", []):
            cited, pl = low(it.get("cited")), str(it.get("placed_in") or "").strip()
            lab = f"AI Overview sentence '{str(it.get('item'))[:50]}'"
            if cited not in ("yes", "no"):
                p.append(f"{lab}: cited must be yes or no")
                continue
            if cited != "no":
                continue
            nopen += 1
            if pl.upper().startswith(("DROP", "GAP", "REF")) or not pl:
                p.append(f"{lab}: uncited = open slot; place it in a row or send it to its owner page (found '{pl}')")
                continue
            if pl.isdigit() and 1 <= int(pl) <= len(rows):
                for e in str(it.get("eav") or "").split(";"):
                    parts = [low(x) for x in e.split("|")]
                    if len(parts) != 3:
                        continue
                    if not any(rn == int(pl) and parts[1] in s_ and "open slot" in s_ for rn, s_ in passages):
                        p.append(f"row {pl}: the Passage step for '{parts[1]}' must say 'Open slot' (uncited in the AI Overview)")
                r_ = rows[int(pl) - 1]
                if r_.get("writer") and "open slot" not in low(writer_cell(r_)):
                    p.append(f"row {pl}: the writer cell names the open slot too (U-60: the writer reads only this cell)")
    add("K136", not p, "; ".join(cut(p, 20)) or f"every AI Overview sentence records cited; {nopen} open slot(s) placed with an 'Open slot' Passage step")

    # K137 (U-70): facts about conditions at a place carry place and altitude, and their Passage steps name the place.
    p = []
    for n_, f in enumerate(data.get("facts") or [], 1):
        att = low(f.get("attribute"))
        if not any(a in att for a in PLACE_ATTRS):
            continue
        lab = f"fact {n_} ({f.get('entity')} / {f.get('attribute')})"
        place = low(f.get("place"))
        if not place:
            p.append(f"{lab}: a condition at a place records `place`")
            continue
        # U-70 (2026-10-21, universal): the place's measure that changes the value — altitude where height changes it (always
        # for oxygen), else a place_measure (city, area, floor, distance) or altitude_na with a reason
        alt, pm, na = (str(f.get(k) or "").strip() for k in ("altitude", "place_measure", "altitude_na"))
        if "oxygen" in att and not alt and not na:
            p.append(f"{lab}: oxygen depends on height — record `altitude` of {f.get('place')} (or `altitude_na` with a reason)")
        elif not (alt or pm or na):
            p.append(f"{lab}: record the place's measure: `altitude` (height changes the value), `place_measure` (city, area, "
                     f"floor, distance) or `altitude_na` with a reason")
        mine = [(rn, s_) for rn, s_ in passages if att in s_ and (low(f.get("entity")) in s_ or low(f.get("value")) in s_)]
        for rn, s_ in mine:
            if place not in s_:
                p.append(f"row {rn}: the Passage step for {lab} names the place '{f.get('place')}'")
    add("K137", not p, "; ".join(cut(p, 20)) or "every condition-at-a-place fact names its place and its measure in its Passage steps")

    # K138 (U-71): a range is published only with its reason as conditions.
    p = []
    for n_, f in enumerate(data.get("facts") or [], 1):
        val = str(f.get("value") or "")
        if not RANGE_RE.search(val):
            continue
        pub = low(f.get("publish"))
        if pub == "state":
            p.append(f"fact {n_} ({f.get('entity')} / {f.get('attribute')}): the range '{val}' is published 'with conditions' that give its reason, not 'state'")
    add("K138", not p, "; ".join(cut(p, 20)) or "every published range carries its reason as conditions")

    # K142 (U-108): every AI Overview sentence carries aio_audit.py's per-sentence read; the brief records the pattern.
    p, n_ = [], 0
    for src in (ledger or {}).get("sources", []):
        if src.get("kind") != "aio":
            continue
        for it in src.get("items", []):
            if str(it.get("placed_in") or "").strip().upper().startswith("DROP"):
                continue
            n_ += 1
            lab = f"AI Overview sentence '{str(it.get('item'))[:50]}'"
            mt, sf, sp = low(it.get("match_type")), low(it.get("source_format")), low(it.get("source_position"))
            if mt not in AIO_MATCH_TYPES:
                p.append(f"{lab}: match_type '{mt}' — run aio_audit.py with S1:/CITED: blocks and `ledger.py aio-import` (U-108)")
                continue
            if sf not in AIO_FORMATS or sp not in AIO_POSITIONS:
                p.append(f"{lab}: source_format / source_position missing or unknown ('{sf}', '{sp}') — from aio_audit.py")
            if mt == "blocked" and not low(it.get("reason")) and not low(it.get("note")):
                p.append(f"{lab}: its cited pages were not read — save them (--html) or write why in `reason`")
    if n_:
        pat = data.get("aio_pattern") or {}
        if not isinstance(pat, dict) or not pat.get("format") or not pat.get("position"):
            p.append("aio_pattern (format and position counts from aio_audit.py's pattern) is missing in the brief")
        elif not str(pat.get("passage_style") or "").strip():
            p.append("aio_pattern.passage_style is empty — say how the Passage steps follow the pattern (U-106, U-107, U-111)")
    add("K142", not p, "; ".join(cut(p, 20)) or (f"{n_} AI Overview sentences carry their cited-passage read; pattern recorded" if n_ else
                                             "no AI Overview sentences in the ledger"))

    # K143 (U-109): the AI Overview is never the source of a value; every sentence records drift.
    p = []
    for n_f, f in enumerate(data.get("facts") or [], 1):
        if AIO_ONLY_SOURCE_RE.match(str(f.get("source") or "")):
            p.append(f"fact {n_f} ({f.get('entity')} / {f.get('attribute')}): source '{f.get('source')}' is the AI Overview itself — "
                     f"name the cited page's passage, a primary body or the site's own data")
    for src in (ledger or {}).get("sources", []):
        if src.get("kind") != "aio":
            continue
        for it in src.get("items", []):
            if str(it.get("placed_in") or "").strip().upper().startswith("DROP"):
                continue
            lab = f"AI Overview sentence '{str(it.get('item'))[:50]}'"
            d_ = low(it.get("drift"))
            if not d_:
                p.append(f"{lab}: drift missing — 'none' or what Google changed against the cited passage (U-109)")
            elif d_ == "none" and str(it.get("numbers_not_in_source") or "").strip():
                p.append(f"{lab}: drift 'none', but its numbers {it.get('numbers_not_in_source')} are not in the cited passage — "
                         f"say what changed (ranges joined, top of a range, number changed, not on the page)")
    add("K143", not p, "; ".join(cut(p, 20)) or "no fact takes its value from the AI Overview text; every AI Overview sentence records drift")

    # K144 (U-119): a published fact that changes over time carries a real check date, and its Passage steps print it.
    p, n_ = [], 0
    for n_f, f in enumerate(data.get("facts") or [], 1):
        if low(f.get("publish")) == "hold" or not CHANGING_ATTR_RE.search(str(f.get("attribute") or "")):
            continue
        n_ += 1
        lab = f"fact {n_f} ({f.get('entity')} / {f.get('attribute')})"
        if not CHECKED_DATE_RE.match(str(f.get("last_checked") or "")):
            p.append(f"{lab}: last_checked '{f.get('last_checked') or ''}' is not a date (YYYY-MM-DD, YYYY-MM or 'Oct 2026') — "
                     f"a changing value is published only with the date it was re-checked (U-119, U-89)")
        att, ent, val = low(f.get("attribute")), low(f.get("entity")), low(f.get("value"))
        for rn, s_ in passages:
            if att and att in s_ and ((ent and ent in s_) or (val and val in s_)) and "last checked" not in s_:
                p.append(f"row {rn}: the Passage step for {lab} must say 'last checked <month year>' so the page prints the date")
    add("K144", not p, "; ".join(cut(p, 20)) or (f"{n_} changing facts carry their check date and print it" if n_ else
                                             "no published fact with a changing value"))


def writer_sentences(cell):
    """Sentences of a writer cell, without the fixed scaffolding (word limit line, labels, Terms line, tags)."""
    out = []
    for line in cell.splitlines():
        s = line.strip()
        if not s or s == "Plan:" or s.startswith(("Max ", "Terms:")):
            continue
        s = re.sub(r"^(\d+\.|Answers:|Not here:)\s*", "", s)
        for t in WRITER_TAGS:
            s = s.replace(t, "")
        for part in re.split(r"(?<=[.;!?])\s+", s):
            words = re.findall(r"[a-z0-9]+", part.lower())
            if len(words) >= 5:
                out.append((part.strip(), words))
    return out


BOOL_Q = re.compile(r"^(Is|Are|Can|Could|Do|Does|Did|Should|Will|Would|Has|Have)\b")
STOPW = set("what how why when where which who is are do does can should the a an of to for on in at by with from and or your you "
            "there any each it its this that be than".split())
MC_SHARE_MIN = 0.5      # L22-01 "most of the document" (the skill threshold 70-80% is reported, under 50% fails)
H2_MAX = 12             # L47-01 "few H2s": skill threshold
TOP_ROWS = 10           # L23-04 "top 9-10 headings"


def _cw(s):
    return [w for w in re.findall(r"[a-z0-9]+", str(s).lower()) if w not in STOPW and len(w) > 2]


def lecture_brief_checks(data, rows, ledger, add):
    """Batch 3 (2026-10-18): the measurable part of 17 lecture review rules in the brief. Each rule stays on the review
    list (PARTIAL_AUTO) for what no script can judge; checks ending in w are warnings because their measure is approximate."""
    page = data.get("page") or {}
    lv = [base_level(r.get("level")) for r in rows]
    head = [str(r.get("vector") or "") for r in rows]
    zone = [str(r.get("zone") or "") for r in rows]
    entity = str(page.get("central_entity") or "")
    h1 = head[0] if rows else ""
    info = str(page.get("page_type") or "").lower().startswith("info")
    # K146w L18-01: informational headings are direct questions
    if info:
        bad = [f"row {i}" for i, (h, l) in enumerate(zip(head, lv), 1) if l in ("H2", "H3", "H4") and not h.strip().endswith("?")]
        add("K146w", not bad, ("headings that are not questions: " + ", ".join(cut(bad, 12))) if bad else "every informational heading is a question",
            severity="warn")
    # K147 L17-01: a root document's H1 names the Central Entity
    if str(page.get("role") or "").lower() == "root":
        ok = bool(entity) and entity.lower() in h1.lower()
        add("K147", ok, f"root H1 names '{entity}'" if ok else f"root H1 '{h1[:60]}' does not name the Central Entity '{entity}'")
    # K148w L04-02: the CSI predicate's words sit near the top (H1, first two rows' headings and steps)
    csi = _cw(page.get("csi_predicate") or "")
    if csi:
        top = " ".join(head[:3] + [" ".join(map(str, r.get("steps") or [])) for r in rows[:2]]).lower()
        hit = [w for w in csi if w in top]
        add("K148w", len(hit) >= max(1, len(csi) // 2), f"CSI predicate words near the top: {len(hit)}/{len(csi)} ({', '.join(csi)})",
            severity="warn")
    # K149 L22-01: the macro context gets most of the page
    wl = [whole(r.get("word_limit")) for r in rows]
    tot = sum(wl)
    if tot:
        mc = sum(w for w, z in zip(wl, zone) if z == "MC") / tot
        add("K149", mc >= MC_SHARE_MIN, f"macro context (MC rows) holds {round(100 * mc)}% of the planned words "
            f"(fails under {round(100 * MC_SHARE_MIN)}%; the skill target is 70-80%)")
    links = [(i, str(r.get("connection") or "")) for i, r in enumerate(rows, 1) if re.search(r"anchor", str(r.get("connection") or ""), re.I)]
    if links:
        # K150w L22-05, L37-06: the important links sit in the heaviest part (MC)
        in_mc = [i for i, _ in links if zone[i - 1] == "MC"]
        add("K150w", bool(in_mc), f"{len(in_mc)} of {len(links)} links in MC rows" if in_mc else "no link sits in a macro-context row",
            severity="warn")
        # K151 L23-01: every link carries a written reason
        # the reason may sit in the connection or in the row's link step, since K103 fixes the connection to the map's format
        def link_reason(i, c):
            steps = " ".join(str(s) for s in rows[i - 1].get("steps") or [] if re.match(r"(Link placement|Link reason)\b", str(s)))
            return re.search(r"\b(reason|because|so that|why)\b", c + " " + steps, re.I)
        nore = [f"row {i}" for i, c in links if not link_reason(i, c)]
        add("K151", not nore, ("links without a written reason (add 'reason: ...' to the connection or a 'Link reason' to the row's link step): "
                               + ", ".join(nore)) if nore else
            f"all {len(links)} links give their reason")
        # K161w L23-05: high-priority links under an H2 (or the H1)
        h2l = [i for i, _ in links if lv[i - 1] in ("H1", "H2") and zone[i - 1] == "MC"]
        add("K161w", bool(h2l), f"{len(h2l)} MC links under an H2" if h2l else "no MC link under an H2: high-priority links sit under H2",
            severity="warn")
    # K152w L38-02, L19-02: boolean questions sit at the lowest levels, under grouper How / What questions
    p = []
    for i, (h, l) in enumerate(zip(head, lv)):
        if l == "H2" and BOOL_Q.match(h.strip()):
            kids = []
            for j in range(i + 1, len(rows)):
                if lv[j] in ("H1", "H2"):
                    break
                kids.append(head[j])
            if kids and not all(BOOL_Q.match(k.strip()) for k in kids):
                p.append(f"row {i + 1}")
    add("K152w", not p, ("boolean H2 above non-boolean H3s (grouper How/What first, booleans lower): " + ", ".join(p)) if p else
        "boolean questions sit at the lower levels", severity="warn")
    if ledger:
        # K154 L50-04: no heading copies a People Also Ask question
        norm = lambda x: re.sub(r"[^a-z0-9]+", " ", str(x).lower()).strip()  # noqa: E731
        paa = {norm(it.get("item")) for s in ledger.get("sources") or [] if re.search(r"\b(paa|people also ask)\b", str(s.get("name") or ""), re.I)
               for it in s.get("items") or []}
        cp = [f"row {i}" for i, h in enumerate(head, 1) if norm(h) in paa]
        add("K154", not cp, ("headings copied word for word from People Also Ask: " + ", ".join(cp)) if cp else
            f"no heading copies one of {len(paa)} PAA questions")
        # K163 L63-03: a 'chart' query gets the phrase and a chart image
        charts = [str(it.get("item")) for s in ledger.get("sources") or [] if s.get("kind") == "query"
                  for it in s.get("items") or [] if re.search(r"\bchart\b", str(it.get("item") or ""), re.I)
                  and not str(it.get("placed_in") or it.get("placement") or "").strip().upper().startswith(("DROP", "OTHER"))]  # ISSUE-110
        if charts:
            has = any("chart" in str((r.get("visual") or {}).get("component") or "").lower() for r in rows)
            add("K163", has, "a chart component is planned for the 'chart' queries" if has else
                f"'chart' queries ({charts[0][:40]}) but no row plans a chart image")
    # K155 L57-01: colon encapsulation, the entity sits before the H1's colon
    if ":" in h1 and entity:
        ok = entity.lower() in h1.split(":")[0].lower()
        add("K155", ok, "the entity sits before the H1's colon" if ok else f"H1 colon: '{h1.split(':')[0][:50]}' does not hold '{entity}'")
    # K158w L46-05: the first structured answer (table or list) sits in the macro context
    def structured(r):
        txt = str((r.get("visual") or {}).get("component") or "") + " " + " ".join(str(x) for x in r.get("steps") or [] if str(x).lower().startswith("format"))
        return bool(re.search(r"\b(table|list)\b", txt, re.I))
    fs = next((i for i, r in enumerate(rows) if structured(r)), None)
    if fs is not None:
        add("K158w", zone[fs] == "MC", f"first table/list in row {fs + 1} ({zone[fs]})", severity="warn")
    # K159w L47-01: few H2s
    n2 = lv.count("H2")
    add("K159w", n2 <= H2_MAX, f"{n2} H2s (skill threshold {H2_MAX})", severity="warn")
    # K160w L23-04: the top 9-10 headings carry the quality budget (word limit and evidence or a non-commodity slot)
    weak = [f"row {i}" for i, r in enumerate(rows[:TOP_ROWS], 1) if i > 1 and (not whole(r.get("word_limit")) or
            not (str(r.get("non_commodity") or "").strip() or any(re.match(r"(?i)\s*(evidence|non-commodity)", str(x)) for x in r.get("steps") or [])))]
    add("K160w", not weak, ("top rows without word limit and evidence / non-commodity slot: " + ", ".join(weak)) if weak else
        f"the top {min(TOP_ROWS, len(rows))} rows carry their quality budget", severity="warn")
    # K165 L84-06: a comparison table names its columns (at least 3: what is compared and two dimensions)
    cmp_ = [(i, r) for i, r in enumerate(rows, 1) if str((r.get("visual") or {}).get("component") or "").lower() == "table"
            and re.search(r"\b(vs|versus|compare[sd]?|comparison|difference|or)\b", str(r.get("vector") or ""), re.I)]
    if cmp_:
        bad = [f"row {i}" for i, r in cmp_ if len((r.get("visual") or {}).get("columns") or []) < 3]
        add("K165", not bad, ("comparison tables with fewer than 3 named columns: " + ", ".join(bad)) if bad else
            f"{len(cmp_)} comparison tables name their columns")
    # K162w L32-02: the featured (H1) image alt overlaps the H1; other alts do not copy it
    alts = [(i, str((r.get("visual") or {}).get("alt") or "")) for i, r in enumerate(rows) if (r.get("visual") or {}).get("alt")]
    if alts:
        p = []
        for i, a in alts:
            ov = len(set(_cw(a)) & set(_cw(h1))) / max(1, len(set(_cw(h1))))
            if i == 0 and ov < 0.5:
                p.append("the H1 image alt shares under half of the H1's words")
            if i > 0 and a.strip().lower() == h1.strip().lower():
                p.append(f"row {i + 1} alt copies the H1")
        add("K162w", not p, "; ".join(p) or "featured alt consolidates the H1, other alts expand", severity="warn")


QUOTE_MIN_WORDS = 5  # skill threshold (U-126): long enough that a quote cannot be a stock phrase
NA_MIN_CHARS = 15
GENERIC_NOTES = {"not needed", "n/a", "na", "none", "not applicable", "skip", "skipped", "no", "-", "later", "ok", "done",
                 "does not apply", "not relevant", "irrelevant", "nothing", "same"}


def _norm(s):
    return re.sub(r"\s+", " ", re.sub(r"[\u201c\u201d\u2018\u2019\"'`*]", "", str(s))).strip().lower()


def _strings(x):
    if isinstance(x, dict):
        return " ".join(_strings(v) for v in x.values())
    if isinstance(x, list):
        return " ".join(_strings(v) for v in x)
    return str(x) if x is not None else ""


def _leaves(x):
    """Every text of x on its own, normalised as K145 compares it."""
    if isinstance(x, dict):
        return [t for v in x.values() for t in _leaves(v)]
    if isinstance(x, (list, tuple)):
        return [t for v in x for t in _leaves(v)]
    return [_norm(x)] if x is not None else []


FIRST_QUOTED = re.compile(r"'([A-Z0-9-].+?[.?!…])'(?!\w)")
SUMMARY_ITEM = re.compile(r"(?<!\S)(\d{1,2})\. (.+?)(?=\s+\d{1,2}\. |\s+[—–]\s|$)", re.S)


def summary_problems(data):
    """ISSUE-146 (K259): each 'N. sentence' of the EXTRACTIVE SUMMARY is the sentence quoted in row N's 'First sentence'
    step, so the summary cannot go stale when a row changes. A row sentence ending in '…' leaves the rest to the writer:
    the summary then starts with it. A row with no quoted sentence is not compared."""
    rows = data.get("rows") or []
    summ = next((str(x[1]) for x in data.get("reference") or [] if isinstance(x, (list, tuple)) and len(x) > 1
                 and norm(x[0]) == norm("EXTRACTIVE SUMMARY")), "")
    p = []
    for m in SUMMARY_ITEM.finditer(summ):
        n, said = int(m.group(1)), m.group(2).strip()
        if not 1 <= n <= len(rows):
            continue
        first = next((str(s) for s in rows[n - 1].get("steps") or [] if str(s).lower().startswith("first sentence")), "")
        q = FIRST_QUOTED.search(first)
        if not q:
            continue
        want = q.group(1).strip()
        ok = (_norm(said).startswith(_norm(want[:-1]).rstrip()) if want.endswith("…") else _norm(said) == _norm(want))
        if not ok:
            p.append(f"row {n}: summary says '{said[:80]}', the row's first sentence is '{want[:80]}'")
    return p


def review_quote_problems(rv, data, rows):
    """U-126 (K145): a review rule recorded PASS or FIXED quotes the brief text that shows it, and the quote is really there
    (inside the named row when a row is named); an N/A says why. A bare place name ("row 4") proves nothing was read."""
    # ISSUE-144: a quote stands inside one field or step, as the judges read the row (one labelled line per field)
    whole = _leaves({k: v for k, v in data.items() if k != "rule_review"})
    row_text = [_leaves(r) for r in rows]
    p = []
    for status in ("PASS", "FIXED"):
        got = rv.get(status) or {}
        for rid, ev in (got.items() if isinstance(got, dict) else ((x, None) for x in got)):
            if not isinstance(ev, dict):
                p.append(f"{rid} ({status}): give {{where, quote}}, not only a place")
                continue
            q, where = _norm(ev.get("quote", "")), str(ev.get("where") or ev.get("note") or "")
            if len(q.split()) < QUOTE_MIN_WORDS:
                p.append(f"{rid} ({status}): quote shorter than {QUOTE_MIN_WORDS} words")
                continue
            m = re.search(r"\brows?\s+(\d+)\b", where, re.I)
            if m and 1 <= int(m.group(1)) <= len(row_text):
                if not any(q in t for t in row_text[int(m.group(1)) - 1]):
                    p.append(f"{rid} ({status}): the quote is not in row {m.group(1)} (inside one field or step)")
            elif not any(q in t for t in whole):
                p.append(f"{rid} ({status}): the quote is not in the brief")
    na = rv.get("N/A") or {}
    for rid, note in (na.items() if isinstance(na, dict) else ((x, "") for x in na)):
        n = str(note.get("why") if isinstance(note, dict) else note or "").strip()
        if len(n) < NA_MIN_CHARS or n.lower().rstrip(".") in GENERIC_NOTES:
            p.append(f"{rid} (N/A): say why the rule does not apply to this page ({NA_MIN_CHARS}+ characters)")
    return p


REVIEW_SAMPLE = 0.3  # share of the checklist rules a brief without a reviewer agent still records with a quote (skill threshold)


def _scripted(r):
    return any(a in IMPLEMENTED_K for a in r["auto"])


def needs_reviewer(data):
    """A Root, money (Commercial), YMYL or quality-node brief gets a fresh reviewer agent (U-127, K164)."""
    pg = (data or {}).get("page") or {}
    return bool(pg.get("ymyl") or pg.get("quality_node") or str(pg.get("role") or "").lower() == "root" or
                str(pg.get("page_type") or "").lower().startswith("commercial"))


def checklist_ids(rules):
    """Brief rules a K check decides in part (PARTIAL_AUTO). Their measurable part is the K check; their reading goes to the
    reviewer agent's checklist (K164) or, on a brief without a reviewer, to a fixed sample recorded with quotes. Rules whose
    reading is the extractions' pairings are left out: every pairing by meaning goes to the judges anyway (K187)."""
    return [r["id"] for r in rules if "B" in r["scope"] and r["id"] in PARTIAL_AUTO and _scripted(r)
            and "extractions" not in PARTIAL_AUTO[r["id"]]]


def checklist_sample(rules, data):
    """The fixed REVIEW_SAMPLE share of checklist_ids, seeded by the page URL so it does not move when the brief changes."""
    import hashlib
    import random
    ids = checklist_ids(rules)
    url = str(((data or {}).get("page") or {}).get("url") or "")
    seed = int(hashlib.sha1(url.encode("utf-8")).hexdigest()[:8], 16)
    return sorted(random.Random(seed).sample(ids, round(len(ids) * REVIEW_SAMPLE))) if ids else []


def brief_review_ids(rules, data=None):
    """Rules a brief records by review with a quote (U-10, K99): scope B and no implemented K check. Given the brief, a brief
    without a reviewer agent also records the checklist sample. Changed 2026-11-03 on the user's request (token cost): a rule
    a K check decides in part no longer needs a quote on every brief; the K check decides its measurable part."""
    base = [r["id"] for r in rules if "B" in r["scope"] and not _scripted(r)]
    if data is None or needs_reviewer(data):
        return base
    extra = set(checklist_sample(rules, data))
    return [r["id"] for r in rules if r["id"] in extra or r["id"] in set(base)]


PASSAGE_SEP = "||"


def passage_parts(row):
    """Every Passage part of a row. A row may carry one Passage step for all the AI answer lines placed in it, each part split
    by ' || ' (2026-11-03, user's request: IT1 had about 250 Passage steps); one Passage step per line is still accepted.
    Each part is checked alone, so a VERIFY, Open slot or Conditions in one part never counts for another."""
    out = []
    for s in (row or {}).get("steps") or []:
        s = str(s)
        if s.strip().lower().startswith("passage:"):
            out += [x.strip() for x in s.split(PASSAGE_SEP) if x.strip()]
    return out


def position_of(row):
    lv = base_level(row.get("level"))
    if lv == "H1":
        return "H1"
    if row.get("zone") == "MC":
        return "MC-H2" if lv == "H2" else "MC-H3"
    return "SC"


def base_level(level):
    return (level or "").split(" ")[0].strip().upper()


def norm(s):
    return re.sub(r"\s+", " ", str(s or "")).strip().lower()


def num(x):
    try:
        return float(str(x).replace(",", ""))
    except (TypeError, ValueError):
        return None


SITE_DOMAIN = ""  # set from the ledger's site at the start of run_checks


def url_path(u):
    """Compare URLs by path: drop scheme/domain, lowercase, one trailing slash."""
    u = norm(u)
    m = re.match(r"^https?://([^/]+)", u)
    if m and SITE_DOMAIN and m.group(1).lower().removeprefix("www.") != SITE_DOMAIN:
        return u.lower().rstrip("/") + "/"  # another site: keep the whole URL, it equals no page of this site
    u = re.sub(r"^https?://[^/]+", "", u)
    u = u.split("#")[0].split("?")[0]
    if not u.startswith("/"):
        u = "/" + u
    return u.rstrip("/") + "/"


RANKER_DECISIONS = ("owner", "update", "link", "other topic")


def search_data_problems(data, ledger):
    """(ok, message) for K166. A step 3.0e recorded as not done with a real note passes (the ledger's step check judges the
    note); otherwise brief.search_data.file must be search_data.py's JSON for this page's main keyword, its site rows must
    be in the ledger, the main keyword's SERP positions must be in it, and every page of ours it lists has a decision."""
    steps = {str(s.get("id")): s for s in (ledger or {}).get("steps_done", [])}
    st = steps.get("3.0e")
    if st is not None and not st.get("done") and len(norm(st.get("note"))) >= 20:
        return True, f"step 3.0e not run: {norm(st.get('note'))}"
    sd = data.get("search_data") or {}
    f = norm(sd.get("file"))
    if not f:
        return False, ("search_data.file missing — run search_data.py (step 3.0e) with the GSC export, the Bing queries and the "
                       "SERP folder, and set search_data.file to the -search-data.json it wrote; or record step 3.0e as not done "
                       "with the reason (no Search Console or Bing login, no SerpApi key)")
    cands = [f] if os.path.isabs(f) else [os.path.join(d, f) for d in (TEXT_DIR, os.getcwd()) if d]
    path = next((c for c in cands if os.path.exists(c)), None)
    if not path:
        return False, f"search_data.file '{f}' not found (looked in {', '.join(cands)})"
    try:
        got = json.load(open(path, encoding="utf-8-sig"))
    except ValueError:
        return False, f"search_data.file '{f}' is not JSON"
    p = []
    kw = norm((data.get("page") or {}).get("main_keyword")).lower()
    if norm(got.get("keyword")).lower() != kw:
        p.append(f"search_data.file is for '{got.get('keyword')}', this brief's main keyword is '{(data.get('page') or {}).get('main_keyword')}'")
    if not any(norm(x.get("query")).lower() == kw for x in got.get("serp_positions") or []):
        p.append("no SERP positions for the main keyword in it — run serp_fetch.py for the main keyword, then search_data.py again")
    rows = sum(int((c or {}).get("topic_rows") or 0) for c in (got.get("counts") or {}).values())
    names = [str(s.get("name") or "").lower() for s in (ledger or {}).get("sources", [])]
    if rows and ledger is not None and not any(n.startswith("site search data") for n in names):
        p.append(f"{rows} site search rows for this topic are not in the ledger — add the -site-search.csv as 'Site search data — …' "
                 f"(--kind query --col query --meta source,page,clicks,impressions,ctr,position)")
    for src in ("GSC", "Bing"):
        if src not in (got.get("counts") or {}) and not norm(sd.get(f"no_{src.lower()}_reason")):
            p.append(f"no {src} data in search_data.py's run — pass --{src.lower()} <csv>, or record search_data.no_{src.lower()}_reason")
    dec = {url_path(norm(x.get("page"))): x for x in sd.get("ranker_decisions") or []}
    for r in got.get("existing_rankers") or []:
        x = dec.get(url_path(norm(r.get("page"))))
        if not x or norm(x.get("decision")).lower() not in RANKER_DECISIONS or len(norm(x.get("reason"))) < 15:
            p.append(f"our page {r.get('page')} already has {r.get('impressions')} impressions for this topic ({r.get('source')}) — "
                     f"record ranker_decisions {{page, decision: {' / '.join(RANKER_DECISIONS)}, reason}} (U-01 ownership)")
    return (not p), ("; ".join(cut(p, 10)) or f"search data read from {os.path.basename(path)}: {rows} site rows, "
                     f"{len(got.get('serp_positions') or [])} SERP queries, {len(got.get('existing_rankers') or [])} of our pages decided")


def is_gsc(name):
    n = str(name or "").lower()
    return "gsc" in n or "search console" in n


def approval_fingerprint(data, ledger, ownership=None, links=None, project_facts=None):
    """What the user said yes to: the whole brief (rows, facts, terms, reviews, the five final answers), every ledger
    decision and its identity, the map files it was checked against, and the rule registry. Only the approval fields are left out."""
    led = {k: v for k, v in (ledger or {}).items() if k != "gate"}
    brief = {k: v for k, v in data.items() if k not in ("final_check_confirmed", "approved_fingerprint", "queries", "attributes",
                                                       "query_source_counts", "attribute_type_counts")}
    here = os.path.dirname(os.path.abspath(__file__))
    reg = open(os.path.join(here, "koray_rules.txt"), encoding="utf-8").read() if os.path.exists(os.path.join(here, "koray_rules.txt")) else ""
    return content_fingerprint([brief, led, ownership or {}, links, project_facts or [], reg])


# The parts the checks read as lists or objects. '[]' steps into every entry; a part that is absent or null is fine.
SHAPES = [("rows", list), ("rows[]", dict), ("rows[].level", str), ("rows[].vector", str), ("rows[].steps", list), ("rows[].steps[]", str),
          ("rows[].visual", dict), ("page", dict), ("claims", list), ("claims[]", dict), ("claims[].markers", list), ("claims[].uses", list),
          ("claims[].uses[]", dict), ("facts", list), ("facts[]", dict), ("expert", dict), ("expert.followups", list),
          ("expert.followups[]", dict), ("expert.slots", list), ("expert.slots[]", dict), ("section_read", dict), ("section_read.rows", list),
          ("section_read.rows[]", dict), ("centerpiece", dict), ("centerpiece.intents", list), ("competitor_read", list),
          ("competitor_read[]", dict), ("why_rank", list), ("why_rank[]", dict), ("rule_review", dict), ("judges", dict)]


def shape_problems(data):
    if not isinstance(data, dict):
        return ["brief.json is not an object"]
    p = []

    def step(value, parts, name, want):
        if not parts:
            if not isinstance(value, want):
                p.append(f"{name} must be {'a list' if want is list else 'an object' if want is dict else 'text'}, not {type(value).__name__}")
            return
        head, each = parts[0].removesuffix("[]"), parts[0].endswith("[]")
        if not isinstance(value, dict) or value.get(head) is None:
            return
        v = value[head]
        if not each:
            return step(v, parts[1:], f"{name}.{head}".strip("."), want)
        for i, x in enumerate(v if isinstance(v, list) else [], 1):
            if x is None and len(parts) > 1:
                continue
            step(x, parts[1:], f"{name}.{head} {i}".strip("."), want)
    for path, want in SHAPES:
        step(data, path.split("."), "", want)
    return p


def run_checks(data, ownership=None, project_facts=None, links=None, ledger=None, rules=None, final=False):
    bad = shape_problems(data)
    if bad:
        raise SystemExit("ERROR: the brief has parts in a wrong form; fix them, then validate again: " + "; ".join(bad[:20]))
    ownership = ownership or {}
    project_facts = project_facts or []
    rows = data.get("rows", [])
    results = []
    global SITE_DOMAIN
    SITE_DOMAIN = re.sub(r"^https?://", "", str((ledger or {}).get("site") or "")).strip("/").lower().removeprefix("www.")
    stale_lists = False
    if ledger is not None:
        # entered once in the Data Ledger, always derived from it: lists typed into the brief JSON are never trusted
        from ledger import to_brief_lists
        fresh = to_brief_lists(ledger)
        stale_lists = bool(data.get("queries") or data.get("attributes")) and (data.get("queries"), data.get("attributes")) != (fresh[0], fresh[1])
        data["queries"], data["attributes"], data["query_source_counts"], data["attribute_type_counts"] = fresh

    # A failing check the user accepted for this one brief, in their own words with a date (2026-11-02, user-approved):
    # it shows as USER-ACCEPTED (never PASS) and the final check lists it. The rule text and its thresholds do not change.
    accepted = {k: v for k, v in (data.get("user_accepted") or {}).items()
                if isinstance(v, dict) and str(v.get("by") or "").lower() == "user" and len(str(v.get("words") or "").strip()) >= 5
                and re.match(r"\d{4}-\d{2}-\d{2}$", str(v.get("date") or ""))}

    def add(cid, ok, msg, severity="error"):
        if not ok and severity == "error" and cid in accepted:
            results.append({"id": cid, "status": "USER-ACCEPTED", "detail": f"{msg} — accepted by the user on {accepted[cid]['date']}: "
                                                                              f"'{accepted[cid]['words']}'"})
            return
        results.append({"id": cid, "status": "PASS" if ok else ("FAIL" if severity == "error" else "WARN"), "detail": msg})

    rp = registry_problems()
    add("R01", not rp, "; ".join(rp) or "registry complete, well-formed, lecture rules identical to the approved baseline")
    if stale_lists:
        add("R02", False, "the brief JSON carried its own queries / attributes lists that differ from the Data Ledger — they were replaced by the ledger's; "
                          "remove them from brief.json", severity="warn")
    if ledger is not None:
        idp = []
        if ledger.get("mode") != "brief":
            idp.append(f"this is a '{ledger.get('mode')}' ledger — a brief needs its own (ledger.py init … --mode brief --page <url>)")
        elif url_path(ledger.get("page") or "") != url_path((data.get("page") or {}).get("url") or ""):
            idp.append(f"the ledger belongs to page '{ledger.get('page')}', this brief is for '{(data.get('page') or {}).get('url')}'")
        add("R03", not idp, "; ".join(idp) or "the ledger belongs to this brief's page")

    page = data.get("page") or {}
    page_url = url_path(page.get("url", "")) if page.get("url") else ""

    # K20 structure
    problems = []
    if not rows or base_level(rows[0].get("level")) != "H1":
        problems.append("first row must be the H1")
    h1_count = sum(1 for r in rows if base_level(r.get("level")) == "H1")
    if h1_count != 1:
        problems.append(f"found {h1_count} H1 rows (need 1)")
    border_idx = [i for i, r in enumerate(rows) if r.get("zone") == "BORDER"]
    if len(border_idx) != 1:
        problems.append(f"found {len(border_idx)} Contextual Border rows (need 1)")
    else:
        b = border_idx[0]
        if any(r.get("zone") == "SC" for r in rows[:b]):
            problems.append("SC row placed before the border")
        if any(r.get("zone") == "MC" for r in rows[b + 1:]):
            problems.append("MC row placed after the border")
        if base_level(rows[b].get("level")) != "H2":
            problems.append(f"row {b+1}: the Contextual Border is an H2 (L37-02)")
        problems += [f"row {i+1} '{str(r.get('vector'))[:40]}': a supplementary topic after the border is an H3, H4 or H5, not {base_level(r.get('level'))} (L37-02)"
                     for i, r in enumerate(rows) if i > b and r.get("zone") == "SC" and not r.get("outro")
                     and base_level(r.get("level")) not in ("H3", "H4", "H5")]
    add("K20", not problems, "; ".join(problems) or "H1 first, one border, MC → SC order")

    # K21 implicit/explicit label
    missing = []
    for i, r in enumerate(rows):
        if base_level(r.get("level")) in HEADING_LEVELS:
            steps = r.get("steps") or []
            first = steps[0] if steps else ""
            if not re.match(r"^Question type: (IMPLICIT|EXPLICIT)\b", first):
                missing.append(f"row {i+1} '{r.get('vector','')[:50]}'")
    add("K21", not missing, ("missing label: " + "; ".join(missing)) if missing else "all headings labelled")

    # K22 incremental list
    list_rows = [r for r in rows if r.get("list_item")]
    if list_rows:
        h1 = rows[0].get("vector", "") if rows else ""
        m = re.match(r"^\s*(\d+)\b", h1)
        levels = {base_level(r.get("level")) for r in list_rows}
        probs = []
        declared = data.get("list_count")
        n = int(m.group(1)) if m else declared
        if n is not None and int(n) != len(list_rows):
            probs.append(f"H1/list_count says {n}, found {len(list_rows)} list items")
        if len(levels) > 1:
            probs.append(f"list items use mixed levels {sorted(levels)}")
        add("K22", not probs, "; ".join(probs) or f"{len(list_rows)} list items, same level")
    else:
        add("K22", True, "no incremental list in this brief")

    # K108 page type recorded (U-25): a package page is Commercial, an article is Informational
    ptype = str(page.get("page_type") or "").strip()
    add("K108", ptype in PAGE_TYPES, f"page type: {ptype}" if ptype in PAGE_TYPES else
        f"page.page_type must be one of {PAGE_TYPES} (found '{ptype}') — it decides the section order and the FAQs block")
    commercial = ptype == "Commercial"

    # K23 FAQs (U-24): a package page's supplementary content ends with one H3 named FAQs and question H4s under it; an article has no FAQ block
    faq_idx = [i for i, r in enumerate(rows) if FAQ_RE.search(str(r.get("vector") or ""))]
    if commercial:
        p = []
        if len(faq_idx) != 1:
            p.append(f"found {len(faq_idx)} FAQ headings (a package page needs exactly one H3 named FAQs)")
        else:
            fi = faq_idx[0]
            if base_level(rows[fi].get("level")) != "H3" or rows[fi].get("zone") != "SC":
                p.append(f"row {fi+1}: the FAQs heading is an H3 in the supplementary zone (after the border, L37-02)")
            kids = []
            for j in range(fi + 1, len(rows)):
                if base_level(rows[j].get("level")) in ("H1", "H2", "H3") or rows[j].get("outro"):
                    break
                kids.append(j)
            if not any(base_level(rows[j].get("level")) == "H4" for j in kids):
                p.append("the FAQs H3 has no question H4 under it")
            p += [f"row {j+1} '{str(rows[j].get('vector'))[:45]}': a heading under FAQs must be a question"
                  for j in kids if not str(rows[j].get("vector") or "").strip().endswith("?")]
            later = [j for j in range(fi + 1 + len(kids), len(rows)) if not rows[j].get("outro")]
            if later:
                p.append(f"row {later[0]+1}: a heading sits after the FAQs block — FAQs is the last block (only the outro may follow)")
        add("K23", not p, "; ".join(p) or "one FAQs H3 at the end of the supplementary content with question H4s under it")
    else:
        faq = [rows[i].get("vector", "") for i in faq_idx]
        add("K23", not faq, ("FAQ-style headings on an article (questions are separate SC H3 rows): " + "; ".join(faq)) if faq else "no FAQ block")

    # K109 package-page section order and heading form (U-25); not applied to an article
    if commercial:
        p, last, cur = [], 0, None
        for i, r in enumerate(rows):
            lvl = base_level(r.get("level"))
            if lvl == "H1" or r.get("outro"):
                continue
            if lvl == "H2":
                cur = str(r.get("section") or "").strip()
                if cur not in SECTIONS:
                    p.append(f"row {i+1}: H2 needs \"section\": one of {SECTIONS} (found '{cur}')")
                    cur = None
                    continue
                if SECTIONS.index(cur) < last:
                    p.append(f"row {i+1}: section {cur} comes after {SECTIONS[last]} — order is Commercial → Transactional → Informational, then FAQs")
                last = max(last, SECTIONS.index(cur))
            v = str(r.get("vector") or "").strip()
            if cur in ("Commercial", "Transactional") and lvl in HEADING_LEVELS and (v.endswith("?") or QUESTION_RE.match(v)):
                p.append(f"row {i+1} '{v[:45]}': a {cur.lower()} heading is a statement, not a question")
        add("K109", not p, "; ".join(cut(p, 20)) or "Commercial → Transactional → Informational, then FAQs; commercial and transactional headings are statements")
    else:
        add("K109", True, "article: the package-page section order does not apply")

    # K12 connection format, K10 ownership fields, K14 unwritten
    bad_conn, bad_owner = [], []
    for i, r in enumerate(rows):
        c = (r.get("connection") or "").strip()
        if c and not CONN_RE.match(c):
            bad_conn.append(f"row {i+1}: {c[:60]}")
        if c and base_level(r.get("level")) != "H1":
            if not r.get("word_limit") or not r.get("do_not_cover"):
                bad_owner.append(f"row {i+1} '{r.get('vector','')[:45]}'")
    add("K12", not bad_conn, ("bad connection format: " + "; ".join(bad_conn)) if bad_conn else "connections well-formed")
    add("K10", not bad_owner, ("linked rows missing word_limit/do_not_cover: " + "; ".join(bad_owner)) if bad_owner else "every linked row has limit + Do NOT cover list")
    unflag = [f"row {i+1}" for i, r in enumerate(rows) if r.get("target_status") == "unwritten" and not r.get("unwritten")]
    unflag += [f"row {i+1} (unwritten true/false not stated)" for i, r in enumerate(rows)
               if (r.get("connection") or "").strip() and not isinstance(r.get("unwritten"), bool)]
    add("K14", not unflag, ("target unwritten but not flagged red: " + ", ".join(unflag)) if unflag else "unwritten targets flagged")

    # K11 MC link rules
    mc_h2 = [(i, r) for i, r in enumerate(rows) if r.get("zone") == "MC" and base_level(r.get("level")) == "H2"]
    linked_pos = [k for k, (i, r) in enumerate(mc_h2) if (r.get("connection") or "").strip()]
    probs, warns = [], []
    if len(linked_pos) > MAX_MC_H2_LINKS:
        probs.append(f"{len(linked_pos)} linked MC H2s (max {MAX_MC_H2_LINKS}, skill threshold built on L23-02)")
    no_mc_target = False
    if links is not None:
        mine_links = {url_path(k): v for k, v in links.items()}.get(url_path(page.get("url", "")))
        no_mc_target = mine_links is not None and not any(str(l.get("position") or "").startswith("MC-H2") for l in mine_links)
    if mc_h2 and 0 not in linked_pos:
        if no_mc_target:
            warns.append("first MC H2 has no link: the map holds no main-content H2 link for this page yet (targets unpublished / WAIT). "
                         "The rule is not waived — the link is placed when the map moves it out of WAIT; it is listed under WAITING LINKS")
        else:
            probs.append("first MC H2 has no link (strongest link belongs there)")
    for a, b in zip(linked_pos, linked_pos[1:]):
        if b - a < 2:
            probs.append(f"MC H2 #{a+1} and #{b+1} both linked with no gap")
    if len(linked_pos) < 3:
        warns.append(f"only {len(linked_pos)} linked MC H2s (usual 3–5)")
    add("K11", not probs, "; ".join(probs) or f"{len(linked_pos)} MC H2 links, spaced")
    if warns:
        add("K11w", False, "; ".join(warns), severity="warn")

    # K13 ownership map
    conflicts = []
    if ownership:
        own = {norm(k): url_path(v) for k, v in ownership.items()}
        for i, r in enumerate(rows):
            conn = r.get("connection") or ""
            conn_path = url_path(conn.split("→")[-1].strip()) if "→" in conn else ""
            row_owner = norm(r.get("owner", "self"))
            for attr in r.get("attributes", []) or []:
                owner = own.get(norm(attr))
                if owner and owner != page_url and (row_owner in ("self", "") or url_path(row_owner) == page_url):
                    conflicts.append(f"row {i+1} covers '{attr}' owned by {owner}")
                if owner and owner != page_url and owner != conn_path:
                    conflicts.append(f"row {i+1} '{attr}' should link to owner {owner}")
        add("K13", not conflicts, "; ".join(conflicts) or "no ownership conflicts")
    else:
        add("K13", False, "no ownership map supplied — run with --ownership", severity="warn")

    # K30 non-commodity slot
    miss = [f"row {i+1}" for i, r in enumerate(rows) if base_level(r.get("level")) in ("H2", "H3")
            and not str(r.get("non_commodity") or "").strip()
            and not any(str(s).lower().startswith("non-commodity:") and str(s).split(":", 1)[1].strip() for s in r.get("steps") or [])]
    add("K30", not miss, ("missing non-commodity slot: " + ", ".join(miss)) if miss else "every H2/H3 has a slot")

    # K31 no links in methodology
    leak = []
    for i, r in enumerate(rows):
        for s in r.get("steps") or []:
            if URL_IN_STEP_RE.search(s):
                leak.append(f"row {i+1}: '{s[:60]}'")
    add("K31", not leak, ("link instructions in methodology: " + "; ".join(leak)) if leak else "methodology free of link instructions")

    # K40 facts
    def key(f):
        return (norm(f.get("entity")), norm(f.get("attribute")))
    seen, clash, superseded = {}, [], []
    for f in list(project_facts) + list(data.get("facts", [])):
        k = key(f)
        v = norm(f.get("value"))
        if k in seen and seen[k][0] != v:
            old_v, old_date = seen[k]
            if f.get("supersedes") and str(f.get("last_checked") or "") > old_date:
                superseded.append(f"{k[0]} / {k[1]}: '{old_v}' → '{v}' (update project_facts.json and every page stating the old value)")
                seen[k] = (v, str(f.get("last_checked") or ""))
                continue
            clash.append(f"{k[0]} / {k[1]}: '{old_v}' vs '{v}'")
        seen.setdefault(k, (v, str(f.get("last_checked") or "")))
    add("K40", not clash, ("conflicting facts: " + "; ".join(clash)) if clash else f"{len(data.get('facts', []))} facts consistent")
    fp_ = []
    for n_, f in enumerate(data.get("facts", []), 1):
        lab = f"fact {n_} ({f.get('entity')} / {f.get('attribute')})"
        fp_ += [f"{lab}: {k_} missing" for k_ in ("entity", "attribute", "value") if not norm(f.get(k_))]
        st_ = norm(f.get("status")).lower()
        if st_ not in ("verified", "conflict", "unverified"):
            fp_.append(f"{lab}: status must be verified, conflict or unverified (found '{f.get('status')}')")
        elif st_ == "verified" and not (norm(f.get("source")) and norm(f.get("last_checked"))):
            fp_.append(f"{lab}: a verified fact names its source and the date it was checked")
    add("F01", not fp_, "; ".join(cut(fp_, 20)) or "every fact is complete and carries an honest status")

    # K119 verified is not publishable (U-48): every fact carries a separate publication decision, and its Passage steps follow it.
    p119, nheld, ncond = [], 0, 0
    passage_steps = [(i + 1, str(x)) for i, r in enumerate(rows) for x in passage_parts(r)]
    for n_, f in enumerate(data.get("facts", []), 1):
        lab = f"fact {n_} ({f.get('entity')} / {f.get('attribute')})"
        st_, pub, cond = norm(f.get("status")).lower(), norm(f.get("publish")).lower(), norm(f.get("conditions"))
        if pub not in PUBLISH:
            p119.append(f"{lab}: publish must be {', '.join(PUBLISH)} (found '{f.get('publish') or ''}')")
            continue
        if st_ != "verified" and pub != "hold":
            p119.append(f"{lab}: status '{st_}' — a value no source confirms is never published; set publish to 'hold'")
        if pub == "with conditions" and not cond:
            p119.append(f"{lab}: publish 'with conditions' names no conditions (place, months, year, sample, definition)")
        if pub == "state" and cond:
            p119.append(f"{lab}: conditions are recorded but publish is 'state' — use 'with conditions' so the writer keeps them")
        nheld += pub == "hold"
        ncond += pub == "with conditions"
        att, ent, val = (norm(f.get(k)).lower() for k in ("attribute", "entity", "value"))
        for rn, s in passage_steps:
            sl = norm(s).lower()
            if not (att and att in sl and ((ent and ent in sl) or (val and val in sl))):
                continue
            if pub == "hold" and not ("verify" in sl or "data needed" in sl):
                p119.append(f"row {rn}: the Passage step for {lab} must say VERIFY or DATA NEEDED — publish is 'hold'")
            if pub == "with conditions" and cond and not ("conditions:" in sl and cond.lower() in sl):
                p119.append(f"row {rn}: the Passage step for {lab} must carry 'Conditions: {cond}' word for word")
        # U-110: an own figure with no period may not reach the writer as if it were complete
        if pub == "with conditions" and val and any(k in cond.lower() for k in ("no year", "no period", "data needed")):
            for rn, r in enumerate(rows, 1):
                for line in (r.get("writer") or {}).get("plan") or []:
                    ll = norm(line).lower()
                    if val in ll and "[data needed]" not in ll:
                        p119.append(f"row {rn}: own figure '{f.get('value')}' has no period (U-110) — tag it [DATA NEEDED] or give the period")
    add("K119", not p119, "; ".join(cut(p119, 20)) + (f" … {len(p119) - 20} more" if len(p119) > more_at(20) else "") if p119 else
        f"every fact has a publication decision ({ncond} with conditions, {nheld} held)")
    if superseded:
        add("K40s", False, "superseded facts: " + "; ".join(superseded), severity="warn")

    # K50 reference labels
    labels = {norm(x[0]) for x in data.get("reference", []) if isinstance(x, (list, tuple)) and x}
    missing_ref = [l for l in REQUIRED_REF if norm(l) not in labels]
    add("K50", not missing_ref, ("Reference missing: " + ", ".join(missing_ref)) if missing_ref else "all required Reference rows present")
    p259 = summary_problems(data)
    add("K259", not p259, "; ".join(cut(p259, 10)) or "every numbered extractive-summary sentence is its row's first sentence")

    # K60 update actions
    if str(data.get("mode") or "").lower() == "update":  # ISSUE-124: "UPDATE" too
        bad = [f"row {i+1}" for i, r in enumerate(rows) if r.get("update_action") not in UPDATE_ACTIONS]
        add("K60", not bad, ("missing/invalid update_action: " + ", ".join(bad)) if bad else "every row has an update action")

    # K70 query coverage: every query from the user's data is placed (no silent loss)
    qs = data.get("queries", [])
    counts = data.get("query_source_counts", {})
    nrows = len(rows)
    if not qs:
        add("K70", False, "no query list recorded — list every Autosuggest/PAA/Related/Fan-Out/Segregator/GSC query with its placement")
    else:
        p = []
        if not counts:
            p.append("query_source_counts missing — record how many queries each source had")
        for src in sorted({norm(q.get("source")) for q in qs} - {norm(s) for s in counts}):
            p.append(f"source '{src}' has queries but no entry in query_source_counts")
        for src, n in counts.items():
            got = sum(1 for q in qs if norm(q.get("source")) == norm(src))
            if num(n) is None:
                p.append(f"{src}: count '{n}' is not a number")
            elif int(num(n)) != got:
                p.append(f"{src}: source has {n} queries, brief lists {got}")
        unplaced = []
        for q in qs:
            pl = str(q.get("placed_in") or "").strip()
            if not pl:
                unplaced.append(q.get("query"))
            elif pl == "Drop":
                if not str(q.get("reason") or "").strip():
                    p.append(f"'{q.get('query')}': dropped without reason")
                if is_gsc(q.get("source")) and ((num(q.get("clicks")) or 0) > 0 or (num(q.get("impressions")) or 0) > 0):
                    p.append(f"'{q.get('query')}': earns clicks/impressions (GSC) — cannot be dropped")
            elif pl.startswith("OTHER:"):
                if not pl[6:].strip():
                    p.append(f"'{q.get('query')}': OTHER needs the owner URL")
            elif pl == "GAP":
                if not str(q.get("reason") or "").strip():
                    p.append(f"'{q.get('query')}': GAP (no owner page in the map) needs a note")
            elif not (pl.isdigit() and 1 <= int(pl) <= nrows):
                p.append(f"'{q.get('query')}': placed_in '{pl}' is not a row number 1–{nrows}, OTHER:<url>, GAP or Drop")
        if unplaced:
            p.append(f"{len(unplaced)} query(ies) not placed: {cut(unplaced, 10)}")
        add("K70", not p, "; ".join(cut(p, 30)) or f"all {len(qs)} queries placed (row / other page / map gap / drop)")

    # K71 attribute coverage from the Entity & Attributes outputs (gap check)
    ats = data.get("attributes", [])
    if not ats:
        add("K71", False, "no attribute list recorded — list every attribute from the Entity & Attributes outputs with its placement")
    else:
        p = []
        tcounts = data.get("attribute_type_counts", {})
        if not tcounts:
            p.append("attribute_type_counts missing — record how many Root/Rare/Unique attributes the outputs had")
        for typ, n in tcounts.items():
            got = sum(1 for a in ats if norm(a.get("type")) == norm(typ))
            if num(n) is None or int(num(n)) != got:
                p.append(f"{typ}: outputs have {n} attributes, brief lists {got}")
        for a in ats:
            if a.get("type") not in TYPES:
                p.append(f"'{a.get('attribute')}': type must be Root, Rare or Unique (found '{a.get('type')}')")
            pl = str(a.get("placed_in") or "").strip()
            if not pl:
                p.append(f"'{a.get('attribute')}': not placed")
            elif pl == "Drop" and not str(a.get("reason") or "").strip():
                p.append(f"'{a.get('attribute')}': dropped without reason")
            elif pl not in ("Drop", "GAP", "REF") and not pl.startswith("OTHER:") and not (pl.isdigit() and 1 <= int(pl) <= nrows):
                p.append(f"'{a.get('attribute')}': placed_in '{pl}' invalid")
        add("K71", not p, "; ".join(cut(p, 30)) or f"all {len(ats)} attributes typed Root/Rare/Unique and placed")

    # K72 unique headings, K73 no self-link, K75 H1 has steps, K76 numeric word limits
    vecs = [norm(r.get("vector")) for r in rows]
    dupv = sorted({v for v in vecs if v and vecs.count(v) > 1})
    add("K72", not dupv, ("duplicate headings: " + "; ".join(dupv)) if dupv else "headings unique")
    selfl = [f"row {i+1}" for i, r in enumerate(rows)
             if page_url and "→" in (r.get("connection") or "") and url_path(r["connection"].split("→")[-1].strip()) == page_url]
    add("K73", not selfl, ("links to the page itself: " + ", ".join(selfl)) if selfl else "no self-links")
    add("K75", bool(rows and rows[0].get("steps")), "H1 row has intro instructions" if rows and rows[0].get("steps") else "H1 row has no steps (intro/CSI instructions missing)")
    badw = [f"row {i+1}" for i, r in enumerate(rows) if r.get("word_limit") not in (None, "") and not str(r.get("word_limit")).isdigit()]
    now = [f"row {i+1}" for i, r in enumerate(rows) if r.get("word_limit") in (None, "")]
    add("K76", not badw and not now, "; ".join(x for x in [("word_limit must be a number: " + ", ".join(badw)) if badw else "",
                                                          ("rows without a word limit: " + ", ".join(now)) if now else ""] if x) or "every row has a numeric word limit")

    # K74 (L27) and K252-K255w: contextual domains, variants and the answer of every query (query_network.py)
    import query_network
    p74 = query_network.layer_problems(data)
    add("K74", not p74, "; ".join(cut(p74, 20)) or "every MC H2 has its Knowledge Domain, its own Contextual Domain and its layer")
    query_network.checks(data, ledger, add, final)
    import trust_check
    p256 = trust_check.brief_problems(data)
    add("K256", not p256, "; ".join(cut(p256, 10)) or "a real author with a page; every named reviewer is page.reviewer", severity="error" if final else "warn")

    # K77 update mode: every old section of the live page has a decision
    if str(data.get("mode") or "").lower() == "update":  # ISSUE-124: "UPDATE" too
        secs = data.get("existing_sections", [])
        p = []
        if not secs:
            p.append("no existing_sections recorded — list every heading of the live page")
        for sct in secs:
            a = sct.get("action")
            if a not in UPDATE_ACTIONS:
                p.append(f"'{sct.get('heading')}': action must be Keep/Rewrite/Cut/Move/Add")
            elif a in ("Keep", "Rewrite") and not (str(sct.get("new_row") or "").isdigit() and 1 <= int(sct["new_row"]) <= nrows):
                p.append(f"'{sct.get('heading')}': {a} needs new_row (row number)")
            # ISSUE-123: a same-page Move gives its row in new_row (read by K207 and the Section Map)
            elif a in ("Cut", "Move") and not str(sct.get("target") or "").strip() and not (
                    a == "Move" and str(sct.get("new_row") or "").isdigit() and 1 <= int(sct["new_row"]) <= nrows):
                p.append(f"'{sct.get('heading')}': {a} needs target (row number or owner URL)")
        add("K77", not p, "; ".join(p) or f"all {len(secs)} old sections have a decision")

    # warnings: repeated link target (L59), empty fact register
    targets = [url_path((r.get("connection") or "").split("→")[-1].strip()) for r in rows if (r.get("connection") or "").strip()]
    rep = sorted({t for t in targets if targets.count(t) > 1})
    if rep:
        add("K78w", False, f"same target linked more than once (second link passes no extra PageRank, L59): {rep}", severity="warn")
    if not data.get("facts"):
        add("K40w", False, "fact register empty — list every number/fact the page will state", severity="warn")

    # K104 the three filters on every query and attribute (L16-01, U-13)
    p = []
    for kind, items, key in (("query", qs, "query"), ("attribute", ats, "attribute")):
        for it in items:
            vals = {}
            for f in FILTERS:
                v = str(it.get(f) or "").strip().lower()
                vals[f] = v
                if v not in ("yes", "no"):
                    p.append(f"{kind} '{it.get(key)}': {f.capitalize()} must be yes or no")
                elif not str(it.get(f + "_evidence") or "").strip():
                    p.append(f"{kind} '{it.get(key)}': {f.capitalize()} has no evidence")
            pl = str(it.get("placed_in") or "").strip()
            if vals.get("relevance") == "no" and pl.isdigit():
                p.append(f"{kind} '{it.get(key)}': not relevant to the Source Context but placed in row {pl} (L16-01)")
    add("K104", not p and bool(qs or ats), "; ".join(cut(p, 25)) + (f" … {len(p) - 25} more" if len(p) > more_at(25) else "") if p else
        (f"Prominence, Popularity and Relevance recorded with evidence on {len(qs)} queries and {len(ats)} attributes" if (qs or ats) else "no queries/attributes to filter"))

    # K81 / K82 SERP Analysis findings and Frame Semantics elements, when the user supplied them (U-06, U-07)
    for cid, key, cnt, label in (("K81", "serp_findings", "serp_count", "SERP finding"), ("K82", "frames", "frame_element_count", "frame element")):
        items = data.get(key) or []
        if not items:
            gname = "SERP Analysis" if cid == "K81" else "Frame Semantics"
            n = 0
            if ledger is not None:
                from ledger import gpt_sources
                n = sum(len(x.get("items", [])) for x in gpt_sources(ledger, gname))
            add(cid, True, f"{n} {gname} items are in the Data Ledger; their placement is checked by K105" if n else
                f"no {label}s listed here; K105 fails unless {gname} is in the ledger or listed as a missing input")
            continue
        p = []
        if str(data.get(cnt)) != str(len(items)):
            p.append(f"{cnt} ({data.get(cnt)}) must equal the number listed ({len(items)})")
        for it in items:
            name = it.get("finding") or f"{it.get('frame')}/{it.get('element')}"
            pl = str(it.get("placed_in") or "").strip()
            if pl == "Drop":
                if not str(it.get("reason") or "").strip():
                    p.append(f"'{name}': dropped without reason")
            elif not (pl == "REF" or (pl.startswith("OTHER:") and pl[6:].strip()) or (pl.isdigit() and 1 <= int(pl) <= nrows)):
                p.append(f"'{name}': placed_in '{pl}' must be a row number, REF, OTHER:<url> or Drop")
        add(cid, not p, "; ".join(cut(p, 15)) or f"all {len(items)} {label}s applied")

    # K84 outro row, K85 article summary in the intro, K96 no link in the intro (L67-04, L60-01, L37-05)
    add("K84", any(r.get("outro") for r in rows), "outro row present" if any(r.get("outro") for r in rows)
        else "no row is marked \"outro\": true — the closing section is a critical zone")
    h1_steps = " ".join(str(s) for s in (rows[0].get("steps") or [])) if rows else ""
    add("K85", bool(re.search(r"summar", h1_steps, re.I)), "intro carries the article-level summary instruction"
        if re.search(r"summar", h1_steps, re.I) else "H1 row has no article-level summary instruction")
    add("K96", not (rows and (rows[0].get("connection") or "").strip()), "no link in the intro"
        if not (rows and (rows[0].get("connection") or "").strip()) else "the H1/intro row carries a link")

    # K86 page-wide terms and section terms listed (L50-01, L68-01)
    p = []
    if not data.get("pagewide_terms"):
        p.append("pagewide_terms missing")
    p += [f"row {i+1} has no section_terms" for i, r in enumerate(rows) if r.get("zone") == "MC" and base_level(r.get("level")) == "H2" and not r.get("section_terms")]
    add("K86", not p, "; ".join(cut(p, 15)) or "page-wide terms and section terms listed")

    # K110 n-grams position-locked, verbatim (U-28); K111 AI Overview sentences → EAV → passage → fact (U-31)
    def low(x):
        return re.sub(r"\s+", " ", str(x or "")).strip().lower()
    p110, p111, n110, n111 = [], [], 0, 0
    fact_keys = {(low(f.get("entity")), low(f.get("attribute"))) for f in data.get("facts", [])}
    fact_status = {(low(f.get("entity")), low(f.get("attribute"))): low(f.get("status")) for f in data.get("facts", [])}
    fact_value = {(low(f.get("entity")), low(f.get("attribute"))): low(f.get("value")) for f in data.get("facts", [])}
    for src in (ledger or {}).get("sources", []):
        for it in src.get("items", []):
            pl, term = str(it.get("placed_in") or "").strip(), low(it.get("item"))
            if src.get("kind") == "ngram":
                if pl == "PAGE":
                    n110 += 1
                    if term not in {low(t) for t in data.get("pagewide_terms") or []}:
                        p110.append(f"'{it.get('item')}': placed PAGE but not in pagewide_terms, word for word")
                elif pl.isdigit() and 1 <= int(pl) <= nrows:
                    n110 += 1
                    r = rows[int(pl) - 1]
                    hay = NEGATED_RE.sub(" ", low(" ".join([str(r.get("vector") or "")] + [str(t) for t in r.get("section_terms") or []] + positive_steps(r))))
                    if not any(has_term(f, hay) for f in term_forms(it.get("item"))):
                        p110.append(f"'{it.get('item')}': not found word for word in row {pl} (heading, section_terms or a step that is not a boundary / do-not-cover step)")
            elif src.get("kind") == "aio" and pl.isdigit() and 1 <= int(pl) <= nrows:
                n111 += 1
                r = rows[int(pl) - 1]
                passages = " ".join(low(x) for x in passage_parts(r))
                if not passages:
                    p111.append(f"row {pl}: holds an AI Overview fact but has no 'Passage:' step")
                else:
                    cor_ = low(it.get("corroboration"))
                    for e in str(it.get("eav") or "").split(";"):
                        parts_ = [low(x) for x in e.split("|")]
                        if len(parts_) != 3:
                            continue
                        mine_ = [low(x) for x in passage_parts(r) if parts_[1] in low(x)]
                        if not mine_:
                            p111.append(f"row {pl}: no part of the row's Passage step names the attribute '{parts_[1]}' — one Passage part "
                                        f"per AI Overview fact, parts split by ' {PASSAGE_SEP} '")
                        elif cor_.startswith("confirmed:") and not any(parts_[2] in x for x in mine_):
                            p111.append(f"row {pl}: the Passage step for '{parts_[1]}' does not state the value '{parts_[2]}' word for word")
                        elif not cor_.startswith("confirmed:") and not any("verify" in x for x in mine_):
                            p111.append(f"row {pl}: the value of '{parts_[1]}' is not confirmed — its Passage step must tell the writer to verify it")
                for e in str(it.get("eav") or "").split(";"):
                    parts = [low(x) for x in e.split("|")]
                    if len(parts) == 3 and (parts[0], parts[1]) not in fact_keys:
                        p111.append(f"AI Overview fact '{parts[0]} | {parts[1]}' (row {pl}) is not in the brief's facts list")
                    elif len(parts) == 3:
                        cor, fs = low(it.get("corroboration")), fact_status.get((parts[0], parts[1]), "")
                        want = "conflict" if cor.startswith("conflict:") else "unverified" if cor.startswith("none found") else \
                            "verified" if cor.startswith("confirmed:") else "?"
                        if want == "?":
                            p111.append(f"AI Overview fact '{parts[0]} | {parts[1]}': corroboration must start with 'confirmed:', 'none found' or 'conflict:'")
                        elif fs != want:
                            p111.append(f"fact '{parts[0]} | {parts[1]}': status is '{fs}', the ledger's corroboration says '{want}'")
                        if want == "verified" and fact_value.get((parts[0], parts[1])) != parts[2]:
                            p111.append(f"fact '{parts[0]} | {parts[1]}': the fact register says '{fact_value.get((parts[0], parts[1]))}', "
                                        f"the AI Overview EAV says '{parts[2]}' — one value, or mark the fact conflict")
    add("K110", not p110, "; ".join(cut(p110, 20)) or f"{n110} n-grams position-locked word for word")

    # K112 Keyword Segregator clusters are used, not only parked (U-30): the row that receives a cluster's queries
    # names that cluster's context and perspective, word for word, in its heading, section terms or steps
    p112, n112 = [], 0
    for src in (ledger or {}).get("sources", []):
        if not str(src.get("name", "")).lower().startswith("keyword segregator") or src.get("kind") != "query":
            continue
        from ledger import label_of
        seen_ = set()
        for it in src.get("items", []):
            pl = str(it.get("placed_in") or "").strip()
            if not (pl.isdigit() and 1 <= int(pl) <= nrows):
                continue
            for lab in ("context", "perspective"):
                val = low(label_of(it, src, lab))
                if not val or (pl, lab, val) in seen_:
                    continue
                seen_.add((pl, lab, val))
                n112 += 1
                r = rows[int(pl) - 1]
                hay = low(" ".join([str(r.get("vector") or "")] + [str(t) for t in r.get("section_terms") or []] + positive_steps(r)))
                if not has_term(val, hay):
                    p112.append(f"row {pl}: holds queries of cluster '{it.get('group')}' but never names their {lab} '{label_of(it, src, lab)}'")
    add("K112", not p112, "; ".join(cut(p112, 20)) + (f" … {len(p112) - 20} more" if len(p112) > more_at(20) else "") if p112 else
        f"{n112} cluster context / perspective labels named in the rows that hold their queries")
    add("K111", not p111, "; ".join(cut(p111, 20)) or f"{n111} AI Overview sentences carried as EAV facts with a Passage step")

    # K87 boolean headings answered with Yes, / No, or suggestion + if (L79-05)
    p = [f"row {i+1} '{r.get('vector', '')[:45]}'" for i, r in enumerate(rows)
         if BOOLEAN_RE.match(str(r.get("vector") or "")) and not re.search(r"\bYes,|\bNo,|\bif\b", " ".join(str(s) for s in r.get("steps") or []))]
    add("K87", not p, ("boolean heading without a Yes, / No, / if instruction: " + "; ".join(p)) if p else "boolean headings instruct a Yes, / No, or if answer")

    # K89 no main-content link to an unwritten target (L62-07)
    p = [f"row {i+1}" for i, r in enumerate(rows) if r.get("zone") == "MC" and (r.get("connection") or "").strip() and r.get("unwritten")]
    add("K89", not p, ("main-content link to an unpublished page (move it to SC or wait): " + ", ".join(p)) if p else "no main-content link to an unpublished page")

    # K92 / K93 / K95 quality-node and YMYL requirements (L70-04, L28-02, L82-06, L34-02)
    heavy = bool(page.get("quality_node") or page.get("ymyl"))
    add("K92", (not heavy) or bool(data.get("candidate_sources")), "candidate sources listed" if data.get("candidate_sources")
        else ("not a quality/YMYL page" if not heavy else "quality/YMYL page without candidate_sources"))
    ok93 = (not heavy) or all(str(page.get(k) or "").strip() for k in ("author", "author_credentials", "reviewer"))
    add("K93", ok93, "expert author, credentials and reviewer named" if heavy and ok93 else
        ("not a quality/YMYL page" if not heavy else "page.author, page.author_credentials and page.reviewer are required on a quality/YMYL page"))
    qc = data.get("quality_columns") or {}
    ok95 = (not page.get("quality_node")) or all(qc.get(k) for k in ("ranker", "authority", "taxonomy"))
    add("K95", ok95, "three query columns present (ranker, authority, taxonomy)" if page.get("quality_node") and ok95 else
        ("not a quality node" if not page.get("quality_node") else "quality node needs quality_columns: ranker, authority, taxonomy"))

    # K97 SC rows use paragraphs, not tables (L43-05)
    p = [f"row {i+1}" for i, r in enumerate(rows) if r.get("zone") == "SC"
         and any(re.search(r"\btable\b", str(s), re.I) and not re.search(r"\bno table\b", str(s), re.I)
                 and not str(s).strip().lower().startswith(BOUNDARY_PREFIXES) for s in r.get("steps") or [])]
    add("K97", not p, ("SC rows asking for a table: " + ", ".join(p)) if p else "SC rows use paragraphs")

    # K113 boundary entries (U-35), K114 the last step is the contextual bridge (U-38), K115 the steps mirror the row fields (U-34).
    # These read the steps only: they prove the entries are there and agree with the fields, not that their content is right (review).
    def _entry(steps, prefix):
        return [x for x in steps if x.strip().lower().startswith(prefix.lower()) and x.split(":", 1)[1].strip()]

    def _norm(t):
        return re.sub(r"\s+", " ", str(t or "")).strip().lower()
    p113, p114, p115 = [], [], []
    for i, r in enumerate(rows):
        lv = base_level(r.get("level"))
        if lv not in HEADING_LEVELS or (commercial and lv == "H3" and FAQ_RE.search(str(r.get("vector") or ""))):
            continue  # the H1 has its own intro plan; the FAQs H3 is a container with no text of its own
        steps = [str(x) for x in r.get("steps") or []]
        missing = [x for x in BOUNDARY_STEPS if not _entry(steps, x)]
        if missing and _entry(steps, "Boundaries:"):
            # one 'Boundaries:' step may replace the three boundary entries on any row (U-49); an H2/H3 still states its Section job
            missing = [] if lv in ("H4", "H5") else [x for x in missing if x == "Section job:"]
        if missing:
            p113.append(f"row {i+1}: no " + ", ".join(f"'{x}'" for x in missing) + " (one 'Boundaries:' step may replace the three boundary entries)")
        if not _entry(steps[-1:], "Contextual bridge:"):
            p114.append(f"row {i+1}")
        elif BRIDGE_ANNOUNCE_RE.search(steps[-1]):
            # ISSUE-92/93 (L19-04): the step names the fact the section ends on, never a sentence that walks to the next heading
            p114.append(f"row {i+1} (the bridge step announces the next heading: name the last fact, with the hint word inside it)")
        d, joined = [], _norm(" ".join(steps))
        fmt, wl = _entry(steps, "Format and size:"), str(r.get("word_limit") or "").strip()
        if not fmt:
            d.append("no 'Format and size:' step")
        elif wl.isdigit() and not re.search(r"(?<!\d)" + wl + r"(?!\d)", " ".join(fmt)):
            d.append(f"word_limit {wl} is not in the 'Format and size:' step")
        gone = [str(x) for x in r.get("do_not_cover") or [] if _norm(x) not in joined]
        if gone:
            d.append("do_not_cover items not in the steps word for word: " + ", ".join(cut(gone, 5)))
        pos_joined = _norm(" ".join(positive_steps(r)))
        gone = [str(x) for x in r.get("section_terms") or [] if _norm(x) not in pos_joined and _norm(x) not in _norm(r.get("vector"))]
        if gone:
            d.append("section_terms not in the heading or in a step that is not a boundary step, word for word: " + ", ".join(cut(gone, 5)))
        nc_steps = _entry(steps, "Non-commodity:")
        if lv in ("H2", "H3") and not nc_steps:
            d.append("no 'Non-commodity:' step (the field alone is not seen by the writer)")
        elif lv in ("H2", "H3") and _norm(r.get("non_commodity")) and not any(_norm(r.get("non_commodity")) in _norm(x) for x in nc_steps):
            d.append("the 'Non-commodity:' step does not carry the non_commodity field's text (field and step must give the same assignment)")
        if d:
            p115.append(f"row {i+1}: " + "; ".join(d))
    add("K113", not p113, "; ".join(cut(p113, 20)) or "every section row states its job, what is already covered, what not to repeat and what not to pre-answer")
    # K120 the instruction is shorter than the work (U-49): a cell much longer than the section it describes is read as a checklist.
    p120 = []
    for i, r in enumerate(rows):
        wl = str(r.get("word_limit") or "").strip()
        nw = len(" ".join(str(x) for x in r.get("steps") or []).split())
        if wl.isdigit() and base_level(r.get("level")) in HEADING_LEVELS and nw > 2 * int(wl) + 100:
            p120.append(f"row {i+1}: {nw} instruction words for a {wl}-word section")
    add("K120", not p120, ("instructions longer than twice the section plus 100 words — cut repeated boundaries and term lists: " + "; ".join(cut(p120, 20)))
        if p120 else "every cell is shorter than twice its section plus 100 words", severity="warn")
    # K121 required wording is wording a reader would use (U-49): no bare verb lists, no long variant lists.
    p121, w121 = [], []
    for i, r in enumerate(rows):
        for x in _entry([str(s) for s in r.get("steps") or []], "Required wording:"):
            if VERB_LIST_RE.search(x):
                p121.append(f"row {i+1}: a bare list of query verbs ('{VERB_LIST_RE.search(x).group(0)}') — answer the represented query, do not print its verbs")
            q = re.findall(r'"([^"]+)"', x)
            if len(q) > MAX_REQUIRED_TERMS:
                w121.append(f"row {i+1}: {len(q)} quoted terms")
    add("K121", not p121, "; ".join(cut(p121, 20)) or "no Required wording step asks for a list of query verbs")
    if w121:
        add("K121w", False, f"more than {MAX_REQUIRED_TERMS} required terms in one row — keep the ones the section needs, send near-duplicates to other rows or drop them with a reason: " + "; ".join(w121[:20]), severity="warn")

    # K122 claim ownership across the page (U-50, U-51): the page states one thesis; every claim it explains has one home row; a claim's
    # markers (its numbers, quotes, distinctive phrases) and every fact value enter the positive steps of the home row and of declared
    # uses only. A value written into the steps of several rows is how one quote ends up explained in four sections.
    # K122w (U-52): two rows whose Section jobs share most of their words probably answer the same question (sibling rows excepted).
    p122, w122, nrows = [], [], len(rows)
    if not str(page.get("thesis") or "").strip():
        p122.append("page.thesis is empty — state in one sentence the argument the page makes (U-51)")
    claims = data.get("claims")
    if not isinstance(claims, list) or not claims:
        p122.append("no 'claims' list — give every claim the page explains one home row (U-50)")
        claims = []

    def _rowno(x):
        try:
            n_ = int(str(x).strip())
        except ValueError:
            return None
        return n_ if 1 <= n_ <= nrows else None
    pos_text = [_norm(" ".join(positive_steps(r))) for r in rows]
    allowed_for = {}
    for k_, c in enumerate(claims, 1):
        lab = f"claim {k_} ({str(c.get('claim') or '')[:50]})"
        if not str(c.get("claim") or "").strip():
            p122.append(f"claim {k_}: no claim text")
        h = _rowno(c.get("home_row"))
        if h is None:
            p122.append(f"{lab}: home_row is not a row number of this brief")
            continue
        allowed = {h}
        for u in c.get("uses") or []:
            ur = _rowno(u.get("row"))
            if ur is None or ur == h:
                p122.append(f"{lab}: a use names no other row of this brief")
                continue
            if str(u.get("use") or "").strip().lower() not in CLAIM_USES:
                p122.append(f"{lab}: use in row {ur} is '{u.get('use')}' — one of {', '.join(CLAIM_USES)}")
            if not str(u.get("reason") or "").strip():
                p122.append(f"{lab}: use in row {ur} has no reason")
            allowed.add(ur)
        for m in c.get("markers") or []:
            nm = _norm(m)
            if len(nm) < 2:
                continue
            allowed_for.setdefault(nm, set()).update(allowed)
            leak = [i + 1 for i, t in enumerate(pos_text) if (i + 1) not in allowed and nm in t]
            if leak:
                p122.append(f"{lab}: '{m}' is in the steps of row(s) {', '.join(map(str, leak))} — not its home row {h} and not a declared use")
    for f in data.get("facts", []):
        v = _norm(f.get("value"))
        if len(v) < 3:
            continue
        hit = [i + 1 for i, t in enumerate(pos_text) if v in t]
        extra = [x for x in hit if x not in allowed_for.get(v, set())]
        if len(hit) > 1 and extra:
            p122.append(f"fact '{f.get('attribute')}' value '{f.get('value')}' is in the steps of rows {', '.join(map(str, hit))} — give it a claim "
                        f"with its value as a marker, one home row and the other rows as declared uses, or remove it from those rows")
    jobs = []
    for i, r in enumerate(rows):
        steps = [str(x) for x in r.get("steps") or []]
        if any(x.strip().lower().startswith("sibling variation:") for x in steps):
            continue  # sibling rows share a job shape on purpose (U-37); their difference is checked by review
        for x in steps:
            if x.strip().lower().startswith("section job:"):
                toks = set(re.findall(r"[a-z0-9]+", x.split(":", 1)[1].lower())) - JOB_STOP
                if len(toks) >= 4:
                    jobs.append((i + 1, toks))
    for a_ in range(len(jobs)):
        for b_ in range(a_ + 1, len(jobs)):
            (ia, ta), (ib, tb) = jobs[a_], jobs[b_]
            j = len(ta & tb) / len(ta | tb)
            if j >= JOB_OVERLAP:
                w122.append(f"rows {ia} and {ib} share {j:.0%} of their Section job words")
    add("K122", not p122, "; ".join(cut(p122, 20)) + (f" … {len(p122) - 20} more" if len(p122) > more_at(20) else "") if p122 else
        f"thesis stated; {len(claims)} claims each with one home row; no claim marker or fact value outside its home and declared uses")
    if w122:
        add("K122w", False, "possible same-question rows — if the reader question, evidence and outcome are the same, merge the item into one row "
                            "as a step (U-52): " + "; ".join(cut(w122, 20)), severity="warn")
    repeat_across_rows(data, rows, add)
    add("K114", not p114, ("the last step is not a 'Contextual bridge:' that names the section's last fact: " + ", ".join(cut(p114, 30))) if p114 else "every section row ends with its contextual bridge step")
    add("K115", not p115, "; ".join(cut(p115, 20)) or "the steps carry the word limit, Do NOT cover list, section terms and non-commodity slot of the row fields")

    # K116 answer trace (U-42): an item placed in a row names the step of that row that carries it; that step exists and is not a boundary.
    # K117 attribute touch (U-45): an attribute sent to its owner page names the row of this page that keeps its short answer, or says why none.
    # Both read fields only: they prove the trace is there and points at a real step or row, not that the answer is right (review, U-47).
    from ledger import ANSWER_KINDS as _AK
    p116, n116, g116, p117, n117 = [], 0, 0, [], 0
    for src in (ledger or {}).get("sources", []):
        for it in src.get("items", []):
            pl = str(it.get("placed_in") or "").strip()
            if src.get("kind") in _AK and pl.isdigit() and 1 <= int(pl) <= nrows:
                n116 += 1
                g116 += 1 if _norm(it.get("answer_gap")) else 0
                ans = str(it.get("answer") or "").strip()
                lab = _norm(re.split(r"[:—|]", ans)[0]) if ans else ""
                r = rows[int(pl) - 1]
                if not lab:
                    p116.append(f"'{str(it.get('item'))[:50]}': row {pl}, no `answer`")
                elif lab.startswith(tuple(x.rstrip(":") for x in BOUNDARY_PREFIXES)):
                    p116.append(f"'{str(it.get('item'))[:50]}': `answer` names the boundary step '{ans[:40]}' of row {pl} — a boundary tells the writer what not to write")
                elif lab.startswith(INTERNAL_PREFIX.rstrip(":")):
                    p116.append(f"'{str(it.get('item'))[:50]}': `answer` names the 'Internal check' step of row {pl} — that step records our own "
                                f"verification and is never written, so it answers nothing; name the step that tells the writer what to say")
                elif lab != "heading" and not any(_norm(x).startswith(lab + ":") for x in positive_steps(r)):
                    p116.append(f"'{str(it.get('item'))[:50]}': row {pl} has no step '{ans[:40]}:'")
            if src.get("kind") == "attribute" and pl.startswith("OTHER:"):
                n117 += 1
                t = str(it.get("touch") or "").strip()
                if t and not (t.isdigit() and 1 <= int(t) <= nrows):
                    p117.append(f"'{it.get('item')}': touch '{t}' is not a row of this brief")
                elif not t and not _norm(it.get("no_touch_reason")):
                    p117.append(f"'{it.get('item')}': sent to {pl[6:]} with no touch row and no no_touch_reason")
    import process_checks as _PC
    p116 += _PC.must_cover_problems(rows, ledger)
    add("K116", not p116, "; ".join(cut(p116, 20)) + (f" … {len(p116) - 20} more" if len(p116) > more_at(20) else "") if p116 else
        f"{n116} placed items name the step that carries them ({g116} record a part the row does not answer)")
    add("K117", not p117, "; ".join(cut(p117, 20)) or f"{n117} attributes sent to an owner page each name a touch row or give a reason")

    # K118 competitors are internal checks only (U-46): a competitor's brand or domain appears in the steps only inside 'Internal check:' steps.
    comps = [str(c).lower() for c in (ledger or {}).get("competitors") or [] if str(c).strip().lower() != "none"]
    names = data.get("competitor_names") or {}
    p118 = [f"competitor_names has no brand name for {c} (give the name the competitor is known by, so the steps can be checked)" for c in comps
            if not _norm((names or {}).get(c) if isinstance(names, dict) else "")]
    watch = set(comps) | {_norm(x) for x in (names.values() if isinstance(names, dict) else []) if _norm(x)}
    for i, r in enumerate(rows):
        for x in r.get("steps") or []:
            sx = _norm(x)
            if sx.startswith(INTERNAL_PREFIX):
                continue
            hit = sorted(w for w in watch if w and w in sx)
            if hit:
                p118.append(f"row {i+1}: step '{str(x)[:50]}…' names {', '.join(hit)} — a competitor is never evidence for the article; move it to an 'Internal check:' step")
    add("K118", not p118, "; ".join(cut(p118, 20)) + (f" … {len(p118) - 20} more" if len(p118) > more_at(20) else "") if p118 else
        (f"no competitor is named outside 'Internal check:' steps ({len(comps)} competitors watched)" if comps else "no competitors declared in the ledger"))

    # K98 annotation text on every linked row (L53-04)
    p = [f"row {i+1}" for i, r in enumerate(rows) if (r.get("connection") or "").strip() and not str(r.get("annotation") or "").strip()]
    add("K98", not p, ("linked rows without annotation text: " + ", ".join(p)) if p else "every linked row has annotation text")

    # K103 / K90 links come from the map: same targets, anchors and positions (U-17, L74-01)
    def parse_conn(c):
        m = re.match(r'^Anchor: "([^"]+)" → (\S+)$', (c or "").strip())
        return (m.group(1), url_path(m.group(2))) if m else None
    mine = {}
    for i, r in enumerate(rows):
        pc = parse_conn(r.get("connection"))
        if pc:
            mine.setdefault(pc[1], []).append({"row": i + 1, "anchor": pc[0], "pos": position_of(r)})
    if links is None:
        add("K103", False, "no links.json from the map — brief-only mode, links not checked against a map", severity="warn")
    else:
        by_path = {url_path(k): v for k, v in links.items()}
        if page_url not in by_path:
            add("K103", False, f"{page_url or 'page.url'} is not in the map's links.json — a map was supplied, so this page must be in it "
                               f"(a page with no links is listed with an empty list); fix the URL or the map")
        else:
            want = {url_path(l["to"]): l for l in by_path[page_url]}
            p, pa = [], []
            for tgt, l in want.items():
                if l.get("position") == "WAIT":
                    if tgt in mine:
                        p.append(f"{tgt}: the map says WAIT (target not published) but the brief links it")
                    continue
                if tgt not in mine:
                    p.append(f"{tgt}: in the map ({l.get('position')}) but missing in the brief")
                    continue
                for got in mine[tgt]:  # every occurrence, not only the first
                    if got["pos"] != l.get("position"):
                        p.append(f"{tgt}: map position {l.get('position')}, brief row {got['row']} is {got['pos']}")
                    if norm(got["anchor"]) != norm(l.get("anchor")):
                        pa.append(f"{tgt}: map anchor \"{l.get('anchor')}\", brief row {got['row']} has \"{got['anchor']}\"")
                    live = str(l.get("status") or "").lower() in ("published", "live", "green")
                    if l.get("status") and bool(rows[got["row"] - 1].get("unwritten")) == live:
                        p.append(f"{tgt}: the map says the target is {l.get('status')}, brief row {got['row']} marks it {'unwritten' if live else 'live'}")
            for tgt in mine:
                if tgt not in want:
                    p.append(f"{tgt}: linked in brief row {mine[tgt][0]['row']} but not in the map — add it to the map first")
            add("K103", not p, "; ".join(cut(p, 25)) or f"{len(mine)} links match the map (targets and positions)")
            add("K90", not pa, "; ".join(cut(pa, 25)) or "anchors match the map")
    if links is None:
        add("K90", True, "anchor check runs with the map's links.json")
    elif url_path(page.get("url", "")) not in {url_path(k) for k in links}:
        add("K90", False, "anchors cannot be checked: this page is not in the map's links.json")

    # K105 Data Ledger: every supplied item accounted for (U-15); K106 pre-build gate confirmed (U-22)
    if ledger is None:
        add("K105", False, "no Data Ledger — run with --ledger ledger.json (every source added with ledger.py add)")
        add("K106", False, "pre-build gate not confirmed (no ledger)")
    else:
        from ledger import gate_problems
        lp, summ = gate_problems(ledger, nrows=nrows)
        known_pages = {url_path(v) for v in ownership.values()} | {url_path(k) for k in (links or {})} | \
                      {url_path(l.get("to")) for v in (links or {}).values() for l in v}
        if known_pages:  # a map or a page list was supplied: OTHER must name a page that exists in it
            for s_ in ledger.get("sources", []):
                for it in s_.get("items", []):
                    pl = str(it.get("placed_in") or "").strip()
                    if pl.upper().startswith("OTHER:") and url_path(pl[6:]) not in known_pages:
                        lp.append(f"{s_.get('name')}: '{it.get('item')}' is sent to {pl[6:]}, which is not a page in the map — use the real owner, or GAP")
        add("K105", not lp, ("; ".join(cut(lp, 25)) + (f" … {len(lp) - 25} more" if len(lp) > more_at(25) else "")) if lp else
            f"{sum(s['received'] for s in summ)} items from {len(summ)} sources, all accounted for")
        g = ledger.get("gate") or {}
        ok = bool(g.get("shown") and g.get("confirmed_by_user"))
        add("K106", ok, "pre-build gate shown and confirmed by the user" if ok else
            "pre-build gate not confirmed — show `ledger.py gate` output to the user, wait for yes, then set gate.shown and gate.confirmed_by_user",
            severity="error" if final else "warn")

    # K107 the six final questions, answered with evidence and confirmed by the user (U-23)
    fc = data.get("final_check") or []
    p = []
    if len(fc) != FINAL_QUESTIONS:
        p.append(f"final_check has {len(fc)} entries (need {FINAL_QUESTIONS})")
    p += [f"final question {i+1}: {k} missing" for i, x in enumerate(fc) for k in ("question", "answer", "evidence") if not str(x.get(k) or "").strip()]
    if not data.get("final_check_confirmed"):
        p.append("final_check_confirmed is not true — the user has not confirmed yet")
    else:
        fp = approval_fingerprint(data, ledger, ownership, links, project_facts)
        if data.get("approved_fingerprint") != fp:
            p.append(f"the rows or the ledger changed after the user's yes (approved_fingerprint '{data.get('approved_fingerprint')}' ≠ current '{fp}') — "
                     f"show the change, ask again, then record the fingerprint printed by --fingerprint")
    add("K107", not p, "; ".join(p) or "six final questions answered with evidence and confirmed", severity="error" if final else "warn")

    writer_checks(data, rows, add, ledger, final)
    visual_checks(data, rows, add)
    centerpiece_checks(data, rows, add)
    aio_citation_checks(data, rows, add, ledger)

    lecture_brief_checks(data, rows, ledger, add)
    # U-135: lecture review rules decided by script from the brief and its extractions (K167-K186); the synonym pairings
    # they accept are judgments the judges check (K187)
    import extraction_checks
    global LAST_JUDGMENTS
    LAST_JUDGMENTS = extraction_checks.run(data, rows, ledger, add)  # kept outside the brief: it must not touch the fingerprint
    # U-138 to U-204: the measurable part of the expert-layer rules (K188-K229w), from the brief's `expert` block
    import expert_checks
    expert_checks.brief_checks(data, rows, ledger, add, ownership)
    # U-210 to U-213 (2026-11-02): step and data IDs, competitor-read depth by agents, verbatim AI answers, own rule review
    import process_checks
    process_checks.brief_checks(data, ledger, add, {r["id"]: r["text"] for r in (rules or [])}, TEXT_DIR, final, BRIEF_PATH)

    # K164 U-127: a Root, money (Commercial), YMYL or quality-node brief carries a separate reviewer agent's findings, each resolved
    if final and needs_reviewer(data):
        ra = data.get("review_agent") or {}
        p = []
        if not str(ra.get("reviewer") or "").strip():
            p.append("no review_agent.reviewer (Step 7.4: spawn a fresh agent with the brief, ownership, links and the registry)")
        f = ra.get("file")
        fp = os.path.join(TEXT_DIR, f) if f and not os.path.isabs(f) else f
        if not fp or not os.path.exists(fp):
            p.append("review_agent.file (the reviewer's own answer, saved as a file) is missing")
        found = ra.get("findings")
        if not isinstance(found, list):
            p.append("review_agent.findings must list what the reviewer found (an empty list needs notes of 20+ characters)")
            found = []
        elif not found and len(str(ra.get("notes") or "").strip()) < 20:
            p.append("no findings and no reviewer notes: say what the reviewer checked")
        res = ra.get("resolved") or {}
        open_ = [str(x.get("id") or i) for i, x in enumerate(found, 1) if len(str(res.get(str(x.get("id") or i)) or "").strip()) < 10]
        if open_:
            p.append(f"{len(open_)} reviewer findings not resolved (resolved: {{id: 'fixed: … / kept: reason'}}): {open_}")
        # 2026-11-03: the reading of every rule a script checks only in part is on the reviewer's checklist
        cl = ra.get("checklist") or {}
        want = checklist_ids(rules or [])
        miss = [i for i in want if not isinstance(cl, dict) or not re.match(r"(?i)^(ok\b|finding\s+\S+)", str(cl.get(i) or "").strip())]
        if want and miss:
            p.append(f"review_agent.checklist lacks {len(miss)} of the {len(want)} checklist rules "
                     f"({{rule id: 'ok' or 'finding <id>'}}; validate_brief.py --review-template lists them): {miss}")
        add("K164", not p, "; ".join(p) or f"reviewer agent: {len(found)} findings, all resolved; {len(want)} checklist rules read")

    # K187 U-136: three judges checked the judgment calls (every claim on a Root/money/YMYL/quality brief, a fixed sample on
    # the others, every pairing by meaning), each passed the hidden gold items, and the user decided what they did not all accept
    if final:
        import judges
        add("K187", *judges.k187(data, ledger, TEXT_DIR, LAST_JUDGMENTS))

    # K99 every brief review rule recorded PASS / FIXED / N/A (U-10)
    if rules is None:
        add("K99", False, "koray_rules.txt not found — keep it next to the scripts or pass --rules")
    else:
        need = brief_review_ids(rules, data)
        known = {r["id"] for r in rules}
        rv = data.get("rule_review") or {}
        pv = rv.get("PASS") or {}
        passed = set(pv)
        no_ev = (sorted(passed) if not isinstance(pv, dict) else sorted(k for k, v in pv.items() if not str(v or "").strip()))
        noted = {rid: str(n or "").strip() for st in ("FIXED", "N/A") for rid, n in (rv.get(st) or {}).items()}
        p = []
        if no_ev:
            p.append(f"{len(no_ev)} PASS entries without evidence (PASS is {{rule id: where it shows — row / node / sheet}}): {cut(no_ev, 10)}")
        elif isinstance(pv, dict):
            from validate_map import evidence_problem
            # sheet names, field names written as fields (with an underscore or as page.<field>) — not plain words like "facts"
            places = BRIEF_SHEETS + [k for k in data if "_" in k] + [f"page.{k}" for k in (data.get("page") or {})]
            vague = [(k, why) for k, v in pv.items() for why in [evidence_problem(v.get("where") if isinstance(v, dict) else v, places, len(rows), [r["id"] for r in results])] if why]
            if vague:
                p.append(f"{len(vague)} PASS entries point nowhere: " + "; ".join(f"{k}: {w}" for k, w in cut(vague, 8)))
        unknown = sorted((passed | set(noted)) - known)
        if unknown:
            p.append(f"unknown rule IDs {cut(unknown, 10)}")
        empty = sorted(k for k, v in noted.items() if not v)
        if empty:
            p.append(f"FIXED/N/A without a note: {cut(empty, 10)}")
        open_ids = [i for i in need if i not in passed and i not in noted]
        if open_ids:
            p.append(f"{len(open_ids)} review rules not recorded: {cut(open_ids, 30)}")
        ncl = len(checklist_ids(rules))
        add("K99", not p, "; ".join(p) or f"all {len(need)} brief review rules recorded; " +
            (f"{ncl} rules a script checks in part are on the reviewer's checklist (K164)" if needs_reviewer(data) else
             f"a fixed {round(REVIEW_SAMPLE * 100)}% sample of the {ncl} rules a script checks in part is among them"))
        qp = review_quote_problems(rv, data, rows)
        add("K145", not qp, "; ".join(cut(qp, 8)) + (f" (+{len(qp) - 8} more)" if len(qp) > more_at(8) else "") if qp else
            f"{len(pv) + len(rv.get('FIXED') or {})} PASS/FIXED entries quote the brief where they say, every N/A gives a reason")

    return results


def _words(s):
    return re.findall(r"[a-z0-9]+", str(s or "").lower())


def _overlap(a, b):
    a, b = set(a), set(b)
    return len(a & b) / len(a | b) if a and b else 0.0


def writer_checks(data, rows, add, ledger=None, final=False):
    """U-57 to U-62: the writer reads a short cell; the long steps stay for the checks. Skill thresholds, not lecture rules."""
    page = data.get("page") or {}
    cells = [writer_cell(r) for r in rows]
    low = [c.lower() for c in cells]

    # K125 (U-59): every row has a writer cell, and it is shorter than the section it describes.
    p = []
    for i, r in enumerate(rows):
        w = r.get("writer") or {}
        lab = f"row {i+1} ({str(r.get('vector') or '')[:40]})"
        if not w:
            p.append(f"{lab}: no `writer` cell")
            continue
        if not str(w.get("answers") or "").strip():
            p.append(f"{lab}: writer.answers is empty")
        if not is_faq_container(r) and not [x for x in w.get("plan") or [] if str(x).strip()]:
            p.append(f"{lab}: writer.plan is empty")
        n = len(cells[i].split())
        lim = num(r.get("word_limit")) or 0
        cap = max(int(lim), WRITER_MIN_LIMIT)
        if n > cap:
            p.append(f"{lab}: writer cell is {n} words, longer than its section ({int(lim)} words) — keep this section's decisions, move generic rules to Writer Rules")
    add("K125", not p, "; ".join(cut(p, 20)) + (f" … {len(p) - 20} more" if len(p) > more_at(20) else "") if p else
        f"{len(rows)} writer cells, each shorter than its section")

    # K126 (U-60): the writer cell carries every decision of the steps — terms, Passage values, own data, Do NOT cover — and no link or competitor.
    p = []
    comps = [str(c).lower() for c in (ledger or {}).get("competitors") or [] if str(c).strip().lower() != "none"]
    names = data.get("competitor_names") or {}
    watch = {x for x in set(comps) | {norm(v) for v in (names.values() if isinstance(names, dict) else [])} if x}
    for i, r in enumerate(rows):
        if not r.get("writer"):
            continue
        c, lab = low[i], f"row {i+1}"
        terms = [str(t) for t in r.get("section_terms") or []]
        for s in positive_steps(r):
            if s.strip().lower().startswith("required wording:"):
                terms += re.findall(r'"([^"]+)"', s)
        miss = sorted({t for t in terms if norm(t) and norm(t) not in c})
        if miss:
            p.append(f"{lab}: terms not in the writer cell: {cut(miss, 6)}")
        for s in passage_parts(r):
            m = re.search(r"Confirmed value:\s*(.+?)\.(\s|$)", s)
            if "VERIFY" in s and "[verify]" not in c:
                p.append(f"{lab}: a Passage marked VERIFY has no [VERIFY] tag in the writer cell")
            elif m and norm(m.group(1)) not in c:
                p.append(f"{lab}: Passage value '{m.group(1)}' is not in the writer cell word for word")
            elif m and "[passage" not in c:
                p.append(f"{lab}: Passage value has no [Passage, …] tag in the writer cell")
        nc = str(r.get("non_commodity") or "").strip()
        if nc and not nc.lower().startswith("none"):
            marks = re.findall(r"\d[\d.,–-]*%?|\b[A-Z][a-z]+(?:\s[A-Z][a-z]+)+", nc)
            if "[our data]" not in c:
                p.append(f"{lab}: non-commodity data has no [our data] tag in the writer cell")
            elif marks and not any(norm(mk) in c for mk in marks):
                p.append(f"{lab}: none of the non-commodity values {marks[:3]} is in the writer cell")
        for d in r.get("do_not_cover") or []:
            if norm(d) and norm(d) not in c:
                p.append(f"{lab}: Do NOT cover '{d}' is not in the writer cell")
        if URL_IN_STEP_RE.search(cells[i]):
            p.append(f"{lab}: the writer cell holds a link or URL — links live in Contextual Connection only")
        hit = sorted(w_ for w_ in watch if w_ and w_ in c)
        if hit:
            p.append(f"{lab}: the writer cell names a competitor {hit} (U-46)")
    add("K126", not p, "; ".join(cut(p, 20)) + (f" … {len(p) - 20} more" if len(p) > more_at(20) else "") if p else
        "every writer cell carries its row's terms, Passage values, own data and Do NOT cover list")

    # K258 (U-48, ISSUE-129): a "[with conditions]" tag must write its conditions; K258w: a conditional value in the writer cell keeps them.
    bare, loose = [], []
    for i, r in enumerate(rows):
        pairs = []
        for s in r.get("steps") or []:
            for m in COND_TAG_RE.finditer(str(s)):
                x, cond = m.group(1).strip(" ,.-"), m.group(2).strip(" :;,.")
                if not cond:
                    bare.append(f"row {i+1}: '{x}' is marked [with conditions] but its conditions are not written (U-48)")
                elif x:
                    pairs.append((x, cond))
        for s in passage_parts(r):
            v, cnd = re.search(r"Confirmed value:\s*(.+?)\.(\s|$)", s), re.search(r"Conditions:\s*(.+)", s)
            if v and cnd:
                pairs.append((v.group(1), cnd.group(1).strip(" .")))
        c = low[i]
        for x, cond in pairs:
            if r.get("writer") and norm(x) in c and norm(cond) not in c and not words_near(cond, c):
                loose.append(f"row {i+1}: '{x}' is in the writer cell without its conditions '{cond}'")
    add("K258", not bare, "; ".join(cut(bare, 20)) or "every [with conditions] tag writes its conditions",
        severity="error" if final else "warn")
    add("K258w", not loose, "; ".join(cut(loose, 20)) + (f" … {len(loose) - 20} more" if len(loose) > more_at(20) else "") if loose else
        "every conditional value in a writer cell keeps its conditions", severity="warn")

    # K128 (U-59): no instruction sentence repeated across writer cells; K128w near-repeats.
    seen, exact, near = {}, [], []
    for i, c in enumerate(cells):
        for s, w in writer_sentences(c):
            seen.setdefault(" ".join(w), []).append((i + 1, s))
    for k, v in seen.items():
        rs = sorted({n for n, _ in v})
        if len(rs) > 1:
            exact.append(f"'{v[0][1][:70]}' in rows {', '.join(map(str, rs))}")
    keys = [(k, v) for k, v in seen.items() if len({n for n, _ in v}) == 1]
    for a in range(len(keys)):
        for b in range(a + 1, len(keys)):
            (ka, va), (kb, vb) = keys[a], keys[b]
            if va[0][0] != vb[0][0] and _overlap(ka.split(), kb.split()) >= SENT_NEAR:
                near.append(f"row {va[0][0]} '{va[0][1][:50]}' ≈ row {vb[0][0]} '{vb[0][1][:50]}'")
    add("K128", not exact, ("the same sentence in several writer cells — say it once on the Writer Rules sheet or say what differs: "
                            + "; ".join(cut(exact, 15))) if exact else "no sentence repeated across writer cells")
    if near:
        add("K128w", False, f"{len(near)} near-identical sentences in different rows: " + "; ".join(cut(near, 10)), severity="warn")
    else:
        add("K128w", True, "no near-identical sentences across rows")

    # K129 (U-59): the brief does not write the article. A quoted span longer than a phrase is a model sentence, unless it is fixed text.
    fixed = {norm(f.get("value")) for f in data.get("facts", []) if norm(f.get("value"))}
    p = []
    for i, (r, c) in enumerate(zip(rows, cells)):
        own = fixed | {norm(x) for x in (r.get("writer") or {}).get("fixed_text") or []}
        for q in re.findall(r'"([^"]+)"|“([^”]+)”|(?<![A-Za-z0-9])\'([^\']{20,}?)\'(?![A-Za-z0-9])|(?<![A-Za-z0-9])‘([^’]+)’(?![A-Za-z0-9])', c):
            q = next(x for x in q if x)
            if len(q.split()) > QUOTE_MAX_WORDS and norm(q) not in own:
                p.append(f"row {i+1}: '{q[:60]}…'")
    add("K129", not p, ("model sentences in writer cells — say what the sentence must contain, not the sentence (list real fixed text in writer.fixed_text): "
                        + "; ".join(cut(p, 15))) if p else "no model sentences in writer cells")

    # K130 (U-55): one data point, one row.
    p, ncs = [], [(i + 1, _words(r.get("non_commodity"))) for i, r in enumerate(rows)
                  if str(r.get("non_commodity") or "").strip() and not str(r.get("non_commodity")).strip().lower().startswith("none")]
    for a in range(len(ncs)):
        for b in range(a + 1, len(ncs)):
            if _overlap(ncs[a][1], ncs[b][1]) >= DATA_NEAR:
                p.append(f"rows {ncs[a][0]} and {ncs[b][0]}")
    add("K130", not p, ("the same first-hand data point in two rows — give it one home row: " + "; ".join(cut(p, 15))) if p else
        f"{len(ncs)} non-commodity data points, each in one row")

    # K123 (U-57): after the first sentence the writer uses the short form; the writer cells do not prime the full name.
    p = []
    ce, short = str(page.get("central_entity") or "").strip(), [s for s in page.get("entity_short") or [] if str(s).strip()]
    if not ce:
        p.append("page.central_entity is empty")
    if not short:
        p.append("page.entity_short is empty — give the short forms the writer uses after a section's first sentence (e.g. 'the trek', 'the app', 'the implant')")
    if ce:
        heavy = [f"row {i+1} ({c.count(ce.lower())}×)" for i, c in enumerate(low) if c.count(ce.lower()) > 1]
        if heavy:
            p.append(f"writer cells repeat '{ce}' — name it at most once per cell: " + ", ".join(cut(heavy, 15)))
    add("K123", not p, "; ".join(p) or f"short forms {short} given; no writer cell repeats '{ce}'")

    # K124 (U-58): every competitor page was read in full, and the style targets come from those reads.
    p = []
    reads = data.get("competitor_read") or []
    if not reads:
        p.append("no competitor_read — read every competitor page's body text (Step 3)")
    have = {url_path(x.get("url")) for x in reads}
    if len(comps) > MAX_FULL_READ_COMPETITORS:
        p.append(f"{len(comps)} competitors declared; at most {MAX_FULL_READ_COMPETITORS} are read in full (U-58) — "
                 "further ranking pages go to the centerpiece's above-the-fold reads (U-67)")
    for cmp_ in comps:
        if not any(cmp_ in str(x.get("url") or "").lower() for x in reads):
            p.append(f"{cmp_}: not read")
    for x in reads:
        miss = [f for f in COMP_READ_FIELDS if x.get(f) in (None, "", [])]
        if miss:
            p.append(f"{str(x.get('url'))[:50]}: {', '.join(miss)} missing" + (
                " (a page no engine cites says so: 'not cited'; our own page: 'no citation anywhere')" if "aio_passages" in miss else ""))
        p += aio_passages_problems(x)
        if str(x.get("read") or "").lower() not in ("full", "partial", "blocked"):
            p.append(f"{str(x.get('url'))[:50]}: read must be full, partial or blocked")
    st = data.get("style_targets") or {}
    miss = [f for f in STYLE_FIELDS if st.get(f) in (None, "")]
    if miss:
        p.append("style_targets missing " + ", ".join(miss))
    p += language_proof_problems(reads, st)
    add("K124", not p, "; ".join(cut(p, 15)) or f"{len(have)} competitor pages read; style targets set; language values match language_level.py")

    # K140 (U-85): our page is written in simple language — B1–B2 unless the user chose another level, and the sentence target fits it.
    p = []
    lvl = str(st.get("reading_level") or "").upper().replace("–", "-").replace(" ", "")
    if not lvl:
        p.append("style_targets.reading_level missing — the page's target level (default B1-B2)")
    elif lvl not in READING_TARGETS:
        if not str(st.get("reading_level_reason") or "").strip():
            p.append(f"reading_level '{st.get('reading_level')}' is not simple language (A2-B1, B1, B1-B2, B2) — use B1-B2, or record "
                     f"reading_level_reason with the user's decision")
    else:
        try:
            asw = float(st.get("avg_sentence_words"))
        except (TypeError, ValueError):
            asw = None
        if asw is not None and asw > READING_TARGETS[lvl]:
            p.append(f"avg_sentence_words {st.get('avg_sentence_words')} is too long for {lvl} (at most {READING_TARGETS[lvl]}, skill "
                     f"threshold) — competitors' medians never raise our level (U-85)")
    add("K140", not p, "; ".join(p) or f"page written at {st.get('reading_level')}; sentence target fits it")

    # K141w (U-88): each row's word limit is checked against how much the competitors say on that topic, section by section.
    sr = data.get("section_read") or {}
    if not sr.get("rows"):
        add("K141w", False, "section_read missing — run `section_read.py brief.json <competitor texts> --write`: without it a "
            "row's word_limit is a guess, and a topic competitors cover in 300 words can be planned in 100 (U-88)", severity="warn")
    else:
        p = []
        if len(sr["rows"]) != len(rows):
            p.append(f"section_read has {len(sr['rows'])} rows, the brief {len(rows)} — run section_read.py --write again")
        for x in sr["rows"]:
            n = x.get("row")
            if not isinstance(n, int) or not 1 <= n <= len(rows):
                continue
            r = rows[n - 1]
            try:
                lim, sug = whole(r.get("word_limit")), whole(x.get("suggested_word_limit"))
            except (TypeError, ValueError):
                continue
            if sug > lim and not str(r.get("word_limit_reason") or "").strip():
                p.append(f"row {n} word_limit {lim} < suggested {sug} (competitor max {x.get('max_facts')} facts) — raise it, or "
                         f"record word_limit_reason (e.g. the matched sections are another page's topic)")
        add("K141w", not p, "; ".join(cut(p, 12)) or "every row's word limit fits the competitors' section-level coverage",
            severity="warn")

    # K166 (U-132): brief step 3.0e — our site's GSC and Bing data for this topic and the competitors' SERP positions,
    # read from the file search_data.py wrote (never typed), and a decision for every page of ours already shown for it.
    add("K166", *search_data_problems(data, ledger))

    # K231 (U-208): every page is read once. A full-read competitor's above-the-fold elements are recorded in the same read
    # (competitor_read.above_fold); the centerpiece reuses them with method "competitor read" and fetches nothing again.
    p = []
    cr = {url_path(x.get("url")): x for x in data.get("competitor_read") or [] if x.get("url")}

    def fold(v):  # ISSUE-44/109: a dict {element: what is shown} names only the elements that are shown
        if isinstance(v, dict):
            return [k for k, s in v.items() if s not in (None, False, "", [], {}) and str(s).strip().lower() not in ("none", "no", "false", "n/a")]
        return [e for e in v or [] if str(e).strip()]
    for k, x in cr.items():
        if str(x.get("read") or "").lower() != "blocked" and not fold(x.get("above_fold")):
            p.append(f"{str(x.get('url'))[:50]}: no above_fold elements — record them in the same read (step 3.0)")
    for c in (data.get("centerpiece") or {}).get("competitors") or []:
        x = cr.get(url_path(c.get("url")))
        if x is None:
            continue
        if str(c.get("method") or "").strip().lower() != "competitor read":
            p.append(f"{str(c.get('url'))[:50]}: read in full at step 3.0, so its centerpiece method is 'competitor read', "
                     "not a second fetch")
        a = sorted(str(e).strip().lower() for e in c.get("elements") or [])
        b = sorted(str(e).strip().lower() for e in fold(x.get("above_fold")))
        if a != b:
            p.append(f"{str(c.get('url'))[:50]}: centerpiece elements differ from the competitor read's above_fold")
    add("K231", not p, "; ".join(cut(p, 12)) or f"{len(cr)} competitor pages read once, above the fold recorded in the same read")

    # K232 (U-209): every phase of the brief path was closed by `workflow.py close`, in order (its checks ran in code).
    if ledger is not None:
        import workflow as WF
        pp = WF.phase_problems(ledger)
        add("K232", not pp, "; ".join(cut(pp, 8)) or "every phase closed in order by workflow.py close")

    # K139 (U-83): why each competitor likely ranks, system by system, and what our page or site does about it.
    import why_rank as WR
    need = comps or [x.get("url") for x in reads if str(x.get("read") or "").lower() == "full"]
    nrows = len(rows)

    def _home(h):
        h = str(h).strip()
        return (h.isdigit() and 1 <= int(h) <= nrows) or WR.site_task(h) or (h.upper().startswith("OTHER:") and len(h) > 7)
    read_keys = {WR._key(x.get("url")) for x in reads}
    cp_keys = {WR._key(c.get("url")) for c in (data.get("centerpiece") or {}).get("competitors") or []}
    led_names = [str(s.get("name") or "").lower() for s in (ledger or {}).get("sources", [])]
    dv_keys = set()
    try:
        _dvf = str((data.get("devtools") or {}).get("file") or "")
        _dvp = _dvf if os.path.isabs(_dvf) else os.path.join(TEXT_DIR or ".", _dvf)
        if _dvf and os.path.exists(_dvp):
            dv_keys = {WR._key(x.get("url")) for x in json.load(open(_dvp, encoding="utf-8-sig")).get("pages") or []}
    except ValueError:
        pass

    def _src(src, comp):
        s = src.strip().lower()
        if s == "competitor_read":
            return None if comp in read_keys else "source competitor_read, but this competitor has no competitor_read entry"
        if s == "centerpiece":
            return None if comp in cp_keys else "source centerpiece, but this competitor is not in centerpiece.competitors"
        if s == "devtools":  # U-215: the step 3.0f signal table (devtools_signals.py), read from devtools.file
            return None if comp in dv_keys else "source devtools, but this competitor is not in the step 3.0f signal table (devtools.file)"
        if ledger is not None and not any(s == n or s.startswith(n) for n in led_names if n):
            return f"source '{src}' is not a source in the Data Ledger — add the file with ledger.py add, or name competitor_read / centerpiece"
        return None
    p = WR.problems(data.get("why_rank"), need, _home, _src)
    add("K139", not p, "; ".join(cut(p, 15)) + (f" … {len(p) - 15} more" if len(p) > more_at(15) else "") if p else
        f"{len(data.get('why_rank') or [])} why-they-rank rows for {len(need)} competitors; every gap has an action and a home")

    # K127 (U-62): the sixth final question asks whether the writer cells will produce natural English.
    fc = data.get("final_check") or []
    ok = any(re.search(r"natural english", str(x.get("question") or ""), re.I) and str(x.get("evidence") or "").strip() for x in fc)
    add("K127", ok, "final question on natural English answered with evidence" if ok else
        "final_check has no answered question 'Will these writer cells produce natural English?' (evidence: K123, K125, K128, K129)",
        severity="error" if final else "warn")


def main(argv):
    if hasattr(sys.stdout, "reconfigure"):  # python -I ignores PYTHONUTF8; cp1252 cannot print '→'
        sys.stdout.reconfigure(encoding="utf-8")
    if "--short" in argv:  # the old short problem lists (first 10 to 30 per check); a full run is the default
        import report_limits
        report_limits.FULL = False
        argv = [a for a in argv if a != "--short"]
    rules = load_rules(argv[argv.index("--rules") + 1] if "--rules" in argv else None)
    if "--review-template" in argv:
        need = brief_review_ids(rules or [])
        texts = {r["id"]: r["text"] for r in rules or []}
        print(json.dumps({"rule_review": {"PASS": {}, "FIXED": {}, "N/A": {}},
                          "format (U-126, K145)": {"PASS": {"<rule id>": {"where": "row N, <step>", "quote": "5+ words copied exactly from that row"}},
                                                    "FIXED": {"<rule id>": {"note": "what was fixed", "where": "row N", "quote": "the fixed text, 5+ words"}},
                                                    "N/A": {"<rule id>": "why the rule does not apply to this page (15+ characters)"}},
                          "to_record": {i: texts[i] for i in need},
                          "reviewer_checklist (K164: review_agent.checklist {rule id: 'ok' or 'finding <id>'}; a brief without "
                          "a reviewer records the fixed sample of these with quotes instead)":
                              {i: texts[i] for i in checklist_ids(rules or [])}}, indent=1, ensure_ascii=False))
        return
    if len(argv) < 2 or argv[1] in ("-h", "--help", "help"):
        print(__doc__)
        sys.exit(0 if len(argv) >= 2 else 1)

    def opt(k, default):
        return json.load(open(argv[argv.index(k) + 1], encoding="utf-8-sig")) if k in argv else default
    brief = json.load(open(argv[1], encoding="utf-8-sig"))
    global TEXT_DIR, BRIEF_PATH
    BRIEF_PATH = os.path.abspath(argv[1])
    TEXT_DIR = argv[argv.index("--texts") + 1] if "--texts" in argv else os.path.dirname(os.path.abspath(argv[1]))
    if "--fingerprint" in argv:
        print(approval_fingerprint(brief, opt("--ledger", None), opt("--ownership", {}), opt("--links", None), opt("--facts", [])))
        return
    res = run_checks(brief, opt("--ownership", {}), opt("--facts", []), opt("--links", None), opt("--ledger", None), rules, "--final" in argv)
    import layers
    only = argv[argv.index("--layer") + 1] if "--layer" in argv else None
    if only and only not in layers.LAYERS:
        sys.exit(f"--layer takes {' or '.join(layers.LAYERS)}")
    counts = layers.print_passes(res, only)
    if only:  # one pass only: never a delivery run, the stamp is left as it is
        sys.exit(1 if counts[only][0] else 0)
    errors = [r for r in res if r["status"] == "FAIL"]
    print(f"\n{len(errors)} error(s), {sum(r['status']=='WARN' for r in res)} warning(s) "
          f"(koray {counts['koray'][0]}, expert {counts['expert'][0]})")
    write_stamp(argv[1], ok=not errors and "--final" in argv)
    sys.exit(1 if errors else 0)


def write_stamp(brief_path, ok):
    """The writing gate (Claude Code hook, U-125 session 2026-10-18) lets a draft be written only for a brief that passed
    the final check: <brief>.validated.json holds the brief file's hash. A failed or non-final run removes the stamp, and a
    brief edited after its stamp no longer matches it."""
    import datetime
    import hashlib
    stamp = os.path.splitext(os.path.abspath(brief_path))[0] + ".validated.json"
    if not ok:
        if os.path.exists(stamp):
            os.remove(stamp)
        return
    sha = hashlib.sha256(open(brief_path, "rb").read()).hexdigest()
    json.dump({"brief": os.path.abspath(brief_path), "brief_sha256": sha, "validated": datetime.datetime.now().isoformat(timespec="seconds"),
               "check": "validate_brief.py --final, 0 errors"}, open(stamp, "w", encoding="utf-8"), indent=1)
    print(f"stamp written: {stamp}")


if __name__ == "__main__":
    import json as _json
    try:
        main(sys.argv)
    except FileNotFoundError as _e:
        sys.exit(f"ERROR: file not found: {_e.filename} — check the path")
    except _json.JSONDecodeError as _e:
        sys.exit(f"ERROR: not valid JSON ({_e.msg} at line {_e.lineno}, column {_e.colno}) — fix the file or rebuild it "
                 f"with the script that wrote it")
