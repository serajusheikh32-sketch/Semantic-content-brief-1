# Keyword Segregator

*Built-in research step of the koray skill (U-137): it produces the "Keyword Segregator" GPT input. Script paths are relative to the koray core folder (`$K`). Hand-off to the ledger: `README.md` in this folder.*

**Works for any niche and any topic** — travel, health, legal, finance, SaaS, e-commerce, local services, education… The method is the same everywhere; the examples below come from different niches only to show the expected depth. Never carry one niche's attributes, terms or frames into another topic: derive everything from the topic and pages in front of you.

Turn a raw query list into clusters a writer can build headings from: what the searcher wants
(intent), in what situation (context), from which point of view (perspective) — and what each
cluster means for the page structure.

## The user's plugin: Keywords Segregator for User Intents & Contexts (run exactly, 2026-11-13)

This file is the user's Keywords Segregator plugin. Take the list of queries as raw data (the user's main keywords plus
the SerpApi Autosuggest, People Also Ask and Related Searches) and segregate them by dominant user intent, search context
and perspective. For every group give the dominant intent, context and perspective, keep the original queries as a list
under it, and write a grouper heading in question form showing the cluster's context and intent. Give as many contexts
and intents as the data holds; never limit them to 10 or any fixed number. **100% of the raw queries are analysed and
covered** in the output (the ledger counts them). Output layout: the `### <question heading>` / `Intent: … · Context:
… · Perspective: …` / `- query (volume)` blocks below. No sign-off text.

## Input

A list of queries — pasted, or a CSV/XLSX export. If the export has columns (Keyword, Volume,
KD, CPC, Parent Topic, SERP features…), keep them: volume decides which clusters get headings.
Optional: the target keyword of the page, and competitor URLs.

For a file, read it with a script rather than by eye so nothing is dropped, and keep the exact
query strings (typos included — they are real searches).

## Segregation

For every query, decide:
- **Dominant user intent** — Informational, Commercial Investigation, Transactional,
  Navigational, plus a finer label when useful (budget planning, comparison, eligibility,
  how-to, booking…).
- **Search context** — the situation behind the query (e.g. per-day budget, flight logistics, permits, by season — or, in other niches, insurance cover, recovery time, pricing plan, integration, by city).
- **Perspective** — whose point of view (budget buyer, luxury, solo, family, first-timer, expert, business buyer, patient, a nationality or city…).

Group queries that share intent + context (+ perspective where it changes the answer). Give
each cluster a **grouper heading in question form** that shows its context and intent ("How
much does the Lukla flight cost for the Everest Base Camp trek?").

Give as many clusters as the data supports — never cap at a fixed number like 10. A cluster of
one query is fine when that query has its own intent.

## Output

For each cluster:

```
### <Grouper heading as a question>
Intent: <intent> · Context: <context> · Perspective: <perspective>
Volume: <sum, if volumes given> · Queries: <count>
Heading decision: Own H2 / Own H3 under "<parent>" / Fold into "<cluster>" / Separate page
Why: <one line>
- <original query 1> (<volume>)
- <original query 2> (<volume>)
```

Keep the `Intent: … · Context: … · Perspective: …` line and the `- query (volume)` lines exactly in
this shape: `scripts/research/koray_handoff.py` reads every query with its three labels from them
(U-30), so the ledger sees one item per query.

**Heading decision rules** (what the brief needs from the segregation):
- **Own H2** — distinct intent and context, meaningful volume, answerable in a section.
- **Own H3** — a sub-context of another cluster (e.g. Ramechhap flight under Lukla flight).
- **Fold into** — shares intent with another cluster; its queries become terms and n-grams
  inside that heading.
- **Separate page** — a different central entity or a different page type (e.g. "EBC
  helicopter tour" on a trek-cost page, "Annapurna base camp cost") — putting it on this page
  would cannibalize or dilute; list it as an internal-link target instead.

Then:
1. **Intent summary** — table of intents with cluster count, query count and volume share.
2. **Suggested outline** — the Own-H2/H3 clusters in a sensible order (answer the head query
   first, then the biggest-volume sub-contexts).
3. **Separate-page list** — clusters that belong elsewhere, as internal-link anchors.
4. **Competitor coverage** (when URLs are given) — run the shared `research_tools.py coverage` with one
   line per cluster (its main query plus close variants after `|`) and add `Pages` per cluster:
   clusters no competitor covers are openings.
5. **Coverage check** — `Input queries: N · Placed: N · Missing: 0`. Count with a script, not by
   eye. If anything is missing or duplicated, fix it before delivering.

Shared scripts: `scripts/research/`
(`research_tools.py fetch` for competitor text, `research_tools.py coverage` for coverage).

## Saving

Save following the shared layout in
`file-layout.md`
as `SEO Research\<Topic>\All Competitors - <Topic>\<Topic> - Keyword Segregation.md`.
In chat: the file path, number of clusters, the top clusters by volume, the separate-page list, and the
coverage check line.
