# Expert layer (U-138 to U-207)

Added on 2026-10-26 with the user's approval. These are the strategies of four SEO experts, turned into rules that sit **under** Koray. The user's own words were: "conflict nah ho … koray ka koi bhi change nah ho … AEO and GEO mein bhi harek rules use".

The full reports stay outside the skill, in the user's `reports/` folder:
- Bill Slawski (full archive);
- Jason Barnard (kalicube.com and jasonbarnard.com);
- Dan Petrovic (dejan.ai bundle);
- Mike King (ipullrank.com: AI Search Manual and 65 posts).

U-197 (LLM citation capture) was added on 2026-10-28, at the user's request, after a test of three engines. They answered 3 questions on one page. Gemini cited a page that Google ranks. ChatGPT cited only official bodies. Perplexity favoured pages that had been indexed for a long time. The rule makes that reading part of money, YMYL, Root and UPDATE briefs.

U-198 to U-206 (the citation plan) were added on 2026-10-29 from the user's "AI Citation Strategy aur Pro-Level Skill Plan" and "Expert Scorecard". The evidence came from two tests: EBC trek cost (3 queries × 4 engines, 180 quotes checked) and EBC vaccination (3 questions × 3 engines). The user's words: "ab tumahre pass data hai chalo isko koray skill mein update karo". See "Citation plan" below.

## Precedence (U-138)

**Layer test first (2026-10-29).** Before deciding a disagreement, ask which layer it belongs to:

| Layer | Who decides | What it decides |
|---|---|---|
| 1. Facts | owner data, official sources | which value is right; nothing overrides it |
| 2. Meaning and structure | Koray (lectures, earlier U rules, the map) + Slawski | entity, ownership, headings, order |
| 3. Packaging | Petrovic, King, our engine pattern library (U-201) | short answer, list shape, table placement, where a number sits |
| Trust (separate, mostly off-page) | Barnard | entity, brand, proof, corroboration |

- A structure question is always decided by Koray.
- A packaging-only question is decided by the engine format when the library holds it as **confirmed** (2+ engines and 2+ topics or queries). The format is applied inside the lecture rule's boundary.
- The first attempt is always a solution that satisfies both. Examples:
  - "Label: full sentence" list items satisfy L84-08 and a label-and-value list.
  - A first sentence that is the short answer satisfies the intro rules and an answer box.
  - Removing announcement bridges satisfies L19-04 (one bridge with meaning per section) and the plan's "less robotic" aim.
- The reason is written where the decision is recorded.
- Evidence order: owner or official data > Koray lectures > our engine captures > expert studies (DEJAN, iPullRank) > expert opinion.

1. **Lecture rules (L01–L85) win.** Then the earlier user rules (U-01 to U-137). Then the expert layer.
2. **An expert rule is applied only where it fits inside the rules above it.** A disagreement is written in the review note of the expert rule. The lecture or earlier rule is never edited to make room.
3. **The topical map decides** page boundaries, ownership, headings and links. Expert data is an input to those decisions, never an override. Expert data means fan-out, personas, AI-engine results and similarity scores.
4. **Rejected tactics are never planned:**
   - cloaking or different content for AI bots;
   - Markdown-for-bots as a requirement;
   - manufactured or undisclosed self-corroboration (sock-puppet accounts, controlled review sites, ghost-written "independent" articles);
   - paid links without `rel="sponsored"`;
   - a page per synthetic fan-out query;
   - expired-domain redirects;
   - randomised embed-code anchors;
   - spun or scraped copy;
   - text aimed at an AI ranker (U-122);
   - artificial search spikes;
   - fake reviews or review gating;
   - anonymous editing of one's own Wikipedia article.

## Checked apart from Koray (2026-10-30)

The expert layer is never checked in the same list as Koray's rules. `scripts/layers.py` puts every rule and script check in one layer: Koray (L01–L85, U-01 to U-137) or expert (U-138 to U-207). Each step prints the two blocks apart, the validators print a Koray pass and then an expert pass with their own counts, and the draft scorecard prints Koray, expert and human passes. The Koray pass is fixed first; an expert fix works inside it.

## Where each rule runs

