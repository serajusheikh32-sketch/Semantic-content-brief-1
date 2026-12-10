---
name: "koray"
description: "Koray Tuğberk Gübür's Semantic SEO framework (lectures 1–85) plus visual semantics, AEO/GEO (AI Overviews, ChatGPT), ranking research and four experts' rules (Slawski, Barnard, Petrovic, King), one plugin, three paths: TOPICAL MAP (nodes, ownership, links), CONTENT BRIEF (5-column .xlsx, NEW or UPDATE, with Search Console, Bing and SERP data) and SEO AUDIT (SEOmator crawl, speed, GSC, Bing, robots, AI bot access, brand SERP, gated report). Map and brief show why competitors rank; briefs use simple B1-B2 English. Use whenever the user asks for a topical map, site architecture, cluster map, content brief, Koray or semantic brief, heading structure, blog update brief, why competitors rank, or a site, SEO or technical audit — including Hinglish asks like topical map banao, content brief banao, brief likho, purana blog update karna hai, competitor kyu rank kar raha hai, site audit karo — even with only a keyword or a URL. Asks first which of the three to do, then runs only that path, step by step."
---

# Koray Semantic SEO — orchestrator

This skill is the entry point of the koray-seo plugin. It asks one question, then hands the work to one sub-skill. It holds the **shared core** that every sub-skill uses, so the paths never drift apart: one rule list (`scripts/koray_rules.txt`), one ledger, one set of checkers, one lock.

Talk to the user in Hinglish. Write the map and the brief in English.

## Core folder

Every sub-skill and agent runs the scripts of this folder. Set the paths once per session:

```bash
K="${CLAUDE_PLUGIN_ROOT}/skills/koray"; S="$K/scripts"
# if CLAUDE_PLUGIN_ROOT is empty: K="$(dirname "$(dirname "$(find / -path '*skills/koray/scripts/workflow.py' 2>/dev/null | head -1)")")"; S="$K/scripts"
```

Wherever a reference file says `scripts/x.py` or `$S/x.py`, it means `$S/x.py`; `references/…` means `$K/references/…`; a path that starts with `koray-brief/`, `koray-map/` or `koray-audit/` is relative to the skills folder (`$K/..`). Do not rewrite, hand-edit or copy the scripts. They need `openpyxl`.

## Layer 2: the koray MCP server (3.0.0)

The plugin has three layers, as REA has: **instructions** (these skills, the agents, the workflow files and the rule
list, all unchanged), the **koray MCP server** that runs every command and keeps the record, and the **engines** (the
fetch scripts and the new data sources below). Only how a command is run changed: the steps, their order and every
rule are the same.

- **Start:** after the first answer, call `start_path("<brief|map|audit>", "<project folder>")`. The
  session is then locked to that path: the server refuses another path's script, step or folder (U-134), and a step of
  a later phase while an earlier phase is open (U-209). A resumed or restarted session: call `start_path` again, same
  path and folder (safe).
- **Every script:** every `python $S/<script> <args>` in a workflow, skill or agent file is run as the tool
  `run(script="<script>", args=[<args>])`, e.g. `run("workflow.py", ["next", "brief", "ledger.json"])`, and
  `$S/research/record_step.py` is `run("research/record_step.py", [...])`. A direct `python $S/…` in Bash is blocked by
  the plugin's guard, and so is any hand edit of `ledger.json`, `ids.json`, `evidence.json` or the rule files.
- **Evidence:** every tool call is recorded in `<project>/.koray/evidence.json` (E-0001 …) with the hash of every
  file it read or wrote. A tool answers with a short summary and the Evidence id; read the rest with
  `evidence_view(evidence_id, offset)` instead of running the script again. `status` shows the path, the last ids and every
  engine's state.
- **Pages:** `ingest_page(urls=[…])` fetches through Firecrawl when FIRECRAWL_API_KEY is set (the page text never
  passes through the conversation), else through the urllib fetch, and makes the heading-tagged text with
  `research_tools.py html2text`; `ingest_page(files=[…])` takes HTML the user or the browser saved.
- **Competitor read:** the competitor-reader calls `prepare_competitor` once (cut, blocks, English level, entity
  relevance, n-grams in one packet) and `block_check` before it writes (only the blocks still missing are read again).
- **LLM answers:** `ingest_llm_answer` saves an answer copied from ChatGPT, Gemini or Perplexity (or read in the user's
  own browser) as an answer file; `fetch_llm_answer` gets an API answer (gemini and perplexity free; openai and
  dataforseo paid, off until their key is set, and only with `confirm_cost=True`).
- **New engines (data and cross-checks, never a decision):** `salience` (TextRazor entity relevance),
  `semantic_groups` (same-meaning groups for the merges the workflow asks for; nothing is removed) and `intent_check`
  (lists keywords the Segregator put in a cluster they do not sit closest to; the Segregator output stays the source).
- **Bug notes.** A crash of a script is noted by itself. When a check flags correct text, passes wrong text, or contradicts a rule, another check or the user's words, call `note_bug(where, what, expected, got)` at that moment and go on: never change the text, the rule or the check to get past it. At the start of a session and at the hand-over, `run('bug_log.py', ['list'])` and tell the user the open bugs. A page's own failed check is not a bug of the tool.
- **Nothing missed, nothing read twice:** before every `workflow.py close`, before the pre-build gate (U-22) and before
  Step 7 / Step 10 / the audit report, call `gap_check()`. It lists what this path still lacks, each gap with its own
  text and where it sits: ledger items not yet placed (source and row), GPT sections not in the ledger (with the section
  file), steps not recorded, open data IDs, competitor blocks not in `block_map`, audit-gate problems. Read **only**
  what it lists, never the whole file again; then call it again until `missing: 0`. Its `unknown` list (missing inputs,
  pages not fully read, refused or failed calls, engine fallbacks) and `inferred` list (DevTools patterns, API answers)
  go into the user's final check as they are. It adds no rule: the existing checks decide what is missing.
