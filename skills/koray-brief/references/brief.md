# Content Brief workflow

Read SKILL.md first (first question), then `references/data-intake.md` (data intake protocol, the three filters, the three types) and `references/run-protocol.md` (the gates). This file is the brief path only. Lecture numbers such as L23 and rule IDs such as `L23-02` point to `scripts/koray_rules.txt` — the single rule list; to read a lecture's rules run `grep "^L23-" scripts/koray_rules.txt`. Every brief decision must trace back to a rule there.

The brief is a writer-ready .xlsx: a 4-column Content Brief sheet (Contextual Vector, Headings Level, Article Methodology, Contextual Connection) plus Row Data, Link Plan, Fact Register (with the publication decision of each fact), Coverage, Answer Trace (every placed item, the step that answers it and the part left open), Reference, QA and Final Check sheets, with a Data Ledger .xlsx beside it. The writer reads the Content Brief sheet first, so every row must stand on its own.

## Modes

- **NEW** — the page does not exist yet.
- **UPDATE** — an existing (often years-old) blog is being rebuilt on the framework. Use UPDATE whenever the user says update / refresh / purana blog / existing page, or gives a live URL for the page itself.

## How to ask (Step 0 and Step 1)

Ask **one question per message**, in the listed order, and wait for the answer before asking the next. Ask each question **only once**:
- Skip any item already answered in this conversation, in memory, in saved project files, or inside an earlier answer; say in one line "already have: …" and move on.
- If the user skips an item, do not ask it again. List what is missing once, in the Step 2 confirm block, with what it limits. A skipped mandatory input does not stop the intake of the other inputs, but it blocks the analysis that needs it and the build: it is listed in the ledger's `missing_inputs` with its effect, the gate shows it, and nothing is built until the user either supplies the file or says yes to building without it in the gate. When the file arrives later, resume from its intake and redo the Step 3 steps that use it. Asking for a file again in another format because it could not be read is not asking twice.
- Keep each question short, in Hinglish, with one example answer, and say whether it is mandatory or optional.
- Never generate the Autosuggest data, the keyword export or any other user data yourself — they come from the user's own tools or from the fetch scripts (SKILL.md, live data by API, U-125), and a guess would replace real data with invented data. The GPT outputs (section C) are made by the built-in research steps from those inputs (U-137), never typed from memory.
- Every data item (5–7, the keyword list of section C, GSC, sitemap, data pool) is asked for **as a file** (.xlsx, .csv, .tsv, .txt, .md or .docx). The research steps' outputs (section C, U-137) and the AI Overview go through `ledger.py split` first, and every section becomes its own source (SKILL.md: data intake protocol, and the section on what each Custom GPT holds). The moment a file arrives, run the data intake protocol from SKILL.md: `ledger.py add`, report the row count, show what goes where (this page / which owner page / drop and why — provisional at intake: anything that cannot be decided before the page's keyword, role and ownership are known is shown as undecided, never guessed; it is decided in Step 3 and made final in Step 7), show the entity–attribute list for attribute sources, and add its sheet to the Data Ledger (U-15, U-16).

## Step 0 — Project setup (once per site)

First ask: **"Is site ka topical map hai?"**
- **Map hai** → ask for the project files the map workflow wrote: `map.json` (it holds the Setup: Central Entity, Source Context, border, synonyms), `ownership.json`, `pages.json`, `links.json` (and `project_facts.json`, `ledger.json` if they exist). Take ownership, target H1s and this page's links from them and skip item 6 below. Items already recorded in the map's Setup sheet (1–4) are not asked again. If a saved Setup value and the user's answer today differ, show both and ask which one stands.
- **Map nahi, pages ki list hai** → item 6 as a simple list (URL + what the page is about). Build a light `ownership.json` from it; there is no `links.json`, so links are only those the user gives.
- **Kuch nahi (brief-only)** → continue without ownership. Say once, in the Step 2 block and on the QA sheet, that cannibalization and link checks could not run.

