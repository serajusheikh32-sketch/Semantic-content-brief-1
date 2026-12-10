#!/usr/bin/env python3
"""Hard checks for a Koray topical map JSON.

Usage: python validate_map.py map.json [--rules koray_rules.txt] [--ledger ledger.json] [--layer koray|expert]
The results print as two passes, Koray first and the AIO / LLM expert layer after it, each with its own count (layers.py);
--layer runs one of them only.
Exit 0 = no errors (warnings allowed), 1 = errors.
Importable: run_checks(data, rules) -> list of {id, status, detail}.
koray_rules.txt is read from --rules or from this script's folder.
"""
import json
import os
import re
import sys

RULE_RE = re.compile(r"^(L\d{2}-\d{2}|U-\d{2,3}) \| ([MBT](?:,[MBT])*) \| (auto:[A-Z0-9w,]+|review) \| (\S.*)$")
SETUP_FIELDS = ["Website", "Central Entity", "Source Context", "Central Search Intent", "Topical border",
                "Section order", "Brand synonym", "Functional synonyms", "Existing site"]
FILTERS = ("prominence", "popularity", "relevance")
TYPES = ("Root", "Rare", "Unique")
POSITIONS = ("MC-H2", "MC-H3", "SC", "WAIT")
MAX_MC_H2_LINKS = 5  # skill threshold built on L23-02; the lectures give no number (U-19)


