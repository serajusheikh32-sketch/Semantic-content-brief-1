---
name: koray-brief
description: "Content brief path of the koray-seo plugin: a 5-column Koray content brief .xlsx (NEW or UPDATE) with its Data Ledger, built phase by phase B1 to B9 and gated at Step 7. Use after the koray skill routed to Content Brief, or when the user says content brief banao, brief likho, Koray brief, semantic brief, blog update brief or purana blog update karna hai."
---

# Koray content brief (path `brief`)

**koray-seo 3.0.0:** if no session is started yet, call `start_path("brief", "<project folder>")` first; then run every `python $S/<script> <args>` of this path as the koray MCP tool `run(script="<script>", args=[...])`. The orchestrator's "Layer 2" section has the other tools. A direct `python $S/…` in Bash is blocked. A resumed or restarted session has no project in the server yet: call `start_path` again with the same path and folder (safe, it keeps the lock); `status` shows whether a session is active. Before each phase close and the final gate, call `gap_check()` and read only what it lists.


Load the `koray` skill first if it is not loaded: its core folder (`$K`, `$S`), its first question and its rules apply here. **This path reads only its own folder** (`koray-brief/`: the procedure and its `references/research/` copy of the user's plugins, with `README.md` as the order) and the koray core; never open `koray-map/` or `koray-audit/`. This file says only how the brief path runs inside the plugin. The procedure itself is `koray-brief/references/brief.md`, printed one step at a time by `workflow.py`; never read the whole file unless the user asks.

## Start

1. `python $S/workflow.py step brief common`, then `python $S/workflow.py phases brief`.
2. Once the ledger exists (B1), run `python $S/ids.py init <project folder> --ledger ledger-<page>.json` and show the user the full ID list: every step (ST-nn) and every data file (D-nn). A new file later gets its ID with `ids.py scan`. B1 does not close without it (U-210). After the brief is delivered, a draft goes only through the writer skill's four steps and its article gate (U-214).
3. Read `$K/references/data-intake.md` once (project folder, data intake protocol, GPT components, three filters, three types). It applies to every phase.
4. Ask the user to upload the project files they have (`ownership.json`, `pages.json`, `links.json`, `project_facts.json`, earlier ledgers). The sandbox keeps nothing between conversations.

## The loop

Repeat until every phase is closed:

1. `python $S/workflow.py next brief ledger-<page>.json` (add `--layer koray` from phase B9 on, see below).
2. Do the step exactly as printed, with its rules.
3. `python $S/research/record_step.py ledger-<page>.json <id> "<title>" true|false "<note>"`.
4. When `next` says a phase's steps are all recorded and the phase is B2 to B9, run the cold read (below).
5. Then `python $S/workflow.py close brief ledger-<page>.json <phase> --brief brief.json`. A failed close is fixed in the brief or the ledger, never in the script.

## Cold read before every close, B2 to B9 (2026-12-10)

A reader who did not build the work judges whether it was understood and applied, not only counted.

1. `python $S/workflow.py cold brief ledger-<page>.json <phase> --brief brief.json` prints, for each read, the files, their hashes and the empty form (B4: one read per competitor).
2. Start one **fresh `cold-reader` agent** per read (B4: one per competitor, in the same message) with only: the project folder, that printed block, and the text of `workflow.py step brief <id>` for each step of the phase. Never your notes, your reasoning or your opinion of the work.
3. It writes `cold-read/<read>.json`. On a `fail`, fix the output (not the record), then start a **new** reader. Never write or edit a record yourself.
4. A change to a file after its read makes the read stale: read it again before the close.

## Phases and who does the work

| Phase | Steps | Who | Rule blocks printed |
|---|---|---|---|
| B1 Inputs | 0, 1, 2 | you, one question per message; then `00 - Setup and Inputs` saved and confirmed | both |
| B2 Step 1: SerpApi, USA | 3.0e, 3.2 | you: SerpApi fetch after saying its cost, the top 5 ranking competitors (user confirms), the AI Overview cited sources listed, the one page fetch, SERP Analysis with n-grams | both |
| B3 Step 2: AI Overview first | 3.8 | **`aio-analyst` agent**: every cited source read, each AI Overview sentence traced (source, heading, paragraph, format, place), pattern and logic → `AIO Decision.md`; with it the **`citation-analyst` agent** (ChatGPT, Gemini, Perplexity only): each answer read line by line, matched to its source sentences, pattern, logic and strategy → `LLM Decision.md` | both |
| B4 Steps 3 to 6: competitor read | 3.0, 3.4, 3.5 | **`competitor-reader` agents**, one per competitor (at most 5), started together: every block, English level, Context & Perspective, Entity & Attributes, Triples, KD terms, Must cover | both |
| B5 Steps 7 to 9: topic research | 3.6, 3.3, 3.0a | **`topic-researcher` agent**: Entity & Attributes from the keyword with the gaps, Frame Semantics from the keyword only, KD Terms merged | both |
| B6 Step 10: visual semantics | 3.0f | you: DevTools check, all 8 parts, plus `devtools.visual_semantics` per page | both |
| B7 Steps 11 and 12 | 3.7, 3.1, 3.0b | you: Keyword Segregator on the user's main keywords (intent clusters), every source loaded, then the centerpiece | both |
| B8 Why They Rank | 3.0c | you: the `why_rank` rows from the data of B2 to B7 | both |
| B9 The brief | 3.9–3.22, 4, 5, 3.0d, 5.1–5.15, 6 | you: **Koray pass**, then the **expert pass** (`koray-expert`) | Koray first, expert after |
| Step 7 | review, gate, final check, build | you, plus the **`brief-verifier` agent** before the six final questions | all |

**Why B1–B8 print both blocks.** They collect data. Every page is fetched once (U-208, K231). Nothing is fetched twice. The order of B2 to B7 is the user's twelve-step order (2026-11-13): do not move a step.

**Trace page (2026-12-06, user request).** After each phase close, and whenever the user asks where the data went, run `run('trace_view.py', [<ledger>, '--brief', <brief.json>])` (add `'--draft', <draft>` once a draft exists) and give the user the `Trace - <topic>.html` file it writes: every item with its source, its Final Decision file, the row and heading it went to, or the drop reason, or the other page it belongs to, with the competitor paragraph and the draft paragraph. It only reads.

**Final Decision for Content Brief (2026-11-13).** Every agent output is handed off (`koray_handoff.py`; fix every `NOT IN THE LEDGER` line it prints before going on) and added (`ledger.py add`) in the phase that made it. When a phase closes, `workflow.py close` writes that step's small file into the folder `Final Decision for Content Brief - <topic>` next to the ledger (`final_decision.py`): one file per plugin (SERP Analysis, AIO Decision, LLM Decision, Context and Perspective, English Level, Entity and Attributes, Semantic Triples, Competitor Must Cover, Frame Semantics, KD Terms, Visual Semantics, Keyword Segregator, Centerpiece), competitor-based and keyword-based data together, a repeat written once with every place it came from, every unique item with every plugin column, and `00 - INDEX.md` with the counts. Removed items sit in `_Removed/` with their reason. Never edit these files by hand: change the ledger and run `python $S/final_decision.py build <ledger> --brief brief.json`. Tell the user the folder and the files written after each close, and show them in full what left the page: `run('final_decision.py', ['removed', <ledger>])` prints every dropped item with its reason and every item for another page with that page (ISSUE-112); an item the user wants back is placed again. Items for other pages are written to `_For other pages/<owner page>.md`; query sources no plugin file takes (Search Console, Bing, Autosuggest, PAA, Semrush / Ahrefs) go to `14 - Queries`. **Build the brief from these files:** before Step 4 read every file in full, one at a time, and write each row from the items' full columns (context, intent, recommendations, words on the page), not from item names. B9 closes only when `final_decision.py check <ledger> --brief brief.json --final` is clean: every file present and fresh, no item without its brief row.

### B1 — Inputs, then the saved file (2026-11-15)

Ask Step 0 and Step 1 one question per message. Record every answer the moment it comes, by its key (`python $S/setup_file.py list` prints the 24 keys and their IDs I-01 …):
- answered: `python $S/setup_file.py set <ledger> <key> "<answer>"`; when the answer is a data file, add it to the ledger first (`ledger.py add`) and name that source: `--source "<ledger source name>"`;
- the user skipped it: `python $S/setup_file.py missing <ledger> <key> "<what this limits>"` (and the ledger's `missing_inputs` as before);
- it does not apply: `python $S/setup_file.py na <ledger> <key> "<reason>"`.

After Step 1, run `ids.py init`, then `python $S/setup_file.py build <ledger> --brief brief.json`. It saves `00 - Setup and Inputs` in the Final Decision folder only when (1) every input is answered, missing with its effect, or not applicable, (2) the written file, read back, matches the ledger and brief.json, and (3) every data file's rows add up. Fix what it prints; never write the file by hand. **This file is the Step 2 confirm block:** show it to the user in full, with the ids list, and wait. On their yes: `python $S/setup_file.py confirm <ledger> "<their words>"`, record step 2, close B1. An answer that changes later is set again and rebuilt: the file gets a new version that names what changed, and the user confirms again.

**From B2 on, take every B1 answer from this file only** (read it at the start of each phase and of each new session): the keyword, page, page type, mode, country, competitor changes, what is missing. Do not re-read the chat for them and do not ask again. The data files it names are opened only by the step that uses them.

### B2 — Step 1: SerpApi, USA

Run step 3.0e: `serp_fetch.py "<main keyword>" --gl us --autosuggest --templates` (say the cost first). From `-organic.txt` choose the top 5 ranking pages that answer the query (no directories, forums, video or our own site); show the user the list with positions and wait for the yes; `ledger.py expect`. Add the `-aio.txt` (`--kind aio --sentences`) and show the user the AI Overview cited sources (domain, URL, competitor yes / no). Fetch every competitor, the further centerpiece pages and the cited pages once (`research_tools.py fetch`). Then step 3.2: SERP Analysis with `research_tools.py ngrams` over the fetched texts.

### B3 — Step 2: aio-analyst and citation-analyst

Start both agents in the same message.

**`aio-analyst` (AI Overview only)** with: the `-aio.txt` (or the user's `aio.txt`), our page URL, the project folder, the declared competitors and the ledger source name of the AI Overview. It runs `aio_audit.py` (which scans each cited page whole), reads every cited source at the cited section with its heading path and the paragraphs around it, and returns `aio.json`, the AIO audit xlsx, per sentence `eav`, `corroboration`, `cited`, `place`, `source`, `heading`, `paragraph`, `format`, `position`, `page_zone`, and `AIO Decision.md` with the pattern and logic table. You run `ledger.py aio-import`, `koray_handoff.py "AIO Decision.md" --gpt "AIO Decision"` and its `ledger.py add` lines, and add the EAVs to `facts`.

**`citation-analyst` (ChatGPT, Gemini, Perplexity only)** with: the three engines' answer files from Step 1 item 7b, the `-aio.txt` (for the script's four-engine comparison only, K230), our page URL, the project folder and the declared competitors. It runs `citation_audit.py`, reads each answer line by line and every cited source at the cited section, matches each line to its source sentence, and returns the citation audit files and `LLM Decision.md` (answer-line tables, the pattern / logic / strategy table, not-cited pages, engines compared). You run `koray_handoff.py "LLM Decision.md" --gpt "LLM Decision"` and its `ledger.py add` lines. No answer file from any of the three engines: ask the user once; if none comes, list `LLM Decision` in `missing_inputs` with its effect.

Record 3.8 and close B3.

### B4 — Steps 3 to 6: competitor-reader

Always use the agents: a full read made inline in this conversation fails K234 (U-211), which checks each entry's `engagement`, quoted sub-`intents`, `main_content`, every block in `block_map`, `english`, `understanding`, `intent_match`, `topical_coverage`, `why_rank_words` and `research_files`, and on a version-2 read (`agent_version: 2`) `audience`, `return_to_serp` and `writing_pattern`; on a version-3 read (`agent_version: 3`) also the `must_cover` link of every coverage gap, return-to-SERP question and partly / no sub-intent; on a version-4 read (`agent_version: 4`) also `ngram_use`, each n-gram of the page with its meaning and our use. Start one `competitor-reader` agent per competitor (at most 5), in the same message, each with: the competitor URL and position, the main query, Central Entity name and Topic, the project folder, the path of that competitor's saved text and HTML (`research-data/text/…`), the SERP Analysis, the `-aio.txt` and `AIO Decision.md`, `style_targets.keep_terms` if set, and the extra centerpiece URLs it should read above the fold only. Each agent writes `research-data/competitor-read/<domain>.json` plus its research files and returns the paths. Then you:
- paste each entry into `brief.json` → `competitor_read` exactly as written (K124 measures the text files again, so nothing may be retyped);
- hand off and add every agent file: Context & Perspective (3.4), Entity & Attributes with the triples (3.5), and the Must cover table (`koray_handoff.py "<… - Must Cover.md>" --gpt "Competitor Read" --tag <domain>`); the competitors' KD Terms files go to the topic-researcher in B5;
- record 3.0, 3.4 and 3.5 and close B4. Step 3.0d (`section_read.py`) needs the rows, so `workflow.py next` gives it in B9, right after Step 5.

An AI Overview cited URL is not given to a competitor-reader: the aio-analyst read it in B3.

### B5 — Steps 7 to 9: topic-researcher

Start one `topic-researcher` agent with: the main keyword, Central Entity name, Topic, project folder, and every competitor's Entity & Attributes and KD Terms files. It makes Entity & Attributes from the keyword (Topic mode) and the Merged file with the `## Gaps` table, Frame Semantics from the keyword only, and the KD Terms keyword list merged with the competitors' by `research_tools.py kdmerge`. Hand off and add each file (`"Entity & Attributes"` tag `topic` and `merged`, `"Semantic Triples"` tag `merged`, `"Frame Semantics"`, `"KD Terms"` on the merged file), record 3.6, 3.3 and 3.0a, close B5.

### B6 — Step 10: visual semantics (DevTools)

Run step 3.0f in this conversation (agents have no MCP), all its parts: every competitor, at most 2 further centerpiece pages and our page, each opened in Chrome DevTools MCP and read with `evaluate_script` (`sourcePath` = the extractor copy `devtools_signals.py prep` makes, `filePath` = a result file), desktop, then mobile through `emulate`, each stored with `devtools_signals.py save`; then `devtools_signals.py table` and `devtools.file` in the brief. The script and its result go file to file. The extractor (v2) reads visual semantics (U-216, K239). Open every page's mobile screenshot, write `devtools.visual_review` (U-221) and `devtools.visual_semantics` (centerpiece, layout, buttons, colors, icons, section boxes) for it (K244). Show the user the short `signals.md`. No `chrome-devtools` MCP connected: record 3.0f as not done with that reason.

### B7 — Steps 11 and 12

Ask the user for the main keywords (the keyword file) if not given, run the Keyword Segregator (3.7) into intent-wise clusters, run 3.1 (every source loaded, intake sanity), then decide the centerpiece (3.0b) from every competitor's visual semantics and the top competitors' content. Close B7: every GPT component of the ledger is checked here (U-26).

### B8 — Why They Rank

Write the `why_rank` rows of 3.0c from the data of B2 to B7 (the engine part comes from the aio-analyst's and the citation-analyst's B3 files).

### B9 — Koray pass, then expert pass

1. **Koray pass.** For every B9 step run `python $S/workflow.py step brief <id> --layer koray` (or `next … --layer koray`). Lines that name only expert rules are held back and say so. Build the heading vector and the rows from the Koray rules alone.
   - **Structure checkpoint (after Step 4, 2026-11-03).** Before any row is written, show the user the heading vector (H1 → H2/H3 order, ownership, TOUCH and Do-not-cover per heading) and wait for the yes. Then write the memory note (what is recorded, the next step id, the files) and continue Step 5 in a new session. Rows written on an unapproved vector were rewritten six times on one brief.
2. `python $S/validate_brief.py brief.json --ledger ledger-<page>.json --links links.json --facts project_facts.json --layer koray` until it shows 0 errors.
3. **Expert pass.** Load the `koray-expert` sub-skill and follow it for the B9 steps. An expert addition may not move a heading, change the order or change an ownership the Koray pass decided.
4. Validate with `--layer expert` until 0 errors, then run both passes once more without `--layer`, then close B9.

### Step 7 — brief-verifier, then the user

1. Run Step 7 as printed (`workflow.py step brief 7`), in this order: 1, 1b, 2, 3, 4 reviewer (with its checklist), 4b verify, 5 gate, then 4a judges, then 4c. Nothing changes the brief after the judges, so they never run twice. The judges run **once** (4a): two fresh agents, each with its own half (`judges-packet-1.json`, `judges-packet-2.json`), started in the same message; `judges.py merge`, then `judges.py apply` puts their fixes in; only a half whose judge failed the gold is judged again. Give each judge exactly what `run('judges.py', ['prompt', 'judges-packet-1.json'])` prints, nothing added: the role and method are in the packet (`judge_role.py`), and two judges told different things answer differently. `merge` checks that every verdict shows its parts; the items it lists go back to the same judge, they are not a new round. Then `ids.py check <folder> --stage final` (4c). Item 3b, after the first clean validation: `link_check.py` (U-217, K240), `facts_live.py` (U-218, K241) and the `unknowns` register (U-225, K247); with them `section_value` (U-220), `page_type_fit` (U-226), the claim method fields (U-219), `ymyl_review` on a YMYL page (U-222), the monitor's control (U-224) and the mock-up (U-227).
2. Before you show the six final questions (item 6), start one `brief-verifier` agent with: `brief.json`, the ledger, the project files and the builder's own draft answers in a separate file. It has not seen the build. It answers the six questions itself from the files and the scripts, and lists every place where its answer differs from yours.
3. Fix every real difference, then show the user the six questions with evidence and the verifier's result. Stop and wait for the user's yes. Only then set `final_check_confirmed` and `approved_fingerprint`, build, and deliver (items 7 to 9).

## The article: strategy note first, one cold read last (2026-12-10)

1. **Strategy note, before the first sentence of the draft.** The writer reads the brief and writes 8 to 10 lines in its own words to `strategy-note.md`: who the reader is; the page's main answer; for each engine (AI Overview, ChatGPT, Gemini, Perplexity) which section is written for it (the brief's `Citation Placement` sheet); which section each fact lives in (one home each); where each source is named for the first time (after that the fact is stated without it); and what each expert decides:

| Expert | Decides | Where |
|---|---|---|
| Koray | what is written, in which order | the whole page; Koray wins a conflict (U-138) |
| Slawski | the reader's question | each section's answer |
| Petrovic | the answer sits high | the intro and each section's first sentence |
| King | follow-up questions and format | only where there is a sub-question |
| Barnard | proof and source | where a claim appears for the **first** time |

`draft_check.py score` looks for `strategy-note.md` next to the draft and fails without it, under 8 lines, without all five experts and four engines by name, or with 7 words in a row copied from the brief.

2. **Cold read, after the draft checks and before `draft_check.py score`.** Start one fresh agent with only the article, `strategy-note.md` and the `CR1`-`CR4` entries of `run('draft_check.py', ['template'])`. No brief, no rules, no builder's notes: it reads the page once, top to bottom, as the reader does. It answers all four with a quote from the article, and for a `fail` it quotes the whole paragraph. Put its four entries in `reviews.json`; `score` blocks until all four pass. Rewrite a failed paragraph whole (all its sentences are flagged, so `fixcheck` allows it), then run the cold read again with a fresh agent.

## The reader's journey (B8, before the rows)

Write the journey of this query's reader, for any topic: before, during and after; what they see, need, pay and find; what can go wrong and what is done then. Build it from the Frame Semantics elements, the Essential Predicates of the KD Terms and what the competitors' reviews and first-hand lines describe; never from memory. Give each point the row that owns it, with the topic's verbs and the real detail to show it, in that row's `Non-commodity` or `Answer plan` step. Where the data has no real detail, put the point in the non-commodity questions asked at the B8 to B9 boundary: at most 7 short questions about what people see, feel, ask, get wrong and pay. A point another page owns stays there.

## One page, many queries (B7 to B9, 2026-11-30, any topic)

A page ranks for many queries when each contextual domain of its query network has one home and every query is answered there (L15, L27, L46, L61). `query_network.py` holds the checks K74, K252 to K254 and K255w; its labels are reading decisions, so it never fills one.

1. **Parse (B7, step 3.9).** `run('query_network.py', ['suggest', <ledger>, '<main query>'])` lists candidates from the queries' functional words (for, with, without, after, in, vs …). A query without one (an attribute, type or place) has a domain too: the Keyword Segregator's context label names it (U-30). Read the queries a person asks before and after this one (path, correlative, sequential, L02) in the SERP data.
2. **Table.** `brief.contextual_domains`: `{cd, kd, functional, home, reason}`. KD = the concrete part, CD = the functional part ("for smokers"), never the central entity's name and never a label its section does not use; row 1 (the H1) is nobody's home; the CL goes into each row's `contextual_layer` (`KD … → CD … → CL …`). `home` = row numbers, `OTHER:<url>` (a domain with its own demand or an owner page), or `none` with the reason. A domain no query names may stay when the entity class needs it (zero-volume template attributes, L26-03). Domains searched together as A vs B are one comparison (L30-03); mostly the same queries = one domain, about 80/20 (L46-02).
3. **Labels.** `run('query_network.py', ['sheet', <ledger>, 'brief.json', 'labels.csv'])`, read each query, fill, then `ledger.py set`. `variant` (U-79; `main` is the main query), `cd` (`macro` only for row 1 and only for main, equivalent, canonicalization, translation, generalization), and either `answer` = `Answer plan: "5+ words of that row's step"` or `represented_by` = the canonical query of the same row and domain. `brief.query_variants_none` = exactly the types no query has; tell the user, invent none.
4. **Vector (step 4).** About two headings per domain (L18-04), neighbours together with a bridge between domains (L36-03), weight and format by how often the network asks (L49, L60-04): high demand a section or list, low demand one paragraph or a boolean question. A domain with no query and no class need gets no row.
5. **Words.** Macro terms are page-wide; a domain's own terms live in its own section (L50-01, L68). Predicates and antonyms fit the domain (increases for a benefit, causes for a harm, L35). A red link target's noun gets its short definition here until its page exists (L65-06).
6. **Synthetic query.** Title, H1, URL, the anchors that point here and the schema name the same entity and attribute (U-104).
7. **Competitors (B8).** For each full read say in its `why_rank` rows whether it ranks by its content or by its authority and links; the benchmark for the rows is the one that ranks by content (L62-02). Koray answers the hard, authority-owned topics first to be classified with those sites (L29); do not plan the page only for the easy queries.

`run('query_network.py', ['check', <ledger>, 'brief.json'])` shows what is open. K252 to K254 warn during the build and fail at the final check. After the draft, D21 asks it to answer every canonical query, and D25w reads whether each section kept its own terms. No check can promise a ranking.

## Sources (2026-11-30, any topic)

Before a row says what a source says, save its whole page (`ingest_page`) and read it to the end. Record it in `brief.source_reads`: `{sentence, source, url, file, quote, read, limits, ours}` (K250: the quote is on the saved page, every number of the sentence is in the quote). `limits` is what the page says against or around the claim; a limit that changes the answer goes into the row. Never from a snippet, an AI answer, another site or memory. A source that cannot be read is left out or marked VERIFY and not written.

**Claim cards (K251).** Cut a card for every claim from the pages as they are read (`run('claim_cards.py', ['cut', 'cards.json', …])`: the script copies the words, `about` says in the page's words what they are about). Set `brief.claim_cards` to the file and `brief.claims_map` to the records of the rows' claim sentences. Own data is a saved file whose first line says who and when. A reviewer's "no source" finding is closed only by naming its card.

## Trust signals (2026-11-30, any topic; U-124, L28-02, U-03 unchanged)

Ask at B1 and write into `page`: `author` (a real person), `author_page` (URL), and `reviewer` when an expert will read the page (K256; every page has an author, not only YMYL). Ask the owner whether that expert will really read the finished draft: a brief never plans "reviewed by X" for someone who gave data but will not read it. First-hand data goes into `non_commodity` in the owner's words; W62 traces each one to the draft. After the draft, `trust_check.py` (D26, W62) asks for the saved words of each named person, the expert's filled sheet, the AI line, and Google's own questions. No check can see whether someone truly read it: their message and the user's word are the proof.

## Placing and answering (2026-11-30)

- **No default row.** `run('ledger.py', ['place', <ledger>, 'brief.json', 'place.csv'])` offers a row only where the row clearly names the item. Read every line; an empty one is placed by reading it, sent to `OTHER:<url>`, or dropped with its reason. Write the decisions with `run('ledger.py', ['set', <ledger>, 'place.csv'])`; inputs the user does not have with `run('ledger.py', ['missing', …])`. Never write a placement script of your own, and never ask the user to paste one.
- **Must cover is quoted (K116).** Every must-cover item placed in a row has `answer` = `Answer plan: "5+ words of that row's step that cover it"`. A step's name alone fails. A quote that shares no word with the item needs `answer_why`. One quote carries at most 3 items. Write the row first, then the answer; an item the row does not cover changes the row, or is dropped with its reason.
- **Competitor Context & Perspective, item by item (K260, ISSUE-153).** `place.csv` shows each C&P item's `competitor_heading`. A Context, Intent covered, Angle or Addition item that is a paragraph intent of a heading our page has goes to the row that covers that heading's intent, and that row's Section job, Answer plan, Passage or First sentence says it (add it to the step first if it does not); its `answer` quotes that step: `Answer plan: "5+ words of the step"`. Only true background stays REF (a byline date, a table of contents, a forecast source's name), OTHER or Drop, each with its **own** reason that names the item. One reason written for many items fails K260 and the ledger gate.
- **Cluster context and perspective shape the plan (K262, ISSUE-154).** For each Keyword Segregator cluster placed in a row, write its context and perspective into that row's Section job, Answer plan or First sentence: what is answered first, and for whom ("for the reader choosing dates, answer early against late in the month first"). A `Cluster context and perspective` line appended at the end is only a note: K262 fails it.
- **After the judges**, a change the user decided is recorded in `brief.judges.changes` `[{"where": "row 4" | "<rule id>" | "extractions", "by": "user", "reason": "<the user's words>"}]`; K187 then needs no new round. Any other change after the judges fails K187 and is named there. Change the row text itself with `run('judges.py', ['edit', 'brief.json', 'edits.json', '--reason', '<the user\'s words>'])` (`[{"row": N, "old", "new"}]`, the same guards as a judge fix); it records each changed row in `judges.changes`. Never edit brief.json by hand.

## Agents never touch the ledger

Agents write only their own files and return them (the cold-reader writes only its record). Only this conversation runs `ledger.py add`, `ledger.py aio-import`, `record_step.py`, `workflow.py close`, `rule_lock.py` and the builders.