- **DevTools:** for each page of step 3.0f, `devtools_record` keeps its status (full / partial / blocked, with the
  reason), what was measured and what was read into it, with the hash of its files. Look at all the screenshots of the
  step together and write each review straight away.

## First question — always

Ask before anything else, as three tappable options when an options tool is available:

> **Kya karna hai: Topical Map, Content Brief ya SEO Audit?**

| Answer | Load this sub-skill | Its workflow file |
|---|---|---|
| Topical Map | `koray-map` | `koray-map/references/map.md` |
| Content Brief | `koray-brief` | `koray-brief/references/brief.md` |
| SEO Audit (ours or a competitor's) | `koray-audit` | `koray-audit/references/audit.md` |

Skip the question only when the user has already said which one. Then load only that sub-skill and run only that path (U-134). **Each path owns a folder and reads only it (2026-11-14):** a brief reads `koray-brief/`, a map reads `koray-map/`, an audit reads `koray-audit/`, plus this core folder's scripts and shared references. Never open, list or run anything in the other two paths' folders: not their procedure, not their research files, not their sub-skill. The user's plugins exist as one copy in `koray-brief/references/research/` and one in `koray-map/references/research/` (kept identical by a test); the Ontology Builder exists only in the map's folder.

## Rules every path keeps

- **One step at a time (U-134).** `python $S/workflow.py step <path> <id>` prints the step's text with its rules; `python $S/workflow.py next <path> <ledger.json | audit.json>` prints the first step not yet recorded. Follow that text exactly. Never describe a rule from memory.
- **Record every step** with `python $S/research/record_step.py <ledger.json> <id> "<title>" true|false "<note>"`; never hand-edit the JSON. The gate refuses a path with a required step missing.
- **Phases are locked in code (U-209).** `workflow.py close <path> <ledger> <phase> --brief brief.json | --map map.json` records a phase only when its checks pass. Never write a `phase:` entry by hand.
- **Two passes, Koray first.** Koray decides meaning, structure, order and ownership. The AIO / LLM expert layer (U-138 to U-207) runs afterwards, inside those limits, through the `koray-expert` sub-skill. No script check belongs to both layers (`python $S/layers.py check`).
- **Only the orchestrating conversation writes the ledger.** Agents (`competitor-reader`, `citation-analyst`, `brief-verifier`) write their own files and return them; the main conversation adds them with `ledger.py add`, records steps and closes phases.
- **Cite the ID.** When you tell the user "this is a rule", give its ID and read its line first (`grep "^L23-" $S/koray_rules.txt`). A number the skill adds is a skill threshold, never Koray's rule. Before saying what Koray said, grep the lecture's file in `references/transcripts/` and quote the timestamp.
- **Never invent data.** AI Overview, Autosuggest, PAA, Related Searches, keyword exports and GSC data come from the user's own tools or the fetch scripts. Never generate, guess or "reconstruct" them.
- **No draft without a validated brief.** `validate_brief.py brief.json --final` with 0 errors writes `brief.validated.json`; never write around it.
- **The rules are locked one way** (`scripts/koray_rules.lock`, `scripts/rule_lock.py`). Run `rule_lock.py approve` only after the user said yes to the listed changes.

## How to ask

One question per message, in the workflow's order, each with one short example answer and marked mandatory or optional. Wait for the answer. Do not ask again for anything already in the conversation, in memory or in the project folder — say "already have: …" in one line and move on. If the user skips an item, list it once later with what it limits.

## Live data by API (U-125)

The fetch scripts write files; the ledger reads them like the user's own. Before a fetch, say its cost. Full table, logins and rules: `references/live-data.md`.

| Script | Gives |
|---|---|
| `serp_fetch.py` | AI Overview with links, PAA, Related Searches, Autosuggest, organic URLs (`SERPAPI_KEY`) |
| `gsc.py` | Search Console pages, queries, index status |
| `bing.py` | Bing queries, pages, crawl state, links, submit (U-130) |
| `entity_check.py` | Knowledge Graph, Wikidata, Root / Rare / Unique suggestion (U-129) |
| `pagespeed.py` | lab scores and Core Web Vitals (audit only) |
| `search_data.py` | brief step 3.0e: our GSC and Bing queries, our pages shown, competitors' positions (U-132) |
| `site_audit.py` | SEOmator technical audit, ours vs a competitor's (U-131) |
| `ai_access.py` | audit step A9: raw HTML as each AI bot sees it |
| `audit_gate.py` | the audit's gate (U-133) |

No login on this machine: the script stops with a message; ask for the user's file instead.

## Where everything lives

| File (in `$K`) | Read it when |
|---|---|
| `references/run-protocol.md` | the full original run protocol and gates, word for word |
| `references/rule-list.md` | how the rule list, the lock and the two layers work |
| `references/data-intake.md` | map or brief: project folder, data intake, GPT inputs, three filters, three types |
| `references/live-data.md` | before any fetch script |
| `references/files-and-scripts.md` | which reference file or script does what |
| `references/expert-rules.md` | the expert pass (`koray-expert`) |
| `references/transcripts/` | before telling the user what Koray said |

When a workflow file points to a SKILL.md section that is not above (data intake protocol, the GPT components, the three filters, the three types, the gates, live data by API, project folder, scripts), that section now lives word for word in the reference file of this table.

If a check fails, fix the map or the brief, not the script.
