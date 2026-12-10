#!/usr/bin/env python3
"""Process checks (2026-11-02, the user's request after the EBC cost-for-Indians brief: "koi bhi step miss nah ho aur robotic
nah lage, competitors ka content achhe se read kare, intent fulfilment, topical coverage ... har steps par ID lagao").

These checks do not judge the writing. They close the doors through which a step was skipped or done in a shortcut:

  K233  (U-210) every step and every data file has an ID in ids.json, and at the final check every ID is done with its
        evidence or waived by the user (ids.py writes and reconciles the register)
  K234  (U-211) each full competitor read was made by a competitor-reader agent and records how deep it read: engagement
        (where the answer starts, examples, tables, lists, images, filler, the first place a reader may leave) and every
        sub-intent with yes / partly / no and a quote from the page's saved text. 2026-11-27, agent version 2: also
        audience {who, quote}, return_to_serp {will_return, why, questions} and writing_pattern. 2026-11-13: also the main content only
        (what boilerplate was cut), every block of it mapped in block_map (no word skipped), the English level, the
        understanding, intent match with the topic, topical coverage, why it ranks with quotes, and every per-competitor
        research file (blocks, Context & Perspective, Entity & Attributes with triples, KD terms, Must cover)
  K235  (U-212) every AI answer (ChatGPT, Gemini, Perplexity, AI Overview) used in the brief is a verbatim capture with its
        raw file; a reconstructed answer stands only with the user's own reason
  K236  (U-213) the rule review is this brief's own: one quote is not reused for many rules, and the review is not a copy of
        a sibling brief's review (same quote, or same rule at the same row number)
  K238  (U-215, 2026-11-08) step 3.0f: every competitor read in full, our page and at most 2 further centerpiece pages were
        checked in Chrome DevTools (desktop and mobile) with devtools_extract.js unchanged, and the signal table is
        devtools_signals.py's own file, or the step is recorded as not done with the reason
  K237w (U-213) a PASS quote that shares no word with its rule and gives no 'why' is listed; judges.py sends every one of
        them to the judges, also on a sampled brief

2026-11-09 (the user's request: "visual semantics dev tools se karwao ... jo codex ne bola woh bhi ... add karo koray seo
plugin mein"), all universal (any niche):
  K239  (U-216) the DevTools pages were read with the visual-semantics extractor (v2): heading hierarchy, contrast, bold,
        block order, sentence next to each visual, hidden text, positions, overlays, overflow, first-screen components, controls
  K240  (U-217) every planned link was opened (link_check.py) and every flagged link has a decision
  K241  (U-218) the site's own live pages were read for the brief's first-party numbers (facts_live.py); every 'differs'
        has a decision
  K242  (U-219) every first-party rate, share or 'X of Y' claim records its denominator, period and definition
  K243  (U-220) a section value table: at least 3 sections per full-read competitor, each with observed evidence, the
        question it answers, an assessment, a confidence with its reason, a label and an action
  K244  (U-221) every page checked in DevTools has a screenshot review note
  K245  (U-222) a YMYL page records a safety and money wording review for every row that gives such guidance
  K246  (U-224) the monitor keeps title and body changes apart, names its control and the update dates it reads around
  K247  (U-225) a limits and unknowns register: what is not known, why, the route that would answer it, and the action
  K248  (U-226) the query types of the network are mapped to page types, with this page's type for the main query
  K251 (2026-11-30; U-42, U-46, U-89) every claim of the rows stands on a claim card; a 'no source' finding is closed only with one
  K250 (2026-11-30; U-89, U-199) a sentence that says what a source says has that source's page saved and read (source_check.py)
  K249w (U-227) a mock-up (draw.io, Figma or a wireframe) of the page's layout, or the reason there is none

Skill thresholds (not Koray's): QUOTE_REUSE_MAX, COPY_SHARE, MIN_INTENTS, WHY_MIN.
"""
import glob
from report_limits import cut, more_at  # noqa: E402  (full FAIL lists, 2026-11-03)
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
QUOTE_REUSE_MAX = 3      # K236: one quote may prove at most this many rules
COPY_SHARE = 0.2         # K236: share of review records repeating a sibling brief (same quote / same rule at the same row)
MIN_INTENTS = 2          # K234: a page's intent is read as at least two sub-intents
WHY_MIN = 20             # K236: a PASS whose quote shares no word with its rule explains itself in 20+ characters
QUOTE_MIN = 5            # words in a sub-intent quote
ENGAGEMENT_INT = ("answer_at_words", "examples", "tables", "lists", "images", "filler_paragraphs")
ENGAGEMENT_TEXT = ("drop_point",)
INTENT_STATUS = ("yes", "partly", "no")
# K234, 2026-11-13 (the user's competitor-reader order): what the one word-by-word read of the main content also records.
READ_TEXT_MIN = 30       # characters in each written judgement (understanding, why it ranks, each visual field)
VISUAL_FIELDS = ("centerpiece", "layout", "buttons", "colors", "icons", "section_boxes")  # K244: step 10, per DevTools page
# 2026-11-13, second order: the agent's files (steps 3 to 6) and the block map that proves no block of the main content was
# skipped ("ek bhi data words chutna nahi chahiye"); frame semantics is made from the keyword only, so no frame file here.
RESEARCH_FILES = ("blocks", "context_perspective", "entity_attributes", "kd_terms", "must_cover")
ENGLISH_FIELDS = ("ease", "style", "simpler_words")
CAPTURES = ("verbatim", "reconstructed")
STOP = set("a an the of and or in on for to with at by from is are was were be been it its this that these those as into "
           "than then there their they them we our you your he she his her not no yes can could will would should may might "
           "must do does did done has have had if when where which who whom what why how all any each every one two more most "
           "other some such only own same so too very just also about after before over under up down out off again per via "
           "page brief rule row rows step steps section sections writer text".split())


def norm(s):
    return re.sub(r"\s+", " ", re.sub(r"[“”‘’\"'`*]", "", str(s or ""))).strip().lower()


def words(s):
    return [w for w in re.findall(r"[a-z0-9]+", norm(s)) if w not in STOP and len(w) > 2]


def share_word(a, b):
    sa = {w[:5] for w in words(a)}
    return any(w[:5] in sa for w in words(b))


def _path(folder, f):
    f = str(f or "").strip()
    f = f if not f or os.path.isabs(f) else os.path.join(folder or ".", f)
    # ISSUE-29: Windows without LongPathsEnabled cannot open a path of 260+ characters unless it carries the \\?\ prefix
    if f and os.name == "nt" and len(os.path.abspath(f)) >= 260 and not f.startswith("\\\\?\\"):
        f = "\\\\?\\" + os.path.abspath(f)
    return f


def _read(path):
    try:
        return open(path, encoding="utf-8", errors="replace").read()
    except OSError:
        return ""


# ------------------------------------------------------------------------------------- must cover (K116), block map (K234)
MUST_STOP = set("""a an the and or but of to in on for with at by from is are was were be been it its this that these those as if
then than so not no do does did can could should would will may might must you your we our they their what which who when where why
how all any each more most some such only very just also into over under about after before per vs one gap sub intent partly match
beat pattern attribute triple triples return serp question must cover page heading""".split())
QUOTE_REUSE = 3  # as K236: one quote carries at most this many records


