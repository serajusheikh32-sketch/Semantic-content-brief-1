---
name: koray-expert
description: "AIO / LLM expert pass of the koray-seo plugin (Slawski, Barnard, Petrovic, King; rules U-138 to U-207): adds what Koray does not already cover for AI Overview, AI Mode, ChatGPT, Gemini and Perplexity citation, after the Koray pass of a brief (phase B9) or a map (phase M4) is clean. Use only when koray-brief or koray-map sends you here."
---

# Expert pass (U-138 to U-207)

**koray-seo 3.0.0:** if no session is started yet, call `start_path("brief", "<project folder>")` first (the path the brief or map runs on); then run every `python $S/<script> <args>` of this path as the koray MCP tool `run(script="<script>", args=[...])`. The orchestrator's "Layer 2" section has the other tools. A direct `python $S/…` in Bash is blocked. A resumed or restarted session has no project in the server yet: call `start_path` again with the same path and folder (safe, it keeps the lock); `status` shows whether a session is active.


Load the `koray` skill first if it is not loaded. Run this pass only after the Koray pass of the same phase validates with 0 errors (`validate_brief.py … --layer koray` or `validate_map.py … --layer koray`). Read `$K/references/expert-rules.md` once at the start of the pass.

## One goal, one job each

The experts help Koray toward one goal: cited in AI Overviews and LLMs, ranking on Google and Bing. They add only what Koray does not already cover, inside the same rows or nodes.

| Layer | Decides | Never decides |
|---|---|---|
| Facts (owner data, official sources) | which value is right | — |
| Koray + Slawski | entity, ownership, headings, order | — |
| Petrovic, King, engine patterns (packaging) | short answer, list shape, table placement, where a number sits | a heading, an order, an ownership |
| Barnard (trust, mostly off-page) | entity, brand, proof, corroboration tasks | page structure |

A disagreement is settled by this layer test (`references/expert-rules.md`, Precedence). The first attempt is always a solution that satisfies both; the reason goes in the rule's review note. A lecture rule or an earlier user rule is never edited to make room.

## How to run it

1. For each step of the phase that has expert rules, run `python $S/workflow.py step <brief|map> <id> --layer expert`. It prints the step text and only the expert block.
2. Apply each expert rule inside the rows or nodes the Koray pass built. Fill the brief's `expert` block (or the map's expert node fields) that the K188–K230 / A35–A50 checks read.
3. Engine patterns (`references/engine-patterns.md`, U-201): a **confirmed** pattern is applied in a row or the brief says why it does not fit the page; an observed or stale one is a suggestion. Each pattern came from one niche; say so when you apply it.
4. Validate with `--layer expert` until 0 errors. If a fix would move a heading, change an order or change an ownership, stop: that is a Koray decision. Write the conflict in the rule's review note instead.
5. Hand back to `koray-brief` or `koray-map`, which validates both passes together and closes the phase.

## Checked apart

The Koray pass and the expert pass are checked apart, never in one mixed list (`python $S/layers.py check`). Every rule still runs: the validators fail while any expert rule of the phase has no record.
