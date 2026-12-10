---
name: koray-map
description: "Topical map path of the koray-seo plugin: nodes, ownership, URLs, titles, links and priority, built phase by phase M1 to M4 and gated at Step 10, delivered as the Topical Map .xlsx plus ownership, pages and links files. Use after the koray skill routed to Topical Map, or when the user says topical map banao, site architecture, cluster map or map update karo."
---

# Koray topical map (path `map`)

**koray-seo 3.0.0:** if no session is started yet, call `start_path("map", "<project folder>")` first; then run every `python $S/<script> <args>` of this path as the koray MCP tool `run(script="<script>", args=[...])`. The orchestrator's "Layer 2" section has the other tools. A direct `python $S/…` in Bash is blocked. A resumed or restarted session has no project in the server yet: call `start_path` again with the same path and folder (safe, it keeps the lock); `status` shows whether a session is active. Before each phase close and the final gate, call `gap_check()` and read only what it lists.


Load the `koray` skill first if it is not loaded: its core folder (`$K`, `$S`), its first question and its rules apply here. The procedure is `koray-map/references/map.md`, printed one step at a time by `workflow.py`. **This path reads only its own folder** (`koray-map/`: the procedure and its `references/research/` copy of the user's plugins, with `README.md` as the order and the Ontology Builder) and the koray core; never open `koray-brief/` or `koray-audit/`, and never start a brief agent (aio-analyst, citation-analyst, competitor-reader, topic-researcher, brief-verifier).

## Start

1. `python $S/workflow.py step map common`, then `python $S/workflow.py phases map`.
2. Read `$K/references/data-intake.md` once (project folder, data intake protocol, GPT components, three filters, three types).
3. Ask for the project files the user already has. A map update is applied inside the existing main map sheet, never as a new separate sheet.

## The loop

1. `python $S/workflow.py next map ledger-map.json` (add `--layer koray` in phase M4, see below).
2. Do the step exactly as printed, with its rules.
3. `python $S/research/record_step.py ledger-map.json <id> "<title>" true|false "<note>"`.
4. When a phase's steps are all recorded: `python $S/workflow.py close map ledger-map.json <phase> --map map.json`.

## Phases

| Phase | Steps | Rule blocks printed |
|---|---|---|
| M1 Inputs and setup | 1, 2 | both (the expert setup keys of Step 2 are inputs) |
| M2 Data collection | 3.1–3.8 | both: every source is read once |
| M3 Analysis | 3.9–3.13 | both |
| M4 The map | 4–9 | Koray first, expert after |
| Step 10 | review, validate, build | all |

**M4 — Koray pass, then expert pass.** Run each M4 step with `--layer koray` first: nodes, hierarchy, URLs, titles (the best of Koray's five title techniques per page, chosen by you, not left to the user), ownership and links come from the Koray rules alone. Validate with `python $S/validate_map.py map.json --layer koray` until 0 errors. Then load `koray-expert` for the M4 steps, validate with `--layer expert`, run both passes once more, and close M4.

Visual semantics steps belong in the brief, never in the map.