def trace_words(t):
    """The content words of a text, without their endings, so 'weeks' meets 'week'."""
    out = set()
    for w in re.findall(r"[a-z0-9]+(?:[.,][0-9]+)*", str(t).lower()):
        if w in MUST_STOP or (len(w) < 3 and not w.isdigit()):
            continue
        for end in ("ing", "ies", "es", "s", "ed"):
            if w.endswith(end) and len(w) - len(end) >= 3:
                w = w[:-len(end)]
                break
        out.add(w)
    return out


def must_cover_items(ledger):
    return [it for s in (ledger or {}).get("sources") or [] if str(s.get("name") or "").startswith("Competitor Read")
            and s.get("kind") == "addition" for it in s.get("items") or []]


def must_cover_problems(rows, ledger):
    """K116 (U-42 'placed is not answered'): a must-cover item placed in a row quotes the words of that row that cover it:
    answer = 'Answer plan: "5+ words of the step"'. A step's label alone is in every row, so it proves nothing (2026-11-30)."""
    p, used = [], {}
    for it in must_cover_items(ledger):
        pl = str(it.get("placed_in") or "").strip()
        if not (pl.isdigit() and 1 <= int(pl) <= len(rows)):
            continue
        name = str(it.get("item") or "")[:60]
        m = re.search(r'["“](.+)["”]', str(it.get("answer") or ""))
        q = norm(m.group(1)) if m else ""
        if len(q.split()) < QUOTE_MIN:
            p.append(f"must cover '{name}': row {pl}, answer needs a quote: Answer plan: \"{QUOTE_MIN}+ words of the step that covers it\"")
            continue
        steps = [x for x in rows[int(pl) - 1].get("steps") or [] if not str(x).lower().startswith(("do not cover", "boundar", "internal check"))]
        if not any(q in norm(x) for x in steps):
            p.append(f"must cover '{name}': its quote is not in row {pl}")
            continue
        if not trace_words(it.get("item")) & trace_words(m.group(1)) and len(str(it.get("answer_why") or "").strip()) < 10:
            p.append(f"must cover '{name}': its quote shares no word with it — quote the words that cover it, or say in "
                     f"answer_why how they do")
        used.setdefault((pl, q), []).append(name)
    p += [f"must cover: one quote of row {pl} answers {len(v)} items ({', '.join(v[:3])} …); a quote carries at most {QUOTE_REUSE}"
          for (pl, _q), v in used.items() if len(v) > QUOTE_REUSE]
    return p


BLOCK_LONG = 12  # words: a block this long holds something to read, so its note names something of it


def block_map_problems(tag, blocks, bm):
    """K234: a long block's note carries a word or number of that block. A note written for a whole range of blocks, or a
    letter, is not a read. 'repeat of B012: …' is allowed when the two blocks hold the same text."""
    text = {b.get("id"): str(b.get("text") or "") for b in blocks}
    bad = []
    for i, t in text.items():
        note = str(bm.get(i) or "").strip()
        if len(t.split()) < BLOCK_LONG or not note:
            continue
        if note.lower().startswith("no data"):
            if len(note) < 18:
                bad.append(i)
            continue
        rep = re.match(r"repeat of (B\d+)\b", note, re.I)
        if rep:
            other = trace_words(text.get(rep.group(1).upper(), ""))
            mine = trace_words(t)
            if not other or rep.group(1).upper() == i or len(mine & other) < 0.8 * len(mine | other):
                bad.append(i)
            continue
        own = re.sub(r"^C&P:[^;]*;", "", note).strip() or note  # the heading's words are not this block's words
        if not trace_words(own) & trace_words(t):
            bad.append(i)
    return [f"{tag}: {len(bad)} block notes name nothing of their block ({', '.join(bad[:10])}{' …' if len(bad) > 10 else ''}): "
            f"read the block and note what it says"] if bad else []


# ------------------------------------------------------------------------------------------------------------- K234
def competitor_depth_problems(data, folder):
    p = []
    for x in data.get("competitor_read") or []:
        tag = str(x.get("url"))[:50]
        if str(x.get("read") or "").lower() != "full":
            continue
        af = _path(folder, x.get("agent_file"))
        if not str(x.get("reader") or "").lower().startswith("competitor-reader"):
            p.append(f"{tag}: reader is not 'competitor-reader agent' — every full read is made by its own agent (U-211)")
        elif not af or not os.path.exists(af):
            p.append(f"{tag}: agent_file (the agent's research-data/competitor-read/<domain>.json) not found")
        elif not os.path.normcase(os.path.abspath(af.removeprefix("\\\\?\\"))).startswith(os.path.normcase(os.path.abspath(folder or ".")) + os.sep):
            # ISSUE-120: the agent's own definition file (or any path outside the project) is not its read
            p.append(f"{tag}: agent_file '{str(x.get('agent_file'))[:60]}' is outside the project folder: name the read's "
                     "research-data/competitor-read/<domain>.json")
        eng = x.get("engagement") or {}
        miss = [k for k in ENGAGEMENT_INT if not isinstance(eng.get(k), int) or isinstance(eng.get(k), bool)]
        miss += [k for k in ENGAGEMENT_TEXT if len(str(eng.get(k) or "").strip()) < 10]
        if miss:
            p.append(f"{tag}: engagement missing {', '.join(miss)} (numbers counted on the page; drop_point in words)")
        tf = _path(folder, x.get("text_file"))
        if tf and not os.path.exists(tf):  # ISSUE-31: a bare name is the agent's file in research-data/competitor-read
            alt = _path(folder, os.path.join("research-data", "competitor-read", os.path.basename(tf)))
            tf = alt if os.path.exists(alt) else tf
            if not os.path.exists(tf):
                p.append(f"{tag}: text_file '{x.get('text_file')}' is not in the project folder, so its sub-intent quotes cannot be checked")
        text = norm(_read(tf))
        ints = x.get("intents") or []
        if len(ints) < MIN_INTENTS:
            p.append(f"{tag}: {len(ints)} sub-intents read; at least {MIN_INTENTS}, each yes / partly / no with a quote")
        for it in ints:
            st = str((it or {}).get("status") or "").lower()
            name = str((it or {}).get("intent") or "")[:30]
            if st not in INTENT_STATUS or not name.strip():
                p.append(f"{tag}: sub-intent '{name}' needs intent and status yes, partly or no")
                continue
            q = norm(it.get("quote"))
            if st == "no":
                if len(str(it.get("note") or "").strip()) < 10:
                    p.append(f"{tag}: sub-intent '{name}' = no needs a note (what the page lacks)")
                continue
            if len(q.split()) < QUOTE_MIN:
                p.append(f"{tag}: sub-intent '{name}' quote shorter than {QUOTE_MIN} words")
            elif text and q not in text:
                p.append(f"{tag}: sub-intent '{name}' quote is not in the page's saved text")
        if not re.match(r"^(yes|partly|no)\b", norm(x.get("intent_met"))):
            p.append(f"{tag}: intent_met starts with Yes, Partly or No")
        p += read_depth_problems(x, tag, folder, text)
    return p