# Rules whose automatic check covers only part of the rule's text. The rule line is never edited; these rules are
# checked by script AND stay on the review list, so the part no script can judge is still reviewed (with evidence).
PARTIAL_AUTO = {
    "L09-02": "script decides from the brief and its extractions (K185); review the reading behind each extraction and every synonym pairing (U-135, 2026-10-20)",
    "L17-03": "script decides from the brief and its extractions (K169); review the reading behind each extraction and every synonym pairing (U-135, 2026-10-20)",
    "L18-02": "script decides from the brief and its extractions (K177); review the reading behind each extraction and every synonym pairing (U-135, 2026-10-20)",
    "L19-03": "script decides from the brief and its extractions (K167); review the reading behind each extraction and every synonym pairing (U-135, 2026-10-20)",
    "L20-02": "script decides from the brief and its extractions (K176w); review the reading behind each extraction and every synonym pairing (U-135, 2026-10-20)",
    "L21-05": "script decides from the brief and its extractions (K171); review the reading behind each extraction and every synonym pairing (U-135, 2026-10-20)",
    "L27-02": "script decides from the brief and its extractions (K184); review the reading behind each extraction and every synonym pairing (U-135, 2026-10-20)",
    "L35-03": "script decides from the brief and its extractions (K175); review the reading behind each extraction and every synonym pairing (U-135, 2026-10-20)",
    "L37-04": "script decides from the brief and its extractions (K183w); review the reading behind each extraction and every synonym pairing (U-135, 2026-10-20)",
    "L38-07": "script decides from the brief and its extractions (K178); review the reading behind each extraction and every synonym pairing (U-135, 2026-10-20)",
    "L41-04": "script decides from the brief and its extractions (K180); review the reading behind each extraction and every synonym pairing (U-135, 2026-10-20)",
    "L42-05": "script decides from the brief and its extractions (K179); review the reading behind each extraction and every synonym pairing (U-135, 2026-10-20)",
    "L43-03": "script decides from the brief and its extractions (K182); review the reading behind each extraction and every synonym pairing (U-135, 2026-10-20)",
    "L45-03": "script decides from the brief and its extractions (K171); review the reading behind each extraction and every synonym pairing (U-135, 2026-10-20)",
    "L46-04": "script decides from the brief and its extractions (K171); review the reading behind each extraction and every synonym pairing (U-135, 2026-10-20)",
    "L48-03": "script decides from the brief and its extractions (K180); review the reading behind each extraction and every synonym pairing (U-135, 2026-10-20)",
    "L49-01": "script decides from the brief and its extractions (K170w); review the reading behind each extraction and every synonym pairing (U-135, 2026-10-20)",
    "L49-04": "script decides from the brief and its extractions (K168); review the reading behind each extraction and every synonym pairing (U-135, 2026-10-20)",
    "L54-03": "script decides from the brief and its extractions (K173); review the reading behind each extraction and every synonym pairing (U-135, 2026-10-20)",
    "L58-01": "script decides from the brief and its extractions (K172); review the reading behind each extraction and every synonym pairing (U-135, 2026-10-20)",
    "L60-02": "script decides from the brief and its extractions (K181); review the reading behind each extraction and every synonym pairing (U-135, 2026-10-20)",
    "L63-02": "script decides from the brief and its extractions (K174); review the reading behind each extraction and every synonym pairing (U-135, 2026-10-20)",
    "L64-02": "script decides from the brief and its extractions (K186w); review the reading behind each extraction and every synonym pairing (U-135, 2026-10-20)",
    "L76-04": "script decides from the brief and its extractions (K169); review the reading behind each extraction and every synonym pairing (U-135, 2026-10-20)",
    "L07-04": "script checks the brief's links equal the map's (targets and positions); review the must-link reasons (round 2, 2026-10-18)",
    "L14-02": "script checks table columns, the sentences before and after and image details; review the statistics or research named (round 2, 2026-10-18)",
    "L21-03": "script checks every numeric value names its unit or currency; review dates and names (round 2, 2026-10-18)",
    "L25-06": "script checks changing facts carry last_checked and print it; review that conflicting sources were verified with the official one (round 2, 2026-10-18)",
    "L84-06": "script checks a comparison table names 3+ columns; review that they are type, pros, cons, purpose, example, price range where they fit (round 2, 2026-10-18)",
    "L03-05": "script checks every node has a clean, unique URL; review that each node really is one page with its own brief (round 2, 2026-10-18)",
    "L05-01": "script warns when under 80% of Core titles carry the Central Entity; review the CSI phrases in intros and headings (batch 4, 2026-10-18)",
    "L06-03": "script counts Core titles with the Central Entity; review the contextual terms (cost, permit, itinerary) in them (batch 4, 2026-10-18)",
    "L05-02": "script warns on a quality node not linked from the homepage; review how close it sits (batch 4, 2026-10-18)",
    "L29-03": "script warns on a quality node not linked from the homepage; review that YMYL quality pages are among them (batch 4, 2026-10-18)",
    "L05-07": "script warns on Outer pages with no Core link and no Outer-to-Outer link; review that the links follow meaning (batch 4, 2026-10-18)",
    "L07-08": "script warns on seeds and nodes that do not link up to their root; review the root-homepage links (batch 4, 2026-10-18)",
    "L09-05": "script checks URL, meta description, image, alt text and status are filled; review the publication dates (batch 4, 2026-10-18)",
    "L18-06": "script warns on an anchor used more than 3 times; review the 'most of the time' exceptions (batch 4, 2026-10-18)",
    "L38-04": "script warns when a root's first link is not a money page; review that it is the Source Context page (batch 4, 2026-10-18)",
    "L18-01": "script warns on an informational heading that is not a question; review that each is a direct, answerable question (batch 3, 2026-10-18)",
    "L17-01": "script checks a root H1 names the Central Entity; review that it also carries the CSI and that the root is linked from the homepage (batch 3, 2026-10-18)",
    "L04-02": "script counts the CSI predicate words in the H1 and the first rows; review that the predicate itself, not only its words, sits near the top (batch 3, 2026-10-18)",
    "L22-01": "script checks the MC rows hold most of the planned words; review that secondary topics only appear through the macro lens (batch 3, 2026-10-18)",
    "L22-05": "script warns when no link sits in an MC row; review that the important links sit in the heaviest part (batch 3, 2026-10-18)",
    "L37-06": "script warns when no link sits in an MC row; review that the important links sit in the heaviest part (batch 3, 2026-10-18)",
    "L23-01": "script checks every link connection gives a reason; review that the reason really bridges the two pages (batch 3, 2026-10-18)",
    "L23-05": "script warns when no MC link sits under an H2; review link priority and distance (batch 3, 2026-10-18)",
    "L38-02": "script warns on a boolean H2 above non-boolean H3s; review the grouper How / What / boolean order (batch 3, 2026-10-18)",
    "L19-02": "script warns on a boolean H2 above non-boolean H3s; review the grouper How / What / boolean order (batch 3, 2026-10-18)",
    "L50-04": "script checks no heading copies a PAA question word for word; review that near-copies are rewritten too (batch 3, 2026-10-18)",
    "L63-03": "script checks a chart is planned when a placed query asks for a chart; review the exact phrase in the text (batch 3, 2026-10-18)",
    "L57-01": "script checks the entity sits before the H1's colon; review the flow after the colon (batch 3, 2026-10-18)",
    "L46-05": "script warns when the first table or list sits outside the MC; review that it is the first structured answer (batch 3, 2026-10-18)",
    "L47-01": "script warns over 12 H2s (skill threshold); review that formats do not repeat across sections (batch 3, 2026-10-18)",
    "L23-04": "script checks the top 10 rows carry a word limit and evidence or a non-commodity slot; review the quality of that budget (batch 3, 2026-10-18)",
    "L32-02": "script checks the H1 image alt overlaps the H1 and other alts do not copy it; review that secondary alts expand with synonyms (batch 3, 2026-10-18)",
    "L19-04": "script checks the last step is 'Contextual bridge:'; review that it hands over to the next section (U-38) (batch 3, 2026-10-18)",
    "U-69": "script checks cited yes/no, that uncited sentences are placed and carry an 'Open slot' Passage step; review that the open-slot passage is the clearest sentence on the page",
    "U-70": "script checks place and altitude on condition facts and the place in their Passage steps; review that other numeric passages name their place where it matters",
    "U-71": "script checks that a range is never published as 'state'; review that the conditions really give the reason for the range",
    "U-67": "script checks intents trace to the ledger, 8-10 above-the-fold reads with method and elements, and the common list; review that each above-the-fold record is what a reader sees",
    "U-68": "script checks elements serve intents, common elements used or dropped, placement and monitor; review that the centerpiece matches Google's expected function for the query",
    "U-63": "script checks one component per row, none with a reason, SC without tables, no links and no restated Plan point; review that the visual adds no claim and conflicts with nothing in its Article Methodology",
    "U-64": "script checks the facts box fields and that shown values are publishable, conditioned and declared claim uses; review that the facts box values match the text",
    "U-65": "script checks every numeric value has a unit or currency; review that places carry their altitude and ranges their conditions",
    "U-66": "script checks columns, surrounding sentences, image file name, alt, qualifier and chart queries; review alt vocabulary (L10-03, L32-02) and image quality",
    "U-50": "script checks every claim has one home row, declared uses with reasons, and that markers and fact values stay inside them; review that every claim the page explains is listed and its markers are distinctive",
    "U-51": "script checks a thesis is stated; review that every Section job says what the section adds to it",
    "U-52": "script warns when two Section jobs share most of their words; review the rows for the same question, evidence and outcome",
    "U-49": "script checks cell length and verb lists; review the main-answer home, the intro summary and the bridges",
    "L19-01": "script checks the type label; review the order Unique → Root → Rare",
    "L15-02": "script checks the map is recorded; review that every distant domain is reached through an intermediate one",
    "L22-03": "script checks the summary is recorded; review that the first sentences read as one story",
    "L53-04": "script checks an annotation exists; review the unique information gain and the preceding questions",
    "L74-01": "script checks the anchor equals the map's anchor; review that anchor and heading match the target's title/H1 (pages.json)",
    "L34-01": "script counts the quality nodes; review that each is one click from the homepage",
    "U-30": "script checks the labels were read and named in the row; review that intent, context and perspective shaped the section, layer and angle",
    "U-34": "script checks the steps carry the word limit, Do NOT cover list, section terms and non-commodity slot; review that the row can be written from its cell alone",
    "U-35": "script checks the boundary entries are present; review that each names real earlier and later claims and their sections",
    "U-38": "script checks the last step is the contextual bridge; review that it gives a finding, the next concept and their relationship, not an announcement",
    "U-42": "script checks `answer` names a real, non-boundary step of the row; review that the step really answers the item",
    "U-45": "script checks a touch row or a reason is recorded; review that the touch gives this page's angle and that the reason is the user's decision where the entity is this page's own topic",
    "U-46": "script checks no competitor is named outside 'Internal check:' steps; review that each evidence instruction names the site's own data or an official body",
    "U-139": "script checks every main-keyword word has an explicit slot, all seven implicit slot types are considered and each slot is placed; review that the implicit slots are the ones a retrieval system would fill (expert checks, 2026-10-27)",
    "U-140": "script checks each row with placed queries names the expected format, table/list formats are offered or refused with a reason, and tool-shaped queries get dated values; review the format a router would really expect (expert checks, 2026-10-27); "
             "since 2026-10-29 also that every confirmed engine pattern is applied or answered (K225)",
    "U-141": "script checks advice rows carry a 'Scope:' step with a precondition, dated on YMYL pages; review that the condition is the true one (expert checks, 2026-10-27)",
    "U-142": "script checks a money, comparison or YMYL brief has a 'Limits:' step from owner-confirmed limits; review that the limits are honest and inside the border (expert checks, 2026-10-27)",
    "U-143": "script checks comparison tables carry a 'Trade-off:' step with 'suits … because' and persona rows a 'Condition: If …' step; review the trade-off itself (expert checks, 2026-10-27)",
    "U-145": "script checks the main answer starts within ~500 planned words and every MC H2 has a decisive sentence with a fact or number; review that the sentence answers alone (expert checks, 2026-10-27)",
    "U-146": "script checks the meta description names the brand and the differentiator within ~165 characters, the title leads with the query terms, and brand pages have distinct titles and descriptions; review that the differentiator is owner-confirmed and the title promises only what the page answers (expert checks, 2026-10-27)",
    "U-147": "script checks each brand fact has a forward sentence starting with the brand and a reverse one opening with the need; review the owner-confirmed wording (expert checks, 2026-10-27)",
    "U-148": "script checks every Passage row has all six lenses recorded and the proof lens names a source, fact or date; review the lens readings (expert checks, 2026-10-27)",
    "U-149": "script checks the main answer and facts box rows are not collapsed and collapsed rows stay under 30% of the words; review the live page's tabs and accordions (expert checks, 2026-10-27)",
    "U-150": "script checks a comparison or 'best' brief has a 'Disclosure:' step naming the brand, and the map's site tasks name U-150; review that no manufactured independence is planned anywhere (expert checks, 2026-10-27)",
    "U-151": "script checks credential facts and claims carry a start year and an evidence number or link; review relationship type and field (expert checks, 2026-10-27)",
    "U-152": "script checks the brief's query profile and every content node's persona, need state and job, and that each audience task ends somewhere; review that the audiences are complete and the Relevance filter decided the misfits (expert checks, 2026-10-27)",
    "U-153": "script checks follow-up questions are listed and placed in the brief and on every content node; review that they are the questions people really ask next (expert checks, 2026-10-27)",
    "U-154": "script checks an UPDATE keeps its URL and changes content rows, no URL carries a year, and moved pages land on their topic; review recurring and seasonal pages (expert checks, 2026-10-27)",
    "U-155": "script checks the five lexical relations are recorded and each term placed; review that the lists are complete (expert checks, 2026-10-27)",
    "U-156": "script checks provider, content and serving locations are recorded; review that About, Contact and schema state them apart (expert checks, 2026-10-27)",
    "U-157": "script checks siblings of one class share facts-box fields and the H1 pattern; review units and title pattern (expert checks, 2026-10-27)",
    "U-158": "script warns on rows with more related terms than the competitors and fails a repeated keyword in alt text; review each extra term's need (expert checks, 2026-10-27)",
    "U-159": "script checks the grounding label likely/memory on the brief and every content node, marked as a judgment; review the label itself (expert checks, 2026-10-27)",
    "U-160": "script checks the AI-visibility site tasks and audit findings name a fast or slow lane with its reason; review the routing (expert checks, 2026-10-27)",
    "U-161": "script checks fan-out sources are named fan-out/synthetic with engine or tool and date, and no row or node rests on synthetic queries alone; review the source of each fan-out (expert checks, 2026-10-27)",
    "U-162": "script checks the six brand question types are listed with an owner node or H3; review that the answers are factual and in order (expert checks, 2026-10-27)",
    "U-163": "script checks About, Contact and Reviews nodes exist with distinct titles and descriptions; review the noindex decisions on legal pages (expert checks, 2026-10-27)",
    "U-164": "script checks the Entity Home is one map page and its brief has the triple, a 20-50-word summary and the profiles; review the present-to-past order and the fact-change plan (expert checks, 2026-10-27)",
    "U-165": "script checks the Entity Home schema has the type, url = Entity Home, @id and sameAs, and the map lists the schema task; review that values mirror the visible text (expert checks, 2026-10-27)",
    "U-166": "script checks each entity has name, home, @id and relation and shared names carry a qualifier; review that every distinct entity is listed (expert checks, 2026-10-27)",
    "U-167": "script checks the map's site tasks name U-167; review the brand + topic demand work and the branded-query tracking (expert checks, 2026-10-27)",
    "U-168": "script checks the positioning sentence and the four claim types of the corroboration map; review that the owner approved the sentence (expert checks, 2026-10-27)",
    "U-169": "script checks the map's site tasks name U-169; review the press hub and the flow of new mentions (expert checks, 2026-10-27)",
    "U-170": "script checks one logo file is recorded on the map and the Entity Home brief; review person photos and captions (expert checks, 2026-10-27)",
    "U-171": "script checks a long page plans a table of contents and every table a caption and header columns; review the HTML of the live page (expert checks, 2026-10-27)",
    "U-172": "script checks the map's site tasks name U-172; review platform choice and the no-gating ask (expert checks, 2026-10-27)",
    "U-173": "script checks a 'Video:' step names the 30-second answer, chapters and transcript; review the script against the headings (expert checks, 2026-10-27)",
    "U-174": "script checks the map's site tasks name U-174; review the form options (expert checks, 2026-10-27)",
    "U-175": "script warns when a topic's nearest page by TF-IDF is not its owner and lists content nodes that own no topic; review every flag — the map decides (expert checks, 2026-10-27)",
    "U-176": "script checks each competitor has per-engine retrieved/cited notes when AI engine results are in the ledger; review the notes against the captures (expert checks, 2026-10-27)",
    "U-177": "script checks two or more competitors are compared in pairs with 'because' and evidence; review the rationales (expert checks, 2026-10-27)",
    "U-180": "script checks an UPDATE saves the whole query set before the edit and a compare date; review the comparison when it is run (expert checks, 2026-10-27)",
    "U-181": "script checks a brand-excluded CTR curve, rank zones and a projection range in UPDATE briefs and audits with Search Console data; review the numbers (expert checks, 2026-10-27)",
    "U-182": "script checks every outbound link has status and keep/replace/remove and no broken link is kept; review stale targets (expert checks, 2026-10-27)",
    "U-183": "script checks a planned fact change lists its places, a publish date and the old name as alternateName; review that the list is complete (expert checks, 2026-10-27)",
    "U-186": "script checks the visible, schema and sitemap dates agree; review that they change only with the content (expert checks, 2026-10-27)",
    "U-187": "script checks moved and redirected pages land on a page of their topic (never the homepage) and the audit records the redirect check; review link prospects (expert checks, 2026-10-27)",
    "U-188": "script checks the audit records the duplicate-defence check; review canonicals, PDFs and syndicated copies (expert checks, 2026-10-27)",
    "U-189": "script checks every audit finding has acceptance criteria and an update response waits 14+ days and checks the change log; review one-change-at-a-time (expert checks, 2026-10-27)",
    "U-190": "script checks a test has change, hypothesis, control, settle days and a status, and 'proven' has 6+ trials at 70%; review the base-rate warning (expert checks, 2026-10-27)",
    "U-191": "script checks the brand SERP record has every field (queries, devices, markets, owned share, rich elements, panel, namesakes, deep pages, branded impressions); review the readings (expert checks, 2026-10-27)",
    "U-192": "script checks the corroboration inventory tags every item first/second/third party and the citation gaps are listed; review the order of work (expert checks, 2026-10-27)",
    "U-193": "script checks each AI fact has a status, a wrong fact its cause source and fix, and every fact a lane; review the correction order (expert checks, 2026-10-27)",
    "U-194": "script checks AI visibility numbers carry engine, mode, location, date, prompt, runs and a range no narrower than the runs allow; review the prompts (expert checks, 2026-10-27)",
    "U-195": "script checks every finding has a factor and the report names the weakest factor (most P1/P2/P3 weight) first; review the grouping (expert checks, 2026-10-27)",
    "U-196": "script checks a negative page-one result has the reputation plan's fields; review the plan's ethics (expert checks, 2026-10-27)",
    "U-197": "script checks a money, YMYL, Root or UPDATE brief has the three engines' answers as labelled ledger sources or a reason; "
             "review that every cited page was read in full and each quote marked found, blocked or not on the page (2026-10-28)",
    # citation plan (2026-10-29): the script proves the record and counts the draft; the reading stays a review
    "U-198": "script checks every held-back value has an action, a fact id, a question or a reason (K223); review that the "
             "replacement really is our own or official data (2026-10-29)",
    "U-199": "script checks rule rows name a dated official source and a first-hand line, and rule sentences in the draft carry "
             "both (K224, D09w); review that the source really sets the rule (2026-10-29)",
    "U-200": "script flags label fragments, '… are included' items and lists with one ending (D05); review that each item is a "
             "definitional sentence (2026-10-29)",
    "U-201": "script checks every confirmed, fresh pattern of the library is applied or answered (K225); review the fit and keep "
             "the library's counts honest (2026-10-29)",
    "U-202": "script checks the position, its dated source and a site task outside the top 20 (K226); review the plan (2026-10-29)",
    "U-203": "script checks the short answer, the H1, the table leads and early numbers (K227, K228w, D03, D04, D10w, D11); "
             "review that the answer is right and reads well (2026-10-29)",
    "U-204": "script scores the experts and gates on the fact lock and 8/10 each (K229w, D12); the review checks are the "
             "reviewers' findings with quotes (2026-10-29)",
    "U-205": "script matches every number of the draft to the brief and the facts (D01); review that the number is used for "
             "the right fact (2026-10-29)",
    "U-206": "script counts numbers, phrases, openings and announcements (D02, D06, D07, D08); the editor reads for the rest "
             "(2026-10-29)",
    "U-207": "script checks the citation audit file holds all four engines (or a reason each) and every field on every line "
             "(K230); review the traced passages and the EAV reading, which are estimates (2026-10-29)",
}