| Path | Step | Rules |
|---|---|---|
| Map | Step 2 setup | U-152 audiences and tasks, U-156 three locations, U-164 Entity Home, U-166 entity separation, U-168 positioning and corroboration map |
| Map | Step 3.8 AI Overview | U-159 grounding label, U-161 fan-out by source, U-153 follow-up questions |
| Map | Step 3.13 Why They Rank | U-176 per engine, U-177 pairs, U-178 co-citation (optional, paid), U-179 sub-query audit (optional) |
| Map | Step 5 nodes | U-155 lexical relations, U-162 brand questions, U-152 persona and need state, U-175 measured ownership |
| Map | Step 6 URLs | U-154 URL permanence, U-157 sibling templates |
| Map | Step 7 titles | U-146 snippet layer, U-163 sitelink candidates, U-170 brand images |
| Map | Step 9 site tasks | U-165, U-167, U-169, U-172, U-174, U-150, U-183, U-194, U-160, U-190 |
| Brief | Step 1 item 7b, 3.0c Why They Rank | U-176, U-177, U-178, U-179, U-197 AI answers with citations |
| Brief | 3.0e search data | U-181 |
| Brief | 3.8 AI Overview | U-161, U-159 |
| Brief | 3.13 questions | U-139 slots, U-153 follow-ups, U-152 persona |
| Brief | 3.19 YMYL | U-141 scope sentence, U-142 limits row |
| Brief | 3.20 facts | U-147 both directions, U-151 credentials, U-183 fact change |
| Brief | 3.22 UPDATE | U-182 outbound links, U-180 blast radius, U-154, U-190 |
| Brief | Step 4 vector | U-140 format per sub-query, U-158 over-coverage, U-157, U-164, U-146 |
| Brief | Step 5 rows | U-145, U-143, U-148, U-149, U-150, U-171, U-173, U-165, U-170, U-186 |
| Brief | Step 1 item 7c, Step 4, Step 5, 7.4b | U-202 retrieval, U-201 patterns, U-203 short answer and table leads, U-199 rule rows, U-198 withheld values, U-204 style anchors |
| Writer | draft | U-144 passage checks (plus every B,T rule above) |
| Check step | draft | U-205 fact lock, U-206 anti-repetition, U-200 list shape, U-203, U-199, U-204 scorecard (`draft_check.py`) |
| Audit | A9 AI access | U-184, U-185, U-186 (`ai_access.py`), U-187, U-188, U-182, U-189 |
| Audit | A10 brand and AI answers | U-191, U-192, U-193, U-194, U-160, U-196, U-197 re-run at 4 and 8 weeks |
| Audit | A8 report | U-195, U-160, U-181, U-189, U-190, plus the site tasks |

Every review rule of a path is recorded at its final review with a quote, as before: brief Step 7 (K99, U-126), map Step 10 (A15, U-128). The audit's rules are applied through A9, A10 and A8, and `audit_gate.py` checks that every A9 note became a finding.

## Proposal → rule

- **Slawski:**
  - P-1 → U-152, P-2 → U-156, P-3 → U-157, P-4 → U-158
  - P-5 → U-167, P-6 → U-154, P-7 → U-155, P-8 → U-182
- **Barnard:**
  - B-1 → U-164, B-2 → U-165, B-3 → U-166, B-4 → U-192
  - B-5 → U-183, B-6 → U-193, B-7 → U-191, B-8 → U-163
  - B-9 → U-162, B-10 → U-172, B-11 → U-169, B-12 → U-170
  - B-13 → U-171, B-14 → U-195, B-15 → U-196, B-16 → U-151
- **Petrovic:**
  - D-1 → U-159, D-2 → U-160, D-3 → U-146, D-4 → U-145, D-5 → U-144
  - D-6 → U-147, D-7 → U-148, D-8 → U-149, D-9 → U-184, D-10 → U-185
  - D-11 → U-194, D-12 → U-193, D-13 → U-192, D-14 → U-180, D-15 → U-181
  - D-16 → U-161, D-17 → U-176, D-18 → U-177, D-19 → U-190, D-20 → U-188
- **King:**
  - M-1 → U-139, M-2 → U-140, M-3 → U-141, M-4 → U-142, M-5 → U-143, M-6 → U-144
  - M-7 → U-152, M-8 → U-154, M-9 → U-153, M-10 → U-150, M-11 and M-12 → U-184
  - M-13 and M-14 → U-185, M-15 → U-186, M-16 → U-175, M-17 → U-187, M-18 → U-189
  - M-19 → U-194, M-20 → U-179, M-21 → U-178, M-22 → U-168, M-23 → U-174, M-24 → U-173

`references/source_map.json` holds the same mapping, one point per proposal (C07).

## What the experts agree on (why these rules matter for AI search)

**All five agree (Koray, Slawski, Barnard, Petrovic, King):**
- a clear entity;
- answer-first, self-contained passages;
- the same facts everywhere;
- related entities and coverage;
- dated, conditional facts.