def read_depth_problems(x, tag, folder, text):
    """K234, 2026-11-13: the main content was read word by word (boilerplate cut and named), the page is understood, its
    intent is matched against the topic, its topical coverage and why it ranks are written from its own words, visual
    semantics was noted in the same read, every per-competitor research step left its file, and the agent decided what
    must be covered."""
    p = []
    mc = x.get("main_content") or {}
    if mc.get("boilerplate_removed") is not True or len(mc.get("removed") or []) < 1:
        p.append(f"{tag}: main_content.boilerplate_removed true with main_content.removed naming what was cut (menu, "
                 f"footer, sidebar, related posts, comments, forms)")
    if len(str(x.get("understanding") or "").strip()) < READ_TEXT_MIN:
        p.append(f"{tag}: understanding (what the page is and what it is trying to say) in {READ_TEXT_MIN}+ characters")
    if not re.match(r"^(yes|partly|no)\b", norm(x.get("intent_match"))):
        p.append(f"{tag}: intent_match (does the page's intent match the topic's) starts with Yes, Partly or No, then why")
    tc = x.get("topical_coverage") or {}
    if not isinstance(tc.get("covered"), list) or not isinstance(tc.get("missing"), list) or not (tc.get("covered") or tc.get("missing")):
        p.append(f"{tag}: topical_coverage.covered and .missing (lists, against the topic's attributes, frames and KD terms)")
    why = x.get("why_rank_words") or []
    if not why:
        p.append(f"{tag}: why_rank_words: at least one {{pattern, quote}} from the page's own words (patterns only, U-58)")
    for w in why:
        q = norm((w or {}).get("quote"))
        if len(str((w or {}).get("pattern") or "").strip()) < 10 or len(q.split()) < QUOTE_MIN:
            p.append(f"{tag}: why_rank_words entry needs a pattern (10+ characters) and a quote of {QUOTE_MIN}+ words")
        elif text and q not in text:
            p.append(f"{tag}: why_rank_words quote is not in the page's saved text")
    en = x.get("english") or {}
    if str(en.get("level") or "").strip() != str(x.get("reading_level") or "").strip() or not en.get("level"):
        p.append(f"{tag}: english.level must be the reading_level language_level.py printed")
    miss = [k for k in ENGLISH_FIELDS if len(str(en.get(k) or "").strip()) < 10]
    if miss:
        p.append(f"{tag}: english missing {', '.join(miss)} (how easy, how it is written, simpler words for its hard words)")
    if int(x.get("agent_version") or 1) >= 2:
        p += reader_v2_problems(x, tag, text)
        p += must_cover_link_problems(x, tag, folder)
    p += ngram_use_problems(x, tag, text)
    rf = x.get("research_files") or {}
    bf = _path(folder, rf.get("blocks"))
    if bf and os.path.exists(bf):
        try:
            blocks = json.load(open(bf, encoding="utf-8-sig")).get("blocks") or []
            ids = [b["id"] for b in blocks]
        except (ValueError, KeyError, TypeError):
            ids = None
        if ids is None:
            p.append(f"{tag}: research_files.blocks is not research_tools.py blocks output")
        else:
            bm = x.get("block_map") or {}
            lost = [i for i in ids if not str(bm.get(i) or "").strip()]
            if lost:
                p.append(f"{tag}: {len(lost)} of {len(ids)} blocks of the main content are in no output and have no reason "
                         f"in block_map ({', '.join(lost[:10])}{' …' if len(lost) > 10 else ''}): no word may be skipped")
            p += block_map_problems(tag, blocks, bm)
    for k in RESEARCH_FILES:
        f = _path(folder, rf.get(k))
        if not f or not os.path.exists(f):
            p.append(f"{tag}: research_files.{k} not found — the agent runs this step and saves its file")
    return p


def ngram_use_problems(x, tag, text):
    """K234, agent version 4 (ISSUE-236): the page's n-grams are read, not only counted. Each one that carries meaning
    says what it means there and how our page uses it, with a quote of the page that holds it. The cold reader judges
    whether the use makes sense."""
    if int(x.get("agent_version") or 1) < 4:
        return []
    got = [y for y in x.get("ngram_use") or [] if isinstance(y, dict)]
    if not got:
        return [f"{tag}: ngram_use: read <domain>-ngrams.md and write {{ngram, quote, use}} for each n-gram that carries meaning"]
    p = []
    for y in got:
        gram, q = norm(y.get("ngram")), norm(y.get("quote"))
        name = f"{tag}: ngram_use '{gram[:30]}'"
        if not gram or gram not in q:
            p.append(f"{name}: the n-gram is not inside its quote")
        elif len(q.split()) < QUOTE_MIN:
            p.append(f"{name}: quote shorter than {QUOTE_MIN} words")
        elif text and q not in text:
            p.append(f"{name}: quote is not in the page's saved text")
        if len(str(y.get("use") or "").strip()) < READ_TEXT_MIN:
            p.append(f"{name}: use (what it means on that page and how our page should use it), {READ_TEXT_MIN}+ characters")
    return p


RETURN_STATUS = ("yes", "partly", "no")
WRITING_FIELDS = ("section_endings", "sources", "sentence_variety", "human_or_templated")


def reader_v2_problems(x, tag, text):
    """K234 for reads made by competitor-reader agent version 2 (2026-11-27, the user's order: for whom the page is
    written, whether the reader goes back to Google and for what, and how it is written, human or templated)."""
    p = []
    au = x.get("audience") or {}
    q = norm(au.get("quote"))
    if len(str(au.get("who") or "").strip()) < READ_TEXT_MIN:
        p.append(f"{tag}: audience.who: for whom the page is written (reader type, market or country, level, budget), "
                 f"{READ_TEXT_MIN}+ characters")
    if len(q.split()) < QUOTE_MIN:
        p.append(f"{tag}: audience.quote: {QUOTE_MIN}+ words of the page that show its reader")
    elif text and q not in text:
        p.append(f"{tag}: audience.quote is not in the page's saved text")
    rs = x.get("return_to_serp") or {}
    st = str(rs.get("will_return") or "").lower()
    if st not in RETURN_STATUS:
        p.append(f"{tag}: return_to_serp.will_return must be yes / partly / no (does the reader go back to Google after this page)")
    if len(str(rs.get("why") or "").strip()) < READ_TEXT_MIN:
        p.append(f"{tag}: return_to_serp.why: the reason in {READ_TEXT_MIN}+ characters")
    qs = [y for y in rs.get("questions") or [] if isinstance(y, dict)]
    if st in ("yes", "partly") and not qs:
        p.append(f"{tag}: return_to_serp.questions: each question the reader still has, with next_search (what they type) "
                 "and answered_by (the competitor or page that answers it, or 'none')")
    for y in qs:
        if not all(str(y.get(k) or "").strip() for k in ("question", "next_search", "answered_by")):
            p.append(f"{tag}: return_to_serp.questions entry needs question, next_search and answered_by")
            break
    wp = x.get("writing_pattern") or {}
    miss = [k for k in WRITING_FIELDS if len(str(wp.get(k) or "").strip()) < 10]
    if miss:
        p.append(f"{tag}: writing_pattern missing {', '.join(miss)} (how sections end, how sources are named, how sentence "
                 "length varies, and whether the page reads as written by a person or by a template)")
    return p



def must_cover_table_items(path):
    """The Item column of a competitor's `… - Must Cover.md` table, lower-cased."""
    out, on = set(), False
    for ln in (_read(path) or "").splitlines():
        if ln.startswith("## "):
            on = ln[3:].strip().lower() == "must cover"
        elif on and ln.startswith("|") and not re.match(r"^\|\s*(Item\b|-)", ln):
            cell = ln.strip().strip("|").split("|")[0]
            if norm(cell):
                out.add(norm(cell).lower())
    return out