ROW_REF_RE = re.compile(r"\brows?\s+((?:\d+\s*(?:,|and|to|–|-|&)?\s*)+)", re.I)


def evidence_problem(ev, places, nrows=None, ids=()):
    """A PASS must point at a place the user can open (U-10, U-11): a row that exists, a node id, a sheet, a field of the JSON,
    or a check id. Returns None when it does, else what is wrong. It cannot judge whether the place really shows the rule —
    that is the user's spot check on the QA sheet."""
    e = str(ev or "").strip()
    low = e.lower()
    if not e:
        return "no evidence"
    for m in ROW_REF_RE.finditer(e):
        bad = [int(n) for n in re.findall(r"\d+", m.group(1)) if nrows is not None and not 1 <= int(n) <= nrows]
        if bad:
            return f"names row {bad[0]}, but there are {nrows} rows"
    if ROW_REF_RE.search(e) or re.search(r"\b(all|every) (rows|nodes|sections|headings|pages)\b", low):
        return None
    if any(str(p).lower() in low for p in places if len(str(p)) >= 3):
        return None
    if any(re.search(r"(?<![\w-])" + re.escape(str(i)) + r"(?![\w-])", e) for i in ids if str(i)):
        return None
    return "names no row, node, sheet, field or check — write where it shows (e.g. 'row 4, Passage step', 'Fact Register', 'node S3')"


def _sha(s):
    import hashlib
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def rule_lines(text):
    """{id: (scope, checks, wording)} for every well-formed rule line."""
    out = {}
    for line in text.splitlines():
        m = RULE_RE.match(line.strip())
        if m:
            rid, scope, enf, txt = m.groups()
            out[rid] = (scope, sorted(enf[5:].split(",")) if enf.startswith("auto:") else [], txt)
    return out


