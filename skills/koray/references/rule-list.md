<!-- Moved word for word from the single-skill SKILL.md (2026-10-30) when the skill became the koray-seo plugin. In the plugin, `scripts/` and `references/` mean this core folder: ${CLAUDE_PLUGIN_ROOT}/skills/koray/. -->
# One rule list

## One rule list

`scripts/koray_rules.txt` is the only rule list: every rule of lectures 1–85 plus the user's methodology (U-xx), each with an ID (`L23-02`), a scope (M map, B brief, T writer text) and how it is enforced (`auto:<check>` or `review`). The map path applies M rules, the brief path applies B rules; rules tagged for both are written once, so the two paths cannot read them differently.

Three honesty rules about it:
- **Cite the ID.** When you tell the user "this is a rule", give its ID and read its line first (`grep "^L23-" scripts/koray_rules.txt`).
- **Lecture rule vs skill threshold.** Some lecture rules give no number ("links are few and spaced"). Where the skill adds a number (at most 5 linked main-content H2s), call it a skill threshold, never Koray's rule.
- **Check the transcript.** Every lecture rule was checked against the audio transcripts in `references/transcripts/` (one file per lecture, `L01.txt` … `L85.txt`, each line with its timestamp; `INDEX.md` lists them). Before you tell the user what Koray said, grep that lecture's file for the rule's words and quote the timestamp. The transcripts are audio only, so a rule may also rest on what was on screen. Never bend a lecture rule to make a check pass. Where the transcript, the registry and an AI summary disagree, `references/sources.md` says which one the registry follows and why.

**Expert layer under Koray (U-138 to U-207, `references/expert-rules.md`).** Four experts' strategies are rules too: Bill Slawski, Jason Barnard, Dan Petrovic and Mike King. They cover AEO/GEO, which means being retrieved, extracted and cited by AI Overviews, AI Mode, ChatGPT, Perplexity and Copilot. Examples: slots and follow-up questions, the format each sub-query needs, scope sentences and a limits row, front-loaded answers, the Entity Home and its schema, AI bot access, brand SERP and AI fact audits, and AI visibility as a rate with a range. They add to the lecture rules and never replace one (U-138): the lecture rule or the earlier U rule wins, the map decides boundaries and ownership, and a disagreement is written in the rule's review note. Each path's steps name its expert rules, and every review rule is recorded at the final review as before. The audit has two more steps, A9 (AI access) and A10 (brand SERP and AI answers), which run before the report step A8. 64 of the 70 expert-layer rules (U-138 to U-207) also have script checks in `expert_checks.py`: brief K188–K230 (from the brief's `expert` block, koray-brief/references/brief.md), map A35–A50 (setup keys and node fields, koray-map/references/map.md) and audit gate G01–G11 (manifest fields, koray-audit/references/audit.md). Each of these rules stays reviewed as well (PARTIAL_AUTO), because the script checks only that the record is there and holds together. U-197 (added 2026-10-28) asks once, on money, YMYL, Root and UPDATE briefs, for the answers ChatGPT, Perplexity and Gemini give with their citations. The best input is a doc from the user's Claude browser extension (prompt in koray-brief/references/brief.md, Step 1 item 7b). Every cited page is read at its cited section (heading, paragraph, place, format, words taken, subject, predicate and value) before a reason is given.

**Two separate passes, never one mixed list (`scripts/layers.py`, 2026-10-30).** The Koray rules (lectures L01–L85 and the user's methodology U-01 to U-137) and the AIO / LLM expert layer (U-138 to U-207) are applied and checked apart:
- `workflow.py step` prints each step's rules in two blocks, Koray first; apply the Koray block, then the expert block inside its limits.
- `scripts/validate_brief.py`, `scripts/validate_map.py` and `scripts/audit_gate.py` print a Koray pass and an expert pass, each with its own error count (`--layer koray|expert` runs one). Fix the Koray pass first; expert errors are read again once it is clean, because an expert fix may not move a heading, an order or an ownership the Koray pass decided.
- `draft_check.py score` prints three passes: Koray, the expert layer, and the human read (repetition, natural English); each expert is scored on its own rows only.
- No script check belongs to both layers; `python scripts/layers.py check` proves it.

**Citation plan and citation audit (U-198 to U-207).** Writing runs Plan → Write → Check → Fix (U-204): the writer gets the brief, the Writer Rules and 2–3 style anchors, never the rule list; `draft_check.py` checks the draft and `citation_audit.py` traces how AI Overview, ChatGPT, Gemini and Perplexity cite. The rules print in full at their steps; `references/expert-rules.md` has the table.

`python scripts/check_coverage.py` proves that every lecture 1–85 is present and that no rule names a check the scripts do not have. Run it once at the start of the build step.

**The rules and steps are locked, one way.** `scripts/koray_rules.lock` (version 2) holds the approved wording and scope of every rule (L01–L85 and U-xx), every rule's script checks, the rules checked by script and reviewed (`PARTIAL_AUTO`) and the workflow steps (`REQUIRED_STEPS`). Every validator and builder compares the skill with it and refuses to run if anything was removed, reworded or weakened. Additions are free: a new rule, a new step, or a lecture rule moving from `review` to a script check (`python scripts/rule_lock.py update` records them). Never edit a lecture line or drop a check to make something pass. A removal, a new wording or a weakening happens only when the user approves it in the conversation: show the user what `python scripts/rule_lock.py status` lists, and after their yes run `rule_lock.py approve --reason "<their approval>"`; the reason and date stay in the lock history. A lecture rule's wording still changes only after a transcript check.

**No draft without a validated brief.** `validate_brief.py brief.json --final` with 0 errors writes `brief.validated.json` (the brief file's hash); a failed run removes it. On the user's computer a Claude Code hook blocks any article draft that does not name a stamped, unchanged brief on its first line (`<!-- brief: brief.json -->`). This is the guard against skipping the brief path: never write around it, and never create the user's `BRIEF-WAIVER.txt` yourself.

## Where the rule details live

The user rules that used to be summarised here are printed in full by `workflow.py step` at the step that applies them, and the procedure is in `koray-brief/references/brief.md` or `koray-map/references/map.md`. Read them there, never from a summary:
- competitor read, at most 5 pages, and AI Overview cited URLs read at the cited section only (U-58); section-level read (U-88); fact and intake checks (U-89 to U-92);
- package page or article, section order and the FAQs block (U-24, U-25; brief Step 4);
- writer cell and Edit Map (U-57 to U-60; brief 5.13); Visual Semantics and the centerpiece (U-63 to U-78; brief 3.0b and 5.14);
- AI Overview reading, citation and cited passages (U-69 to U-71, U-79 to U-82, U-106 to U-115; brief Step 3 item 8 and 5.8);
- ranking research, Google papers and Why They Rank (U-83, U-87, U-116 to U-124; `references/ranking-research.md`);
- simple language at B1-B2 (U-84 to U-86; Writer Rules sheet).

L69-04 and L67-07 still make the first sentence repeat the heading's entity and verb, and no lecture rule is changed by any of these; the lock file proves it.