def must_cover_link_problems(x, tag, folder):
    """K234, agent version 3 (ISSUE-113, 2026-12-06): every coverage gap, every return-to-SERP question and every
    partly / no sub-intent names the Must Cover row that carries it (`must_cover`: that row's Item word for word) or says
    why it has none (`no row: <reason>`). Reads of version 1 and 2 are not asked: they were made before this field."""
    if int(x.get("agent_version") or 1) < 3:
        return []
    mc = _path(folder, (x.get("research_files") or {}).get("must_cover"))
    if not mc or not os.path.exists(mc):
        return []           # the missing file is reported by the research-file check
    items, p = must_cover_table_items(mc), []
    need = [("coverage gap", g, (g.get("gap") or g.get("heading")) if isinstance(g, dict) else g) for g in x.get("coverage_gaps") or []]
    need += [("return-to-SERP question", q, q.get("question")) for q in (x.get("return_to_serp") or {}).get("questions") or []
             if isinstance(q, dict)]
    need += [("sub-intent", i, i.get("intent")) for i in x.get("intents") or []
             if isinstance(i, dict) and str(i.get("status") or "").lower() in ("partly", "no")]
    for kind, e, label in need:
        label = norm(label)[:70]
        link = norm(e.get("must_cover")) if isinstance(e, dict) else ""
        if not link:
            p.append(f"{tag}: {kind} '{label}' names no Must Cover row (must_cover: that row's Item word for word, or 'no row: <reason>')")
        elif link.lower().startswith("no row:"):
            if len(link) < 15:
                p.append(f"{tag}: {kind} '{label}': 'no row:' needs its reason")
        elif link.lower() not in items:
            p.append(f"{tag}: {kind} '{label}': must_cover '{str(e.get('must_cover')).strip()}' is not an Item of the Must Cover table")
    return p

# ------------------------------------------------------------------------------------------------------------- K235
def engine_names(ledger):
    out = []
    for s in (ledger or {}).get("sources") or []:
        n = str(s.get("name") or "")
        m = re.match(r"^(AI answer \(([^,)]+)|AI Overview: Sentences)", n)
        if m:
            out.append((n, m.group(2) or "AI Overview", s))
    return out


def capture_problems(data, ledger, folder):
    caps = (data.get("expert") or {}).get("ai_answer_capture") or []
    by = {norm(c.get("engine")): c for c in caps if isinstance(c, dict)}
    p = []
    for name, engine, _s in engine_names(ledger):
        c = by.get(norm(engine))
        if not c:
            p.append(f"{engine}: no expert.ai_answer_capture entry {{engine, capture: verbatim|reconstructed, raw_file}}")
            continue
        cap = str(c.get("capture") or "").lower()
        if cap not in CAPTURES:
            p.append(f"{engine}: capture must be verbatim or reconstructed")
        rf = _path(folder, c.get("raw_file"))
        if not rf or not os.path.exists(rf):
            p.append(f"{engine}: raw_file (the engine's answer as captured, word for word) not found")
        if cap == "reconstructed" and not (str(c.get("by") or "").lower() == "user" and len(str(c.get("reason") or "").strip()) >= 15):
            p.append(f"{engine}: a reconstructed answer stands only with the user's own reason (by: user, reason)")
    return p


# ------------------------------------------------------------------------------------------------------------- K236
def _records(rv):
    for status in ("PASS", "FIXED"):
        got = rv.get(status) or {}
        if isinstance(got, dict):
            for rid, ev in got.items():
                if isinstance(ev, dict):
                    yield status, rid, ev


def sibling_reviews(folder, me):
    """rule_review blocks of other briefs next to this one (the project's other brief folders)."""
    if not folder:
        return []
    out, mine = [], os.path.normcase(os.path.abspath(me or ""))
    parent = os.path.dirname(os.path.abspath(folder))
    for f in glob.glob(os.path.join(parent, "*", "brief*.json")) + glob.glob(os.path.join(parent, "brief*.json")):
        if os.path.normcase(os.path.abspath(f)) == mine or f.endswith(".validated.json") or ".before-" in os.path.basename(f):  # ISSUE-137
            continue
        try:
            d = json.load(open(f, encoding="utf-8-sig"))
        except (OSError, ValueError):
            continue
        if isinstance(d, dict) and isinstance(d.get("rule_review"), dict):
            out.append((f, d["rule_review"]))
    return out


def unrelated_quotes(data, rules):
    """K237w: PASS/FIXED records whose quote shares no word with the rule and carry no 'why' naming it. The judges get every
    one of them, also on a sampled brief (judges.py)."""
    out = []
    for _status, rid, ev in _records(data.get("rule_review") or {}):
        q, why = norm(ev.get("quote")), str(ev.get("why") or "")
        if q and not share_word(rules.get(rid, ""), q) and not (len(why.strip()) >= WHY_MIN and share_word(rules.get(rid, ""), why)):
            out.append(rid)
    return out


def _copy_sig(rv):
    """(rule, quote) pairs, and (rule, place) pairs whose place names a row number: an independent review of another page
    almost never repeats them."""
    out = set()
    for _s, rid, ev in _records(rv):
        q, w = norm(ev.get("quote")), norm(ev.get("where"))
        if q:
            out.add((rid, "q", q))
        if re.search(r"\brows? \d", w):
            out.add((rid, "w", w))
    return out


def review_own_problems(data, rules, folder, brief_path=None):
    rv = data.get("rule_review") or {}
    p, quotes = [], {}
    for _status, rid, ev in _records(rv):
        q = norm(ev.get("quote"))
        if q:
            quotes.setdefault(q, []).append(rid)
    reused = {q: r for q, r in quotes.items() if len(r) > QUOTE_REUSE_MAX}
    for q, r in list(reused.items())[:5]:
        p.append(f"one quote proves {len(r)} rules ({', '.join(cut(r, 6))}…): '{q[:50]}' — quote what shows each rule")
    n = len(list(_records(rv)))
    mine = _copy_sig(rv)
    for f, other in sibling_reviews(folder, brief_path):
        same = {x[0] for x in mine & _copy_sig(other)}
        if n and len(same) / n >= COPY_SHARE:
            p.append(f"{len(same)} of {n} review records repeat {os.path.basename(os.path.dirname(f))}/{os.path.basename(f)} "
                     f"(same quote, or same rule at the same row) — review this brief's own rows")
    return p