def lecture_hash(text):
    """Fingerprint of the lecture rules (L01–L85): id, scope and wording. The enforcement column is not part of it, so a
    lecture rule can gain a script check without touching its approved wording (lock version 2, 2026-10-18); losing a
    check is caught separately by lock_problems."""
    rl = rule_lines(text)
    lines = [f"{rid} | {sc} | {txt}" for rid, (sc, _, txt) in rl.items() if rid.startswith("L")]
    return _sha("\n".join(lines)), len(lines)


def lock_baseline(text, required_steps=None, partial_auto=None):
    """What the lock protects: every rule's scope and wording, every rule's checks, the review-and-script rules and the
    workflow steps. Everything in it may only grow without the user's approval."""
    rl = rule_lines(text)
    got, cnt = lecture_hash(text)
    return {"version": 2, "lecture_sha256": got, "lecture_lines": cnt,
            "rules": {rid: {"text": _sha(f"{sc} | {txt}")[:16], "checks": checks} for rid, (sc, checks, txt) in rl.items()},
            "partial_auto": sorted(PARTIAL_AUTO if partial_auto is None else partial_auto),
            "required_steps": {k: list(v) for k, v in (required_steps or {}).items()}}


def required_steps_now(here):
    """ledger.REQUIRED_STEPS when ledger.py sits beside this file, else None (a copy of the registry checked alone)."""
    if not os.path.exists(os.path.join(here, "ledger.py")):
        return None
    if here not in sys.path:  # once: a growing sys.path made every later import slow (test suite 17 s -> 41 min, 2026-10-18)
        sys.path.insert(0, here)
    try:
        import ledger
        return ledger.REQUIRED_STEPS
    except Exception:  # noqa: BLE001 — an unreadable ledger.py is reported by its own checks
        return None


def lock_problems(want, text, required_steps=None, partial_auto=None):
    """One-way lock: rules, wording, checks, review-and-script rules and steps may be added; nothing may be removed,
    reworded or weakened without the user's approval (rule_lock.py approve)."""
    p = []
    got, cnt = lecture_hash(text)
    if got != want.get("lecture_sha256") or cnt != want.get("lecture_lines"):
        p.append(f"LECTURE RULES CHANGED: {cnt} lines, hash {got[:12]} — the approved baseline is {want.get('lecture_lines')} lines, "
                 f"hash {str(want.get('lecture_sha256'))[:12]}. Restore koray_rules.txt; a lecture rule changes only when it is checked against "
                 f"the lecture transcripts (or the user's own notes) and the user approves a new baseline")
    if want.get("version", 1) < 2:
        return p
    rl = rule_lines(text)
    for rid, base in (want.get("rules") or {}).items():
        if rid not in rl:
            p.append(f"RULE REMOVED: {rid} is in the approved baseline and missing from the registry")
            continue
        sc, checks, txt = rl[rid]
        if not rid.startswith("L") and _sha(f"{sc} | {txt}")[:16] != base.get("text"):
            p.append(f"RULE TEXT CHANGED: {rid} differs from its approved wording or scope")
        lost = sorted(set(base.get("checks") or []) - set(checks))
        if lost:
            p.append(f"ENFORCEMENT WEAKENED: {rid} lost its script check(s) {lost}")
    pa = PARTIAL_AUTO if partial_auto is None else partial_auto
    gone = sorted(set(want.get("partial_auto") or []) - set(pa))
    if gone:
        p.append(f"ENFORCEMENT WEAKENED: {gone} left PARTIAL_AUTO, so the part no script checks is no longer reviewed")
    if required_steps is not None:
        for mode, steps in (want.get("required_steps") or {}).items():
            miss = [s for s in steps if s not in (required_steps.get(mode) or [])]
            if miss:
                p.append(f"STEP REMOVED: {mode} workflow steps {miss} are in the approved baseline and missing from REQUIRED_STEPS")
    return p


def registry_problems(path=None):
    """The registry must be complete, well-formed, and match the locked baseline: lecture wording unchanged, and no rule,
    wording, script check, review-and-script rule or workflow step removed or weakened."""
    here = os.path.dirname(os.path.abspath(__file__))
    path = path or os.path.join(here, "koray_rules.txt")
    if not os.path.exists(path):
        return [f"{path} not found"]
    text, p = open(path, encoding="utf-8").read(), []
    bad = [l.strip()[:60] for l in text.splitlines() if re.match(r"^(L\d|U-)", l.strip()) and not RULE_RE.match(l.strip())]
    if bad:
        p.append(f"{len(bad)} malformed rule lines, e.g. {bad[:3]}")
    n = sum(1 for l in text.splitlines() if RULE_RE.match(l.strip()))
    if n < 400:
        p.append(f"only {n} rules parsed — the registry is empty or truncated")
    lock = os.path.join(here, "koray_rules.lock")
    if not os.path.exists(lock):
        p.append("koray_rules.lock missing — the lecture rules cannot be verified against the approved baseline")
    else:
        p += lock_problems(json.load(open(lock, encoding="utf-8-sig")), text, required_steps_now(here))
    return p


def content_fingerprint(obj):
    import hashlib
    return hashlib.sha256(json.dumps(obj, ensure_ascii=False, sort_keys=True, default=str).encode("utf-8")).hexdigest()[:16]


def map_fingerprint(data, ledger, rules_path=None):
    """What the user said yes to at the map gate: the whole map, every ledger decision, and the registry it was checked against."""
    led = {k: v for k, v in (ledger or {}).items() if k != "gate"}
    here = os.path.dirname(os.path.abspath(__file__))
    reg = open(rules_path or os.path.join(here, "koray_rules.txt"), encoding="utf-8").read() if os.path.exists(rules_path or os.path.join(here, "koray_rules.txt")) else ""
    return content_fingerprint([{k: v for k, v in data.items() if k != "approved_fingerprint"}, led, reg])


def load_rules(path=None):
    path = path or os.path.join(os.path.dirname(os.path.abspath(__file__)), "koray_rules.txt")
    if not os.path.exists(path):
        return None
    out = []
    for line in open(path, encoding="utf-8"):
        m = RULE_RE.match(line.strip())
        if m:
            rid, scope, enf, txt = m.groups()
            out.append({"id": rid, "scope": set(scope.split(",")), "auto": enf[5:].split(",") if enf.startswith("auto:") else [], "text": txt})
    return out


def map_review_ids(rules):
    """Rules the map must record: scope M and no automatic A check."""
    return [r["id"] for r in rules if "M" in r["scope"] and (not any(a.startswith("A") for a in r["auto"]) or r["id"] in PARTIAL_AUTO)]

MAP_SHEETS = ["Setup", "Attribute Filter", "Topical Map", "H3-only Topics", "Ownership", "Link Map", "Existing Pages", "Why They Rank",
              "QA", "SERP & Frames", "Legend", "Data Ledger"]
LAYERS = {"Root", "Seed", "Node"}
SECTIONS = {"Core", "Outer"}
STATUS = {"Black", "Orange", "Yellow", "Blue", "Green"}
STOP = {"a", "an", "the", "of", "and", "or", "in", "on", "for", "to", "with", "at", "by", "from", "is", "are", "how", "what"}
UPDATE_ACTIONS = {"Keep", "Update", "Merge", "Redirect", "Move", "Remove"}


def norm(s):
    return re.sub(r"\s+", " ", str(s or "")).strip().lower()


ANCHOR_MAX = 3          # L18-06 "not more than three times"
CE_TITLE_SHARE = 0.8    # L05-01 / L06-03 sitewide n-grams: skill threshold for Core titles that carry the Central Entity


QUOTE_MIN_WORDS, NA_MIN_CHARS = 5, 15   # same skill thresholds as K145 (U-126)
GENERIC_NOTES = {"not needed", "n/a", "na", "none", "not applicable", "skip", "skipped", "no", "-", "later", "ok", "done",
                 "does not apply", "not relevant", "irrelevant", "nothing", "same"}


def _qn(s):
    return re.sub(r"\s+", " ", re.sub(r"[\u201c\u201d\u2018\u2019\"'`*]", "", str(s))).strip().lower()


def _flat(x):
    if isinstance(x, dict):
        return " ".join(_flat(v) for v in x.values())
    if isinstance(x, list):
        return " ".join(_flat(v) for v in x)
    return "" if x is None else str(x)