Ask for:
1. Website domain
2. Central Entity
3. Source Context (what the business sells and how it earns)
4. Main money/package page URL
5. Author and reviewer names, roles and credentials (experience, licences, projects, cases or jobs handled) (L28)
6. Topical map: every page's URL, title/H1, Root/Seed/Node, parent page, Core/Outer, status (published / not written)
7. UPDATE only: sitemap URL (fetch every blog's headings and content yourself). Add the sitemap's blog URLs to the ledger as a `page` source and record for each one whether it was fetched; a URL that could not be fetched is reported to the user by name (never silently left out) and stays open until the user supplies its content or says to leave it
8. UPDATE only: Google Search Console export for 12–16 months (Pages, Queries, and query+page if available). With a Search Console login on the machine, run `python $S/gsc.py export <site> --days 486` instead of asking, and add its CSV (`--kind query --col query --meta clicks,impressions,ctr,position,page`) (U-125)
9. Non-commodity data pool: real prices paid and customer or order counts by year, the named people who deliver the service and their experience, real incidents (failures, delays, returns, complications, cancellations) with cost and outcome, review texts, non-public operational facts

Then build and save, for reuse by every later brief:
- `ownership.json` — every attribute/query of the map → its single owner page URL (ownership rule U-01)
- `project_facts.json` — list of `{entity, attribute, value, source, last_checked}` (E-A-V register, L65, L74)
- an **Ownership Audit** sheet listing each overlap (two pages covering the same attribute/question) with a proposed fix: choose owner, change one page's angle, or merge + 301 (UPDATE). Also list map nodes with no page and pages that fit no node.

Show the audit and wait for the user to confirm owners before writing any brief. That confirmation covers what the map or page list shows today. When a brief's own data (Step 3) brings an attribute or query whose owner is not in `ownership.json`, or two pages now claim it, show only those new decisions and wait for the user's yes again before placing them. Then suggest the writing/update order: Root and money page first, then YMYL/quality nodes, then the rest (L29, L34); an initial batch then patternless publishing (L11, L33); when a page's anchor or H1 changes, list the pages linking to it that need updating (L24).

## Step 1 — Per-brief inputs (always first, one question at a time)

**A. Page (mandatory)**
1. Page URL (live URL in UPDATE mode)
2. Main keyword
3. Page type: **package page (Commercial)** or **article (Informational)** — recorded as `page.page_type`; take it from the map's node when there is a map. It decides the section order and the FAQs block (U-24, U-25)
4. Role: Root / Seed / Node; quality node or not; sibling pages of the same class (for the shared template, L26) — skip what the topical map already says

**B. SERP data (mandatory)**
5. Top competitor URLs (at most 5: the top 5 USA ranking pages, 2026-11-13). They are chosen in phase B2 from the SerpApi organic results (USA unless the user names another country, Step 3 item 0e 1b) and the user confirms the list; here ask only whether the user wants to add or exclude a URL. Each page is fetched once in B2 and its **full body text** read in B3, not only its H1–H4 (U-58, Step 3 item 0). Ask for the page text only for sites that block fetching or come back cut off; say which by name.
   - Centerpiece (U-67): 2 to 4 more ranking URLs for the main keyword, so 8 to 10 pages are read above the fold. Ask the user for them (or for above-the-fold screenshots of all of them) in the same question; these extra pages are read above the fold only.
   - Schema: fetching removes the page's markup, so ask the user once for each competitor's view-source file, Rich Results Test export or Screaming Frog structured-data export. Without it, `schema` is recorded as `not available — <reason>`, never guessed.
6. Google Autosuggest, People Also Ask, Related Searches (USA location — the user supplies these, or `serp_fetch.py` fetches them with item 7 when `SERPAPI_KEY` is set: say the search cost first, U-125)
7. AI Overview text + Query Fan-Out queries + cited URLs (fetch cited URLs yourself). The text file is added with `--kind aio --sentences`, so every sentence is an item (U-31). Ask for it as `aio.txt` with **each sentence and the links Google showed for that sentence** (U-108) — one block per sentence or list item, a sentence without a link written without a CITED line:
   ```
   QUERY: <main keyword>
   AIO:
   S1: <first sentence or block, as Google shows it>
   CITED: <link> <link>
   S2: <next sentence>
   CITED: <link>
   FANOUT:
   <fan-out queries, one per line>
   ```
   Keep any `#:~:text=` part of a link (Google's own highlight). A page that needs a login (Facebook, some forums) is saved by the user from the browser and passed with `--html URL=file.html`.
   With `SERPAPI_KEY` set, `python $S/serp_fetch.py "<main keyword>" --autosuggest` writes this file (`-aio.txt`) and the item 6 lists, desktop US by default; run `--device mobile` too when the page is a package page. A `-aio.incomplete.txt` means the API dropped list items: ask the user to copy them from the browser (`scripts/aio_console_snippet.js` gives the links) — the ledger refuses the file until then. The API returns no fan-out queries: ask for them or record them as missing. A capture is one view; U-121 still asks for 2–3 captures on different days before a sentence counts as uncited.

7b. **AI answers with their citations (U-197)**: ask for these on a money (Commercial), YMYL, Root or UPDATE brief, in this same list, once. Do not ask on other briefs. The questions are the main query plus 2–3 follow-ups taken from PAA, the fan-out or GSC; write them yourself. Run each in ChatGPT, Perplexity and Gemini, every question in a new chat. Ask the user, in this order of preference:
   1. **A doc from their Claude browser extension.** Give them this prompt with the questions filled in:
      ```
      For each question below, ask ChatGPT, Perplexity and Gemini in a new chat. After each answer, ask: "For each
      section of your answer, give the exact source URL it came from." Then make one doc with, per engine: (1) the
      question, (2) a table: answer line | citation chip | the source's exact passage | source URL, (3) any source
      listed but not cited inline. Questions: 1. <main query> 2. <follow-up> 3. <follow-up>
      ```
      Read the doc with the Claude Docs connector.
   2. Otherwise PDFs named `<engine>_ <question>.pdf`.
   3. Otherwise screenshots that show the source pop-ups.

   Each engine's answer becomes one ledger source, `AI answer (<engine>, <YYYY-MM-DD>)` (`--kind aio`), with one item per cited line and its URL. Then:
   - Read each cited page at its cited section only, not the whole page: the heading the quote sits under, its full paragraph, its place on the page, its format (paragraph, list or table), the exact words taken, and the subject, predicate and value of the source sentence (`citation_audit.py` records them, U-197, U-207). Mark each quote **found**, **blocked** (the site refused the fetch) or **not on the page** (the engine added it).
   - Type each source: official body, health or other specialist, company, forum, blog.
   - Mark our page **cited**, **retrieved but not cited** or **not found**, with the U-179 miss class.
   - Feed the results to Why They Rank (`engines`, U-176), the competitor set, the Passage steps (U-144) and the consensus values (L56-03).
   - Label every engine reading **one sample** (U-194).

   If the user declines, or the brief is of another kind, record `expert.ai_answers_reason`. K222w warns when a needed answer is missing.

   **Citation audit of all four engines (U-207, K230), the same on every niche.**
   1. Write each engine's answer to one question as an answer file. One S-block per answer line, with the links the engine showed for it. The AI Overview of item 7 is one of them.
      ```
      ENGINE: Google AI Overview | ChatGPT | Gemini | Perplexity
      QUERY: <the question>
      ANSWER:
      S1: <answer line>
      CITED: <link> <link>
      ```
   2. Run `python $S/citation_audit.py <project>/<Page>-Citation-Audit.xlsx <answer files> --our <our page URL> --json <project>/citation-audit.json`. A blocked page is saved from the browser and passed with `--html URL=file.html`.
   3. The audit traces every answer line and records:
      - the source and its type;
      - the exact words taken and the source sentence;
      - the heading, the format (paragraph, list item, table cell) and the place on the page (top, middle or bottom, with %);
      - the source sentence as subject | predicate | object with its value (EAV);
      - the sentence pattern;
      - the reasons it was likely picked.

      It then gives each engine's pattern and compares the engines. Read the Lines sheet against the pages (the EAV and the match are estimates).
   4. Tell the user, per engine, what was taken, from where and why.
   5. Record `expert.citation_audit` = `{file: "citation-audit.json", missing: {"<engine>": "<reason>"}}`. Every engine must be audited or carry a reason.
   6. The patterns go to `references/engine-patterns.md` with their counts (U-201). The audit explains how the engines cite. It never makes one topic's findings a content rule.

7c. **Retrieval first (U-202, K226)**: on the same briefs as 7b, read where the site stands for the main query before planning for AI citations. Use Search Console (`gsc.py page`), Bing, or the SERP fetch of item 7. Record `expert.retrieval` = `{query, position: <number> | "not in top 20", source: "GSC <YYYY-MM-DD>", plan}`.
   - Outside the top 20, say so to the user: content alone is unlikely to be cited. The `plan` names at least one `SITE: <task>` (trust page, brand mentions, links, indexing, Bing submission; U-160 lanes).
   - Gemini and AI Overviews cite pages Google ranks. ChatGPT grounds on Bing, and Perplexity on its own index (engine-patterns P03, P12).

**C. Custom GPT outputs (all mandatory; one sheet per component in the Data Ledger — U-26) — made by the built-in research steps (U-137)**

Ask the user only for: the **keyword list with volume** as a file (Ahrefs / Semrush / GSC export), and the **home page URLs of the sites cited in the AI Overview** (the USA competitor URLs come from the SerpApi organic results in phase B2, item 5). Then read `koray-brief/references/research/README.md` and run its steps in order, telling the user after each one what came out:
8. Context & Perspective (per competitor): headings, angles, intents covered, additions — `research/context-perspective-analyzer.md`
9. Entity & Attributes: Root / Rare / Unique — topic-based first (`— topic`, before any competitor is read), then per competitor, then merged with the gaps no competitor covers — `research/attributes-triples.md`
10. Keyword Segregator: queries with cluster, intent, context and perspective — `research/keyword-segregator.md`, on the user's keyword file
11. Semantic Triples: the EAV statements — from the item 9 tables (topic and merged)
12. SERP Analysis for the main keyword: n-grams, entity relationships, intent, attributes, ontology — `research/serp-analyzer.md`
13. Frame Semantics: frame elements and contexts — `research/frame-semantics.md`

Each output goes to the ledger through `scripts/research/koray_handoff.py`, then `ledger.py split` and one `ledger.py add` per component, as the hand-off prints them. When the map's ledger already holds SERP Analysis or Frame Semantics for this entity, reuse those sources (say "already have") and run only what is specific to this page's keyword. If the user sends a GPT file of their own instead, it is read as before.

**D. Quality nodes only**
14. Authority benchmark source(s) for query column 2 (government, university, top authority) (L34, L45)

**E. Non-commodity data**
15. Only the page-specific data the pool does not already hold

**F. Optional**
16. Schema preference; any existing methodology to keep (link counts, supplementary rules); competitor schema files (see item 5)
17. Competitors' off-page data for Why They Rank (U-83): an Ahrefs / Semrush export with Domain Rating or Authority Score, referring domains, backlinks and organic traffic per competitor URL or domain (example: `ahrefs-competitors.csv`). Add it with `ledger.py add ledger.json --name "Off-page: Ahrefs" --kind finding --file <file> --col "<URL or domain column>" --meta "<metric columns>"` and place every item `REF` with the reason "Why They Rank". Without it, the links and brand rows say `not supplied` and what that limits — never an estimate.
18. Target reading level (U-85), only if the user wants something other than the default **B1-B2** simple English. Do not ask when the user has said nothing; record `B1-B2`.

## Step 2 — Confirm the setup in one short block

Restate Central Entity, Source Context, CSI predicate (L4), macro context, page type, role, mode, the attributes this page OWNS, and the attributes it may only TOUCH (partial answer + link). List any skipped mandatory item once, with what it limits (a missing GPT output or Autosuggest list means that part of the analysis cannot be done — the brief waits for it). Proceed only after the user confirms.

**The B1 file (2026-11-15).** The confirm block is the saved file `00 - Setup and Inputs` (Final Decision folder), written by `python $S/setup_file.py build <ledger> --brief brief.json` after its three checks: every input answered, missing with its effect, or not applicable; the file read back and matched against the ledger and brief.json; every data file's rows counted. Show that file, wait for the user's yes, record it with `setup_file.py confirm`. Phase B1 closes only with that confirmed version, and every later phase takes the B1 answers from it.

**IDs before the work (U-210, K233).** Once the ledger exists, run `python $S/ids.py init <project folder> --ledger ledger.json`. It writes `ids.json`: every step of the path in phase order (ST-01 …, with the Step 7 items and the article steps AR-1 to AR-8) and every file the user supplied or a fetch saved (D-01 …). Show the user the full list in the same message as the confirm block. Every later file gets its ID with `ids.py scan <folder>`; IDs are never renumbered. Any third-party audit or suggestion file the user gives (an AEO/GEO audit, a tool export, a spreadsheet of suggestions) is a data ID like any other: it goes into the ledger with `ledger.py add`, or the user says in their own words why it is not used (`ids.py data <folder> D-nn --not-used "…"`). Phase B1 does not close without `ids.json`.

## Step 3 — Analyse

Keep notes for the Reference sheet. Work in this order:

0. **Competitor read (U-58) — before the GPT outputs are placed.** Recorded in `steps_done` as step `3.0`. For every competitor page (at most 5), read the whole body from the text the research fetch saved (`research-data/text/*.txt`, README step 2; never a second fetch) and record one `competitor_read` entry. An AI Overview cited URL is not read as a whole page and gets no `competitor_read` entry: only its cited section is read, meaning the cited heading, its full paragraph, the heading it sits under with its place on the page, and the exact words the AI Overview took (`aio_audit.py` records them, item 8). In the same read, record `above_fold`: the elements above the page's fold (facts, price, reviews, comparison, CTA, form, card, image, engagement buttons), and read the further ranking pages the centerpiece needs (8 to 10 in all) above the fold only, in this same pass. No page is fetched again later (U-208, K231). Each competitor entry holds: `url`, `read` (full / partial / blocked), `words`, `keyword_per_100` (full Central Entity name per 100 words), `avg_sentence_words`, `openings` (how sections start), `repeats` (claims explained twice, values that conflict), `coverage_gaps` (what each heading leaves unanswered), `robotic_words`, `intent_met` (does the page answer the query's question early and completely), `schema` (types, or `not available — reason`), `aio_passages` (for each AI Overview sentence the page supports: the passage, its distance from its heading, its wording form), and the **language read (U-84)**: `language` (and US or UK spelling), `reading_level` (CEFR band estimate) and `hard_words` (the advanced words the page uses). Read the page **top to bottom**, then save its body text (no menu, footer or cookie text) to a .txt file in the project folder and run `python $S/language_level.py page1.txt page2.txt --json` (with `--keep "<terms>"` only if the same terms are in `style_targets.keep_terms`); paste `text_file`, `words`, `language`, `reading_level` and `hard_words` into the entry exactly as printed. **K124 measures every `text_file` again** (`--texts <folder>`, default the brief's folder) and fails on any value that differs, so the values cannot be typed or guessed. A page that cannot be read is `read: blocked` with `not available — <reason>` in the language fields. Counts from a fetch summary are estimates — say so; when the user supplies page text, count by script. Set `style_targets` from the medians (`avg_sentence_words`, `keyword_per_100_max`, `voice`) plus `reading_level` = **B1-B2** (U-85); they are skill thresholds, never Koray rules. The competitors' level shows how the ranking pages are written; it never raises ours: if their median sentence is 24 words, ours is still at most 18 for B1-B2 (K140). Another level only when the user asks for it, recorded as `reading_level_reason`. Their repeats, conflicts and gaps go to the Gap check as accuracy and information-gain wins. Patterns only: never copy a competitor's sentence, never call a pattern the reason a page was chosen, and remember that links and domain history do not show on the page.
   **Depth of the read (U-211, K234).** Every full read is made by its own `competitor-reader` agent (`reader: "competitor-reader agent"`, `agent_file`: the agent's `research-data/competitor-read/<domain>.json`), never inline in the main conversation. Each full read also records:
   - `engagement`: `answer_at_words` (how many words before the page first answers the query), `examples`, `tables`, `lists`, `images` and `filler_paragraphs` (counts), and `drop_point` (the first place a reader is likely to leave, and why).
   - `intents`: the query's sub-intents (at least 2), each `{intent, status: yes | partly | no, quote}`. A yes or partly quotes 5+ words that K234 finds in the page's saved text; a no gives a `note` saying what is missing.
   - `intent_met` starts with Yes, Partly or No.
   - Agent version 2 (2026-11-27, `agent_version: 2`; K234 asks these of every version-2 read):
     - `audience`: `{who, quote}`: for whom the page is written (reader type, market or country, level, budget), with 5+ words of the page that show it.
     - `return_to_serp`: `{will_return: yes | partly | no, why, questions: [{question, next_search, answered_by}]}`: whether a reader who finished this page still goes back to Google, for which question, what they would type, and which competitor or page answers it (`none` when no ranking page does). A return is a bad click for this page (L52 [05:21] "click satisfaction").
     - `writing_pattern`: `{section_endings, sources, sentence_variety, human_or_templated}`: how the sections end (a fact, a quote, a caption, or a separate bridge or summary line), how sources and people are named, how sentence length varies, and whether the page reads as written by a person or by a template, with an example.
   The sub-intents a competitor leaves at partly or no, and every `return_to_serp` question with `answered_by: none`, are information-gain candidates for the Gap check (item 17). A question another competitor answers is a must-cover item. The competitors' `writing_pattern` entries are read beside U-228 when the Writer Rules are written: the pattern of a page that ranks and reads as written by a person is a style anchor, a templated one is the failure to avoid.
   **The user's order (2026-11-13, "isko change mat karna").** The brief's research runs in twelve steps, each a phase or part of one: (1) B2 SerpApi, USA: the top 5 ranking competitors, the AI Overview with its cited sources, the one page fetch, SERP Analysis; (2) B3 the aio-analyst reads every AI Overview cited source first and writes `AIO Decision.md` (each sentence's source, heading, paragraph, format and place, with `page_zone` marking the intro under the H1, then the pattern and the logic, item 8), and the citation-analyst does the same for ChatGPT, Gemini and Perplexity in `LLM Decision.md`; (3) to (6) B4, one `competitor-reader` agent per competitor: main content only, every block numbered (`research_tools.py blocks`) and mapped in `block_map` so no word is skipped, the English level (`english`: level, ease, style, simpler words), Context & Perspective on every heading and its content, Entity & Attributes with the words each is stated in, Semantic Triples with where and how each is used, the KD terms the page uses, and the Must cover table; (7) to (9) B5, the `topic-researcher` agent: Entity & Attributes from the keyword compared with the competitors' (covered, left out = gaps), Frame Semantics from the keyword only, KD Terms from the keyword merged with the competitors' (`research_tools.py kdmerge`: every unique term kept, a repeat written once); (10) B6 visual semantics in DevTools (item 0f, all 8 parts); (11) B7 the Keyword Segregator on the user's main keywords, intent-wise clusters (item 7); (12) B7 last, the centerpiece (item 0b). Every output goes into the ledger, and when a phase closes `workflow.py close` writes that step's small file into the folder `Final Decision for Content Brief - <topic>` (`final_decision.py`: one file per plugin, competitor and keyword data together, a repeat once, every unique item with every column; removed items in `_Removed/` with the reason; counts in `00 - INDEX.md`). The brief is built from these files only, and B9 closes only when no item of any file is without its brief row. K234 fails on any missing field, block, quote or file of a competitor read.

0a. **KD Terms (knowledge domain terms) — phase B5, step 9 of the user's order, made by the topic-researcher agent.** Recorded in `steps_done` as step `3.0a`. Each competitor-reader agent has already built the KD terms its page uses (B4). The topic-researcher runs `koray-brief/references/research/kd-terms.md` on the main keyword (at least 100 terms with definition, importance, adjacent contexts, named entities and predicates), then merges the keyword list with every competitor's list: `python $S/research/research_tools.py kdmerge "<Topic> - KD Terms.md" keyword=<keyword list> <domain>=<competitor list> …`. Every unique term is kept; a term in two or more lists is written once with every list it came from, and differing values are all kept (the script prints input rows and unique terms; every input row is in one output row). Hand off the merged file with `koray_handoff.py "<file>" --gpt "KD Terms"` and add it as `KD Terms: Terms` (kind `ngram`). Every term is placed like an n-gram: a page-wide term (`PAGE`, in `pagewide_terms` word for word), a row's section term, its owner page, or Drop with a reason. Mandatory on the brief path (the gate fails without it, or with `KD Terms` in `missing_inputs` and its effect).

0b. **Centerpiece research (U-67) — at the end of phase B7, after the Keyword Segregator and Entity & Attributes items are in the ledger; its page reads come from step 3.0.** Step 12 of the user's order: the last research step, in phase B7 after the Keyword Segregator. Decide it from every competitor's visual semantics (`devtools.visual_semantics` of step 10, the DevTools signals and screenshots, `above_fold` of each competitor_read entry) and from the top competitors' content as the agents understood it (`understanding`, `why_rank_words`, Context & Perspective): no page is read again for the centerpiece. Recorded in `steps_done` as step `3.0b`. Koray's visual semantics method (Semantic SEO Podcast ep. 32) on Google's centerpiece annotation. It changes no lecture rule and adds no new data source.
   1. *Query augmentation:* write `centerpiece.intents` from the main query plus its intents and attributes, taken only from the Keyword Segregator and Entity & Attributes items already in the ledger.
   2. *Competitors:* 8 to 10 ranking pages for the main keyword: the item 5 competitors (at most 5, already read in full) plus further ranking pages that are read above the fold only and are not added to `competitor_read`. Fewer only with `fewer_reason`. All of them were already read at step 3.0: the full-read competitors take `method: competitor read` with the same elements as their `above_fold`, and the further pages carry the reads made there. Nothing is fetched again here (U-208, K231).
   3. *Above the fold:* for each page record `url`, `method` (`screenshot` from the user, `browser` when a browser tool is available, `fetch order` as the weakest reading, or `competitor read` for a page read in full at step 3.0) and `elements` (taken from the step 3.0 read, never a new fetch): what sits above the fold (facts, price, reviews, comparison, CTA, form, card, image, engagement buttons). Every element shown by at least half of them goes in `centerpiece.common`.
   (Steps 4 and 5, the decision and click monitoring, are in 5.14.)

0c. **Why They Rank (U-83, K139) — after the competitor read and the centerpiece research, once the GPT outputs are in the ledger.** Recorded in `steps_done` as step `3.0c`. Read `references/ranking-research.md` first. For every competitor read in full, write one `why_rank` row per ranking system: at least `topicality`, `passage`, `clicks`, `site_quality`, `links`, `freshness`, `trust_eeat` and `original`; add `aio`, `layout`, `brand` and `focus` where the data shows them. Each row:
   - `competitor` (URL or domain) and `system` (one of the keys above);
   - `observed`: what the data shows on that competitor for this system — from the competitor read, the Context & Perspective and Entity & Attributes outputs, the AI Overview cited URLs, the centerpiece reads, the off-page export. What a page shows is a signal: `clicks` is read through its proxies (intent answered early, title and snippet that match the query, a centerpiece that completes the task), never as click data we do not have;
   - `source`: where it came from — `competitor_read` (the competitor must have a competitor_read entry), `centerpiece` (it must be in `centerpiece.competitors`), or the exact name of a Data Ledger source (`Off-page: Ahrefs`, `GSC`, `Context & Perspective: Angles — rival.com`); K139 fails on a source that does not exist, so every observation can be opened and checked. `observed` is at least six words: what was seen and where (heading, table, page). `links` and `brand` never show on a page: give them from an `Off-page: …` or GSC source, or write `observed` = `not supplied — <what that limits>`;
   - `our_status`: `ahead`, `equal`, `behind` or `unknown` for our page or site;
   - `our_action` and `home` when behind or unknown: a row number of this brief (the action becomes part of that row's steps), `OTHER:<owner url>`, or `SITE: <task>` (trust page, Google Business Profile, links, reviews).
   Write each pattern as what likely helps the page, never as the reason it ranks (U-58). The evidence level of each system is added by the script from `references/ranking-research.md`; never type it. The builder writes the **Why They Rank** sheet with our plan sorted strongest evidence first. Tell the user in Hinglish, in the reply after this step, the three strongest gaps and their homes.
    Expert layer (U-138): when AI engine results are supplied or fetched, add per engine whether each competitor was retrieved and cited (U-176); compare competitors in pairs ('A ranks above B because …', U-177); the optional co-citation run (U-178) and the Deep Research sub-query audit (U-179, every miss classed) feed these rows, only after the user agrees any cost. The three engines' cited answers from Step 1 item 7b (U-197) are read here: for each engine, which competitor pages were cited and for which line, and why our page was or was not cited.

   **Section value table (U-220, K243).** After the Why They Rank rows, record `section_value`: for every competitor read in full, at least 3 of its sections, each `{"competitor": url, "section": "<its heading>", "observed": "<what is there: words, table, numbers, position>", "question": "<the reader question it answers>", "assessment": "<our reading of why it helps or not>", "confidence": "<high / medium / low and why>", "label": "observed | documented | hypothesis | unknown", "action": "<what our page does about it>"}`. `observed` = seen on the page or in DevTools; `documented` = in Google's own text or a patent; `hypothesis` = our reading; `unknown` = no evidence either way (`ranking-research.md` maps these to the evidence levels). An assessment never states a Google weight or score.

0d. **Section-level read (U-88, K141w) — after the competitor read.** A page-level word count hides how much each competitor says per topic. Once the rows exist (Step 5), run `python $S/section_read.py brief.json <the saved competitor texts> --write`: it splits each text into sections, counts words and specific statements (a sentence with a number, a proper noun or a quotation) per section, gives each section to the one row it matches and stores `section_read` with a suggested word limit per row (largest matched fact count × 18 words, a skill threshold). Read the matched headings it prints: a section about another page's topic (summit records, a day-by-day itinerary, a `do_not_cover` item) does not count. For every row it marks ⇧, raise `word_limit`, or record `word_limit_reason` saying why the row stays short. A row owned by another page keeps its short answer (U-42). Run it again after any row change.

0e. **Search data: our site and the competitors' positions (U-132, K166) — NEW and UPDATE, before item 1.** Recorded in `steps_done` as step `3.0e`. What Google and Bing already show for this topic decides ownership and the plan, so it is read before any item is placed.
   1. *Fetch (say each cost first):* `python $S/gsc.py export <site> --days 486` (Search Console, every query + page), `python $S/bing.py queries <site>` (Bing), and `python $S/serp_fetch.py "<main keyword>" --gl us --autosuggest --templates` (SerpApi; USA unless the user names another country; 2–3 searches, plus 10 for the Autosuggest templates: say 12–13 in all).
   1a. *Autosuggest by query template (the user's rule, 2026-11-15):* `--templates` asks Google Autosuggest for the main keyword plus one preposition at its end: for, in, with, without, near, vs, to, after, on, at. The keyword is never changed, shortened or reworded in the query: it is the B1 main keyword word for word, then the preposition. It writes `-autosuggest-templates.csv` (Suggestion, Templates, Keyword kept). Add it as `Autosuggest templates — <tag>` (`--kind query --col Suggestion --meta "Templates,Keyword kept"`). A suggestion in which Google itself changed the keyword has `Keyword kept: no` and is also listed in `-autosuggest-keyword-changed.txt`: it stays in the ledger and is placed like any query (usually another page's), never mixed up with the keyword's own suggestions and never dropped silently. Tell the user per template how many suggestions came.
   1b. *Competitors and the one fetch (phase B2, 2026-11-13):* choose the competitors from the `-organic.txt` (the top 5 ranking pages that answer the same query; leave out directories, forums, video and our own site), show the user the list with each position and wait for the yes, then `ledger.py expect` them. Add the `-aio.txt` as `AI Overview: Sentences` (`--kind aio --sentences`) with its cited links, so the AI Overview sentences and citations are in the ledger before any page is read. Then fetch every chosen competitor, the further centerpiece pages and the AI Overview cited pages once: `python $S/research/research_tools.py fetch <Topic>/research-data <url> …`. Nothing is fetched again later. Write the list of AI Overview cited sources (domain, URL, competitor yes / no) for the user. Then item 2 (SERP Analysis with its n-grams over these texts) closes the phase; B3 (item 8, the AI Overview citations) comes next, before any competitor is read. For each sub-query whose competitors you want to see (the 3–5 strongest fan-out or Segregator queries), one more `serp_fetch.py` run: say the searches it costs and ask before running them.
   2. *Read:* `python $S/search_data.py "<main keyword>" --entity "<Central Entity>" --also "<specific synonyms of the topic>" --gsc <gsc csv> --bing <bing queries csv> --serp <serp folder> --site <domain>`. It keeps only this topic's site queries (all the keyword's own words, or an `--also` phrase word for word), lists our pages that already earn impressions for them, and reads the organic positions of every SERP fetch of this topic. Read the list it prints: it is a word filter.
   3. *Ledger:* add its `-site-search.csv` as `Site search data — <keyword> — <date>` (`--kind query --col query --meta source,page,clicks,impressions,ctr,position`); these queries are placed like every query, and one that earns clicks or impressions is never dropped (item 1).
   4. *Brief:* set `search_data.file` to the `-search-data.json` it wrote (K166 reads the file; nothing is typed). For every page of ours in `existing_rankers` record `search_data.ranker_decisions` `{page, decision, reason}`: `owner` (that page owns the topic: this brief becomes its UPDATE, or stops), `update` (it is rebuilt as part of this brief), `link` (it keeps its own topic and links here, or this page touches it), or `other topic` (the word filter caught a different question). Two pages never give the full answer to the same question (U-01).
   5. *Why They Rank:* the SERP positions are the `topicality` and `clicks` context of each competitor (U-83): who ranks for the main keyword and for how many of the sub-queries, and where we stand. Competitors' own impressions and keyword counts are not in any of these sources; they come only from the off-page export (item 17), never estimated.
   No Search Console or Bing login, or no SerpApi key: record step 3.0e as not done with that reason, or set `search_data.no_gsc_reason` / `no_bing_reason` for the one source that is missing; the gate shows it.
    UPDATE briefs also read the Search Console opportunity: a brand-excluded CTR curve, rank zones (1-3, 4-10, 11-20, 21-40, 41-100) and conservative ranges from the query's own numbers (U-181).

0f. **DevTools check of the ranking pages (U-215, K238) — phase B6, step 10 of the user's order: visual semantics, after the competitor read (B4) and the topic research (B5).** Recorded in `steps_done` as step `3.0f`. The question is what Google valued on each ranking page, seen in a real browser and in the SERP. The main conversation does it (agents have no MCP).
   1. *Pages:* every competitor of item 5 (at most 5, U-58), at most 2 further ranking pages from the centerpiece list (the next organic results of the main keyword), and our page (UPDATE: the page itself; NEW: our closest page on the topic, or `--no-ours "<reason>"`). No other page.
   2. *Each page, in Chrome DevTools MCP:* first, once, `python $S/devtools_signals.py prep research-data/devtools` (MCP reads and writes files only inside the project folder, so the extractor is copied there). Then per page: `new_page` with the URL (note its page id); `evaluate_script` with `sourcePath` = the absolute path of `research-data/devtools/devtools_extract.js` and `filePath` = `research-data/devtools/tmp-desktop.json` (absolute); `python $S/devtools_signals.py save research-data/devtools <url> desktop research-data/devtools/tmp-desktop.json`. Then `emulate` with `viewport` `412x915x2.625,mobile,touch` and `userAgent` `Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Mobile Safari/537.36`, `navigate_page` type `reload`, the same `evaluate_script` with `filePath` `…/tmp-mobile.json`, and `save … mobile`. Clear the emulation (`emulate` with no viewport and an empty userAgent) before the next page, and `close_page` when done. Optionally `take_screenshot` of the mobile view with `filePath` `research-data/devtools/<page>-mobile.png` (saved to disk, not shown). Never `take_snapshot`, never paste the script, never print the page or the result into the conversation: the script and its JSON go file to file, so a page costs almost no tokens and nothing is retyped. A page that will not open (captcha, block, error): `python $S/devtools_signals.py block research-data/devtools <url> "<reason>"`.
   3. *Table:* `python $S/devtools_signals.py table research-data/devtools --keyword "<main keyword>" --serp <main keyword -fetch.json of step 3.0e> --html research-data/html --text research-data/text --ours <our url>`. It adds what Google showed for each page (title rewritten or not and where the shown title came from, the snippet's bold words, the heading the snippet was taken from, the featured snippet) and writes `signals.json` and `signals.md`: JavaScript-only headings, title / H1 / headings, schema, canonical, robots, dates, author, links, mobile against desktop, the mobile above-the-fold elements, lab LCP / CLS / TTFB, status, redirects, failed files, each marked `baseline` (every competitor has it), `upper` (only the higher-ranked half has it), `none` or `mixed`, with our page `ahead`, `equal`, `behind` or `unknown`.
   4. *Brief:* set `devtools.file` = `research-data/devtools/signals.json` (K238 reads it; nothing is typed). Show the user `signals.md` in short: the bold words, the title rewrites, the snippet headings, and every signal where our page is behind.
   5. *Use:* the bold words and snippet headings are SERP evidence for the rows (exact wording, item 2 n-grams, the first sentence of 5.5); the mobile above-the-fold elements are the centerpiece reads of these pages (method `browser`, step 3.0b); JavaScript-only headings tell the competitor-reader which sections the raw text lacks. In Why They Rank (step 3.0c) `devtools` is a source: every signal where our page is `behind` becomes a row with its action and home (a row number, `OTHER:<url>` or `SITE: <task>`). Patterns only: four to seven pages give no weights, and a signal is never called the reason a page ranks (U-58, U-83).
   6. *Visual semantics read (U-216, K239):* the extractor (`devtools_extract.js`, version `devtools-extract-2`) also returns `visual` for each view: heading font hierarchy, lowest and middle text contrast, line height, body font size, bold words and their share, the content block order (paragraph, list, table, image, form, question, call to action), the share of images and tables with a sentence next to them, captions, text hidden at load, where the H1, the first answer, the first table, form, price and call to action start (pixels), overlays (consent or not), sideways scrolling and tables wider than the screen, the first-screen components in order with their screen share, the main-purpose component, and whether the page's own tabs, accordions and expanders open when clicked (the script clicks each one and restores it). `signals.md` adds the visual semantics table. Bold share, line height, hidden words, block order, main purpose and first-screen order are `info`: shown, never ahead or behind, because no direction is better in every niche. Use them in 5.14 (the first-screen plan and the component order) and in Why They Rank (`layout` rows).
   7. *Screenshot review (U-221, K244):* take the mobile screenshot of every page (`take_screenshot` with `filePath` `research-data/devtools/<page>-mobile.png`), open each file and write `devtools.visual_review` = `{"<page key>": "<what the first screen shows top to bottom, any overlay, whether images and tables fit the text next to them, anything the numbers miss>"}` (20+ characters each). The extractor measures; the screenshot confirms. Final-check error, warning before.
   8. *Control page (U-224):* optionally one lower-ranked or differently built page for the main keyword, added with `--control <url>` to the table command: it is shown in each signal row's `control` and kept out of the patterns, so a pattern every page shares is not read as a reason.
   9. *Visual semantics per page (2026-11-13, K244):* for every page checked, write `devtools.visual_semantics` = `{"<page key>": {"centerpiece", "layout", "buttons", "colors", "icons", "section_boxes"}}`: the main-purpose block, the block order top to bottom, the calls to action and what they say, the main, accent and button colors, where icons are used and for what, and which sections sit in their own box or card and what each holds (10+ characters each, or `not shown — <reason>`). Read deeply: the extractor's numbers, the screenshot and the saved HTML together. The centerpiece (step 3.0b) is decided from these.
   No Chrome DevTools MCP in this session (`claude mcp list` does not show `chrome-devtools` connected): record step 3.0f as not done with that reason; the gate shows it. The competitor-reader agents still read the research fetch's saved copy, so no page is read twice (U-208).

1. **Load all data — every row, never a sample.** Every source is already in the Data Ledger (`ledger.py add` at intake); if one is not, add it now from its file. The brief's `queries` and `attributes` lists are derived from the ledger by the scripts, so each item is entered once. Record:
   - `queries`: every query from Autosuggest, PAA, Related, Fan-Out, the Keyword Segregator, the Site search data of step 3.0e (both modes) and (UPDATE) the page's Search Console queries, each with its `source` (and `clicks` and `impressions` for GSC). `query_source_counts` = how many each source had after removing exact duplicates inside that source. Remove exact duplicates only inside the same source and say how many; a query found in two sources keeps one entry per source, so the per-source counts still match the input.
   - `attributes`: every attribute from the Entity & Attributes outputs (all competitors), with its type (Root / Rare / Unique). `attribute_type_counts` = how many of each type the outputs had after removing exact duplicates.
   - Every query and attribute later gets `placed_in`: a row number, `OTHER:<owner URL>`, or `Drop` with a reason. A GSC query that earns clicks or impressions is never dropped. When such a query belongs to another page it is placed `OTHER:<owner url>` (and may get a TOUCH row here); when it is not relevant to the Source Context it can be neither placed nor dropped, so show it to the user and let the user decide — never decide it silently.
   If a file cannot be read or fetched, say so and ask for it in another format instead of continuing without it.
   - **Intake sanity (U-92), before any item is placed.** Run `python $S/ledger.py relevance ledger.json --keyword "<main keyword>" --entity "<Central Entity>" --also "<the topic's synonyms>"` and show the user every flagged query source (an "age limit" page fed with "elevation" queries). Read every warning `ledger.py add` printed about a numeric column turned into dates and ask for the original values. When the user's "own data" names other companies or reads like an AI-search answer, ask where it came from before attributing it to anyone.
2. **SERP Analysis — every item of every part gets a use.** It runs in phase B2 (step 1 of the user's order, 2026-11-13), from the SerpApi files (USA) and `research_tools.py ngrams` over the fetched competitor texts, before any competitor is read; its items are placed in B6 like every item.
   - N-grams: each is a page-wide term (`PAGE`, written into `pagewide_terms` word for word) or belongs to one section (word for word in that row's heading, `section_terms`, or as a quoted term in its steps).
   - Entity relationships: each is stated in a row as one sentence (subject + predicate + object), or belongs to another page.
   - Intent: decides the section each heading sits in and its form.
   - Attributes: the three filters and a type, like every attribute.
   - Ontology: decides the H2 → H3 nesting and the order of list items.
3. **Frame Semantics.** Step 8 of the user's order, phase B5: the topic-researcher agent makes it from the main keyword only; it is not checked against the competitors. Every frame element and every context becomes a row, a preceding question inside a row, a contextual layer, or goes to its owner page.
4. **Context & Perspective (one per competitor).** Step 3 of the user's order: each competitor-reader agent runs it on every heading of its page and the full content under it (item 0); in B4 you hand off and add each agent's file.
   - **One point, one item (U-44).** Every column of this output holds several points in one cell. Add each column with `ledger.py add … --points`, so every point is its own ledger item with its own placement. A cell read as one item can be "placed in row 14" while three of its five points are things row 14 tells the writer not to cover; that is how supplied points vanish while the ledger says nothing is open. If the output has a column the table in SKILL.md does not name (for example a "Contexts" column holding the competitor's facts), ask where it belongs and add it by point too.
   - Headings: the competitor's coverage, heading by heading.
   - Angles: shape the answer steps of this brief's matching heading; name the angle in the step.
   - Intents covered: checked against this page's sections; an intent this page owns but does not serve is a missing row.
   - Additions: each becomes its own row (see Gap check) or goes to its owner page.
5. **Semantic Triples.** Each triple is a fact in the brief's `facts` list and gets a home (a row, its owner page, or Drop with a reason). The triple that answers a section's question is worded as subject + predicate + object in that heading (L63-02) or its first sentence; the other triples of the section are stated inside its body, one sentence each. A triple is the GPT's statement, not a verified value: it follows the Facts step like every other fact.
6. **Entity & Attributes.** Step 4 of the user's order: each competitor-reader agent makes its page's list in B4 (Page mode, with the words each entity and attribute is stated in, and the triples of item 5, step 5). Step 7, phase B5: the topic-researcher agent makes the list from the keyword (Topic mode) and compares it with every competitor's list (Merge mode): what they covered and what they left out is the Gaps table. Add every file. Every attribute from every competitor's output gets the three filters, a type (Root / Rare / Unique) and a home: a row, its owner page, or Drop with a reason (U-05). Read the GPT's own Root/Rare/Unique label with `--type-col`; it is kept as `supplied_type` and never rewritten. The final `type` comes from the entity class (see Attribute typing); where the two differ, write `type_reason`.
   - **An attribute never leaves the page silently (U-45).** The attributes in this output were generated for *this page's topic*. When one is owned by another page (`OTHER:<url>`), decide in the same step whether this page still owes the reader a short answer from its own angle: "packing by season" is owned by the packing page, but *what the season changes in the pack* is a question of the best-time page. Record `touch` = the row that gives that short answer, or `no_touch_reason`. Where the attribute's supplied entity is this page's own topic and you would send it away with no touch, show it to the user and let them decide; do not decide it alone. Ownership (U-01) stops two pages giving the *full* answer; it does not delete a page's own angle on a neighbouring attribute. Read the attribute's content and design recommendation columns too: they say what the answer was expected to hold.
7. **Keyword Segregator.** Step 11 of the user's order, phase B7: after every competitor and topic research step is in the ledger, the user gives the main keywords (the keyword file); with the SerpApi Autosuggest, PAA and Related lists they are clustered intent-wise, before the centerpiece decision. Every query carries its cluster and its three labels. The intent label decides the section (Commercial / Transactional / Informational, or the FAQs block, on a package page) and the heading form; the context label decides the contextual domain and layer; the perspective label decides the angle of the answer step. The row that receives a cluster's queries names that cluster's context and perspective word for word in its heading, section terms or steps (K112) — a cluster parked in a row that never mentions them fails.
8. **AI Overview.** Step 2 of the user's order, phase B3, before any competitor is read: the `aio-analyst` agent (AI Overview only; the `citation-analyst` agent handles ChatGPT, Gemini and Perplexity beside it and writes `LLM Decision.md`: each answer line matched to its source sentence, then the pattern, logic and strategy per engine, handed off with `--gpt "LLM Decision"`) reads every cited source and writes `AIO Decision.md` (the cited sources list, each sentence's source, heading, paragraph, format and the words taken, and the `## Patterns` table with the logic of what was cited). Hand it off with `koray_handoff.py "AIO Decision.md" --gpt "AIO Decision"` and add it as `AIO Decision: Patterns`.
   - **Verbatim capture (U-212, K235).** Every engine answer the ledger holds (AI Overview, ChatGPT, Gemini, Perplexity) has one `expert.ai_answer_capture` entry: `{engine, capture: "verbatim", raw_file}`, where the raw file is the answer exactly as captured (the `serp_fetch.py` `-aio.txt`, the user's doc or export). Never retype or rebuild an answer from memory or from a summary. If only a reconstruction exists, ask the user; it stands only as `capture: "reconstructed"` with `by: "user"` and the user's reason.
   - Sentences: for each one write `eav` as `entity | attribute | value` (several separated by `;`); open the cited URLs and write `corroboration` in one of three forms only — `confirmed: <the cited source that states the same value>`, `none found`, or `conflict: <source> says <value>`; add the EAV to `facts` (a conflict is a fact the writer verifies, see Facts); place the sentence in the row that owns the attribute. That row gets a `Passage:` step (Step 5).
   - Cited or not (U-69): for each sentence record `cited` — `yes` when the AI Overview showed a source link for it, `no` when it did not. An uncited sentence is an **open slot**: no source convinced Google, so the page that states it most clearly can win the link. It is placed in a row of this page or sent to its owner page (never Drop, GAP or REF), and the owner row's Passage step for its attribute starts with "Open slot" after the attribute name. The row's writer cell names it too (its Plan point says "open slot"), because the writer reads only that cell (U-60). Its value still follows U-48: when no cited or official source confirms it, the Passage step says VERIFY and the number is not stated.
   - Place and range (U-70, U-71): a fact about conditions at a place (temperature, rainfall, snowfall, weather, visibility, oxygen, wind) records `place` and the place's measure in `facts` — `altitude` where height changes the value (always for oxygen), or `place_measure` (city, area, floor, distance), or `altitude_na` with a reason — and its Passage steps name the place. A value written as a range is a verified fact with publish `with conditions`, and its conditions give the reason for the range (survey, month, group size); an unverified range stays `hold`.
   - Fan-out queries: three filters and a home, like every query.
   - Trace each sentence to its cited passage with `python $S/aio_audit.py aio.txt <project>/<page>-AIO-Audit.xlsx --json aio.json`. The user writes `aio.txt` from their own search: `QUERY:`, then `AIO:` with the AI Overview text, `CITED:` with every cited link as opened (keep any `#:~:text=` part — it is Google's own highlight of the cited passage) and optional `COMPETITORS:`. The script fetches each page once (a blocked page is saved by the user and passed with `--html URL=file.html`) and reports per sentence the closest cited passage, its heading, format and position, the shared phrases and numbers, Google's highlight, and "no cited passage found" (an open-slot candidate for U-69); per page the schema types, tables, lists, forms and what comes first in HTML order. Its matching is a word-based estimate (thresholds are skill thresholds); use it to fill `corroboration`, `cited` and `sources_confirming`, and still read the passages yourself. It never queries Google.
   - Cited passage by script (U-108): with the `S1:` / `CITED:` form, `aio_audit.py` matches each sentence only against its own cited pages and writes per sentence `match_type` (copy / close / paraphrase / abstract), `source_format` (paragraph / list item / table cell), `source_position` (top / middle / bottom third), the heading (question or not) and `numbers_not_in_source`; readers' comment sections are not read as the page. Copy these onto the ledger items with `python $S/ledger.py aio-import ledger.json --name "<AI Overview source>" aio.json` (K142). Put the audit's `pattern` in the brief as `aio_pattern` and add `passage_style`: one line saying how this page's Passage steps follow it (for example "paragraph sentence first, list after; each AI Overview attribute answered in the first third; label then a full sentence where a section lists several attributes"). Read the counts next to the cited pages' own word share per format before calling it a preference.
   - Drift (U-109): every AI Overview item records `drift` — `none`, or what Google changed against its cited passage: two sources' ranges joined, the top of a range taken, a number changed, a claim widened ("studies show"), or a statement no cited page makes. An item with `numbers_not_in_source` cannot say `none` (K143). The fact register takes the value from the cited passage, a primary body or the site's data, never from the AI Overview text; a fact's `source` never names the AI Overview itself (K143).
   - Cited passage as the bar (U-115): the Passage step of each AI Overview fact answers one question only, and the writer is told to state the attribute at least as completely as the passage Google cited (value, condition, source), in the page's own words.
   - Corroboration strength (U-80): for each sentence also record `sources_confirming` (how many cited sources state the same value) and `official` (yes / no — whether one of them is an official or primary body). A value confirmed only by one non-official source is checked against an official source before its fact is published `state`.
   - Query variants (U-79): give each query of the page's main query a `variant` field on its ledger item: equivalent, follow-up, generalization, canonicalization, translation, entailment, specification or clarification (the eight variant types of Google's query-variant patent). A type with no query in the data is written "none in data" in the gate block for the user; never invent one. Every follow-up and specification query must end in a row or on its owner page.
   - Cited URLs: fetched and used for the corroboration above.

   In each of these steps every item gets a provisional home now (`OWN`, `OTHER:<url>`, `GAP`, or `Drop` with a reason) and its final one in Step 7.
   Expert layer (U-138): label every fan-out query by its source — `fan-out (<engine>, <date>)` when an engine ran it, `synthetic (<tool>, <date>)` when an LLM made it, never volume and never a row on its own (U-161); give the main query its `grounding` label, likely or memory (U-159).
9. **Query filtration (L15, L16-01, L55, U-13) — all three filters, never two.** Every query and every attribute in the ledger gets **Prominence**, **Popularity** and **Relevance**, each yes/no with one line of evidence (definitions in SKILL.md). For a large clustered source (Keyword Segregator) set the filters on the cluster in the source's `groups` and let the queries inherit them; say that the filter was set per cluster. All three yes = primary. Not relevant to the Source Context = never placed in a row. Choose niche-appropriate words and grouper terms.
10. **Ownership (U-01):** mark each candidate attribute/question OWN (full answer here), TOUCH (partial answer + link to the owner), OTHER PAGE (leave out, list under topics not covered) or DROP (with reason). Use `ownership.json`.
11. **Business priority (L5, L17, L83):** rank attributes by how directly they serve revenue; note attributes to repeat.
12. **Semantic distance map (L15):** label each heading and link target with its knowledge domain; reach distant domains only through an intermediate domain.
13. **Question generation (L20, L51, L54, L75):** generate by variants, settings, problems, sub-parts, demographics, siblings and unit shifts. Canonicalize each question (short, unambiguous), and keep the represented variations for embedding. Do not copy PAA verbatim (L50).
   Also list the main query's explicit and implicit slots (time frame, audience, level, budget, goal, place, format), each to a row, a table column, a fact, its owner page or Drop with a reason (U-139); the follow-up questions a person asks after an AI answer, each to a row or its owner page (U-153); and each query's persona, need state and job (U-152).
14. **Contextual layers (L27), mandatory for every main-content H2:** Knowledge Domain → Contextual Domain → Contextual Layer. A layer with demand and depth becomes a paired H3; otherwise it becomes a preceding question inside the section, written as a step starting "Contextual layer:".
15. **Implicit vs explicit (L24), mandatory for every heading:** implicit → consensus answer (mostly H2); explicit → exact figure first (mostly H3/SC).
16. **Attribute typing and order (L19-01, U-14, L36, L47):** type every attribute **Root** (every entity of this class has it), **Rare** (some have it) or **Unique** (only this entity has it) — from the entity class, never from how many competitors mention it. The user's own data (completion rates, incidents) is non-commodity information, not a "Unique attribute". Order: Unique → Root → Rare after the implicit macro answer; inside a list, popular first, rare last; related items adjacent, with bridge items between clusters.
17. **Gap check:** an attribute or perspective found in only 1–2 competitors but relevant to the Source Context gets its own heading, never a bullet. Ownership and the three filters come first: this applies only to what this page owns and what passed the filters; a gap that belongs to another page goes to that page (`OTHER:<url>`), and one with no owner page is a map gap (`GAP`).
18. **Macro vs micro and the border (L9, L22, L43):** main content = 70–80% of the page; choose the Contextual Border question.
19. **Derived / YMYL (L29):** note safety, health or money attributes that need emphasis and stronger evidence.
   On a YMYL, money or comparison page also plan the scope sentence for every piece of advice (U-141) and the limits row — counterarguments, edge cases, 'when this does not apply', from owner-confirmed limits (U-142).
20. **Facts (L25, L65, L74):** list every fact the page will state as E-A-V. Compare with `project_facts.json`; where values differ, or competitors disagree, tell the writer to verify with the official source and add "Last checked". Every fact carries `status`: `verified` (a named source states this value), `conflict` (sources disagree) or `unverified` (no source found yet). A statement from a GPT, a competitor or the AI Overview starts as `unverified` and is not a verified value until a source confirms it; the writer is told to verify, never handed a conflict or an unverified figure as a definitive answer. Every fact has entity, attribute, value and status; a `verified` fact also names its `source` and `last_checked` (F01).
   **Verified is not publishable (U-48, K119).** `status` says whether a source agrees; `publish` says whether and how the article may state the value. Every fact carries `publish`:
   - `state`: the value is true without any qualifier and may be stated as it is.
   - `with conditions`: the value is true only in a scope. Write that scope in `conditions` (place, months, year, sample, definition, e.g. "next-day delivery, October–November 2025, one courier's schedule"). The writer states the value only together with these conditions.
   - `hold`: the value is not stated as a value. Its steps say `VERIFY:` or `DATA NEEDED:`. A fact whose status is `conflict` or `unverified` is always `hold`. Use `hold` also for a verified value that would be misleading in print: a percentage without its year and sample, a promise the company does not make in writing (insurance cover, refunds), a ranking with no basis.
   When a value needs a qualifier to stay true (a deposit that is non-refundable, a crowd level that is low only in comparison), the qualifier goes into `conditions`, not into a second step.
   Key brand facts are written in both directions on their owner page and the Entity Home (U-147); every credential, licence or partnership claim names the relationship, the field and the start year in one sentence with its evidence (U-151); a changed fact is changed everywhere at once (U-183).
21. **Quality nodes (L34, L45):** build three query columns (ranker, authority benchmark, phrase taxonomy) and cover all three.
22. **UPDATE mode:** fetch the live page and record every heading as `existing_sections`. Give each an action — Keep / Rewrite (with `new_row`), Cut / Move (with `target`: a row number or the owner URL), Add. A section that covers another page's owned attribute in detail becomes Cut (partial answer + link). Keep every query that earns clicks or impressions in the new structure. Audit the old text with L66–L69: changed headings, weak first sentences after headings, absolute claims without conditions, missing evidence. Keep the URL unless its parent folder is wrong (L7), then 301.
   UPDATE briefs also check every outbound link (dead, soft 404, redirected to another topic, stale; U-182), compare the URL's whole Search Console query set before and after the edit (blast radius, U-180), keep a recurring or seasonal page on its URL and change the main content, never only the dates (U-154), and mark a change meant as a test with its hypothesis and control (U-190).

## Step 4 — Build the heading vector

- **Page thesis first (U-51).** Before any heading, write `page.thesis`: one sentence stating the argument the page makes, built from the implicit macro answer and the business priority (for example "the cost is set by the season and the group size, not by the route"). It is a statement a reader can disagree with, not a topic label. Every heading below either supports it, qualifies it, or applies it to a condition; a heading that does none of these is a candidate for another page.
- **Query type to page type (U-226, K248).** Before the headings, record `page_type_fit`: at least 3 query types of the network (informational, commercial, comparison, local, navigational …), each `{"query_type", "example": "<a query of that type>", "page_type": "<guide, product or service page, comparison, location page, home …>", "home": "this page | <other page url> | not served"}`. The main query's type has home `this page`; a type this page should not serve goes to its page, never into a row here.
- **Same-question merge before adding a row (U-52).** Before an item from the ledger becomes a new heading, test it against the headings that already exist: does an existing row already answer the same reader question, with the same evidence, giving the reader the same decision? If yes, the item becomes a step of that row (a preceding question, a condition, a sub-point), never a new heading. Typical pairs to test on any topic: "who finds X hardest / who is X for / can a beginner do X / is X right for you"; "X vs Y" and "is X better than Y"; "best time" and "worst time" when both are answered by the same periods. Two headings that survive this test must have different Section jobs; K122w warns when they share most of their words.
- **H1:** Central Entity + macro context; a summary of all H2s (L19). Use a numeric value for list pages (L35, L36), conditional synonyms (L46) or colon encapsulation (L57) where they fit. The intro's first sentence carries the CSI predicate (L4, L17).
- **Order:** the first H2 answers the implicit macro question. Then business priority, Unique → Root → Rare, semantic-distance order (each H2 in the same or an adjacent knowledge domain; insert the intermediate domain first) (L15, L22).
- **Hierarchy (L18, L38, L49, L54):** direct questions in canonical form; H2 + H3 pairs per contextual domain; grouper "How" → specific "What" → Boolean at the lowest levels; broad H3 → specific H4. Explicit secondary questions sit low (H3/H4) with short answers.
- **Incremental lists (L36, L38, L42, L58):** all items at the same level; the H1 count equals the number of items (set `list_item: true` on each item row); noun-first headings for plural "what" lists; a definitional question before the list (L45, L46).
- **Link placement — the brief does not decide links, the map does (U-17).** With a map: take this page's entries from `links.json` and place exactly those — same target URL, same anchor word for word, same position (`MC-H2` → a main-content H2 row, `MC-H3` → a main-content H3/H4 row, `SC` → a supplementary row). A link with position `WAIT` is not placed; list it in the Reference sheet under `WAITING LINKS`. If a link seems missing or wrong, or a lecture rule about position cannot be met with the map's links, do not fix it in the brief: list the conflict, propose the map change, wait for the user's yes, update the map and its `links.json`, then place the links again and re-run the validator. Without a map: only the links the user gives.
- **Lecture rules behind the positions (L23, L38, L59, L62-07):** links are few and spaced at least one H2 apart; at most 5 linked main-content H2s (skill threshold built on L23-02 — the lectures give no number; say so when you mention it); the strongest link sits in the first H2 (when the map holds no main-content link for this page yet because every target is unpublished, the rule is not waived: the link stays under `WAITING LINKS` and is placed when the map moves it out of WAIT); no main-content link to an unpublished page; a second link to the same target passes no extra PageRank; a link to a distant knowledge domain goes under the intermediate section (L15); the heading wording carries the target's context (L18).
- **Section order and heading form (U-25) — package pages only.** When `page.page_type` is `Commercial`: Commercial → Transactional → Informational, then the FAQs block inside the supplementary content. Every H2 row carries `"section"` with one of those three values (the Segregator's intent labels and the SERP Analysis intents tell you which). Commercial and transactional headings are statements (predicate + noun, L35-03); question headings (L18-01) are used in the informational section and under FAQs. Both are lecture rules; this line only says where each applies on a package page. **On an article (`Informational`) this order is not applied**: use the Order and Hierarchy bullets above.
- **Contextual Border:** one H2 that moves from macro to micro context (a bridge that forces scientific evidence, an attribute-manipulation question, or the last step of a task) (L43, L47, L64, L85).
- **Outro (L67-04):** the last row closes the page and connects to the broader hub; mark it `"outro": true`.
- **Supplementary levels (L37-02).** The Contextual Border is an H2; every supplementary topic after it is an H3, H4 or H5 — never an H2.
- **FAQs (U-24).** Koray's lectures do not mention an FAQ block; this is the user's methodology and it stays inside L37-02. Package page: the supplementary content ends with one H3 named `FAQs`, and every question is its own H4 under it; only the outro may follow. Article: no FAQ block — the questions a competitor puts in an FAQ become separate SC H3 rows. On both page types a competitor's FAQ question goes through the three filters and ownership first like any other query: one that this page's main content must answer becomes a main-content row, one that another page owns goes to that page.
- **Supplementary and FAQs H3s — question forms come from the lecture rules, nothing stricter:** definitional, grouping, comparative and boolean questions are all allowed, booleans lower (L19-02); order is grouper "How" → specific "What" → Boolean at the lowest levels (L38-02); SC carries boolean timing/condition questions, phrase-taxonomy shifts and antonyms at the very bottom (L37-04); explicit secondary questions are short (L49-01). Each gives 2–3 key points and links to the owner page when the map holds that link for this page; if the map has no such link, the row carries no link and the missing link is raised as a map change (see Link placement). Antonym/edge extremes and comparison bridges go here (L38, L56). Low-demand topics go last; the outer-most topic is the final heading (L47, L85).
- **Cross-links:** note that each linked page should carry an SC H3 linking back where it helps, but reciprocal links are not mandatory — route equity toward the Root (L9, L80).
- **Same-class template (L26):** keep sibling pages' H2 positions; add 10–20% entity-specific unique/rare attributes.
- **Expert-layer checks on the vector (U-138, inside the lecture rules above):** each sub-query placed in a row records the format a router expects and the row's component offers it (U-140); a row's related-term list longer than the top three competitors' combined is flagged (U-158); a sibling page keeps the class's title/H1 pattern, facts-box fields and units (U-157); the Entity Home page follows its template (U-164); brand pages and the meta description carry the snippet layer (U-146).

## Step 5 — Write the rows

Each row has two layers (U-59, U-60):

- `steps` — the full specification of the section: every label, term, Passage, boundary and trace the checks need. It goes to the **Row Data** sheet and is read by the validator and the editor.
- `writer` — the short cell the writer reads, printed in the Article Methodology column (5.13). It carries every decision of the steps in plain language and nothing generic.

Write the steps as before; then write the writer cell from them. The steps are constraints on that section; they are not a list of sentences to append one after another (U-36). This step only governs how the decisions already made (heading vector, ledger placements, ownership, facts) are turned into writer instructions. It changes no lecture rule.

Many writers receive one row at a time: the Writer Rules sheet pasted once at the start of the chat, then the heading and its Article Methodology cell, with no other sheet and no earlier section in view. A cell that leans on the Row Data sheet or on "the writer has read the rest" produces a section that re-introduces the topic, repeats the page's main answer and reuses the same company fact. So every cell must work on its own together with the Writer Rules (U-34).

Expert layer in the rows (U-138; every one sits under the lecture rules of this step): the main answer and key facts within the first ~150-500 words and one decisive sentence per main-content H2 (U-145); trade-off sentences in comparison rows and condition-led answers for persona rows (U-143); a six-lens read of every Passage row before the gate (U-148); key facts visible on load, collapsed blocks for secondary detail only (U-149); a brand-owned comparison says the brand wrote it (U-150); long pages get section ids, an anchor table of contents and data-only tables (U-171); a planned video gets the 30-second answer, chapters and transcript (U-173); the Entity Home's schema follows U-165 and brand images U-170; dates on the page, in schema and in the sitemap agree (U-186). The writer applies the passage checks (U-144) in the draft.

**Expert block — what the brief records so the expert checks can decide (K188–K229w, `expert_checks.py`).** A check proves the record is there and holds together; the rule stays on the review list for the reading (PARTIAL_AUTO).
- `page.brand` and `page.differentiator` (owner-confirmed): the meta description names both within ~165 characters, the title puts the query terms before the differentiator (K194, U-146).
- `expert.slots`: `[{slot, kind: explicit|implicit, type, to}]` — every main-keyword word in an explicit slot, all seven implicit types (time frame, audience, level, budget, goal, place, format); `to` = `row N`, `fact <id>`, `owner: /url/`, `link: /url/` or `Drop: <reason>` (K188, U-139).
- `expert.query_profile` `{persona: [...], need_state: research|compare|decide|use, job}` (K200, U-152); `expert.followups` `[{question, to}]` (K201, U-153); `expert.grounding` `{label: likely|memory, note: "judgment: …", corroboration}` — `corroboration` only for memory (K206, U-159).
- Each row with placed queries: `query_format` `{format: paragraph|list|table|video|tool|download, offered: "yes" | "no — <reason>"}`; a row holding a cost, compare or plan query gives dated values in its steps (K189, U-140).
- Step labels in the rows: `Scope:` on every advice row (How to / Should / Best way / Tips), with `as of <Month YYYY>` on YMYL (K190, U-141); `Limits:` once on a money, comparison or YMYL page, from owner-confirmed limits (K191, U-142); `Trade-off:` ('X suits A, Y suits B, because …') beside a comparison table and `Condition: If …` on a row with `persona` (K192, U-143); `Decisive sentence:` with a fact or number on every MC H2, and `main_answer: true` on the main answer row, which starts within ~500 planned words (K193, U-145); `Disclosure:` naming the brand as author and one of the options on a comparison or 'best' page (K198, U-150); `Video:` with the 30-second answer, chapters and transcript (K211, U-173).
- `expert.lens_read` `{"<row>": {alignment, substance, architecture, style, framing, proof}}` for every Passage row; proof names a source, fact, our data or a date (K196, U-148). `collapsed: true` on a row shown in tabs or an accordion — never the main answer or the facts box, under 30% of the words (K197, U-149).
- The brand's own credential facts and claims carry a start year and an evidence number or link (K199, U-151). `section_terms` stay within `competitor_terms` (or 10) per row; no alt text repeats the keyword (K204w, K205, U-158). A page of 1,500+ planned words sets `page.toc`; every table has `caption` and `columns` (K210, U-171).
- `page.entity_home: true` → `expert.brand_facts` `[{forward, reverse}]` (K195, U-147) and `expert.entity_home` `{triple, summary (20–50 words), profiles, images: {logo}, schema: {@type, url, @id, sameAs, alternateName}}` (K208, K209, U-164, U-165, U-170). `page.entity_class` → `expert.sibling` `{url, h1_pattern, facts_fields}` (K203, U-157).
- `why_rank` rows carry `engines` `{<engine>: {retrieved, cited}}` when AI engine results are in the ledger; with 2+ competitors, `why_rank_pairs` `[{above, below, because, evidence}]` (K212, K213, U-176, U-177). Fan-out sources are named `fan-out (<engine>, <YYYY-MM-DD>)` or `synthetic (<tool>, <YYYY-MM-DD>)`; no row rests on synthetic queries alone (K207, U-161). AI answers with citations are named `AI answer (<engine>, <YYYY-MM-DD>)`. A money, YMYL, Root or UPDATE brief holds ChatGPT, Perplexity and Gemini answers, or gives `expert.ai_answers_reason` (15+ characters) saying why not (K222w warning, U-197).
- UPDATE mode: `expert.update` `{url_kept: true | url_change_reason, blast_radius: {before, compare_on}, opportunity: {brand_excluded: true, zones, projection: "a-b"}, outbound_links: [{url, status, action: keep|replace|remove}]}` and at least one Rewrite/Add/Cut/Move row (K202, K214–K216); `expert.dates` `{visible_published, schema_published, visible_modified, schema_modified, sitemap_lastmod}` agree (K217, U-186).
- **Citation plan (2026-10-29, K223–K229w):**
  - `Short answer:` in the H1 row or the main answer row. It is the page's first sentence: up to 40 words, the main query's words, and the number when the query asks one (K227, U-203).
  - `Table lead:` on every table row: one sentence with the table's key numbers (K228w).
  - On a row whose heading is a requirement, rule, permit, licence, visa, certificate, vaccination or entry condition (K224, U-199):
    - `Official:` naming the body that sets it, with the date read;
    - `First-hand:` with what our own work shows that the body does not say, or `First-hand: none — <reason>`.
  - `expert.withheld` `[{row, value, from, action: replace|ask owner|drop, fact | question | reason}]` for every row holding a VERIFY tag or "Do not state" (K223, U-198).
  - `expert.patterns` `{"P01": "row 2", "P03": "expert.retrieval", "P02": "n/a — <reason>"}`: every **confirmed**, fresh pattern of `references/engine-patterns.md` (K225, U-201, U-140). Observed and engine-specific patterns are suggestions; apply them where they fit.
  - `expert.retrieval` (item 7c, K226, U-202).
  - `expert.citation_audit` `{file, missing}` (item 7b, K230, U-207): the citation_audit.py JSON with all four engines, or a reason for each one that is missing.
  - `style_anchors` `[{text (25+ words), source, why}]`: 2–3 passages that show the voice the writer should hit. Our own best passage, or a competitor's for its shape only, never to copy (K229w, U-204).
- When planned: `expert.fact_changes` `[{fact, old, new, places (2+), publish_by, alternate_name}]` (K218, U-183); `expert.test` `{change, hypothesis, control, settle_days, status: untested|likely|proven, trials, agreement}` (K219, U-190); `expert.ai_visibility` `[{metric, engine, mode, location, date, prompt, runs, range: "±N points"}]` or `runs: "one sample"` (K220, U-194). K221w warns when the main keyword's nearest page by TF-IDF over the map's ownership is another page (U-175; the map decides).

### 5.1 The five columns

| Column | What goes in it |
|---|---|
| Contextual Vector | The exact heading text, in page order |
| Headings Level | H1, H2, H3, H4, H5, or "H2 (Contextual Border)" |
| Article Methodology | The row's short writer cell (5.13), generated from the row's `writer` field; the full `steps` go to Row Data |
| Visual Semantics | One visual component for the row (facts box, table, list, image, chart) or `None: <reason>`, sits next to Article Methodology, generated from the row's `visual` field (5.14, U-63 to U-66) |
| Contextual Connection | Only `Anchor: "anchor text" → /url/`, or empty. Target not written yet → `"unwritten": true` (red, L14); live target → `"unwritten": false` — every linked row states it |

The builder prints the `writer` cell into Article Methodology and the numbered `steps` into Row Data. For the steps:

- Put everything the writer needs for the section inside `steps`. Keep filling the row fields as before (`word_limit`, `do_not_cover`, `section_terms`, `non_commodity`, `contextual_layer`) and mirror them into the steps with the same values. K115 fails a row whose steps lack its word limit, a `do_not_cover` item, a section term or the non-commodity step.
- Write the steps in English even when the conversation is in Hinglish.
- Steps are instructions. Do not ask the writer to print step labels, rule IDs, `DATA NEEDED`, `VERIFY` or any planning word in the article.
- No linking instructions and no URLs in the steps; links live only in Contextual Connection (the anchor sentence goes in the row's `annotation` field for the Link Plan sheet). K31 reads every step, including "do not" lines: a URL, `→ /`, `href`, "link to", "link it", "link this" or "add a link" fails the row. Name a section by its heading text and another page by its title.

### 5.2 Decide where each claim is explained, before writing any steps (U-35)

Page ownership (U-01) says which page owns an attribute. It does not say which section of this page explains a claim, and that gap is what puts "October and April are the busiest months" into ten sections. So read the vector, the ledger and the fact register and decide for every row:

1. The one reader question this row answers.
2. The claims explained in full in this row.
3. The earlier claims the writer may take as already explained.
4. The later claims, or claims owned by another page, that this row must not explain in full.
5. Any short reminder the reader needs to follow this answer.
6. The next concept in the vector.

A claim has one section that explains it in full. Elsewhere it may appear as a short answer, a table entry, a required Passage, a comparison or a one-clause reminder, each with a reason. The target is the duplicated explanation, not the repeated word: do not ban a required summary, an entity name or a contextual term because it appeared earlier (L15-04 and L48-04 both hold).

**The page's main answer has one home (U-49).** The answer to the H1's question (for a best-time page: which seasons, their months and the shared reason) is stated in full in one row, normally the first H2. The intro may give it in one sentence. Every later row takes it as known: its first sentence answers its own heading's condition and does not restate the main answer or its reason, and its bridge does not either. A reason repeated in eight rows ("stable weather and clear views") is the failure this prevents.

The same goes for the user's own data. One first-hand fact (a cancellation rate, the months customers book most) has one home row where it is stated in full; give it to another row only when that row's answer needs it, and say so in that row's steps.

**Every claim has one home (U-50).** The two rules above cover the main answer and first-hand data. The same holds for every claim the page explains: a fact, a number, a quoted source line, a reasoning claim ("a higher price does not buy a faster delivery") or a trade-off ("the cheapest month is also the busiest"). Write them into the brief's `claims` list before writing any steps:

```json
"claims": [
  {"claim": "A higher price does not buy a faster delivery.", "home_row": 6, "markers": ["does not buy a faster"],
   "uses": [{"row": 14, "use": "reminder", "reason": "the premium-plan buyer is this row's own case"}]}
]
```

- `home_row`: the one row whose steps explain the claim in full: its value, its evidence, its source, its reasoning.
- `markers`: the distinctive values and phrases that identify the claim (a number with its unit, a quoted source line, a short key phrase). Every fact value in `facts` is checked the same way automatically.
- `uses`: every other row that needs the claim, each with `use` = `reminder` (one clause, so the reader can follow this row), `table` (a cell in a comparison or summary table), `passage` (a required AI Overview passage), `comparison` (this row compares against it) or `summary` (the intro or a parent's summary list), and a `reason`.
- Only the home row and the declared uses may carry the claim's markers in their positive steps (K122). In a row with a declared use, the step says how short it is: `Answer plan: name the busiest period in one clause as the contrast; its reasons are under <heading>.`
- A source quote is a marker. When one source line supports several sections (a duration, a regulation, a measured value), it is quoted in its home row only; the other rows state the consequence for their own question, without the quote.

This is the decision that prevents repetition. A value that is not in a row's steps is not written into that row's section; a value that is in five rows' steps is written five times, whatever the boundary steps say.

`owner` keeps meaning the owner page. Name a section by its exact heading inside the steps; never put a heading in `owner`.

If two rows have the same question, the same evidence and the same outcome for the reader, that is an outline overlap. Do not invent a difference and do not silently drop an approved heading: raise it and settle it through the heading, ledger and approval steps.

Several ledger items often state one claim in different words (an AI Overview sentence, a triple, a competitor angle). Every item stays accounted for in the ledger, but the writer gets one instruction for the claim, not one per source. Items whose conditions differ (early October, late October) are different claims and stay separate.

### 5.3 The order of the steps in a section row

For every H2, H3, H4 and H5 row, including the Contextual Border and the outro:

1. **`Question type: IMPLICIT — …` or `Question type: EXPLICIT — …`** is always `steps[0]` (L24, K21). Follow it with the variables the reader has not said, or the stated condition, and the answer task. An explicit question gets a precise answer to its condition; it does not get an invented number when the answer is not numeric.
2. **`Section job:`** the one question, what the reader newly knows or can decide after this section, and what this section adds to the page thesis (supports it, qualifies it, or applies it to a condition) (U-51).
3. **`Already covered above:`** the earlier heading by name and only the claims the writer must not explain again. This is a boundary, not a request for an opening recap. The first section uses `none — opening section`.
4. **`Do not repeat:`** the earlier explanations that must not be reproduced, plus any short reminder that is allowed and why.
5. **`Do not pre-answer:`** the later explanations, or those owned by another page, that are reserved for their section. Allow only the context this answer needs.
6. **`Format and size:`** (5.4)
7. **`Answer plan:`** (5.4), then the first-sentence step (5.5), `Required wording:` and the contextual layer (5.6), `Evidence and units:` (5.7), one `Passage:` step holding every AI answer line placed in the row, one part per line split by ` || ` (5.8), `Non-commodity:` (5.7), the TOUCH or `Do not cover:` step (5.9) and `Sibling variation:` (5.10), each only where it applies.
8. **`Contextual bridge:`** is always the last step (5.11, K114): it names the fact the section ends on, never a link sentence to copy (U-93).

**One `Boundaries:` step is enough (U-49).** Steps 3 to 5 may be folded into one `Boundaries:` step on any row: `Boundaries: do not explain <claim> again (<heading>); <later claim> belongs to <heading>.` Name the heading; do not re-describe what it says. Listing earlier claims in detail primes the writer to mention them again.

Steps 2 to 5 are checked by K113. Write `none — reason` where a boundary has nothing in it; never make up earlier coverage to fill a label. These entries describe the approved plan, not a finished draft: the earlier section may not be written yet, so name what it is planned to explain. Keep the entries short and specific; do not paste the outline or a growing recap into every row.

**Short rows.** An H4 or H5 row with a small word limit (a month answer, a question under FAQs) may fold steps 2 to 5 into one step: `Boundaries: answers only <question>; main explanation is under <heading>; do not repeat <claim>; do not pre-answer <claim>.` The instruction should stay shorter than the section it describes.

**The FAQs H3** on a package page is a container with no text of its own: it carries `Question type:` (K21) and one line saying so, and needs no boundary entries and no bridge.

A step is not a sentence (U-36). When the direct answer, a semantic triple, the evidence instruction and a Passage step all describe the same verified fact, tell the writer that one sentence satisfying all of them is the goal, and that restating the fact to "tick" each step is an error.

### 5.4 Format, size and answer plan

`Format and size:` states:

- the format: FS answer under 40 words / PAA answer in one certain sentence / table / list / paragraph (L13, L43, L44, L60);
- the word limit as a number equal to `word_limit` (L21-02). It is a ceiling, not a quota to fill;
- for a table: the number of columns and their names, what the sentence before and after it does, and the section image (L14-02); for a list: that a complete sentence introduces it (L43-03);
- supplementary rows ask for paragraphs, never a table (L43-05, K97);
- an H2 with H3 children: its own answer, ending on its own last fact. A short list of the children belongs only to an H2 that asks for a set ('What are the risks…?') and answers with it (L60-02 as approved 2026-12-03: Koray's water articles have no list in 69 of 73 such H2s; K181 refuses a 'summary list' that only previews the H3s, and draft_check D18 refuses a colon lead with a list that names them). Say whether the word limit covers the parent text only.

Do not prescribe a three- or four-sentence pattern for every row. Where an exact number of sentences is given, every instruction in the row must fit inside that number: give each sentence its role, and check that no step needs a sentence that was not counted.

`Answer plan:` gives the logical order of the information, using the lecture order that fits the question type:

- implicit questions: total → per unit → details → variations, numbers and time units bold, "approximately" (L21, L24-02). Do not force totals or per-unit values onto a question that is not about a quantity;
- attribute order and the exact terms in quotes (L21-01, L21-04);
- preceding questions and represented variations answered inside the text, 1–2 lines each (L21-06, L75); minor topics stay at 1–2 lines (context protection);
- the row's own variable-filling template (L24-03). Write it for this row; one surface sentence copied across rows is what makes sections read alike.

**Depth after a summary (U-54).** When a row gives a table, a list or a summary (a factor table, a period-by-period table, a preference table, an H2's summary list of its children), every row below it that develops one of its entries starts from what the summary cell does not say: the reason, the condition, the data, the first-hand observation. The summary value itself appears there at most as a one-clause verdict. Write it in the answer plan: `Answer plan: the table already gives "High"; start from why this factor sets the rating …`. A table row repeated as the first sentence, then repeated again as a bullet list below the table, is the failure this prevents.

### 5.5 The first sentence

State the first sentence's answer, entity, predicate, condition and reason or effect. First resolve which opening rule fits this row's answer type, then give the writer that one:

- a definition: the "X is/are …" construction, main noun on the left (L51-02, L76-03);
- a Boolean heading (Is…, Can…, Do…, Should…): open with `Yes,` or `No,`, or with the suggestion followed by its `if` condition (L79-05, K87);
- a quantity: the numeric answer with the consensus organisation when a source supports it (L74-02);
- otherwise: entity + reason + effect (L48-01).

In every case the sentence is definitive, repeats the heading's entity and verb and mirrors the query's words and pronouns (L43-02, L69-04, L72-01, L79-01). It answers this heading's own condition. Outside the main answer's home row it does not open with the page's main answer ("The best time for … is spring and autumn") even when the heading repeats the page's key phrase.

"No modality" is a rule for the first sentence only. Modality by certainty (present tense for consensus, can/may for research, should + you for advice, L71-01) is a separate instruction for the sentences that follow: write the two as two steps, never under one "First sentence:" label. A condition or a stated limit keeps a definitive opening true; do not turn an uncertain claim into an absolute one to lose a modal verb (L69-02, L80-02).

The first sentence carries the heading's entity and verb once (L69-04). The sentences after it add a new attribute, condition or consequence; they do not say the first sentence's answer again in other words ("Yes, X is good if Y. X pairs A with B" restates the answer when A and B were already the condition). On a short answer, tell the writer in the answer plan what the second sentence adds.

Do not stack every opening formula on every row. Record in `rule_review` which rule applied and why another did not. If two applicable rules cannot both be met in one row, report the conflict; do not waive either silently.

### 5.6 Exact wording, contextual layer, continuity

`Required wording:` lists the position-locked terms and exact sequences for this row (U-28, K110), each with the context or relationship it belongs in, not a bare insertion quota.

- N-grams, quoted sequences and query vocabulary keep their ledger placement, word for word.
- Text in double quotes is text the writer prints. Never put an instruction inside a quote, and do not quote a whole sentence unless it really is fixed.
- Add no mandatory phrase that is in neither the approved inputs nor a rule.
- At most four required terms per row (K121w), each with the sentence or element it belongs in. Near-duplicate variants of one phrase ("project management software pricing", "PM software price", "pricing of project management tools") do not go into one short section: keep the one the section needs and place the others in rows where they fit, or drop them with a reason.
- Never ask for a list of query verbs ("visit, go, hike, do"; "buy, get, use") or a raw query fragment ("best time trek", "price app cheap"). A query is answered by the heading and the text; its exact sequence is printed only when it is a phrase a reader would write. An n-gram that is not natural English is dropped with that reason (U-28 allows it); never hide it in an alt text to tick it (K121).
- A term is not "placed" by naming it inside a prohibition.
- Local terms stay in their section; page-wide terms float (L50-01).

On every MC H2 mirror the contextual layer (KD → CD → CL) in the steps and say whether it is developed by a child heading or by a short preceding question inside this section.

Tell the writer how consecutive ideas connect: cause, qualification, comparison, consequence or decision. Consecutive sentences share an anchor segment (L67-01); an attribute sits next to its function (L66-05); density beats repeating a term (L48-04); the tone stays declarative and objective (L49-02). No term enters a section only because it is in the keyword data.

### 5.7 Evidence, units and the non-commodity slot

`Evidence and units:` gives the sources that may be used in this row by name, each fact's status, dates, places, units and conversions.

- *Claim method (U-219, K242).* A first-party rate, share, percentage or "X of Y" fact records `denominator` (what was counted), `period` (from when to when) and `definition` (what counts as a yes) in its fact entry. Without them the claim is written as a plain count or left out.
- *YMYL wording gate (U-222, K245).* When `page.ymyl` is true (health, safety, legal or money decisions), every row whose steps give such guidance has a `ymyl_review` entry `{"row": n, "statement": "…", "source": "<the primary source>", "reviewer": "<who checked>", "decision": "kept | reworded | removed | sent to an expert"}`. Guidance is never stronger than its source.

- Units and conversions, primary unit first; precise figures; dates (L21-03, L71-02, L71-03, L78).
- Named organisation or expert woven into the sentence, declaration first and citation second; limits stated honestly (L70, L72-01, L75, L80).
- Keep a value's scope: a national figure is not a trail measurement, an estimate is not a measured statistic, a company observation is not a universal fact.
- **An `Internal check:` step is never written and answers nothing.** It does not place an n-gram or term (K110) and an item's `answer` may not name it (K116); the item needs a step that tells the writer what to say.
- **A competitor is a check, never evidence (U-46, K118).** The corroboration of an AI Overview value (Step 3.8) and the status of a fact are our own verification. They do not tell the writer whom to cite. Naming a competing operator after a claim ("…, according to <competitor>") hands that competitor the authority for the topic, on our own page. So: a competitor's brand or domain appears in the steps only in a step that starts `Internal check:` (for example `Internal check: value confirmed by <competitor domain>, opened <date>. Do not name it in the article.`). The sources the writer may name, in this order: the site's own data and named staff (guide, reviewer, dated group observation), then an official or primary body (tourism board, national park, meteorological office). If a value has only a competitor behind it, the writer states it without a source name, or the step marks `DATA NEEDED: <own or official source>`. List every competitor's brand name in the brief's `competitor_names` (`{"domain": "Brand Name"}`) so the check can see them.
- Every proper name, credential, number, date, price and rate in the steps comes from the fact register, the user's own data pool or the ledger. If it is in none of them, write `DATA NEEDED: <entity> <attribute>`; for a conflict or an unconfirmed value write `VERIFY: …`. Never write a plausible value in its place (U-40). "According to our experience" in front of a number does not verify it.

Every H2 and H3 keeps the `non_commodity` field and a visible step `Non-commodity: …` with the same assignment (U-03, K30, K115): which real data from the pool goes here, or `none — reason`. The slot is mandatory, never "rare". On TOUCH rows, one data point only. Give each data point to its home row (5.2), not to every row it could decorate.

**Fold it in (U-55).** The non-commodity step says which claim of this row the data point supports, and tells the writer to put it inside that sentence: `Non-commodity: one client project lost 2–3 days to a supplier delay — use it as the evidence in the sentence about delay risk.` Never a separate sentence whose only job is to show authority ("The company runs 50+ projects a year."), and never the same data point in another row. A data point is a claim: it is in `claims` with its home row.

### 5.8 AI Overview Passage steps (U-31, U-39)

Every AI Overview or AI answer fact placed in the row has its own part in the row's one `Passage:` step, and that part names the attribute (K111). Parts are split by ` || ` and each is checked alone, so a part's `VERIFY`, `Open slot` or `Conditions:` covers that part only: `Passage: [ChatGPT q1 4] altitude = 5,364 m. Open slot. VERIFY || [AIO 2] start point = Lukla. Confirmed value: Lukla.` (2026-11-03: one step per line made about 250 steps on one brief; one step per line is still accepted.)

Confirmed fact:

`Passage: <attribute>. Entity: <entity>. Confirmed value: <value, word for word>. State this entity, attribute and value in one self-contained sentence that still makes sense when lifted out of the page, declaration first and evidence second. Use the sentence the answer plan already has for this fact; do not add a second sentence that says it again.`

Confirmed fact with `publish: with conditions`:

`Passage: <attribute>. Entity: <entity>. Confirmed value: <value, word for word>. Conditions: <the fact's conditions, word for word>. State the value together with these conditions in the same self-contained sentence; never state the value without them.`

`none found` or `conflict:` fact, and any fact with `publish: hold`:

`Passage: <attribute>. Entity: <entity>. VERIFY: <the value or the competing values with their named sources>. Confirm the value and its scope before stating it; do not publish it as a definitive answer.`

One Passage step per fact; related facts are not merged and no step is dropped. One article sentence may satisfy the opening step, a triple, the evidence instruction and a Passage step when it fully meets each. One sentence may satisfy several Passage steps only when it states every entity, attribute and value, keeps each confirmed value word for word, keeps the conditions and attribution, and still reads on its own; otherwise use separate connected sentences. Never push unrelated facts into one sentence to meet a sentence count.

**Passage style from the cited passages (U-106, U-107, U-110, U-111, U-114, U-115).** The study of five real AI Overviews (27 cited pages, three matching methods) found the cited block was most often a paragraph and most often in the top third of the page. So the Passage step adds, where it applies:
- *Value in a sentence:* a value the row also gives in a list or table is stated in a paragraph sentence of the row (U-106; the list stays, L60-04).
- *Early:* each attribute of the main query's AI Overview is answered by one sentence in the first third of the page — the implicit macro answer or the first rows carry it; the full answer stays in its own row (U-107).
- *Own data with its name:* a first-party figure carries the company's name, the period and the count in one sentence (U-110).
- *Label then sentence:* in a section that lists several attributes, an answer may open with a short label ("Cost:", "Where to get it:") followed by a full sentence with the entity and the value (U-111).
- *Captions and transcripts:* an image that shows a fact has a caption stating it; a video has a transcript or a summary paragraph (U-114).
- *One question per passage:* a passage that answers two questions is split; ours is at least as complete as the cited passage, in our own words (U-115).

**Keep the passage in one paragraph (U-82).** Google's generative-summary design links each part of its answer to the source passage closest to it in meaning, and its thematic-search design summarises a passage (a paragraph) with its title and headings as context. So the Passage sentence and the sentence that supports it stay together in one paragraph, under a heading that names the same attribute; a table, an image or another attribute never sits between them. Put this in the row's Passage step when the row also carries a visual.

### 5.9 TOUCH rows and Do not cover (U-01, L44-01)

A row that only touches an attribute owned by another page carries:

`Partial answer only: max N words, from the [macro context] angle. Do NOT cover: A, B, C — they belong to [owner page title].`

Every row with a `do_not_cover` list repeats each item word for word in its steps: in the `Partial answer only:` step on a TOUCH row, in a `Do not cover:` step on any other row (K10 reads the field, K115 reads the steps). The owner page gets the full format.

### 5.10 Sibling rows: same structure, different sentences (U-37)

For rows of one class (the twelve month questions, the items of a list) add `Sibling variation:` to each.

They share an information structure: the X-variable template (L42) and the five dimensions — definition, severity, commonality, frequency, perception & mitigation — renamed to fit the topic (L49). They do not share a prose skeleton: predicates vary (L77-04) and every sentence is unique (L85-04).

For each sibling give: the decision or condition this one answers, the fact that sets it apart, its opening construction, its evidence or qualification, and how it ends. Boolean siblings keep `Yes,` / `No,` / suggestion + `if`; what follows the opening differs.

Write the sibling rows together and read their steps side by side before delivery. A verdict, a generic "it suits…" sentence and a generic "see the … page" sentence repeated twelve times is the failure to prevent. Do not invent differences the facts do not hold, and do not rotate synonyms to fake variety. A short supplementary answer stays short; it is not a small article because its subject belongs to a class. Sibling answers that follow each other directly need no bridge: write `Contextual bridge: none — sibling answer; the next one follows directly.` Only the last sibling of the group carries a real bridge to the next concept.

### 5.11 The last step: the ending fact that carries the next heading's word (L19-04, L56-01, L76-04, U-38, U-93)

`Contextual bridge:` is an instruction to the writer, never a sentence to copy. It names (1) the fact, quote, number or caption the section ends on, (2) the word or concept of the next heading that sits inside that fact, and (3) the link between them, in a few words. Example: `Contextual bridge: end on the shared squat toilets at Lobuche and Gorak Shep; "shared" leads into the tented-camp heading. No separate bridge sentence.`

- **Koray's way (L56 [01:04], L76 [07:01]).** The next heading's phrase appears inside the previous paragraph's own facts: "doctors like Dr. Brenda Davy acknowledge that overhydration can be just as dangerous as dehydration", then the heading "Are There Dangerous Effects Of Drinking Too Much Water?". Koray's 29 svalbardi.com water articles (2026-11-27) have 0 announcement sentences in 5,659, and only 1.8% of 515 sections end on a lone one-sentence paragraph that points at the next heading. A brief that asks for a closing link sentence on every section produced a draft with 22 of 28 sections ending that way (D18).
- The ending is the section's last useful fact. It is never an extra sentence added after a complete ending, and never a summary of the section ("Eight highlights give the key facts at a glance").
- It never announces the next heading, the order or number of sections, or a table or question block further down ("Winter is the last season." and "The extra comfort raises the last question" are announcements, not bridges).
- It does not answer the next section. Only the concept or condition needed for continuity appears.
- K114 refuses a step that walks to the next heading: "the next heading takes up …", "the H3 below answers …", "… is the next stop" (ISSUE-92, 2026-12-03: these cells came back as bridge sentences in the draft). Name only the last fact and, when it fits, the hint word inside it.
- A hint is not forced (L76-04 as approved 2026-12-03; K169 is a warning). When no fact of this section honestly carries a word of the next heading, write `Contextual bridge: end on <the last fact>; the heading order carries the link.` If the order itself has no honest link, flag a vector-order problem; do not invent one.
- **The next row does not say it again (U-53).** Whatever claim the ending fact makes is said. The next row's `Boundaries:` (or `Already covered above:`) names it as said by the previous heading, and its first sentence answers its own heading without restating it: an ending on "the safest period is also the busiest" means the next row, about crowds, opens on when crowds thin, not on that period being busy.
- Never a question, a teaser ("one open question: which one"), a metaphor or a slogan in this step: writers copy its wording into the article.
- The outro row connects to the broader hub instead of a next section (L22-02, L67-04).

### 5.12 The H1 row: an intro plan that fits

The H1 row carries the intro instructions. Keep every applicable rule:

- the most accurate definition of entity + predicate, "X is Y", summative, no premature hyponyms (L40-01, L40-03, L41-03);
- the CSI predicate (L04-02), placed as Step 4 says;
- the article-level summary in heading order (L60-01, L40-02, L48-02) — use the words `article-level summary` in the step (K85) — which does not pre-answer the sections (L64-02). It summarizes, it does not list: one sentence that groups the page into two to four decisions the reader can make (which month, what the off-seasons allow, how priorities change the choice). Never a list of every heading, and never "this page covers", "in this article" or "we will" (U-49);
- the terms of links placed low on the page, named once (L41-04, L48-03), inside the summary sentence where the topic fits it naturally; never as a separate sentence that only lists terms;
- early authority evidence (L67-06), from supplied names and credentials only;
- query variations clustered at the end of the intro (L67-02): one or two variations a reader really writes ("best time to visit <place>", "pricing for small teams"), inside a sentence that says something. Never a list of verbs or synonyms ("to visit, to go, to hike or to do");
- no link in the intro (L37-05).

Then make them fit. Give each sentence one role and assign every requirement to a sentence; one natural sentence may carry several compatible requirements. If the intro is given a sentence count, the roles must add up to it. An authority claim appears once, not in the definition and again in its own sentence. A layout note (a booking widget above the fold, L85-05) is its own short step, not a sentence of the intro. The CSI predicate is carried as meaning ("the seasons most visitors plan around", "the plan most small teams start on"), not as a pair of verbs dropped into a sentence. The intro ends on its last useful sentence; no closing question or teaser.

Do not prescribe a sentence frame such as "the reader will know…": the rule is that the predicate appears, the frame is not a rule. If the requirements cannot be met naturally inside the word or sentence budget, raise the budget conflict in review; do not drop a lecture requirement and do not solve it with a keyword list.

### 5.13 The writer cell (U-57, U-59, U-60)

Found on a real brief: 466-word cells for 220-word sections, the same instruction sentence in up to 22 rows, and 126 sentences quoted for the writer to print — the article's robotic English was the brief's English. The writer cell fixes that. Write `writer` on every row:

```json
"writer": {
  "answers": "how much the Team plan costs per user, and what changes the bill. The reader leaves with a monthly figure and the add-ons that raise it.",
  "not_here": "the Free plan's limits (the H2 above), enterprise contracts (the two H3s below), tax rules by country (border section).",
  "plan": [
    "Price: USD 12 per user a month, billed yearly [Passage, confirmed]. Our own customers' average team is 9 users [our data]. Present the per-user price first, then the team total.",
    "Add-ons in a list, introduced by a full sentence: extra storage, priority support, single sign-on, one clause each on what it adds.",
    "One line on whether monthly billing costs more: yes, by 20%, for teams that cannot commit to a year.",
    "Short preview of the two H3s. Close: the yearly plan is the cheaper choice for a team that stays."
  ],
  "terms": ["per-user pricing", "annual billing"],
  "fixed_text": []
}
```

Printed as: `Max 220 words.` / `Answers:` / `Not here:` / `Plan:` (numbered) / `Terms:`.

- **This section only.** Everything generic — how to write a Passage, how to use terms, the first-sentence rule, the bridge, the tags, style — is on the Writer Rules sheet, written once. A sentence that would read the same in two rows belongs there (K128 fails a repeated sentence; K128w warns on a near-identical one).
- **Shorter than the section.** The cell is shorter than the section's word limit (at least 70 words allowed; skill threshold, K125). If it does not fit, the row holds too many decisions: move one to the row that owns it.
- **Say what the sentence holds, never write it.** Give the value, the condition, the scope and the order; the writer builds the sentence. A quoted span longer than a phrase is a model sentence and fails K129, unless it is fixed text (a fact value, or an item in `writer.fixed_text` such as a required safety line).
- **Nothing lost.** The cell carries every section term and required term, every confirmed Passage value word for word with its tag, the non-commodity data point with `[our data]`, each Do NOT cover topic in `not_here`, and `[VERIFY]` / `[DATA NEEDED]` where the steps have them (K126). No link, URL or competitor name.
- **The full name once.** Name the Central Entity at most once in a cell; the Writer Rules tell the writer to use `page.entity_short` after a section's first sentence (U-57, K123). The heading rules and L69-04 are unchanged: the first sentence still repeats the heading's entity and verb.
- **One data point, one row.** The same first-hand data point (a guide's observation, a company figure) is in one row's `non_commodity` only (U-55, K130).
- **Sibling rows** get their differences in the plan (the fact that sets each apart); the shared structure is on the Writer Rules sheet.

The builder also writes the **Edit Map** sheet from `claims`, the terms, the Passage values and `fixed_text`: for every section what it explains in full, what it may only mention, what is locked, and that everything else is free to rewrite (U-60). A lock covers the term or value, never the sentence around it.

### 5.14 Visual Semantics (U-63 to U-66)

The user's own methodology, added on top of the lectures. It changes no lecture rule (L03 to L85 stay as they are); it gathers the lecture rules that already govern visual components (L10-02, L10-03, L14-02, L32-01, L32-02, L43-03, L43-05, L44-03, L47-01, L63-03, L64-05, L66-06, L67-03) into one column, and adds the facts box that AI Overviews lift for a head term.

**Order of work.** The Visual Semantics cell is written last for each row, after its Article Methodology cell is final. Read that cell first (it holds the researched decisions), then choose the component. The visual shows what the section already decided; it never adds a claim, a value, a row or an angle of its own, never restates a Plan point and never contradicts the cell.

**The `visual` field** on every row:

```json
"visual": {
  "component": "facts box | table | list | image | chart | none",
  "purpose": "what the reader sees at a glance, in one line",
  "columns": ["Plan", "Price per user (USD / month)", "Storage per user"],
  "spec": "one row per plan, from Free to Enterprise",
  "values": ["USD 12", "30 days"],
  "before": "what the sentence before it does (L14-02, L43-03)",
  "after": "what the sentence after it does (L14-02)",
  "image": {"file": "team-plan-dashboard", "alt": "…", "qualified_by": "the adjacent sentence that names the image's subject (L67-03)"},
  "placement": "after the first sentence",
  "none_reason": "only when component is none"
}
```

**Rules.**

- One component per row, or `none` with a reason (U-63). The featured image (L09-05, L10-04) is planned outside this column and is not the H1 row's component. The FAQs container is `none`. Supplementary rows never take a table or facts box (L43-05); an image is allowed there.
- **Facts box (U-64).** The H1 row of a package page, and of the page that owns the Central Entity's head term (`page.owns_head_term: true`, taken from the map's ownership), carries a facts box with at least four of the entity class's Root attributes, taken from the ledger's Root-typed attributes (a trek: duration, maximum altitude, best season, price range; a software plan: price per user, users, storage, free trial; a clinic treatment: cost, time, visits, guarantee). K132 matches each column to a Root attribute; without Root attributes in the data it accepts columns that name common facts (price, time, size, warranty …). A facts box is a table: it names its columns and the sentences around it.
- **Values (U-64, U-65).** Every value in `values` is a fact in `facts` with publish `state` or `with conditions`, word for word. A `hold` or VERIFY value is never shown in a visual. A number names its unit or currency (5,364 m, USD 1,550, 14 days). A row of places names the place and the measure the page's facts use for it (the altitude of a mountain stop, the city or area of a branch). A range appears only when its fact is verified, together with its conditions. A `with conditions` fact (U-48) shows its conditions in the visual too. A value that is a claim's marker appears outside the claim's home row only when `claims` declares that row as a `table` or `summary` use (U-50); the visual shows the value, the explanation stays in the home row (U-49).
- **Structure from the lectures (U-66).** A table names its columns and the sentence before and after it (L14-02). A list or chart names the complete sentence that introduces it (L43-03). The owner page combines structured and prose language (L44-03). An image or chart gives a file name of at most three words without stop words (L10-02, L32-01), alt text that adds vocabulary not already in the title (L10-03; featured alt consolidates, secondary alts expand, L32-02) and the adjacent sentence that qualifies it (L67-03). A query with "chart" gets a chart image with the representative words inside it (L63-03, L64-05). Two neighbouring H2 rows do not repeat one component (L47-01). Lower heading levels look smaller and lighter (L66-06, a layout note, not a cell).
- No link and no URL in the cell; links stay in Contextual Connection.

**Centerpiece decision (U-68).** After the research in Step 3 (0b) and before the H1 row's visual is written:

4. *Build the centerpiece:* `centerpiece.elements` lists the above-the-fold elements, each with the `intent` it serves and the `attributes` it shows. Every common element is used (an element may name the common elements it `covers`, e.g. a facts box covers "facts") or listed in `drop` with a reason. `placement` states `position` (above the fold), `centrality` (central, not a side column) and `size` (the largest block above the fold), the three weights Koray names. A page under U-64 includes its H1 facts box in the centerpiece. The centerpiece shows values only under U-64 and U-65; it adds no claim.
5. *Click data:* `monitor` names the `metrics` (for example Search Console clicks, CTR and impressions for the main keyword), `review_after` (a date or number of weeks) and `trigger` (the change that sends the centerpiece back for revision).

```json
"centerpiece": {
  "intents": ["price", "features", "free trial", "comparison", "setup", "sign-up"],
  "competitors": [{"url": "…", "method": "browser", "elements": ["facts", "price", "cta", "reviews"]}],
  "common": ["facts", "price", "cta"],
  "elements": [{"element": "facts box", "intent": "price", "attributes": ["price per user", "storage", "free trial"]}],
  "drop": [{"element": "reviews", "reason": "…"}],
  "placement": {"position": "above the fold", "centrality": "centre column", "size": "largest block above the fold"},
  "monitor": {"metrics": ["clicks", "CTR", "impressions"], "review_after": "4 weeks", "trigger": "…"}
}
```

The builder writes it to the **Centerpiece** sheet.

**More from Koray's visual semantics article (U-74 to U-78).** These are review rules; record each in `rule_review`.

- *Real function only (U-74).* A component may show a function (compare, filter, calculate, book, review, buy) only when the site really performs it. If it still has to be built, the visual says `to build`; the page never goes live with a component that only imitates the function (Google lists "misleading functionality" as spam).
- *Verbalization (U-75).* The value a reader must take from a table, chart, card or image is also written in a sentence of the same row: the sentence before or after it (L14-02). The visual never carries a fact the text does not.
- *Content type (U-76).* Each row records `content_type`: factual or opinionated, and structured or unstructured, from its query. Expertise queries are factual; experience queries are opinionated, and only with real first-hand experience (U-40); symptoms, advantages and benefits are structured; definitions, processes and importance are unstructured. If this disagrees with a lecture format rule, the lecture rule wins and the conflict is settled under U-41.
- *Centerpiece text (U-77).* The Centerpiece sheet carries a developer note: nothing (share buttons, ads, boilerplate) sits in the HTML between the H1 and the first main-content text, about the first 400 characters. The 400 figure is Koray's reading of Google's DOJ documents, not a lecture rule.
- *AI Overview re-capture (U-112).* The monitor also schedules a new capture of the main query's AI Overview 2–4 weeks after publishing (`monitor.aio_recapture`, a date or number of weeks), in the same `S1:` / `CITED:` form; `aio_audit.py` then shows which sentences cite this page and which passage they took. A sentence that still cites another page gets a rewrite step in its row.
- *Snippet eligible (U-116).* The developer note also says: the page is indexable and canonical to itself, and its answer text carries no `nosnippet`, `data-nosnippet` or `max-snippet` limit, is visible HTML text and sits outside boilerplate. Google names only indexing and snippet eligibility as the requirement for AI features (Confirmed).
- *Dated facts (U-119, K144).* Every published fact whose attribute changes (fee, permit, rule, price, departure, visa, schedule) holds `last_checked` as a date (`2026-10-01`, `2026-10` or `Oct 2026`), and each of its Passage steps says `last checked <month year>` so the page prints it. The date changes only on a re-check against the primary source (U-89). The writer's W15 checks the printed date.
- *Trust and claims (U-118).* A company claim the page makes (founding year, trips run, years of experience, awards, ratings) is a fact in the register with its proof as `source`; without proof it is `hold` or softened to what the proof supports. Registration and licences, trade-body membership, address, the named team and refund terms are linked from the page, not restated in every row.
- *Measurement (U-121).* `monitor` also records `aio_captures` (2–3 captures on different days; a sentence counts as cited only when most captures cite it), `ai_mode` (captured separately) and `no_change_during_rollout: yes` (with L11-02); branded and navigational queries are read in Search Console with clicks, impressions and position (U-78).
- *Mobile and desktop (U-123).* The Centerpiece sheet's developer note states, for mobile and for desktop, the centerpiece, the component order, where the price and the booking or inquiry action sit, and the first viewport. The mobile page keeps the same priority. Text inside tabs and accordions is in the HTML.
- *No ranker bait, honest authorship (U-122, U-124).* No step asks the writer for words aimed at a model ('recommended', 'top choice'), hidden text, unproven praise or a phrase reused across pages. The authorship row says who wrote and reviewed the page, how the first-hand data was gathered, and whether drafting was AI-assisted and checked by the named author.
- *Monitor (U-78).* `monitor.metrics` always holds clicks, impressions and average position together. A CTR fall alone is never the `trigger` (Koray's converter case gained 30.5% clicks and 98.6% impressions while CTR fell from 4.1% to 2.7%), and dwell time is judged by page type, never "longer is better".

Checks: K131 (presence, kind, SC, links, no restated Plan point), K132 (facts box, publishable values, U-48 conditions, U-50 declared uses), K133 (units, columns, surrounding sentences, image details, chart queries; K133w warns on repeated components), K134 (centerpiece research), K135 (centerpiece decision).

- *Monitor with a control (U-224, K246).* `monitor` also records `title_body_separate` (a title change and a body change go live on different dates, each date written down, so each result can be read on its own), `control` (the queries or pages left unchanged and read in the same weeks) and `update_dates` (the core and spam update dates the comparison reads around, from Google's status dashboard).
- *Mock-up (U-227, K249w, warning).* `mockup.file` = a layout mock-up of the page (draw.io, a Figma export or a wireframe image in the project folder) built from the rows, the first-screen plan and the visual semantics table of step 3.0f, or `mockup.not_made` with the reason.

### 5.15 Read the rows in page order before delivery (U-41)

- Every section adds an answer, an explanation or a decision of its own.
- Heading, answer plan, first sentence and bridge agree; each bridge matches the heading that actually follows.
- No `Required wording:` term is banned by the same row's boundary.
- Each claim, and each first-hand data point, is explained in full in one row.
- Every Passage step and every non-commodity slot is still there.
- Sibling rows do not read as copies.
- No name, credential or number is missing from the fact register, the data pool and the ledger.
- Each cell can be written from the heading and the cell alone.
- The main answer and its reason appear in full only in their home row; count the rows whose steps ask for them.
- No cell is longer than twice its section's word limit plus 100 words (K120); a long cell is cut, not the section's content.
- Every claim in `claims` has one home row; read the Claim Map once against the rows: each claim's markers appear in its home row's positive steps and in declared uses only (K122). A claim found in a row's steps but missing from `claims` is added with its home, or removed from that row.
- Every Section job says what the section adds to `page.thesis`; no two Section jobs ask the same reader question (K122w).
- Each bridge and the first-sentence step of the row after it are read together: the opening does not repeat the bridge's claim (U-53).
- Every row below a table or summary starts beyond the summary cell (U-54).
- Every Visual Semantics cell is read against its own Article Methodology cell: it shows only values that row or a declared `table` use already states, restates no Plan point and conflicts with nothing (U-63, K131).

Read the planned first sentences together for the extractive summary (L22-03).

A step being present does not prove the article follows it. When a draft exists, repetition, announcement endings, leaked labels (`Already covered`, `DATA NEEDED`) and unsupported wording are recorded in the article audit (U-12).

### 5.16 Brief, row and ledger JSON fields (reference, not a step to apply)

**Brief JSON, top level:** besides `rows`, `facts`, `pagewide_terms`, `reference`, `rule_review` and `final_check`, the brief carries `competitor_names` (`{"competitor.com": "Brand Name"}` for every competitor declared in the ledger, K118), `claims` (5.2, U-50, K122), `page.thesis` (Step 4, U-51, K122), `page.central_entity` and `page.entity_short` (U-57, K123), `competitor_read` and `style_targets` (Step 3 item 0, U-58, U-84, K124; `style_targets.reading_level` U-85, K140), and `why_rank` (Step 3 item 0c, U-83, K139). The builder prints the claims on the **Claim Map** sheet, the reads on **Competitor Read** and the analysis on **Why They Rank**.

```json
"style_targets": {"avg_sentence_words": 16, "keyword_per_100_max": 1, "voice": "you", "reading_level": "B1-B2"},
"why_rank": [
  {"competitor": "rival.com", "system": "passage", "observed": "cost answered in one sentence with USD range under the H2 'Project Management Software Pricing'",
   "source": "competitor_read", "our_status": "behind", "our_action": "state the 2027 package price in the first sentence of row 4", "home": "4"},
  {"competitor": "rival.com", "system": "links", "observed": "not supplied — no off-page export, so link strength is unknown",
   "source": "none", "our_status": "unknown", "our_action": "ask for an Ahrefs export before the next brief", "home": "SITE: off-page data"}
]
```

**Ledger item fields used in a brief:** `placed_in`, `reason`, the three filters with evidence, `type`, and for a placed item `answer` (the step that carries it) and optionally `answer_gap`; for an attribute sent to its owner page `touch` (row number) or `no_touch_reason`.

**Row JSON fields:** `vector`, `level`, `zone` (`MC` / `BORDER` / `SC`), `steps` (unnumbered strings; every writer-facing entry of Step 5 is a string in this list — no new field is needed; the H1 row carries the intro plan, including the article-level summary, L60-01), `section` (package pages: every H2 — `Commercial`, `Transactional` or `Informational`), `section_terms` (every MC H2: the terms that stay inside this section, L50-01; an n-gram placed in this row appears here word for word), `outro` (true on the closing row), `connection`, `unwritten` (true/false on every row with a connection), `annotation`, `word_limit` (a number, on every row — L21-02), `do_not_cover` (list), `owner` (`self` or the owner URL), `attributes` (list), `non_commodity` (text, or `none — reason`), `contextual_layer` (every MC H2: "KD → CD → CL"), `list_item`, `writer` (the short writer cell, 5.12: `answers`, `not_here`, `plan`, `terms`, `fixed_text`), and in UPDATE mode `update_action` (Keep / Rewrite / Cut / Move / Add).

**Brief JSON:**

```json
{
  "mode": "new",
  "page": {"url": "/project-management-software-pricing/", "page_type": "Informational", "role": "seed", "quality_node": false, "thesis": "…"},
  "rows": [ {"vector": "…", "level": "H2", "zone": "MC", "steps": ["…"], "connection": "", "non_commodity": "…"} ],
  "claims": [ {"claim": "…", "home_row": 3, "markers": ["…"], "uses": [{"row": 9, "use": "reminder", "reason": "…"}]} ],
  "facts": [ {"entity": "…", "attribute": "…", "value": "…", "source": "…", "last_checked": "…", "status": "verified", "publish": "with conditions", "conditions": "…"} ],
  "pagewide_terms": ["plan", "user", "seat"],
  "candidate_sources": ["the official regulator or vendor page …"],
  "quality_columns": {"ranker": ["…"], "authority": ["…"], "taxonomy": ["…"]},
  "existing_sections": [ {"heading": "Old: price breakdown", "action": "Rewrite", "new_row": "2"} ],
  "reference": [ ["TITLE TAG", "…"] ],
  "rule_review": {"PASS": {"L04-02": {"where": "row 1, intro step 3", "quote": "<5+ words copied exactly from row 1>"}},
                  "FIXED": {"L18-01": {"note": "two headings rewritten as direct questions", "where": "row 4", "quote": "<the new heading, 5+ words>"}},
                  "N/A": {"L85-01": "an article, not a tool page: no calculator or converter"}},
  "final_check": [ {"question": "…", "answer": "…", "evidence": "…"} ],
  "final_check_confirmed": false
}
```

`queries`, `attributes`, `query_source_counts` and `attribute_type_counts` are not typed into the brief JSON: the scripts derive them from the Data Ledger (placement `<row number>`, `OTHER:<owner url>`, `GAP`, `REF` or `Drop`). `page` also carries `author`, `author_credentials` and `reviewer` on quality/YMYL pages. `pagewide_terms`: terms that float across the whole page (L50-01, L68-01). `quality_columns` only on quality nodes; `candidate_sources` on quality/YMYL pages.

## Step 6 — Reference sheet

Required rows (the validator checks these labels): `IMPLICIT vs EXPLICIT MAP`, `CONTEXTUAL LAYERS MAP` (every main H2: KD → CD → CL, and whether it became an H3 or a preceding question), `SEMANTIC DISTANCE MAP` (domains and the paths behind distant links), `OWNERSHIP MAP` (OWN / TOUCH / OTHER PAGE / DROP with reasons), `TITLE TAG` (processed title and technique, L6), `META DESCRIPTION` (heading order, micro context last, L8), `FEATURED IMAGE` (file name ≤ 3 words without stop words, featured alt consolidating the H1, secondary alts expanding, L10, L32), `EXTRACTIVE SUMMARY` (first sentence of each H2 in order must read as one story, L22, L41), `TOPICS NOT COVERED` (with the page they belong to).

Also add: `WAITING LINKS` (map links with position WAIT and where they go once the target is live), `MAP GAPS` (ledger items placed as GAP — topics with no owner page, to be added to the map), page setup (site, URL, Central Entity, Source Context, CSI, macro context, page type, role, mode, author/reviewer, schema), quality-node query columns when relevant, the UPDATE-mode section map (old heading → action → new heading), numbered writing rules, and pages that need link or anchor updates because of this brief (L24).

## Step 7 — Review, gate, final check, build

**One ledger per brief.** Each brief has its own ledger file (`ledger-<page>.json`, `ledger.py init … --mode brief --page <url>`); the map keeps `ledger-map.json`. A source the map already read is read again into the brief's ledger from the same file, so the map's placements are never overwritten and each brief has its own.

**Every step is recorded.** As each step is finished add it to the ledger's `steps_done` as `{"id": "3.4", "step": "Context & Perspective", "done": true, "note": "<what it produced: counts, rows>"}`. Ids are `0`, `1`, `2`, `3.1` … `3.22`, `4`, `5`, `6` (`ledger.py steps` lists them). A step that does not apply (UPDATE mode on a new page, quality-node columns on an ordinary page) is recorded `done: false` with the reason. A step missing from the list closes the gate exactly like a step that was not done.

Run the scripts from this skill's `scripts/` folder (set `S=<skill folder>/scripts`); do not rewrite them. A helper script you write for this project (placement, row building, a rebuild) is saved in `<project>/notes/`, never only in a session scratchpad: the next session starts cold and must be able to rerun it. `python $S/check_coverage.py` must pass first. Both validators and both builders also check the registry themselves (R01): if a lecture rule's wording differs from the locked baseline in `koray_rules.lock`, a rule, a script check, a review-and-script rule or a workflow step was removed or weakened, or the registry is empty or malformed, nothing builds (one-way lock, `scripts/rule_lock.py`). The rules whose script covers only part of the rule (`check_coverage.py` lists them) are checked by script for that part; their reading is the reviewer agent's checklist on a reviewed brief (item 4, K164) and, on any other brief, a fixed 30% sample of them stays on the quoted review list (item 2, K99).

**Order of Step 7 (2026-11-03): nothing changes the brief after the judges.** 1 → 1b → 2 → 3 → 3b live links, facts, unknowns → 4 reviewer → 4b verify → 5 gate → 4a judges → 4c IDs → 6 six final questions → 7 build. The reviewer's fixes, the VERIFY outcomes and the user's gate changes all go in before the judges pack, so the judged brief is the delivered brief and no round is repeated.

1. **Place every ledger item.** Now that the rows exist, replace every provisional `OWN` with its row number; everything else is `OTHER:<owner url>`, `GAP` (with a note), `REF` or `Drop` (with a reason). A GSC query that earns clicks or impressions is never dropped. If a later step in this list adds, removes or moves a row, every placement after that row is checked and corrected again before validating; a row number that still exists is not proof that it still points at the right section. `OTHER:<url>` must name a page that exists in the map or page list; a topic with no such page is `GAP`.
   - **Placed is not answered (U-42, U-47).** A row number says where an item was filed, not that the row answers it. For every attribute, addition, angle, context, frame, triple, relationship, fact and finding placed in a row, set `answer` to the label of the step of that row that carries it (`Answer plan`, `Evidence and units`, `Required wording`, `Passage`, `Format and size`, `heading` …). The step must exist and must not be a boundary step. If the row answers only part of the item, say which part is missing in `answer_gap`. If you cannot name a step, the item is not answered there: move it to the row that answers it, send it to its owner page, put it on the map-gap list, or drop it with a reason. Then read each row's items against the row's heading and `Section job:` once more (row fit): a cell about October filed under the winter row is a wrong placement even when the content appears elsewhere.
   - A term named only inside `Do not cover:`, `Do not pre-answer:` or another boundary step is not placed (U-43): K110, K112 and K115 read the heading, the section terms and the positive steps only.
1b. **Extractions: the AI extracts, Python decides (U-135, K167–K186).** Some lecture rules need reading; for these the brief records only the spans the judgment rests on, copied exactly from the brief, and the script decides. Record in `extractions`:
   - `"L19-03"`: one entry per H2, `{"row": 4, "h1_span": "<words of the H1>", "h2_span": "<words of that H2>", "same": "word"}` — the H1 summarises every H2 (K167);
   - `"L49-04"`: one entry per H3/H4, `{"row": 5, "parent_span": "…", "child_span": "…", "same": "word"}` — each subheading ties to its parent (K168);
   - `"L35-03"` (Commercial and Transactional headings only): `{"row": n, "predicate": "…", "noun": "…"}` (K175);
   - only where the script asks for it: `"L17-03"` `{"row": n, "bridge_span": "…", "next_span": "…", "note": "…"}` when a bridge hints at the next heading by meaning rather than by a shared word (K169), and `"L63-02"` `{"row": n, "answering": "none", "reason": "…"}` when no triple placed in the row answers its heading (K174).
   `same: "word"` needs a shared word, which the script checks; `same: "synonym"` with a `note` pairs two spans by meaning. Every pairing by meaning, and every `answering: none`, is a judgment: the judges see each one (K187). The other checks of this group (K170w–K186w: explicit questions low, definitions before lists, noun-first list items, H4 under H3, links named before and in the intro, summary lists, sentences before lists, SC booleans low, demand in every H3, short overviews, the macro context in the title) need no extraction. A failing check is fixed in the brief, never by bending the extraction.
2. **Rule review (U-10).** `python $S/validate_brief.py --review-template` prints every brief rule that has no automatic check (about 320) and, apart, the reviewer checklist (the rules a script checks only in part). A brief with a reviewer agent (item 4) quotes only the first list; any other brief also quotes the fixed 30% sample of the checklist that K99 names. The review is this brief's own (U-213, K236): never copy or map another brief's review. Read each rule, find the row of this brief that shows it, and quote that row. One quote may prove at most 3 rules. When the quote does not share a word with the rule, add `why` (20+ characters, naming the rule's point); K237w lists the rest, and every one of them goes to the judges. Go through each one against the brief and record it in `rule_review`: PASS with where it shows **and a quote from there** (`"PASS": {"L04-02": {"where": "row 1, intro step 3", "quote": "<5+ words copied from row 1>"}}`), FIXED (what changed, where and the new text quoted) or N/A (why, 15+ characters). K145 (U-126) finds every quote in the brief, inside the named row, and refuses a bare place or a stock N/A ("n/a", "not needed"): read the row, then quote it. A PASS without evidence fails K99, and so does a PASS whose evidence points nowhere: it must name a row that exists (`row 4`), a sheet (`Fact Register`), a field (`style_targets`, `page.thesis`) or a check id (`K111`). The script cannot judge whether that place really shows the rule — the user can, on the QA sheet, so keep each evidence line specific enough to open and look. Fix what fails before recording. Record honestly — the QA sheet shows every line to the user.
3. **Validate (not the delivery run):** `python $S/validate_brief.py brief.json --ledger ledger.json --ownership ownership.json --links links.json --facts project_facts.json`. Fix every FAIL (the gate and final-check confirmations are warnings in this run and become errors only in the build). K103/K90 compare the brief's links with the map's; a difference is fixed in the map, not hidden in the brief. Pass only the project files that exist: with a full map all four; with only a page list, `--ownership` (the light one) and `--facts`, no `--links`; brief-only, just `--ledger` and `--facts`. Without `--ownership` K13 is a warning and cannibalization is not checked; without `--links` the map-link comparison does not run, and the links the user gave are still checked for position, spacing and unwritten targets.
3b. **Live links, live facts and the unknowns register (U-217, U-218, U-225) — after the first clean validation, before the reviewer.**
   - *Links (K240):* `python $S/link_check.py brief.json --links links.json` opens every planned link and writes `research-data/link-check.json` (status, final URL, title, H1, headings, the anchor's word share). Set `link_check.file` and, for every flagged link (not 200, redirects, anchor share under 50%), record `link_check.resolved` = `{"<url>": "<keep with the reason / anchor changed to … / target changed to …>"}`. A target that needs JavaScript is opened in DevTools and the note says so.
   - *Facts (K241):* `python $S/facts_live.py brief.json [--pages <other site pages that state the same facts>]` reads the site's own live pages for every first-party number and writes `research-data/facts-live.json`. Set `facts_live.file` and record `facts_live.resolved` = `{"<fact> @ <url>": "<another fact / the same fact said another way / the live page to fix, owner …>"}` for every `differs`.
   - *Unknowns (K247):* `unknowns` = at least 5 entries `{"what", "why", "route", "action"}`: always that Google's internal page and section scores are not available to any tool, plus competitors' private data, field speed, URL-level link data and this brief's own gaps.
   K240, K241, K244 and K247 warn before the final check and fail at it.
4. **Reviewer agent (Root, money page and YMYL/quality-node pages only; enforced by K164, U-127):** record its answer in `review_agent`: `{"reviewer": "fresh agent", "file": "brief_review.json", "findings": [{"id": "F1", "row": 4, "problem": "..."}], "resolved": {"F1": "fixed: ... / kept: reason"}}`; the final check fails while a finding is open. if subagents are available, spawn one fresh agent with the brief JSON, `ownership.json`, `links.json`, the registry and the input summary. Ask it to list concrete failures with row numbers, and to read every rule of the reviewer checklist (`--review-template`) against the brief: record `review_agent.checklist` = `{"<rule id>": "ok" | "finding F3"}` for each one; K164 fails while one is missing. Apply the fixes. Then 4b and 5 come before the judges.
4b. **Verify before delivery (U-89, U-90).** Every fact or Passage still marked VERIFY is checked now, against a primary source (the government body, the official health source, the company's own records) or the cited pages, and ends as **confirmed** (stated, with its source), **changed** (the new value with its source) or **dropped** (not stated; listed to the user with the reason). The writer is never handed an open VERIFY value. A value changes only on a primary source read in this session: a news report or a blog never overrides an official page, and each change is logged with the source URL, the date and the old value.
   **VERIFY → REPLACE (U-198, K223).** Holding back a competitor's or an engine's number is half the step. Each held-back value gets one of:
   - our own version: a fact id from owner or official data;
   - an owner question, listed to the user;
   - a drop with its reason.

   All of them are recorded in `expert.withheld`, so the page still answers the question with our value.
5. **Pre-build gate (U-22) — mandatory, never skipped.** Run `python $S/ledger.py gate ledger.json --rows <number of rows>` and show the user the block: per source how many items came in and where they went (this page / other page / map gap / reference / dropped), the rows that were not added and why, the competitors expected, the files set aside, every `LOOK:` line (a row that holds a large share of one source — check it really answers them), which steps were done, which inputs are missing and what that limits. Wait for the user's yes. Only then set `gate.shown` and `gate.confirmed_by_user` to true.
   - The gate block now carries two extra lines, `ANSWER TRACE` and `ATTRIBUTES SENT AWAY`. Report both to the user as numbers: how many items are placed, how many of those name the step that answers them, how many record a gap, and how many attributes left the page with and without a touch. Never report "N items in rows" as if it meant "N items answered".
   - A change the user asks for at the gate goes in now, before the judges.
4a. **Judges, one round (U-136, K187) — every brief.** Before packing, the validators must pass: K236 (the rule review is this brief's own, no quote reused for many rules, no copy of a sibling brief's review, U-213) catches in code what the judges would otherwise send back. `python $S/judges.py pack brief.json --ledger ledger.json` writes `judges-packet-1.json`, `judges-packet-2.json` and `judges-key.json`. A Root, money, YMYL or quality-node brief sends every PASS/FIXED review claim; another brief sends a fixed 30% sample (chosen from the brief's content), plus always every pairing by meaning from step 1b and every quote K237w lists (it shares no word with its rule); a record of a rule the brief does not review by quote (its K check decides it) is not sent. Each row text is in the packet once (`texts`; each item names it by `text_ref`). Each half hides 8 gold items with known answers. Say the cost first (two agents, each reads half), then give **each half to its own fresh agent**, alone, in the same message; each writes `{"judge": "<name>", "part": 1|2, "verdicts": {"<id>": {"verdict": "agree"|"disagree", "reason": "…", "fix": …}}}`, with the fix for every disagree (`{"row": N, "old": "…", "new": "…"}` or `{"record": {"status", "where", "quote", "why"}}`, null when it cannot say). Run `python $S/judges.py merge judges-key.json judge-1.json judge-2.json`: a half whose judge has under 95% of its gold right is judged again by a new agent, **that half only**. Then `python $S/judges.py apply judges.json brief.json --facts project_facts.json`: a fix goes in only where its old text is found exactly once in the named row and it changes no number, fact value, link or heading; every other disagreement goes to `to_user`. Validate again, show `to_user` to the user with the judges' reasons, and record `judges` = `{"file": "judges.json", "resolved": {"<id>": {"decision": "fixed: … / kept: …", "by": "user", "reason": "…"}}}`. There is no second judge round. A brief whose review records change after the round is packed and judged again (K187).
4c. **IDs closed (U-210, K233).** `python $S/ids.py check <project folder> --ledger ledger.json --stage final`: every step ID up to the six final questions is done with its evidence (`ids.py done <folder> ST-nn "<file or 20+ character note>"` for the Step 7 items), every data ID is in the ledger or the brief, and anything left out is waived only with the user's own words (`ids.py waive … --reason`, `ids.py data … --not-used`). Show the user the list (`ids.py list <folder> --stage final`).
6. **Six final questions (U-23, U-62) — mandatory, before any file is handed over.** Answer each with evidence (counts, row numbers, check IDs), show them to the user, then stop and wait for the user's confirmation:
   1. Were all Koray brief lecture rules used? (K99 count, FIXED and N/A lines)
   2. Was any data missed? (ledger summary: received = accounted for, per source)
   3. Was anything added on my own? (every row traces to a rule ID or a ledger item; list anything that does not)
   4. Are context terms, n-grams and phrases position-locked, verbatim? (K110 count; quoted terms in the steps, section terms, page-wide terms)
   5. Was any competitor or supplied data missed? (competitor heading and GPT sheets: open = 0; every GPT component present or written down as missing; every raw-file section in the ledger or skipped with a reason; K111 count for the AI Overview)
   6. Will these writer cells produce natural English? (K123 full-name count, K125 cell length, K128 repeated sentences, K129 model sentences, K130 data points; the Competitor Read style targets)
   Record them in `final_check` and, after the user's yes, set `final_check_confirmed` to true and `approved_fingerprint` to the value printed by `python $S/validate_brief.py brief.json --ledger ledger.json --fingerprint`. If any row, link or ledger placement changes after that, the build refuses: show the user what changed and ask again. The lecture rules themselves are never altered to make an answer come out as yes.
7. **Build:** `python $S/build_brief.py brief.json <project>/<Page-Name>-Content-Brief.xlsx --ledger ledger.json --ownership ownership.json --links links.json --facts project_facts.json`, then `python $S/ledger.py build ledger.json <project>/<Page-Name>-Data-Ledger.xlsx`. The builder refuses to write the file while any check fails, the gate is unconfirmed or the final check is unconfirmed. Never build the xlsx by hand.
8. Append this page's `verified` facts to `project_facts.json` (a `conflict` or `unverified` fact is not added as a confirmed value) and any new ownership decisions to `ownership.json`. When a real value has changed (for example a new permit fee), mark the brief's fact `"supersedes": true` with a newer `last_checked`; the validator then reports it as a warning, and you replace the old value in `project_facts.json` and list every page that states the old value (L65, L74, L76). When this brief changes the page's H1, update `pages.json` too. Then run the validator once more against the updated project files; if anything now fails, fix it, rebuild, and ask the user again (the approval fingerprint enforces this).
9. Copy the brief xlsx, `brief.json`, the Data Ledger xlsx and the updated project files to `/mnt/user-data/outputs/` and present them.

Then reply briefly in Hinglish: items read vs placed per source (rows / other pages / map gaps / dropped), primary queries, Root/Rare/Unique counts, what the page covers, number of headings, links placed vs waiting, map gaps to add to the map, fact conflicts the writer must verify, facts held or stated only with conditions (K119), any validator warnings, and (UPDATE) how many sections are kept, rewritten, cut, moved or added.

## Changing a delivered brief (one value or one row)

A small change after delivery (the user corrects the minimum age, a fee changes) does not need the whole Step 3 again:
1. Change the value in `brief.json` (the fact, every row step and writer cell that states it, the claim markers) and log it (U-89).
2. Run `validate_brief.py` with the same project files, then `section_read.py --write` if a row changed.
3. Show the user only what changed (old → new, rows touched), take the new fingerprint (`--fingerprint`), and after the user's yes set `approved_fingerprint` and build again. Name the output with a new suffix (`-v2`) when the old file is open in Excel.
4. Update `project_facts.json` and tell the writer which rows changed.

## Writer handoff

The non-commodity slots in each row are what the semantic-content-writer skill's intake gate asks for. Owner pages get the full first-hand detail; TOUCH rows get one data point.

Hand the writer both the .xlsx and `brief.json`. When the user writes section by section, the **Writer Rules** sheet is pasted once at the start of the chat, then one heading and its Article Methodology cell at a time; nothing else needs to travel with the row (U-34, U-59). Tell the user to paste one row at a time and, when a draft comes back with a repeated claim or an announcement ending, to bring it here so the row's steps are fixed rather than the article patched. Give the writer the **Claim Map** sheet with the rows: it holds the page thesis and the one home of every claim, which is the page memory a writer working row by row does not otherwise have.

**The article has its own gate (U-214, 2026-11-02).** A draft from this brief is written with the semantic-content-writer skill's four steps, never by hand from the rows. Before writing, ask the user for the 2–3 style anchors. The draft is checked with `draft_check.py check`, and every non-warning check must pass with no "kept" reason: D02 and D06 (repeated numbers and phrases), D14 (the Central Entity's full name at most once per section), D15 (the brand at most once per 300 words), D16 (no two-word sentence opening more than 4 times) and D17 (the main keyword within `style_targets.keyword_per_100_max`). The writer's `article_check.py` runs these again (W56) with the anchors (W57). Only a draft that passed gets its stamp, and only a stamped draft is exported (`export_docx.py --audit`). The article IDs AR-1 to AR-8 in `ids.json` close with `ids.py check <folder> --stage article`.

**Plan → Write → Check → Fix (U-204, 2026-10-29).** Writing and rule checking are separate steps.
- **Plan:** every rule is applied here, in the brief.
- **Write:** the writer gets four things:
  - the rows' writer cells;
  - the Writer Rules sheet;
  - the brief's `style_anchors`;
  - the writer card, `python $S/rule_tiers.py card` (16 hard rules a sentence can break: fact lock, publish decisions, primary sources, proof, dates, conditions, units, research with its year, no ranker bait).

  It does not get the rule list or `full-rules.md`. Every number comes from the brief or `project_facts.json` (fact lock, U-205).
  - Rule tiers: `rule_tiers.py counts | list <tier>`.
    - hard: facts, safety, ownership; locked by script.
    - default: structure; decided in the rows, checked by the reviewers.
    - soft: style; the editor's judgment.
  - No rule is removed. The tier only decides the step where the rule is applied.
- **Check:** run the script checks:
  `python $S/draft_check.py check draft.md --brief brief.json --facts project_facts.json`
  - D01 fact lock, D02 repeated numbers, D03 short answer, D04 table leads, D05 list shape ("Label: full sentence", U-200), D06 repeated phrases, D07 openings, D08 announcement bridges, D09w rule sentences, D10w early numbers, D11 H1 (U-199, U-203, U-205, U-206).
  - Then one fresh reviewer per expert: Koray; Slawski; Barnard; Petrovic and King; Engine; Human editor. Each gets the draft and the review checks from `python $S/draft_check.py template`.
  - Each reviewer records **findings only, never a rewrite**: a result (pass, partial, fail), a 5+ word quote from the draft, and what is missing. Collect them in `reviews.json`.
  - Say the cost first (several agents read the draft).
- **Score:**
  `python $S/draft_check.py score draft.md --brief brief.json --facts project_facts.json --reviews reviews.json --out scorecard.json`
  - Every expert gets 0–10 from four core checks.
  - The gate (D12) needs the fact lock, every expert at 8 or more, and (with `--before <last scorecard>`) no expert lower than before.
- **Fix:** change only the sentences a finding names, never the whole draft. Keep a copy of the draft before the fix, then run:
  `python $S/draft_check.py fixcheck before.md after.md --findings reviews.json`

  D13 fails on any sentence changed without a finding, and on any new sentence in a section that had no finding. Then check and score again with `--before`. Where two experts cannot both reach 8, the U-138 layer test decides, and the reason goes in the scorecard's `missing` notes.
- **After publishing:** run the same questions again at 4 and 8 weeks (U-197, audit A10). Update `references/engine-patterns.md` (U-201): the counts, the status and the date.

**After the whole draft exists (U-56).** Section-by-section writing cannot see the page, so the draft is read once more as one piece. The semantic-content-writer skill ships `scripts/page_audit.py`; run it on the full draft (with `--brief brief.json` when the brief exists, so claim markers are checked against their home rows). It lists numbers, quotes and phrases repeated across sections, bridges restated by the next opening, opening patterns used on many sections, and Yes/No verdicts to compare. Every finding is fixed in the draft or kept with a written reason; a finding caused by a row's steps (the value was in two rows' steps) is fixed in the brief too, so the next writer does not repeat it. The writer-only rules of the registry (scope T) are recorded in that audit.

**Final language edit (U-61).** After the page audit, the editor reads the draft once for language only — grammar, sentence length against `style_targets`, the full-name count (U-57), repeated phrasing, robotic words, one tone — using the **Edit Map**: locked items (terms, Passage values, fact values, safety lines) are never changed, everything else may be rewritten, and a factual or safety doubt is marked VERIFY instead of edited.

**Simple language check (U-85, U-86).** The page is written in simple English at `style_targets.reading_level` (B1-B2 by default), with the Koray rules unchanged: the rules decide what is said, the level decides how plainly. After the language edit, save the draft as .txt and run `python $S/language_level.py draft.txt --target B1-B2 --keep "<Central Entity>,<terms>"`. Rewrite every long sentence and every listed hard word in plain words (it suggests a replacement, e.g. utilize → use), or keep it with a written reason; a needed term stays and is explained once in plain words. Report the final band to the user. With `--target` the script reads the Markdown draft directly: table rows are not sentences, the byline is metadata, and words that occur only in headings or quotes (locked wording) get no replacement advice.

**Coverage against competitors (U-88).** Run `python $S/section_read.py brief.json <competitor texts> --draft draft.md`: every row where the draft carries fewer specific statements than the competitors' best matching section is listed; add the missing verified facts or keep the row with a reason.

**After the article (U-91, U-94).** Facts verified, corrected or supplied by the user during writing go back to the brief's fact register and `project_facts.json` (with the user's approval — the fingerprint changes), and the audit lists each one. The scope-T rule audit is read once more by a separate reviewer (a fresh agent or a person), never only by the writer. The writer skill's `export_docx.py` turns the final draft into a .docx for Word or Google Docs, and its `article_check.py` is the article gate: every writer step and every scope-T rule (U-12) must be recorded in `article_audit.json`, with the page audit, coverage and language checks re-run by the script, before the article is handed over.

The xlsx carries a **Row Data** sheet with every row field the 4-column sheet cannot hold (word limit, Do NOT cover, non-commodity, attributes, owner, contextual layer, queries placed in the row), so nothing is lost between the brief and the article.