**Four of five agree:**
- one idea per paragraph;
- question-shaped headings;
- information gain;
- topical focus and pruning;
- third-party corroboration;
- AI fetchers need the content in raw HTML.

**Where an expert pushed against Koray, Koray's rule stays:**
- "One big page for every sub-query" → the map's node ownership decides.
- "Entity density over keyword placement" → query terms stay in the title, H1 and first sentence.
- "One term per concept" → one primary term plus Koray's deliberate variants.
- A fixed best word count → length follows the brief's coverage.
- Synthetic fan-out → real queries first.

## Evidence notes

- **Expert numbers are their own data or vendor studies:**
  - DEJAN's grounding measurements;
  - iPullRank's BubbaChunk test and the 79K-pair study;
  - AirOps, Ahrefs, Profound, Seer, Muck Rack and Yext citation studies.
  - State them with their source and as observational unless the study was controlled (U-87).
- **Not adopted from Mike King:** his reading of one router patent. The skill's source ledger found it wrong (references/sources.md).
- **Thresholds the skill adds are skill thresholds, never an expert's or Koray's rule:**
  - 1.0 s and 2.5 s to headers;
  - 5,700 characters;
  - 20 links;
  - 20% less text;
  - about 200 words per passage;
  - 150–500 words;
  - 6 trials and 70% for "proven".

## Script checks (2026-10-27)

64 of the 70 rules (U-138 to U-207) have a script check in `scripts/expert_checks.py`: brief K188–K230, map A35–A50, audit gate G01–G11. The registry line names each check, and every one of these rules stays in PARTIAL_AUTO, so it is still reviewed with a quote: the script proves that the record exists and holds together, while the reading stays a judgment. The fields each check reads are listed in brief.md ("Expert block"), map.md (Step 1, expert-layer setup) and audit.md (A8).

Six rules are review only:
- U-138: precedence. It is a judgment on every conflict.
- U-144: passage checks in the draft. They belong to the writer's article audit.
- U-178 and U-179: optional and paid. They run only after the user agrees the cost.
- U-184 and U-185: `ai_access.py` measures them, and the gate already turns every one of its notes into a finding.

## Citation plan (U-198 to U-206, 2026-10-29)

The plan's main finding was that more rules would not give pro output. The writer was holding 85 lectures, about 200 user rules and the expert rules at once, so the text came out mechanical. Writing and checking are now separate steps (U-204):

1. **Plan:** every rule is applied in the brief.
2. **Write:** the writer gets the brief, the Writer Rules and 2–3 style anchors.
3. **Check:** `draft_check.py check` runs the script checks. One reviewer per expert records findings only, each with a quote.
4. **Fix:** only the flagged sentences change. Then check and score again.

| Rule | What | Checked by |
|---|---|---|
| U-198 | VERIFY → REPLACE: a held-back number gets our own value, an owner question or a drop reason | K223 |
| U-199 | Rule rows: the official body with a date, plus a first-hand line | K224, D09w |
| U-200 | "Label: full sentence" list items; no "… are included" fragments | D05 |
| U-201 | Engine pattern library (`references/engine-patterns.md`): a confirmed pattern is required, observed or engine-specific is a suggestion, stale after 90 days | K225 |
| U-202 | Retrieval first: our position for the main query; outside the top 20, a site task | K226 |
| U-203 | Short answer (≤ 40 words), H1 with the query's words, table lead sentences, early numbers | K227, K228w, D03, D04, D10w, D11 |
| U-204 | Plan → Write → Check → Fix; style anchors; scorecard with 8/10 per expert and no expert lowered | K229w, D12 |
| U-205 | Fact lock: every number in the draft comes from the brief or the facts | D01 |
| U-206 | Anti-repetition: a number at most twice, no repeated 5-word phrase, no three same openings, no announcement bridges | D02, D06, D07, D08 |
| U-207 | Citation audit, universal and fixed: for AIO, ChatGPT, Gemini and Perplexity, every answer line's source, words taken, heading, format, top/middle/bottom place, EAV triple, sentence pattern and likely reason (`citation_audit.py`); patterns, never niche content rules | K230 |

The plan wanted at most 2–3 bridges a page. That cap was not taken, because L19-04 keeps one bridge with meaning per section. D08 removes the announcement form instead, which is what made the bridges robotic.

The scorecard's 28 checks, with their evidence status, are in `draft_check.py` (`SCORECARD`). `python draft_check.py template` prints the review checks a reviewer fills in.

The plan's own limits stay true:
- Errors get very low, not zero: number errors are nearly gone, and meaning errors still need the owner's final read.
- Pro level needs first-hand material (the guide's stories, incidents, photos).
- Patterns from one niche are not universal.
