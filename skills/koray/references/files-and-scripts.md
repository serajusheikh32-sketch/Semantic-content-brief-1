<!-- Moved word for word from the single-skill SKILL.md (2026-10-30) when the skill became the koray-seo plugin. In the plugin, `scripts/` and `references/` mean this core folder: ${CLAUDE_PLUGIN_ROOT}/skills/koray/. -->
# Reference files and scripts

## Reference files

| File | Read it when |
|---|---|
| `koray-map/references/map.md` | building or updating a topical map |
| `koray-brief/references/brief.md` | building or updating a content brief |
| `references/engine-patterns.md` | what AI answer engines were seen to cite, each pattern with its status and date (U-201): read at brief Step 4, and update it after every engine capture |
| `references/sources.md` | someone asks where a rule comes from, or the transcript, the registry and an AI summary disagree |
| `references/ranking-research.md` | before Why They Rank, and whenever you tell the user why a page ranks or how to rank (Google systems, patents, DOJ record, leak, 2025–26 updates, AI Overview citation data, each with its evidence level) |
| `references/transcripts/` | before telling the user what Koray said: grep the lecture's file and quote the timestamp |
| `koray-brief/references/research/README.md` (brief) or `koray-map/references/research/README.md` (map), only the chosen path's | at Step 1 section C of the map or the brief: the built-in research steps that make the GPT inputs (U-137), their order, and the hand-off to the ledger; then each step's own file in that folder |

## Scripts

Run them from this skill's `scripts/` folder; do not rewrite or hand-edit them, and never build an .xlsx by hand. They need `openpyxl`.