def map_quote_problems(rv, data):
    """U-128 (A34): like K145 for the brief. A PASS or FIXED map review entry gives {where, quote}; the quote (5+ words) is in
    the map, inside the named node when the place names a node id; an N/A says why in 15+ characters."""
    whole = _qn(_flat({k: v for k, v in data.items() if k != "rule_review"}))
    nodes = {str(n.get("id")): _qn(_flat(n)) for n in data.get("nodes") or []}
    p = []
    for status in ("PASS", "FIXED"):
        got = rv.get(status) or {}
        for rid, ev in (got.items() if isinstance(got, dict) else ((x, None) for x in got)):
            if not isinstance(ev, dict):
                p.append(f"{rid} ({status}): give {{where, quote}}, not only a place")
                continue
            q, where = _qn(ev.get("quote", "")), str(ev.get("where") or ev.get("note") or "")
            if len(q.split()) < QUOTE_MIN_WORDS:
                p.append(f"{rid} ({status}): quote shorter than {QUOTE_MIN_WORDS} words")
                continue
            ids = [i for i in re.findall(r"\b([A-Z]{1,4}\d{0,3})\b", where) if i in nodes]
            if ids:
                if not any(q in nodes[i] for i in ids):
                    p.append(f"{rid} ({status}): the quote is not in node {ids[0]}")
            elif q not in whole:
                p.append(f"{rid} ({status}): the quote is not in the map")
    na = rv.get("N/A") or {}
    for rid, note in (na.items() if isinstance(na, dict) else ((x, "") for x in na)):
        n = str(note.get("why") if isinstance(note, dict) else note or "").strip()
        if len(n) < NA_MIN_CHARS or n.lower().rstrip(".") in GENERIC_NOTES:
            p.append(f"{rid} (N/A): say why the rule does not apply to this map ({NA_MIN_CHARS}+ characters)")
    return p


def map_lists(data, nodes):
    """ownership and links come in two forms: the lists of node ids in map.md and the url-keyed dicts a workbook sync
    writes ({topic: owner_url}, {from_url: [{to, ...}]}). Both become lists of node ids here; a url that is no node stays
    as written, so A07/A09 name it instead of crashing (2026-10-27: the first project's dict map crashed A07)."""
    id_of = {str(n.get("url") or ""): n.get("id") for n in nodes if n.get("url")}
    own = data.get("ownership") or []
    if isinstance(own, dict):
        own = [dict(v, attribute=k, owner=id_of.get(str(v.get("owner")), v.get("owner"))) if isinstance(v, dict) else
               {"attribute": k, "owner": id_of.get(str(v), v)} for k, v in own.items()]
    lk = data.get("links") or []
    if isinstance(lk, dict):
        lk = [dict(x, **{"from": id_of.get(str(u), u), "to": id_of.get(str(x.get("to")), x.get("to"))})
              for u, ls in lk.items() for x in (ls if isinstance(ls, list) else []) if isinstance(x, dict)]
    return ([o for o in own if isinstance(o, dict)] if isinstance(own, list) else []), \
           ([x for x in lk if isinstance(x, dict)] if isinstance(lk, list) else [])


def link_dict(data, nodes):
    """links keyed by the source url (the form the lecture checks read); a list of node ids is converted."""
    lk = data.get("links")
    if isinstance(lk, dict):
        return lk
    url_of = {n.get("id"): str(n.get("url") or "") for n in nodes if n.get("id")}
    out = {}
    for x in lk if isinstance(lk, list) else []:
        if isinstance(x, dict):
            out.setdefault(url_of.get(x.get("from")) or str(x.get("from")), []).append(dict(x, to=url_of.get(x.get("to")) or x.get("to")))
    return out


def lecture_map_checks(data, add):
    """Batch 4 (2026-10-18): the measurable part of 9 lecture review rules in the map. Each rule stays on the review list
    (PARTIAL_AUTO); checks ending in w are warnings because their measure is approximate."""
    nodes = data.get("nodes") or []
    lk = link_dict(data, nodes)
    setup = data.get("setup") or {}
    by_url = {str(n.get("url") or ""): n for n in nodes}
    out = lambda u: [str(x.get("to") or "") for x in lk.get(u) or []]  # noqa: E731
    ce = str(setup.get("Central Entity") or "").lower()
    # A27w L05-01, L06-03: Core titles repeat the Central Entity (sitewide n-grams)
    core = [n for n in nodes if str(n.get("section")) == "Core"]
    if ce and core:
        share = sum(1 for n in core if ce in str(n.get("title") or "").lower()) / len(core)
        add("A27w", share >= CE_TITLE_SHARE, f"{round(100 * share)}% of Core titles carry '{ce}' (skill threshold {round(100 * CE_TITLE_SHARE)}%)", "warn")
    # A28w L05-02, L29-03: quality and YMYL quality nodes are linked from the homepage
    home = set(out("/")) | set(re.findall(r"/[a-z0-9/-]+/", str(setup.get("Homepage links") or "")))
    far = [n["id"] for n in nodes if n.get("quality_node") and str(n.get("url")) not in home]
    add("A28w", not far, ("quality nodes not linked from the homepage (links['/'] or setup 'Homepage links'): " + ", ".join(far)) if far else
        "every quality node is linked from the homepage", "warn")
    # A29w L05-07: Outer pages link to the Core and to each other
    outer = [n for n in nodes if str(n.get("section")) == "Outer"]
    core_urls = {str(n.get("url")) for n in core}
    outer_urls = {str(n.get("url")) for n in outer}
    p = [n["id"] for n in outer if lk.get(str(n.get("url"))) is not None and not set(out(str(n.get("url")))) & core_urls]
    if outer and not any(set(out(u)) & (outer_urls - {u}) for u in outer_urls):
        p.append("no Outer page links to another Outer page")
    add("A29w", not p, ("Outer pages without a link to the Core: " + ", ".join(p)) if p else "Outer pages link to the Core and to each other", "warn")
    # A30w L07-08: seeds and nodes link up to their root
    def root_of(n, seen=()):
        par = by_url.get(next((str(x.get("url")) for x in nodes if x.get("id") == n.get("parent")), ""), None)
        if n.get("layer") == "Root" or par is None or n.get("id") in seen:
            return n
        return root_of(par, seen + (n.get("id"),))
    up = []
    for n in nodes:
        if n.get("layer") in ("Seed", "Node") and lk.get(str(n.get("url"))) is not None:
            r = root_of(n)
            if r is not n and str(r.get("url")) not in out(str(n.get("url"))):
                up.append(n["id"])
    add("A30w", not up, ("pages that do not link up to their root: " + ", ".join(up[:20]) + (" …" if len(up) > 20 else "")) if up else
        "seeds and nodes link up to their root", "warn")
    # A31 L09-05: the planning columns are filled for every node
    need = ("url", "meta_description", "image_file", "alt_text", "status")
    miss = [f"{n.get('id')}: {', '.join(k for k in need if not str(n.get(k) or '').strip())}" for n in nodes if any(not str(n.get(k) or "").strip() for k in need)]
    add("A31", not miss, ("planning columns empty: " + "; ".join(miss[:15])) if miss else "every node has URL, meta description, image, alt text and status")
    # A32w L18-06: the same anchor text is not used more than three times
    cnt = {}
    for page, ls in lk.items():
        for x in ls or []:
            a = str(x.get("anchor") or "").strip().lower()
            if a:
                cnt[a] = cnt.get(a, 0) + 1
    over = sorted((a for a, c in cnt.items() if c > ANCHOR_MAX), key=lambda a: -cnt[a])
    add("A32w", not over, ("anchors used more than 3 times: " + "; ".join(f"'{a}' x{cnt[a]}" for a in over[:10])) if over else
        "no anchor text is used more than three times", "warn")
    # A33w L38-04: the root's first link goes to the Source Context / money page (a Commercial page)
    # a money page outside the map is named by the site's own URL prefix in setup 'Money URL prefixes' (any niche:
    # /trips/, /products/, /plans/, /treatments/); the first project's /trips/ was hard-coded here until 2026-10-27
    mp = setup.get("Money URL prefixes") or []
    money_prefixes = tuple(x.strip() for x in (mp.split(",") if isinstance(mp, str) else mp) if str(x).strip().startswith("/"))
    for n in nodes:
        if n.get("layer") == "Root" and lk.get(str(n.get("url"))):
            first = by_url.get(out(str(n.get("url")))[0])
            ok = first is not None and str(first.get("page_type") or "").lower() in ("commercial", "package") or \
                bool(money_prefixes) and str((first or {}).get("url") or out(str(n.get("url")))[0]).startswith(money_prefixes)
            add("A33w", ok, f"{n['id']}: first link → {out(str(n.get('url')))[0]}" + ("" if ok else " is not a money page"), "warn")