# ------------------------------------------------------------------------------------------------------------- K238
def devtools_problems(data, ledger, folder):
    """(ok, message) for K238 (U-215, brief step 3.0f). A step recorded as not done with a real reason passes (no DevTools
    MCP on this machine). Otherwise brief.devtools.file is devtools_signals.py's signals.json for this main keyword, made
    with the current devtools_extract.js, holding every competitor read in full (desktop and mobile, or blocked with a
    reason), our page (or no_ours_reason), and at most MAX_EXTRA further pages, each from the centerpiece list."""
    import devtools_signals as DS
    steps = {str(s.get("id")): s for s in (ledger or {}).get("steps_done", [])}
    st = steps.get("3.0f")
    if st is not None and not st.get("done") and len(str(st.get("note") or "").strip()) >= 20:
        return True, f"step 3.0f not run: {str(st.get('note')).strip()}"
    f = str((data.get("devtools") or {}).get("file") or "").strip()
    if not f:
        return False, ("devtools.file missing — run step 3.0f (Chrome DevTools MCP + devtools_extract.js, then "
                       "`devtools_signals.py table`) and set devtools.file to its signals.json; or record step 3.0f as not "
                       "done with the reason (DevTools MCP not connected)")
    path = _path(folder, f)
    try:
        got = json.load(open(path, encoding="utf-8-sig"))
    except (OSError, ValueError):
        return False, f"devtools.file '{f}' not found or not JSON"
    p = []
    if got.get("made_by") != "devtools_signals.py":
        p.append("devtools.file was not written by devtools_signals.py table")
    kw = norm((data.get("page") or {}).get("main_keyword"))
    if norm(got.get("keyword")) != kw:
        p.append(f"devtools.file is for '{got.get('keyword')}', the main keyword is '{(data.get('page') or {}).get('main_keyword')}'")
    if got.get("extract_version") != DS.extract_version():
        p.append(f"extract_version {got.get('extract_version')} is not the current {DS.extract_version()} — run step 3.0f again")
    pages = {str(x.get("key")): x for x in got.get("pages") or []}
    for x in pages.values():
        if not x.get("blocked"):
            if sorted(x.get("views") or []) != sorted(DS.VIEWS):
                p.append(f"{x.get('url')}: desktop and mobile views both needed, saved {x.get('views')}")
            if x.get("extract_hash") != DS.extract_hash() and x.get("extract_hash") not in DS.PRIOR_HASHES:
                p.append(f"{x.get('url')}: saved with another devtools_extract.js (hash {x.get('extract_hash')}) — use the extractor unchanged")
        elif len(str(x.get("blocked")).strip()) < 15:
            p.append(f"{x.get('url')}: blocked without a reason")
    comps = {DS.page_key(c.get("url")) for c in data.get("competitor_read") or [] if c.get("url")}
    for c in sorted(comps):
        if c not in pages:
            p.append(f"competitor {c} (read in full at step 3.0) has no DevTools check")
    ours = got.get("ours")
    if ours:
        if DS.page_key(ours) not in pages:
            p.append(f"our page {ours} has no DevTools check")
    elif len(str(got.get("no_ours_reason") or "").strip()) < 15:
        p.append("our page is not in the table and no_ours_reason does not say why (a NEW page: our closest page is checked)")
    ctrl = DS.page_key(got.get("control")) if got.get("control") else None   # U-224: one control page, not a centerpiece page
    extra = [k for k in pages if k not in comps and (not ours or k != DS.page_key(ours)) and k != ctrl]
    if len(extra) > DS.MAX_EXTRA:
        p.append(f"{len(extra)} further pages; at most {DS.MAX_EXTRA} from the centerpiece list (U-215)")
    cp = {DS.page_key(c.get("url")) for c in (data.get("centerpiece") or {}).get("competitors") or [] if c.get("url")}
    if cp:
        p += [f"further page {k} is not in centerpiece.competitors" for k in extra if k not in cp]
    p += [f"signals.json: {x}" for x in got.get("problems") or []]
    if p:
        return False, "; ".join(cut(p, 12)) + (f" … +{len(p) - 12}" if len(p) > more_at(12) else "")
    behind = [r["signal"] for r in got.get("signals") or [] if r.get("our_status") == "behind"]
    return True, (f"{len(pages)} pages checked in DevTools (desktop + mobile), {len(got.get('signals') or [])} signals"
                  + (f"; our page behind on {len(behind)}: {', '.join(behind[:8])}" if behind else ""))


# ------------------------------------------------------------------------------------------- K239-K249w (2026-11-09)
NOTE_MIN = 20
LABELS = ("observed", "documented", "hypothesis", "unknown")   # U-220 labels; ranking-research.md maps them to evidence levels