| Script | Job |
|---|---|
| `koray_rules.txt` | the rule registry |
| `aio_audit.py` | trace each AI Overview sentence to the cited passage it came from: page, heading, format, position, shared phrases, Google's `#:~:text=` highlight, open slots; writes an AIO-Audit .xlsx. Reads only the text and links the user copied from their own search; it never queries Google |
| `check_coverage.py` | registry is complete and every named check exists |
| `setup_file.py` | brief phase B1: saves `00 - Setup and Inputs` (every input with its ID) after the checklist, read-back and row-count checks, records the user's yes; B1 closes only with it |
| `final_decision.py` | writes one small file per plugin into the Final Decision for Content Brief folder when a brief phase closes; checks them before the brief is delivered |
| `trace_view.py` | one offline HTML page (`Trace - <topic>.html`) of every ledger item: source, Final Decision file, used in which row and heading, dropped (reason), other page (which), the competitor paragraph (block) and, with `--draft`, the draft paragraph that carries it; reads only, writes that one page |
| `scripts/language_level.py` | a page's language, sentence length, Flesch-Kincaid grade, CEFR band estimate and advanced words (competitor read, U-84); with `--target B1-B2` it lists what to simplify in our draft (U-86) |
| `why_rank.py` | the Why They Rank check and sheet shared by both paths; holds each ranking system's evidence level |
| `scripts/ledger.py` | read source files, split GPT outputs into their sections, track every item, gate, build the Data Ledger workbook |
| `validate_map.py`, `build_map.py` | check and build the map; write ownership, pages and links files |
| `validate_brief.py`, `build_brief.py` | check and build the brief; compare its links with the map |
| `workflow.py` | one path, one step at a time: each step's text with the rules it names and the rules `step_rules.json` assigns to it; `next` gives the first step not recorded whose prerequisites are done; `check [path]` proves no line, step or rule of a path is left out, and fails while any rule appears only at the final review (U-134) |
| `layers.py` | splits every rule and script check into the Koray layer or the AIO / LLM expert layer, so the two are checked in separate passes; `check` proves no check is shared |
| `step_rules.json` | the working step of every rule the workflow text does not name by ID; changes no rule wording |
| `search_data.py` | brief step 3.0e: our site's GSC and Bing queries for the topic, our pages already shown for it, the competitors' SERP positions (U-132, K166) |
| `devtools_extract.js` + `devtools_signals.py` | brief step 3.0f and audit step A11 (extractor v2 adds the visual semantics read, U-216; `--control <url>` adds a control page, U-224); brief step 3.0f: the function run with Chrome DevTools MCP `evaluate_script` on each ranking page and ours (desktop, mobile), then `save` / `block` / `table`: the signal table with the SERP evidence (title rewrite, bold words, snippet heading, featured snippet), baseline / upper patterns and our gaps (U-215, K238) |
| `link_check.py` | brief Step 7 item 3b (U-217, K240): opens every planned link (row connections and the page's links.json), reads status, final URL, title, H1 and headings, and lists links that fail, redirect or whose anchor shares under half its words with the target; writes `research-data/link-check.json` |
| `facts_live.py` | brief Step 7 item 3b (U-218, K241): reads the site's own live pages for every first-party number of the brief and marks each reading same or differs; writes `research-data/facts-live.json` |
| `extraction_checks.py` | 24 lecture review rules decided by script from the brief and its `extractions` (K167–K186): the AI copies the spans, Python checks them and decides (U-135) |
| `expert_checks.py` | the measurable part of the expert-layer rules (U-139 to U-207): brief K188–K230, map A35–A50, audit gate G01–G11; run by validate_brief.py, validate_map.py and audit_gate.py, never on its own |
| `rule_tiers.py` | every rule's tier: hard (facts, safety, ownership; locked by script), default (structure; decided in the brief's rows) or soft (style; the editor's judgment). `card` prints the 16 hard rules the writer keeps in view while writing; nothing is removed, the tier only decides the step (U-204) |
| `citation_audit.py` | how Google AI Overview, ChatGPT, Gemini and Perplexity cited, one method for every niche (U-207). For each answer line it gives the source and type, the words taken, the heading, the format, the top/middle/bottom place, the EAV triple, the sentence pattern and why it was likely picked. Then each engine's pattern and a comparison; brief item 7b, K230. A file in the AI Overview form (QUERY: and AIO:, no ENGINE line) is named Google AI Overview by its form; `s_line` is the file's own S-number (`line` is the running sentence count) |
| `draft_check.py` | the Check step of Plan → Write → Check → Fix (U-204): `check` runs D01–D11 and D14–D17 (entity name per section, brand count, sentence openings, keyword density; U-214) on a .md or .docx draft (fact lock, repeated numbers and phrases, short answer, table leads, list shape, announcement bridges); `template` prints the reviewers' checks; `score` gives each expert 0–10 and gates at 8 each (D12); `fixcheck` proves the Fix step changed only the flagged sentences (D13) |
| `judges.py` | judges, one round: the packet is split into two halves, each judged once by its own fresh agent with hidden gold items; a half under 95% on its gold is judged again alone; judges write the fix with each disagreement and `apply` puts safe fixes into the brief (no number, fact, link or heading); the rest goes to the user (U-136, K187) |
| `ids.py` | an ID for every step (ST-nn, AR-n) and every data file (D-nn) in `ids.json`: `init` lists them at the start, `scan` adds new files, `done` / `waive` / `data --not-used` close them, `check --stage final` or `--stage article` proves none is open (U-210, K233) |
| `process_checks.py` | brief checks K233–K237w: IDs reconciled, competitor reads by agents with engagement and quoted sub-intents, verbatim AI answers, the rule review is this brief's own (U-210 to U-213) |
| `audit_gate.py` | the SEO audit gate: every step A1–A10 with its files, every SEOmator fail and robots/sitemap note a finding, the report names every file (U-133) |
| `research/research_tools.py` | the research steps' page fetch (raw HTML + heading-tagged text), n-gram counts and term coverage (U-137) |
| `research/koray_handoff.py` | a research step's Markdown → one sheet per GPT component, and the `split` / `add` commands to run (U-137) |
| `research/md_to_xlsx.py` | the user's readable workbook per competitor, a tab per research step (U-137) |

If a check fails, fix the map or the brief — not the script. If the user wants a threshold changed (for example the 5-link limit), it is one constant at the top of both validators plus rule U-19; change it only on the user's instruction and tell them it was changed.