def run_checks(data, rules=None, ledger=None):
    rules = rules if rules is not None else load_rules()
    nodes = data.get("nodes", [])
    res = []

    def add(cid, ok, msg, sev="error"):
        res.append({"id": cid, "status": "PASS" if ok else ("FAIL" if sev == "error" else "WARN"), "detail": msg})

    rp = registry_problems()
    add("R01", not rp, "; ".join(rp) or "registry complete, well-formed, lecture rules identical to the approved baseline")

    ids = [n.get("id") for n in nodes]
    by_id = {n.get("id"): n for n in nodes}
    own_list, link_list = map_lists(data, nodes)

    # A01 ids, fields, enums
    p = []
    dup = sorted({i for i in ids if ids.count(i) > 1})
    if dup:
        p.append(f"duplicate ids {dup}")
    for n in nodes:
        nid = n.get("id")
        for f in ("title", "url", "macro_context", "raw_pair"):
            if not str(n.get(f) or "").strip():
                p.append(f"{nid}: missing {f}")
        if n.get("layer") not in LAYERS:
            p.append(f"{nid}: layer must be Root/Seed/Node")
        if n.get("section") not in SECTIONS:
            p.append(f"{nid}: section must be Core/Outer")
        if n.get("status", "Black") not in STATUS:
            p.append(f"{nid}: status colour invalid")
    add("A01", not p, "; ".join(p) or f"{len(nodes)} nodes, fields complete")

    # A02 hierarchy
    p = []
    roots = [n for n in nodes if n.get("layer") == "Root"]
    if not roots:
        p.append("no Root node")
    for n in nodes:
        par = n.get("parent")
        if n.get("layer") == "Root":
            if par:
                p.append(f"{n['id']}: Root must not have a parent")
            continue
        if par not in by_id:
            p.append(f"{n.get('id')}: parent '{par}' not found")
            continue
        if n.get("layer") == "Seed" and by_id[par].get("layer") != "Root":
            p.append(f"{n['id']}: Seed parent must be a Root")
        # cycle check
        seen, cur = set(), n.get("id")
        while cur in by_id and by_id[cur].get("parent"):
            if cur in seen:
                p.append(f"{n['id']}: parent cycle")
                break
            seen.add(cur)
            cur = by_id[cur].get("parent")
    add("A02", not p, "; ".join(p) or "Root → Seed → Node hierarchy valid")

    # A03 URLs (L7, L10, L30)
    p, w = [], []
    urls = [norm(n.get("url")) for n in nodes]
    dupu = sorted({u for u in urls if urls.count(u) > 1})
    if dupu:
        p.append(f"duplicate URLs {dupu}")
    for n in nodes:
        u = str(n.get("url") or "")
        if not re.fullmatch(r"/([a-z0-9]+(-[a-z0-9]+)*/)*", u):
            p.append(f"{n.get('id')}: URL '{u}' must be lowercase, hyphenated, start and end with /")
            continue
        words = [t for seg in u.strip("/").split("/") for t in seg.split("-") if t]
        rep = sorted({t for t in words if words.count(t) > 1 and t not in STOP})
        if rep:
            p.append(f"{n['id']}: repeated word(s) {rep} in URL {u}")
        last = u.strip("/").split("/")[-1] if u.strip("/") else ""
        if last and len(last.split("-")) > 3:
            w.append(f"{n['id']}: slug '{last}' longer than 3 words (L10 prefers 1–2)")
    add("A03", not p, "; ".join(p) or "URLs clean, unique, no repeated words")
    if w:
        add("A03w", False, "; ".join(w), "warn")

    # A04 image file names (L10, L32)
    p = []
    for n in nodes:
        img = str(n.get("image_file") or "")
        if not img:
            p.append(f"{n.get('id')}: missing image_file")
            continue
        stem = re.sub(r"\.(jpg|jpeg|png|webp|avif)$", "", img.lower())
        parts = stem.split("-")
        if len(parts) > 3:
            p.append(f"{n['id']}: image '{img}' over 3 words")
        stops = [t for t in parts if t in STOP]
        if stops:
            p.append(f"{n['id']}: image '{img}' has stop words {stops}")
    add("A04", not p, "; ".join(p) or "image names ≤3 words, no stop words")

    # A05 meta description present
    miss = [n.get("id") for n in nodes if not str(n.get("meta_description") or "").strip()]
    add("A05", not miss, ("missing meta description: " + ", ".join(miss)) if miss else "every node has a meta description")

    # A06 one macro context per page, no duplicates (L6, cannibalization)
    mc = [norm(n.get("macro_context")) for n in nodes]
    dupm = sorted({m for m in mc if mc.count(m) > 1})
    add("A06", not dupm, ("same macro context on several nodes: " + "; ".join(dupm)) if dupm else "every macro context unique")

    # A07 ownership (every attribute one owner, owner exists, every node owns something)
    p = []
    own = own_list
    attrs = [norm(o.get("attribute")) for o in own]
    dupa = sorted({a for a in attrs if attrs.count(a) > 1})
    if dupa:
        p.append(f"attribute owned twice: {dupa}")
    for o in own:
        if o.get("owner") not in by_id:
            p.append(f"'{o.get('attribute')}': owner '{o.get('owner')}' not a node")
    owners = {o.get("owner") for o in own}
    lonely = [n["id"] for n in nodes if n.get("id") not in owners]
    if lonely:
        p.append(f"nodes owning no attribute: {lonely}")
    add("A07", not p, "; ".join(p) or f"{len(own)} attributes, one owner each")

    # A08 H3-only topics point to an existing parent page (L9)
    p = []
    for t in data.get("h3_topics", []):
        if t.get("parent_page") not in by_id:
            p.append(f"'{t.get('topic')}': parent '{t.get('parent_page')}' not a node")
        if not str(t.get("reason") or "").strip():
            p.append(f"'{t.get('topic')}': no reason")
    add("A08", not p, "; ".join(p) or f"{len(data.get('h3_topics', []))} H3-only topics placed")

    # A09 links: every Outer node links to Core (L4); link endpoints exist
    p = []
    links = link_list
    for l in links:
        if l.get("from") not in by_id or l.get("to") not in by_id:
            p.append(f"link {l.get('from')}→{l.get('to')}: unknown node")
        if not str(l.get("reason") or "").strip():
            p.append(f"link {l.get('from')}→{l.get('to')}: no reason (L23)")
    for n in nodes:
        if n.get("section") == "Outer" and n.get("layer") != "Root":
            ok = any(l.get("from") == n["id"] and by_id.get(l.get("to"), {}).get("section") == "Core" for l in links)
            if not ok:
                p.append(f"{n['id']} (Outer) has no link to a Core node")
    add("A09", not p, "; ".join(p) or f"{len(links)} links, all Outer nodes link to Core")

    # A10 attribute filter decisions (L15, L16)
    p = []
    for a in data.get("attribute_filter", []):
        d = a.get("decision")
        if d not in ("Keep", "Drop", "H3 only"):
            p.append(f"'{a.get('attribute')}': decision must be Keep/Drop/H3 only")
        if d == "Drop" and not str(a.get("reason") or "").strip():
            p.append(f"'{a.get('attribute')}': drop without reason")
        vals = {}
        for f in FILTERS:  # all three filters, never two (L16-01, U-13)
            v = str(a.get(f, "")).strip().lower()
            vals[f] = v
            if v not in ("yes", "no"):
                p.append(f"'{a.get('attribute')}': {f.capitalize()} must be yes or no (found '{v}')")
            elif not str(a.get(f + "_evidence") or "").strip():
                p.append(f"'{a.get('attribute')}': {f.capitalize()} has no evidence")
        if a.get("type") not in TYPES:  # typed from the entity class (L19-01, U-14)
            p.append(f"'{a.get('attribute')}': type must be Root, Rare or Unique (found '{a.get('type')}')")
        if d in ("Keep", "H3 only") and vals.get("relevance") != "yes":
            p.append(f"'{a.get('attribute')}': kept but not relevant to Source Context")
        if vals.get("popularity") == "yes" and vals.get("relevance") == "no" and d != "Drop":
            p.append(f"'{a.get('attribute')}': popular but irrelevant must be dropped (L16-01)")
    primary = sum(1 for a in data.get("attribute_filter", []) if all(str(a.get(f, "")).lower() == "yes" for f in FILTERS))
    add("A10", not p and bool(data.get("attribute_filter")), "; ".join(p[:25]) or (f"{len(data.get('attribute_filter', []))} attributes filtered on Prominence, Popularity, Relevance and typed Root/Rare/Unique; {primary} primary" if data.get("attribute_filter") else "attribute filter empty"))

    # A11 quality nodes and first batch (L33, L34)
    q = [n for n in nodes if n.get("quality_node")]
    b1 = [n for n in nodes if n.get("batch") == 1]
    w = []
    if not 5 <= len(q) <= 10:
        w.append(f"{len(q)} quality nodes (L34 suggests 5–10)")
    if len(b1) > 30:
        w.append(f"first batch has {len(b1)} pages (L33 suggests ≈20)")
    if not b1:
        w.append("no first batch set")
    add("A11", not w, "; ".join(w) or f"{len(q)} quality nodes, first batch {len(b1)}", "warn")

    # A12 update mode: every existing URL has an action (U-21)
    if str((data.get("setup") or {}).get("Existing site", "")).strip().lower().startswith("yes") and not data.get("existing_pages"):
        add("A12", False, "setup says the site has live pages but existing_pages is empty — list every live URL with an action")
    if data.get("existing_pages"):
        p = []
        for e in data["existing_pages"]:
            if e.get("action") not in UPDATE_ACTIONS:
                p.append(f"{e.get('url')}: action must be one of {sorted(UPDATE_ACTIONS)}")
            if e.get("action") in ("Keep", "Update", "Move") and e.get("node") not in by_id:
                p.append(f"{e.get('url')}: mapped node '{e.get('node')}' not found")
        add("A12", not p, "; ".join(p) or f"{len(data['existing_pages'])} existing pages mapped")

    # A18 setup fields incl. topical border and brand vs functional synonyms (L81-01, L83-01)
    setup = data.get("setup", {})
    miss = [f for f in SETUP_FIELDS if not str(setup.get(f) or "").strip()]
    add("A18", not miss, ("setup missing: " + ", ".join(miss)) if miss else "setup complete (border, brand and functional synonyms set)")

    # A16 YMYL nodes need an expert author (L28-03)
    bad = [n.get("id") for n in nodes if n.get("ymyl") and not n.get("expert_author_required")]
    add("A16", not bad, ("YMYL nodes without expert_author_required: " + ", ".join(bad)) if bad else f"{sum(1 for n in nodes if n.get('ymyl'))} YMYL nodes flagged for an expert author")

    # A17 a slug word shared across two branches means the pages link (L07-03) — warning
    pairs = []
    linked = {frozenset((l.get("from"), l.get("to"))) for l in link_list}
    slug = {n["id"]: {t for t in str(n.get("url") or "").strip("/").split("/")[-1].split("-") if t and t not in STOP} for n in nodes if n.get("id")}
    for a in nodes:
        for b in nodes:
            if a.get("id", "") >= b.get("id", "") or a.get("parent") == b.get("parent"):
                continue
            if a.get("id") in (b.get("parent"),) or b.get("id") in (a.get("parent"),):
                continue
            shared = slug.get(a.get("id"), set()) & slug.get(b.get("id"), set())
            if shared and frozenset((a["id"], b["id"])) not in linked:
                pairs.append(f"{a['id']}–{b['id']} ({', '.join(sorted(shared))})")
    add("A17", not pairs, ("branches share a word but do not link: " + "; ".join(pairs[:15])) if pairs else "shared-word branches link", "warn")

    # A13 SERP Analysis GPT findings (U-08) and A14 Frame Semantics GPT elements (U-09)
    for cid, key, cnt, label, extra in (("A13", "serp_findings", "serp_count", "SERP finding", "SETUP"),
                                        ("A14", "frames", "frame_element_count", "frame element", "H3:")):
        items = data.get(key) or []
        p = []
        if not items and ledger is not None:
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            from ledger import gpt_sources
            gname = "SERP Analysis" if cid == "A13" else "Frame Semantics"
            n = sum(len(x.get("items", [])) for x in gpt_sources(ledger, gname))
            if n:
                add(cid, True, f"{n} {gname} items are in the Data Ledger; their placement is checked by A23")
                continue
            if any(str(m.get("input") or "").strip().lower() == gname.lower() and str(m.get("effect") or "").strip() for m in ledger.get("missing_inputs", [])):
                add(cid, True, f"{gname} is listed as a missing input with its effect; the user confirms it in the gate (A25)")
                continue
        if not items:
            p.append(f"no {key} — add every {label} from the user's GPT output to the Data Ledger")
        try:
            ok_cnt = int(str(data.get(cnt))) == len(items)
        except ValueError:
            ok_cnt = False
        if not ok_cnt:
            p.append(f"{cnt} ({data.get(cnt)}) must equal the number listed ({len(items)})")
        for it in items:
            name = it.get("finding") or f"{it.get('frame')}/{it.get('element')}"
            pl = str(it.get("placed_in") or "").strip()
            if pl == "Drop":
                if not str(it.get("reason") or "").strip():
                    p.append(f"'{name}': dropped without reason")
            elif not (pl in by_id or pl == extra or (extra.endswith(":") and pl.startswith(extra) and pl[len(extra):].strip())):
                p.append(f"'{name}': placed_in '{pl}' must be a node id, {extra}{'<topic>' if extra.endswith(':') else ''} or Drop")
        add(cid, not p, "; ".join(p[:15]) or f"all {len(items)} {label}s mapped")

    # A19 link fields: position, anchor (U-18)
    live = {n.get("id") for n in nodes if n.get("status") == "Green"}
    p = []
    for l in links:
        tag = f"link {l.get('from')}→{l.get('to')}"
        if l.get("position") not in POSITIONS:
            p.append(f"{tag}: position must be one of {POSITIONS} (found '{l.get('position')}')")
        if not str(l.get("anchor") or "").strip():
            p.append(f"{tag}: no anchor")
        if l.get("when_live") not in (None, "", "MC-H2", "MC-H3", "SC"):
            p.append(f"{tag}: when_live must be MC-H2, MC-H3 or SC")
        if l.get("position") == "WAIT" and l.get("when_live") not in ("MC-H2", "MC-H3", "SC"):
            p.append(f"{tag}: WAIT needs when_live (where the link goes once the target is published)")
    add("A19", not p, "; ".join(p[:20]) or f"{len(links)} links carry position, anchor and reason")

    # A20 few main-content links (L23-02; number = skill threshold, U-19)
    p = []
    for n in nodes:
        for label, key in (("now", "position"), ("once all targets are live", "final")):
            cnt = 0
            for l in links:
                if l.get("from") != n.get("id"):
                    continue
                pos = l.get("position") if key == "position" else (l.get("when_live") or l.get("position"))
                cnt += pos == "MC-H2"
            if cnt > MAX_MC_H2_LINKS:
                p.append(f"{n.get('id')}: {cnt} MC-H2 links {label} (max {MAX_MC_H2_LINKS}, skill threshold) — move the rest to MC-H3 or SC")
    add("A20", not p, "; ".join(p[:20]) or f"no page has more than {MAX_MC_H2_LINKS} linked main-content H2s (skill threshold)")

    # A21 no main-content link to an unwritten target (L62-07)
    p = [f"{l.get('from')}→{l.get('to')}: target not published, position {l.get('position')} — use SC or WAIT with when_live"
         for l in links if l.get("to") in by_id and l.get("to") not in live and str(l.get("position", "")).startswith("MC")]
    add("A21", not p, "; ".join(p[:20]) or "no main-content link points to an unpublished page")

    # A24 no FAQ section; one owner across Ownership and H3-only topics (U-20)
    p = []
    for t in data.get("h3_topics", []):
        if re.search(r"\bFAQs?\b|frequently asked", str(t.get("topic") or ""), re.I):
            p.append(f"H3 topic '{t.get('topic')}': a section named FAQ is not assigned to a page — list the questions as separate H3 topics")
    own_by_attr = {norm(o.get("attribute")): o.get("owner") for o in own_list}
    for t in data.get("h3_topics", []):
        o = own_by_attr.get(norm(t.get("topic")))
        if o and o != t.get("parent_page"):
            p.append(f"'{t.get('topic')}': owner {o} in Ownership but parent {t.get('parent_page')} in H3-only topics")
    add("A24", not p, "; ".join(p[:20]) or "no FAQ section; ownership and H3-only topics agree")

    # A26 (U-83): why each competitor site likely ranks, system by system, and which node or site task closes each gap
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import why_rank as WR
    comps = [str(c) for c in (ledger or {}).get("competitors") or [] if str(c).strip().lower() != "none"]
    led_names = [str(s.get("name") or "").lower() for s in (ledger or {}).get("sources", [])]

    def _src(src, comp):
        s = src.strip().lower()
        if s.startswith("site read:"):  # pages of the competitor's site fetched and read during the map
            return None if WR._key(s[10:]) == comp else f"source '{src}' names another site than {comp}"
        if ledger is not None and not any(s == n or s.startswith(n) for n in led_names if n):
            return f"source '{src}' is not a source in the Data Ledger — add the file with ledger.py add, or write 'site read: {comp}'"
        return None
    p = WR.problems(data.get("why_rank"), comps, lambda h: h in by_id or WR.site_task(h), _src)
    add("A26", not p, "; ".join(p[:20]) + (f" … {len(p) - 20} more" if len(p) > 20 else "") if p else
        f"{len(data.get('why_rank') or [])} why-they-rank rows for {len(comps)} competitors; every gap has an action and a home")

    # A51 (U-209): every phase of the map path was closed by `workflow.py close`, in order.
    if ledger is not None:
        import workflow as WF
        pp = WF.phase_problems(ledger)
        add("A51", not pp, "; ".join(pp[:8]) or "every phase closed in order by workflow.py close")

    # A23 Data Ledger: every supplied item accounted for (U-15); A25 pre-build gate confirmed (U-22)
    if ledger is None:
        add("A23", False, "no Data Ledger — run with --ledger ledger.json (every source added with ledger.py add)")
        add("A25", False, "pre-build gate not confirmed (no ledger)")
    else:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from ledger import gate_problems, classify as _cl
        lp, summ = gate_problems(ledger, node_ids=set(ids))
        if ledger.get("mode") != "map":
            lp.insert(0, f"this ledger is a '{ledger.get('mode')}' ledger ({ledger.get('page', '')}) — the map needs its own (ledger.py init … --mode map)")
        topics = {norm(t.get("topic")).lower() for t in data.get("h3_topics", [])}
        for s_ in ledger.get("sources", []):
            for it in s_.get("items", []):
                pl = str(it.get("placed_in") or "").strip()
                if _cl(pl) == "H3" and norm(pl[3:]).lower() not in topics:
                    lp.append(f"{s_.get('name')}: '{it.get('item')}' is placed {pl} but the map has no such H3-only topic")
        add("A23", not lp, "; ".join(lp[:25]) + (f" … {len(lp) - 25} more" if len(lp) > 25 else "") if lp else
            f"{sum(s['received'] for s in summ)} items from {len(summ)} sources, all accounted for")
        g = ledger.get("gate") or {}
        okg = bool(g.get("shown") and g.get("confirmed_by_user"))
        fp = map_fingerprint(data, ledger)
        if okg and data.get("approved_fingerprint") != fp:
            add("A25", False, f"the map or the ledger changed after the user's yes (approved_fingerprint '{data.get('approved_fingerprint')}' ≠ current "
                              f"'{fp}') — show what changed, ask again, then record the value printed by --fingerprint")
        else:
            add("A25", okg, "pre-build gate shown and confirmed by the user, for exactly this map and ledger" if okg
                else "pre-build gate not confirmed — show `ledger.py gate` output to the user, wait for yes, then set gate.shown, gate.confirmed_by_user and approved_fingerprint")

    lecture_map_checks(data, add)
    # U-138 to U-196: the measurable part of the expert-layer rules (A35-A50), from the setup and the nodes
    import expert_checks
    expert_checks.map_checks(data, ledger, add)

    # A15 every map review rule recorded (U-11)
    if rules is None:
        add("A15", False, "koray_rules.txt not found — write it next to this script or pass --rules")
    else:
        need = map_review_ids(rules)
        known = {r["id"] for r in rules}
        rv = data.get("rule_review") or {}
        pv = rv.get("PASS") or {}
        passed = set(pv)
        no_ev = (sorted(passed) if not isinstance(pv, dict) else sorted(k for k, v in pv.items() if not str(v or "").strip()))
        noted = {rid: str(n or "").strip() for st in ("FIXED", "N/A") for rid, n in (rv.get(st) or {}).items()}
        p = []
        if no_ev:
            p.append(f"{len(no_ev)} PASS entries without evidence (PASS is {{rule id: where it shows — row / node / sheet}}): {no_ev[:10]}")
        elif isinstance(pv, dict):
            places = MAP_SHEETS + [k for k in data if "_" in k] + list((data.get("setup") or {}).keys())
            vague = [(k, why) for k, v in pv.items() for why in [evidence_problem(v.get("where") if isinstance(v, dict) else v, places, None, list(by_id) + [r["id"] for r in res])] if why]
            if vague:
                p.append(f"{len(vague)} PASS entries point nowhere: " + "; ".join(f"{k}: {w}" for k, w in vague[:8]))
        unknown = sorted((passed | set(noted)) - known)
        if unknown:
            p.append(f"unknown rule IDs {unknown[:10]}")
        empty = sorted(k for k, v in noted.items() if not v)
        if empty:
            p.append(f"FIXED/N/A without a note: {empty[:10]}")
        open_ids = [i for i in need if i not in passed and i not in noted]
        if open_ids:
            p.append(f"{len(open_ids)} review rules not recorded: {open_ids[:25]}")
        add("A15", not p, "; ".join(p) or f"all {len(need)} map review rules recorded")
        # A34 U-128: a map review PASS / FIXED quotes the map where it says; an N/A says why
        qp = map_quote_problems(rv, data)
        add("A34", not qp, "; ".join(qp[:8]) + (f" (+{len(qp) - 8} more)" if len(qp) > 8 else "") if qp else
            f"{len(pv) + len(rv.get('FIXED') or {})} PASS/FIXED entries quote the map where they say, every N/A gives a reason")
    return res


