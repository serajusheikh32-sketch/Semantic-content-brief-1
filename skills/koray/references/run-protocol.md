<!-- Moved word for word from the single-skill SKILL.md (2026-10-30) when the skill became the koray-seo plugin. In the plugin, `scripts/` and `references/` mean this core folder: ${CLAUDE_PLUGIN_ROOT}/skills/koray/. -->
# Run protocol (all three paths)

The single skill's original title and introduction, kept word for word:

# Koray Semantic SEO — Topical Map, Content Brief and SEO Audit

One skill, three paths (the SEO audit was added on 2026-10-20), one rule list. The map and the brief used to be separate skills with separate rule lists; they drifted apart (the map planned links the brief's checker rejected, a filter was applied with two of its three parts). Everything here exists to stop that: one registry, one set of checkers, one project folder, and a ledger that accounts for every row of data the user gives.

## First question — always

Ask before anything else, as three tappable options when an options tool is available:

> **Kya karna hai: Topical Map, Content Brief ya SEO Audit?**

- **Topical Map** → path `map` (`koray-map/references/map.md`).
- **Content Brief** → path `brief` (`koray-brief/references/brief.md`).
- **SEO Audit** (our site or a competitor's) → path `audit` (`koray-audit/references/audit.md`).

Skip the question only when the user has already said which one. Then run only that path, one step at a time (U-134):
1. `python scripts/workflow.py step <path> common` once, then `workflow.py steps <path>` for the list of required steps.
2. Before each step, `python scripts/workflow.py step <path> <id>` (or `workflow.py next <path> <ledger.json | audit.json>`, which prints the first step that is not yet recorded and whose prerequisites are: brief 3.0c Why They Rank waits until the GPT outputs of 3.1 to 3.8 are in the ledger). Follow that text exactly, with the rules it prints: review rules in full, script-checked rules by ID. Every rule of the path, lecture, user and expert alike, is printed at the step that applies it (the step's own text, plus `scripts/step_rules.json` for rules the text does not name), so apply each one there; the final review only records them, it is never the first time a rule is used. When the text points to another section (Step 5.8, the Gap check, SKILL.md), print that section too before acting on it.
3. Record the step in the ledger's (or the audit manifest's) `steps_done` when it is done, or `done: false` with the reason: `python scripts/research/record_step.py <ledger.json> <id> "<step title>" true|false "<note>"` (never hand-edit the JSON). Brief Step 5 is recorded sub-step by sub-step (5 and 5.1 to 5.15). The gate refuses a path with a required step missing, so a step is never skipped silently.
4. **Phases and locks (U-209).** The map and brief steps run in phases, each with one job (`python scripts/workflow.py phases <path>`). Brief (the user's 12-step order, 2026-11-13): B1 inputs → B2 SerpApi USA: top 5 competitors, AI Overview cited sources, one fetch, SERP Analysis → B3 AI Overview citations first (aio-analyst, AIO Decision) with the three LLMs beside it (citation-analyst, LLM Decision) → B4 competitor read by agents (every block, English level, Context & Perspective, Entity & Attributes, Triples, KD terms, Must cover) → B5 topic research by the topic-researcher (Entity & Attributes from the keyword with the gaps, Frame Semantics from the keyword only, KD Terms merged) → B6 visual semantics in DevTools → B7 Keyword Segregator, then the centerpiece → B8 Why They Rank → B9 the brief → Step 7. When a phase's steps are recorded, `workflow.py close <path> <ledger> <phase> --brief brief.json` (or `--map map.json`) runs its checks in code and records it only when they pass; `next` shows no step of a later phase until then, and the validators fail while a phase is open (K232, A51). Never write a `phase:` entry by hand.
5. **One team, one job each.** Koray decides structure (headings, order, ownership); the AIO / LLM experts add only what Koray does not already cover, inside the same rows; data collection, API data and citation analysis each stay in their own phase. A disagreement is settled by the layer test in `references/expert-rules.md`, never by two roles writing the same thing.
The other paths' files and rules are not read. Read the rules a step names from its output or the registry before you state them — never describe a rule from memory. Reading the whole workflow file at once is still allowed when the user asks; it changes nothing that is checked.

## How to ask

One question per message, in the workflow's order, each with one short example answer and marked mandatory or optional. Wait for the answer. Do not ask again for anything already in the conversation, in memory or in the project folder — say "already have: …" in one line and move on. If the user skips an item, list it once later with what it limits.

The AI Overview, Autosuggest, PAA, Related Searches, keyword exports and GSC data come from the user's own tools, or from the skill's fetch scripts when their login exists (U-125, below). Never generate, guess or "reconstruct" them: invented data would replace real data.

The Custom GPT outputs are now made inside the skill by the **built-in research steps** (U-137; the chosen path's own `references/research/README.md`: `koray-brief/…` for a brief, `koray-map/…` for a map, never the other path's): from the user's keyword list with volume, the competitor URLs that rank in the USA and the home pages of the AI Overview's cited sites, plus the fetch scripts' files. Do not ask the user for GPT files any more; ask for those three inputs, run the steps in the README's order, and hand each output to the ledger with `scripts/research/koray_handoff.py` (then `ledger.py split` and `add`, as U-26 and U-27 always required). If the user still sends a GPT file of their own, it is read exactly as before.

## Gates

- **Pre-build gate (both paths).** Just before building, show the user the gate block (`ledger.py gate`): per source how many items came in and where they went, which steps were done, which inputs are missing and what that limits. Wait for the user's yes. The builders refuse to run without it.
- **Competitors are checks, not evidence (U-46).** A competitor may confirm a value in the fact register; the writer is never told to name a competitor in the article.
- **Final six questions (brief path).** Before handing over a brief, answer the six final questions with evidence and wait for the user's confirmation (`koray-brief/references/brief.md`, Step 7).
- **Every source traced (C07, C08).** `check_coverage.py` fails when a patent, ranking system, GPT component or U rule has no source entry in `references/source_map.json`, or a paragraph of `references/source_ledger.json` is undecided.