def _devtools(data, folder):
    f = str((data.get("devtools") or {}).get("file") or "").strip()
    if not f:
        return None
    try:
        return json.load(open(_path(folder, f), encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None


def _skipped_3f(ledger):
    st = {str(s.get("id")): s for s in (ledger or {}).get("steps_done", [])}.get("3.0f")
    return st is not None and not st.get("done") and len(str(st.get("note") or "").strip()) >= 20


def visual_problems(data, ledger, folder):
    """K239 (U-216): every page of the DevTools table was read with the visual-semantics extractor, desktop and mobile."""
    if _skipped_3f(ledger):
        return True, "step 3.0f not run (its reason is recorded); no visual read"
    got = _devtools(data, folder)
    if got is None:
        return False, "devtools.file missing — the visual-semantics read is part of step 3.0f (devtools_extract.js v2)"
    p = [f"{x.get('url')}: no visual-semantics read (run devtools_extract.js v2 on desktop and mobile)"
         for x in got.get("pages") or [] if not x.get("blocked") and not (x.get("signals") or {}).get("visual_read")]
    if p:
        return False, "; ".join(cut(p, 8))
    n = sum(1 for x in got.get("pages") or [] if not x.get("blocked"))
    return True, f"{n} pages read for visual semantics (hierarchy, contrast, blocks, positions, overlays, overflow, first screen, controls)"


def screenshot_problems(data, ledger, folder):
    """K244 (U-221): each page checked in DevTools has a screenshot review note in brief.devtools.visual_review."""
    if _skipped_3f(ledger):
        return True, "step 3.0f not run (its reason is recorded); no screenshots"
    got = _devtools(data, folder)
    if got is None:
        return False, "devtools.file missing"
    rv = (data.get("devtools") or {}).get("visual_review") or {}
    p = [f"{x.get('key')}: no screenshot review note ({NOTE_MIN}+ characters: what the first screen shows, overlays, whether images fit their text)"
         for x in got.get("pages") or [] if not x.get("blocked") and len(str(rv.get(x.get("key")) or "").strip()) < NOTE_MIN]
    # 2026-11-13 (step 10 of the user's order): every page read in DevTools also records its visual semantics
    vs = (data.get("devtools") or {}).get("visual_semantics") or {}
    for x in got.get("pages") or []:
        if x.get("blocked"):
            continue
        miss = [k for k in VISUAL_FIELDS if len(str((vs.get(x.get("key")) or {}).get(k) or "").strip()) < 10]
        if miss:
            p.append(f"{x.get('key')}: devtools.visual_semantics missing {', '.join(miss)} (or 'not shown — <reason>')")
    return (not p), ("; ".join(cut(p, 8)) if p else f"{len(rv)} pages reviewed from their screenshots, visual semantics recorded")


def _resolved(rec, key):
    return len(str((rec or {}).get(key) or "").strip()) >= 15


def link_check_problems(data, folder):
    """K240 (U-217): link_check.py read every planned link; each flagged link has a decision in brief.link_check.resolved."""
    lc = data.get("link_check") or {}
    if not lc.get("file"):
        return False, "link_check.file missing — run `link_check.py brief.json --links links.json` and set link_check.file"
    try:
        got = json.load(open(_path(folder, lc["file"]), encoding="utf-8-sig"))
    except (OSError, ValueError):
        return False, f"link_check.file '{lc['file']}' not found or not JSON"
    p = [] if got.get("made_by") == "link_check.py" else ["link_check.file was not written by link_check.py"]
    checked = {x.get("url") for x in got.get("links") or []}
    for i, r in enumerate(data.get("rows") or [], 1):
        m = re.search(r"(https?://\S+)", str(r.get("connection") or ""))
        if m and m.group(1) not in checked:
            p.append(f"row {i}: link {m.group(1)} was not checked")
    for x in got.get("links") or []:
        if x.get("flags") and not _resolved(lc.get("resolved"), x.get("url")):
            p.append(f"{x.get('url')}: {'; '.join(x['flags'])} — record a decision in link_check.resolved")
    return (not p), ("; ".join(cut(p, 10)) if p else f"{len(checked)} links opened; every flagged one decided")


def facts_live_problems(data, folder):
    """K241 (U-218): facts_live.py read the site's own pages; each 'differs' has a decision in brief.facts_live.resolved."""
    fl = data.get("facts_live") or {}
    if not fl.get("file"):
        return False, "facts_live.file missing — run `facts_live.py brief.json` and set facts_live.file"
    try:
        got = json.load(open(_path(folder, fl["file"]), encoding="utf-8-sig"))
    except (OSError, ValueError):
        return False, f"facts_live.file '{fl['file']}' not found or not JSON"
    p = [] if got.get("made_by") == "facts_live.py" else ["facts_live.file was not written by facts_live.py"]
    for x in got.get("results") or []:
        k = f"{x.get('fact')} @ {x.get('url')}"
        if x.get("verdict") == "differs" and not _resolved(fl.get("resolved"), k):
            p.append(f"{k}: page numbers {x.get('page_numbers', [])[:5]} near '{x.get('keyword')}' — decide (same fact, other fact, fix the page)")
    n = sum(1 for x in got.get("results") or [] if x.get("verdict"))
    return (not p), ("; ".join(cut(p, 10)) if p else f"{n} fact readings on live pages; every 'differs' decided")


# a measured rate: "92% of", "46 of 50", or a rate word; a bare percentage (a deposit, a discount, a tax) is a term, not a measurement
RATE_RE = re.compile(r"\d\s?%\s+of\b|\b\d[\d,]*\s+(of|out of)\s+\d|\b(rate|share|success\w*|completion|ratio|satisfaction)\b", re.I)


def claim_method_problems(data):
    """K242 (U-219): a first-party rate, share or 'X of Y' fact says its denominator, period and definition."""
    p, n = [], 0
    for f in data.get("facts") or []:
        # first-party = flag or an owner source, the same test as facts_live.check (ISSUE-147)
        own = f.get("first_party") or re.search(r"own data|owner", str(f.get("source")), re.I)
        if not own or str(f.get("attribute", "")).startswith(("AI answer line", "AI Overview line")):
            continue
        if RATE_RE.search(f"{f.get('attribute')} {f.get('value')}"):
            n += 1
            miss = [k for k in ("denominator", "period", "definition") if len(str(f.get(k) or "").strip()) < 3]
            if miss:
                p.append(f"{f.get('entity')} | {f.get('attribute')}: add {', '.join(miss)}")
    return (not p), ("; ".join(cut(p, 10)) if p else f"{n} first-party rate or count claims state denominator, period and definition")


def section_value_problems(data):
    """K243 (U-220): section value table, 3+ sections per full-read competitor, every field filled, labels from LABELS."""
    sv = data.get("section_value") or []
    comps = [c.get("url") for c in data.get("competitor_read") or [] if str(c.get("read") or "").lower() == "full"]
    p = []
    for c in comps:
        k = norm(c).rstrip("/")
        mine = [x for x in sv if norm(x.get("competitor")).rstrip("/") == k]
        if len(mine) < 3:
            p.append(f"{c}: {len(mine)} sections in section_value (3+ wanted)")
    for i, x in enumerate(sv, 1):
        miss = [f for f in ("competitor", "section", "observed", "question", "assessment", "confidence", "action") if len(str(x.get(f) or "").strip()) < 3]
        if miss:
            p.append(f"section_value {i}: {', '.join(miss)} missing")
        if str(x.get("label") or "").lower() not in LABELS:
            p.append(f"section_value {i}: label must be one of {', '.join(LABELS)}")
        if "%" in str(x.get("assessment")) and "weight" in str(x.get("assessment")).lower():
            p.append(f"section_value {i}: no Google weight in an assessment (it is our reading, never Google's score)")
    return (not p), ("; ".join(cut(p, 10)) if p else f"{len(sv)} competitor sections assessed with evidence, label and action")


YMYL_RE = re.compile(r"\b(medic\w*|health|dose|drug|symptom\w*|treat\w*|rescue|evacuat\w*|emergency|first.aid|injur\w*|"
                     r"legal|lawyer|contract|tax\w*|invest\w*|loan|insurance|refund)\b", re.I)


def ymyl_problems(data):
    """K245 (U-222): on a YMYL page every row whose steps give health, safety, legal or money guidance has a review entry."""
    if not (data.get("page") or {}).get("ymyl"):
        return True, "not a YMYL page (page.ymyl false); the safety wording gate does not apply"
    rev = {int(x.get("row")) for x in data.get("ymyl_review") or [] if str(x.get("row") or "").isdigit()
           and len(str(x.get("source") or "")) >= 5 and len(str(x.get("decision") or "")) >= 5}
    p = [f"row {i}: safety, health, legal or money guidance without a ymyl_review entry (statement, source, reviewer, decision)"
         for i, r in enumerate(data.get("rows") or [], 1) if YMYL_RE.search(" ".join(r.get("steps") or [])) and i not in rev]
    return (not p), ("; ".join(cut(p, 10)) if p else f"{len(rev)} rows reviewed for safety and money wording")


def monitor_problems(data):
    """K246 (U-224): the monitor keeps title and body changes apart, names a control and reads around update dates."""
    m = (data.get("centerpiece") or {}).get("monitor") or {}
    p = [f"centerpiece.monitor.{k} missing ({w})" for k, w in (("title_body_separate", "title and body changes dated apart"),
                                                                ("control", "the queries or pages left unchanged for comparison"),
                                                                ("update_dates", "the core and spam update dates the comparison avoids"))
         if len(str(m.get(k) or "").strip()) < 15]
    return (not p), ("; ".join(p) if p else "monitor: title and body changes apart, a control, update dates")


UNKNOWN_MIN = 5


def unknowns_problems(data):
    """K247 (U-225): the limits and unknowns register, including that no tool shows Google's internal scores."""
    u = data.get("unknowns") or []
    p = []
    if len(u) < UNKNOWN_MIN:
        p.append(f"unknowns has {len(u)} entries ({UNKNOWN_MIN}+: at least Google's internal scores, competitors' private data, field speed, "
                 "URL-level links, and this brief's own gaps)")
    for i, x in enumerate(u, 1):
        miss = [k for k in ("what", "why", "route", "action") if len(str(x.get(k) or "").strip()) < 10]
        if miss:
            p.append(f"unknowns {i}: {', '.join(miss)} missing")
    if u and not any(re.search(r"internal|score|weight", str(x.get("what")), re.I) for x in u):
        p.append("unknowns: name that Google's internal page and section scores are not available to any tool")
    return (not p), ("; ".join(cut(p, 10)) if p else f"{len(u)} limits recorded with their reason, route and action")


def page_type_problems(data):
    """K248 (U-226): the network's query types mapped to page types; the main query's type is this page's."""
    pt = data.get("page_type_fit") or []
    p = []
    if len(pt) < 3:
        p.append(f"page_type_fit has {len(pt)} entries (3+ query types of the network, each with its page type and home)")
    for i, x in enumerate(pt, 1):
        miss = [k for k in ("query_type", "example", "page_type", "home") if len(str(x.get(k) or "").strip()) < 3]
        if miss:
            p.append(f"page_type_fit {i}: {', '.join(miss)} missing")
    if pt and not any(str(x.get("home") or "").lower().startswith("this page") for x in pt):
        p.append("page_type_fit: no entry has home 'this page' (the main query's type)")
    return (not p), ("; ".join(cut(p, 8)) if p else f"{len(pt)} query types mapped to page types")


def mockup_problems(data, folder):
    """K249w (U-227): a mock-up file of the planned layout, or the reason there is none."""
    m = data.get("mockup") or {}
    if m.get("file") and os.path.exists(_path(folder, m["file"])):
        return True, f"mock-up: {m['file']}"
    if len(str(m.get("not_made") or "").strip()) >= 15:
        return True, f"no mock-up: {m['not_made']}"
    return False, "mockup.file (draw.io, Figma export or wireframe) or mockup.not_made with the reason"


# ----------------------------------------------------------------------- ISSUE-153 / 154 / 151b (the user's decisions, 2026-12-08)
CP_PREFIX = "context & perspective:"
CP_STEPS = ("section job", "answer plan", "passage", "first sentence")  # the steps that decide what the writer answers, and for whom
BLANKET_MAX = 3  # skill threshold: one reason may close at most this many Context & Perspective items


def _cp_label(it):
    return f"'{norm(it.get('item'))[:50]}'"


def cp_reason_problems(ledger):
    """A competitor Context & Perspective item that leaves the rows (REF, OTHER, GAP, Drop) carries its OWN reason: a reason
    that names something of the item, and not one reason repeated over many items (ISSUE-153). Also run by the ledger gate."""
    p, by = [], {}
    for s in (ledger or {}).get("sources", []):
        if not norm(s.get("name")).lower().startswith(CP_PREFIX):
            continue
        for it in s.get("items", []):
            pl = norm(it.get("placed_in"))
            if not pl or pl.isdigit() or pl == "OWN":
                continue
            why = norm(it.get("reason"))
            if not why:
                p.append(f"{s.get('name')}: {_cp_label(it)} is {pl} without a reason")
                continue
            by.setdefault(why.lower(), []).append(it)
            if not trace_words(it.get("item")) & trace_words(why):
                p.append(f"{s.get('name')}: {_cp_label(it)} is {pl[:40]} with a reason that names nothing of it ('{why[:60]}') — "
                         f"say why THIS item is not a row's paragraph intent")
    p += [f"one reason closes {len(v)} Context & Perspective items (at most {BLANKET_MAX}): '{k[:80]}' — e.g. "
          f"{', '.join(_cp_label(x) for x in v[:3])}; place each in the row that covers its heading's paragraph intent, or give it "
          f"its own reason" for k, v in by.items() if len(v) > BLANKET_MAX]
    return p


def cp_problems(rows, ledger):
    """K260 (ISSUE-153): every competitor Context & Perspective item is either placed in the row that covers its heading's
    paragraph intent AND quoted from that row's Section job / Answer plan / Passage / First sentence step
    (answer = 'Answer plan: "5+ words of the step"'), or sent to REF / OTHER / GAP / Drop with its own reason."""
    p, placed, away = [], 0, 0
    for s in (ledger or {}).get("sources", []):
        if not norm(s.get("name")).lower().startswith(CP_PREFIX):
            continue
        for it in s.get("items", []):
            pl = norm(it.get("placed_in"))
            if not (pl.isdigit() and 1 <= int(pl) <= len(rows)):
                away += bool(pl)
                continue
            placed += 1
            m = re.match(r'\s*([^:"“]+?)\s*:\s*["“](.+)["”]\s*$', str(it.get("answer") or ""))
            lab, q = (norm(m.group(1)).lower(), norm(m.group(2))) if m else ("", "")
            if lab not in CP_STEPS or len(q.split()) < QUOTE_MIN:
                p.append(f"{s.get('name')}: {_cp_label(it)} in row {pl}: answer must quote the step that carries it — "
                         f"'<Section job | Answer plan | Passage | First sentence>: \"{QUOTE_MIN}+ words of that step\"'")
                continue
            steps = [norm(x) for x in rows[int(pl) - 1].get("steps") or [] if norm(x).lower().startswith(lab)]
            if not any(q.lower() in x.lower() for x in steps):
                p.append(f"{s.get('name')}: {_cp_label(it)}: its quote is not in row {pl}'s {lab} step")
            elif not trace_words(it.get("item")) & trace_words(q) and len(norm(it.get("answer_why"))) < 10:
                p.append(f"{s.get('name')}: {_cp_label(it)}: the quote shares no word with it — quote the words that carry it, "
                         f"or say how in answer_why")
    return p + cp_reason_problems(ledger), placed, away


def cluster_cp_problems(rows, ledger):
    """K262 (ISSUE-154): a Keyword Segregator cluster's context and perspective shape the plan of the row that holds its queries:
    their words stand in its Section job, Answer plan or First sentence (what to answer first, and for whom), not only in a note.
    shortcut: at least half of each label's content words, no synonyms; upgrade if real paraphrases fail."""
    import ledger as LG
    p, n, seen = [], 0, set()
    for s in (ledger or {}).get("sources", []):
        if LG.gpt_of(s.get("name")) != "Keyword Segregator" or s.get("kind") != "query":
            continue
        for it in s.get("items", []):
            pl = norm(it.get("placed_in"))
            if not (pl.isdigit() and 1 <= int(pl) <= len(rows)):
                continue
            plan = " ".join(norm(x) for x in rows[int(pl) - 1].get("steps") or []
                            if norm(x).lower().startswith(("section job", "answer plan", "first sentence")))
            have = trace_words(plan)
            for lab in ("context", "perspective"):
                val = LG.label_of(it, s, lab)
                w = trace_words(val)
                if not w or (pl, lab, val.lower()) in seen:
                    continue
                seen.add((pl, lab, val.lower()))
                n += 1
                if len(w & have) * 2 < len(w):
                    p.append(f"row {pl}: the cluster {lab} '{val}' does not shape the plan — say it in the Section job, Answer plan or "
                             f"First sentence (what is answered first, and for whom), not only in a note")
    return p, n


RESEARCH_GPTS = ("SERP Analysis", "Frame Semantics", "Context & Perspective", "Entity & Attributes", "Semantic Triples", "Keyword Segregator")


def research_process_problems(data, ledger, folder):
    """K261, U-137 by script (ISSUE-151 b): every research output reached the ledger through koray_handoff.py and ledger.py split
    (its source is a section of a handed-off workbook named as the component, and that file is in the project), and no number
    from Topic mode or an inferred finding stands in the fact register as verified (U-89). Fails when the proof is missing."""
    import ledger as LG
    from urllib.parse import urlparse
    p, n = [], 0
    missing = {norm(m.get("input")).lower() for m in (ledger or {}).get("missing_inputs", [])}
    secs = {nm: (rf, sec) for rf in (ledger or {}).get("raw_files", []) for sec in rf.get("sections", []) for nm in sec.get("added_as") or []}
    for s in (ledger or {}).get("sources", []):
        name, g = s.get("name"), LG.gpt_of(s.get("name"))
        if g not in RESEARCH_GPTS or g.lower() in missing:
            continue
        n += 1
        comp = re.split(r"\s+[—–-]\s+", name.split(":", 1)[1].strip())[0].strip().lower() if ":" in name else ""
        if name not in secs:
            p.append(f"{name}: not handed off and split — koray_handoff.py, then ledger.py split and add (U-137, U-27)")
            continue
        rf, sec = secs[name]
        if norm(sec.get("title")).lower() != comp:
            p.append(f"{name}: comes from section '{sec.get('title')}', not from a handoff sheet named '{comp}' (koray_handoff.py)")
        f = str(sec.get("path") or rf.get("file") or "").split("#")[0]
        base = os.path.basename(f.replace("\\", "/"))
        if folder and not (os.path.exists(f) or any(os.path.exists(os.path.join(folder, d, base)) for d in ("", "research-data"))):
            p.append(f"{name}: its handoff file '{base}' is not in the project folder")
    # ISSUE-161: the rest of U-137 that a script can see: no research on a page that could not be fetched, and the per-competitor
    # Entity & Attributes lists end in a merged list plus a Gaps section (what no competitor covers)
    host = lambda u: re.sub(r"^www\.", "", urlparse(str(u or "")).netloc.lower() or str(u or "").lower())  # noqa: E731
    blocked = {host(x.get("url")) for x in data.get("competitor_read") or [] if str(x.get("read") or "").lower() == "blocked"}
    names = [str(s.get("name") or "") for s in (ledger or {}).get("sources", []) if LG.gpt_of(s.get("name")) in RESEARCH_GPTS]
    for name in names:
        dom = host(re.split(r"\s+[—–]\s+", name)[-1]) if re.search(r"\s[—–]\s", name) else ""
        if dom and dom in blocked:
            p.append(f"{name}: research on {dom}, a page that could not be fetched (read: blocked) — U-137 never analyses it")
    ea = [x for x in names if LG.gpt_of(x) == "Entity & Attributes"]
    if any(re.search(r"\s[—–]\s(?!merged|topic)", x, re.I) for x in ea):
        if not any(re.search(r"\s[—–]\smerged\b", x, re.I) for x in ea):
            p.append("Entity & Attributes: per-competitor lists but no '— merged' list (U-137: topic first, then per competitor, then merged)")
        # ISSUE-164: only the merged E&A Gaps count (SERP Analysis has a Gaps section of its own); koray_handoff.py hands the
        # E&A Gaps table over as its Findings sheet
        elif not any(norm(sec.get("title")).lower() in ("gaps", "findings")
                     and any(re.match(r"(entity\s*&\s*attributes|e&a)\b.*\s[—–]\smerged\b", str(n), re.I) for n in sec.get("added_as") or [])
                     for rf in (ledger or {}).get("raw_files", []) for sec in rf.get("sections", [])):
            p.append("Entity & Attributes: the merged list has no Gaps section in the ledger (U-137: merged with the gaps no competitor covers)")
    for f in data.get("facts") or []:
        src = norm(f.get("source")).lower() if isinstance(f, dict) else ""
        if re.search(r"\btopic mode\b|\binferred\b", src) and norm(f.get("status")).lower() == "verified":
            p.append(f"fact '{f.get('entity')} | {f.get('attribute')}': from {f.get('source')} but verified — it enters as VERIFY (U-89)")
    return p, n


# ------------------------------------------------------------------------------------------------------------- run
def brief_checks(data, ledger, add, rules, folder, final=False, brief_path=None):
    """Called by validate_brief.run_checks. K233 runs only when ids.json exists or at the final check."""
    p = competitor_depth_problems(data, folder)
    n = sum(1 for x in data.get("competitor_read") or [] if str(x.get("read") or "").lower() == "full")
    add("K234", not p, "; ".join(cut(p, 12)) + (f" … +{len(p) - 12}" if len(p) > more_at(12) else "") if p else
        f"{n} full reads by competitor-reader agents, each with engagement and sub-intents quoted from the page")
    add("K238", *devtools_problems(data, ledger, folder))
    # 2026-11-09 (U-216 to U-227). The live-page checks and the register run at Step 7, so before the final check they warn.
    late = "error" if final else "warn"
    add("K239", *visual_problems(data, ledger, folder))
    add("K244", *screenshot_problems(data, ledger, folder), severity=late)
    add("K240", *link_check_problems(data, folder), severity=late)
    add("K241", *facts_live_problems(data, folder), severity=late)
    add("K242", *claim_method_problems(data))
    add("K243", *section_value_problems(data))
    add("K245", *ymyl_problems(data))
    add("K246", *monitor_problems(data))
    add("K247", *unknowns_problems(data), severity=late)
    add("K248", *page_type_problems(data))
    add("K249w", *mockup_problems(data, folder), severity="warn")
    import source_check as SRC
    p = SRC.problems(SRC.brief_sentences(data.get("rows")), data.get("source_reads"), folder)
    add("K250", not p, "; ".join(cut(p, 20)) or "every source the rows name is read: page saved, quote on it, numbers in the quote",
        severity="error" if final else "warn")
    import claim_cards as CARDS
    p = CARDS.brief_problems(data, folder) + CARDS.finding_problems((data.get("review_agent") or {}).get("findings"))
    add("K251", not p, "; ".join(cut(p, 20)) or "every claim of the rows stands on a card cut from a fetched page or the owner's data",
        severity="error" if final else "warn")
    if ledger is not None:
        p = capture_problems(data, ledger, folder)
        add("K235", not p, "; ".join(cut(p, 10)) or f"{len(engine_names(ledger))} AI answer sources captured verbatim with raw files")
        rows = data.get("rows") or []
        p, placed, away = cp_problems(rows, ledger)
        add("K260", not p, "; ".join(cut(p, 20)) + (f" … +{len(p) - 20}" if len(p) > more_at(20) else "") if p else
            f"{placed} competitor Context & Perspective items quoted from their row's steps; {away} sent away, each with its own reason")
        p, n = cluster_cp_problems(rows, ledger)
        add("K262", not p, "; ".join(cut(p, 20)) or f"{n} cluster context / perspective labels shape their row's plan")
        p, n = research_process_problems(data, ledger, folder)
        add("K261", not p, "; ".join(cut(p, 20)) + (f" … +{len(p) - 20}" if len(p) > more_at(20) else "") if p else
            f"{n} research sources handed off and split from their workbooks; no Topic-mode number verified (U-137)")
    rv = data.get("rule_review") or {}
    if rv.get("PASS") or rv.get("FIXED"):
        p = review_own_problems(data, rules, folder, brief_path)
        add("K236", not p, "; ".join(cut(p, 8)) or "the rule review is this brief's own: no quote reused for many rules, no copy")
        u = unrelated_quotes(data, rules)
        add("K237w", not u, f"{len(u)} quotes share no word with their rule and give no 'why' — the judges check every one: "
            f"{', '.join(cut(u, 12))}{' …' if len(u) > more_at(12) else ''}" if u else "every quote shares a word with its rule or says why",
            severity="warn")
    import ids as IDS
    reg = IDS.find_register(folder)
    if reg or final:
        p = IDS.reconcile_problems(reg, ledger, final=final) if reg else [
            "ids.json missing — `ids.py init <project folder> --ledger <ledger>` lists every step and data file with an ID (U-210)"]
        add("K233", not p, "; ".join(cut(p, 10)) + (f" … +{len(p) - 10}" if len(p) > more_at(10) else "") if p else
            "every step and data ID is done with evidence or waived by the user")