def main(argv):
    if hasattr(sys.stdout, "reconfigure"):  # python -I ignores PYTHONUTF8; cp1252 cannot print '→'
        sys.stdout.reconfigure(encoding="utf-8")
    if len(argv) < 2:
        sys.exit(__doc__)
    rules = load_rules(argv[argv.index("--rules") + 1] if "--rules" in argv else None)
    ledger = json.load(open(argv[argv.index("--ledger") + 1], encoding="utf-8-sig")) if "--ledger" in argv else None
    if "--fingerprint" in argv:
        print(map_fingerprint(json.load(open(argv[1], encoding="utf-8-sig")), ledger))
        return
    res = run_checks(json.load(open(argv[1], encoding="utf-8-sig")), rules, ledger)
    import layers
    only = argv[argv.index("--layer") + 1] if "--layer" in argv else None
    if only and only not in layers.LAYERS:
        sys.exit(f"--layer takes {' or '.join(layers.LAYERS)}")
    counts = layers.print_passes(res, only)
    if only:
        sys.exit(1 if counts[only][0] else 0)
    e = sum(r["status"] == "FAIL" for r in res)
    print(f"\n{e} error(s) (koray {counts['koray'][0]}, expert {counts['expert'][0]})")
    sys.exit(1 if e else 0)


if __name__ == "__main__":
    import json as _json
    try:
        main(sys.argv)
    except FileNotFoundError as _e:
        sys.exit(f"ERROR: file not found: {_e.filename} — check the path")
    except _json.JSONDecodeError as _e:
        sys.exit(f"ERROR: not valid JSON ({_e.msg} at line {_e.lineno}, column {_e.colno}) — fix the file or rebuild it "
                 f"with the script that wrote it")
