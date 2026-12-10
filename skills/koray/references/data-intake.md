<!-- Moved word for word from the single-skill SKILL.md (2026-10-30) when the skill became the koray-seo plugin. In the plugin, `scripts/` and `references/` mean this core folder: ${CLAUDE_PLUGIN_ROOT}/skills/koray/. -->
# Project folder, data intake, GPT inputs, filters and types (map and brief)

## Project folder

Each site has one folder of files that both paths share, so nothing is asked or decided twice:

| File | Written by | Read by |
|---|---|---|
| `map.json`, `<Site>-Topical-Map.xlsx` | map | user, map updates |
| `ownership.json` (attribute → owner URL) | map | brief |
| `pages.json` (URL → H1) | map | brief |
| `links.json` (page → its links: target, anchor, position, live/unwritten) | map | brief |
| `project_facts.json` (entity, attribute, value, source, last checked) | brief | every later brief |
| `ledger-map.json` / `ledger-<page>.json` (one ledger per map and per brief), `<Name>-Data-Ledger.xlsx` | both | user |

The sandbox does not keep files between conversations. At the start ask the user to upload the project files they have, and at the end present every updated file so they can keep it.

## Data intake protocol — every time data arrives

Topical authority depends on coverage: one missed topic is a hole in the map. So no item the user supplies may disappear silently.

1. **File, not paste.** Ask for each source as a file (.xlsx, .csv, .tsv, .txt). A .txt or .md file is read one item per line (a comma is part of the item); columns need .csv, .tsv or .xlsx. If the user pastes it instead, ask once for the file and explain why: a script must read every row; retyping pasted text is how rows get lost.
2. **Read every row by script.** `python scripts/ledger.py read <file>` shows the columns and the row count; `python scripts/ledger.py add ledger.json --name "<source>" --kind <query|attribute|heading|fact|finding|page> --file <file> --col "<column>"` puts every row in the ledger (exact duplicates inside one source are removed and counted). A cell that holds several points separated by a blank line (every Context & Perspective column) is added with `--points`, so each point becomes its own item (U-44); a cell read whole needs `--cell-reason`.
3. **Report in the same message (U-16).** Tell the user, for this source: rows read; how many will be used and where (this page or node / which owner page / H3 topic); how many are dropped and why; anything that has no home yet. For attribute sources show the full entity–attribute list with each attribute's type. Before the headings or nodes exist, "where" is the page and the kind of section; the exact row number or node id is filled in later.
4. **Nothing falls out on the way in.** `add` accounts for every row of the file: items + repeated rows + rows with an empty item column + empty rows must equal the rows in the file, or it stops. A row that has data but no item, and a repeated item whose other columns differ (the same query on two pages in a GSC export), close the gate until they are read (`--meta`) or explained. A workbook with several sheets must have every sheet added or skipped. Every file in the uploads folder must be in the ledger or listed in `ignored_files` with a reason. Before the gate, declare the competitors with `ledger.py expect ledger.json --competitors a.com,b.com`: each per-competitor GPT (Context & Perspective; in a brief also Entity & Attributes) must then have every component for every competitor, named `<GPT>: <Component> — <competitor>`.
5. **Custom GPT outputs and the AI Overview: split first, never read by eye (U-26, U-27).** A GPT source that was not read from a split file closes the gate. A GPT output holds several different kinds of data in one file. Run `python scripts/ledger.py split ledger.json <file> --gpt "<GPT name>" --out sections [--tag competitor.com]`: it cuts the file into its sections, prints the row count of each, and stops if the line count does not add up. Then add **every** section as its own source, named `<GPT>: <Component>` (table below; `ledger.py components` prints the exact names and kinds), or skip a section that holds no data with `ledger.py skip … --reason`. The gate stays closed while any section, any component or any whole GPT is unaccounted for.
6. **One sheet per source.** Each source is its own sheet in the Data Ledger workbook (`ledger.py build`): Autosuggest, PAA, Related Searches, GSC, AI Overview and fan-out, each Custom GPT, competitor headings, sitemap, the user's own data.
7. **Account for every item — and placed is not answered.** Each item ends in exactly one place (table below). In a brief, an item placed in a row also names the step of that row that carries it (`answer`), and an attribute sent to its owner page names the row that keeps its short answer here (`touch`) or says why none (U-42, U-45). The gate reports placed and answered as two numbers.

| | Map path | Brief path |
|---|---|---|
| used here | node id | row number |
| smaller topic | `H3:<topic>` on a parent page | — |
| belongs elsewhere | `BORDER` (outside the topical border) | `OTHER:<owner url>` |
| no home in the map yet | — (the map creates the node) | `GAP` — goes on the map-gap list so a node gets added |
| reference only | `SETUP` | `REF` |
| page-wide term (n-grams only) | — | `PAGE` |
| not used | `Drop` + reason | `Drop` + reason |

A GPT item marked `REF` or `SETUP` needs a reason saying what it sets. `SETUP` is a map placement only; in a brief it is rejected. In a brief, an n-gram, an angle, an addition or an AI Overview sentence is never `REF`: it is used in a row, sent to its owner page, or dropped with a reason.

## What each Custom GPT holds, and where each part goes

All seven inputs are mandatory on **both** paths. Nothing here is a lecture rule; it is the user's methodology (U-26 to U-33). The user built these GPTs; the built-in research steps (U-137) now make the six GPT inputs, and `scripts/research/koray_handoff.py` cuts each output into exactly the components below — if an output has a part this table does not name, ask where it belongs; if it lacks a part, fix the research output or record it in `absent_components` with a note. Never skip it silently. Entity & Attributes has a topic-based source (`— topic`, made before any competitor is read) beside the per-competitor ones, so attributes no competitor covers are not missed.

Each input below is its own step in both workflows. `ledger.py components` prints the exact source names and kinds.

### SERP Analysis
| Part → kind | In the map | In the brief |
|---|---|---|
| N-grams → `ngram` | titles, H1s, sitewide n-gram list (`SETUP`) | a row, word for word (heading, section terms or steps), or `PAGE` = page-wide term |
| Entity relationships → `relationship` | a link, an ownership touch, or a node | a row (the relation stated as a sentence) or the owner page |
| Intent → `intent` | page type of the node, section order | the section a heading sits in, and its form |
| Attributes → `attribute` | three filters + type → node / H3 topic | three filters + type → row / owner page |
| Ontology → `ontology` | parent → child nodes | H2 → H3 nesting, list order |

### Frame Semantics
| Part → kind | In the map | In the brief |
|---|---|---|
| Frame elements → `frame` | attribute of a node or H3 topic | a row or the owner page |
| Contexts → `context` | a node or H3 topic | a row, a preceding question, or a contextual layer |

### Context & Perspective (one per competitor)
| Part → kind | In the map | In the brief |
|---|---|---|
| Headings → `heading` | which topics competitors give a page or a section | competitor heading coverage |
| Angles → `perspective` | a node or H3 topic for an angle with its own demand | the answer steps of the matching heading |
| Intents covered → `intent` | checked against the node list | checked against this page's sections |
| Additions → `addition` | a new node or H3 topic | a new row (its own heading, never a bullet) |

### Semantic Triples
| Part → kind | In the map | In the brief |
|---|---|---|
| EAV → `eav` | attribute → owner node; the site's fact set | fact register + subject–predicate–object wording |

### Entity & Attributes
| Part → kind | In the map | In the brief |
|---|---|---|
| Attributes → `attribute` | three filters + type → node / H3 topic | three filters + type → row / owner page |

### Keyword Segregator
| Part → kind | In the map | In the brief |
|---|---|---|
| Queries → `query`, with cluster and the labels intent, context, perspective | cluster → node; intent → page type | intent → section and heading form; context → contextual domain; perspective → answer angle |

### AI Overview
| Part → kind | In the map | In the brief |
|---|---|---|
| Sentences → `aio` | each sentence as entity \| attribute \| value; the attribute's owner node | EAV + corroboration + fact register + a `Passage:` step in its row |
| Fan-out queries → `query` | demand data | queries, three filters |
| Cited URLs → `page` | competitors to check | fetched and used to corroborate each value |

**Why the AI Overview is read this way.** A search engine first understands subject + attribute + value (or relation); it finds the same statement in other sources; the passages that state it rank; the language model writes one sentence from them; the supporting citations are attached. So every AI Overview sentence is one or more EAV statements the page must state itself, in one self-contained sentence, with a value that other sources confirm. For each sentence record `eav` (`entity | attribute | value`, several separated by `;`) and `corroboration` in one of three forms only: `confirmed: <the cited source that states the same value>`, `none found`, or `conflict: <source> says <value>` (a conflict is a fact the writer must verify; only `confirmed:` makes the fact verified, and the fact register must then hold the same value).

## The three filters (lecture 16) — all three, never two

Every attribute and every query gets all three, each **yes or no with one line of written evidence**:

- **Prominence** — is the entity's definition incomplete without this attribute? Altitude, route and duration are prominent for a trek; storage, price and integrations for a software plan; Wi-Fi and laundry are not prominent for a trek, however often they are searched. Evidence: why the definition needs it, or does not.
- **Popularity** — do people search it? Evidence: the volume or the GSC impressions from the user's data, never a guess.
- **Relevance** — how directly does it serve the Source Context (what the business sells)? Evidence: the link to the offer.

All three yes = a primary attribute. Popular but not relevant = dropped. Low popularity alone is not a reason to drop a prominent attribute — that is exactly the topic a competitor-driven plan misses.

## The three types (lecture 19) — from the entity class

Every attribute is typed by comparing the entity with the other entities of its class, **not** by counting how many competitors mention it:

- **Root** — every entity of the class has it (every trek has a duration, a cost and a difficulty; every laptop has a processor, a screen and a battery).
- **Rare** — some entities of the class have it (a helicopter return on a trek; a touch screen on a laptop).
- **Unique** — only this entity has it (the one viewpoint only this route passes; the patented hinge only this model has).

Order is Unique → Root → Rare: in the map it sets node priority and batches; in the brief it sets heading order. The user's own first-hand data (completion rates, incidents, prices) is non-commodity information that fills slots in the brief; it is not a "Unique attribute" and does not change the order.

Both the filters and the types are used on **both** paths, in the same six ledger columns. When a GPT output carries its own Root/Rare/Unique label, read it with `--type-col`: it is kept as `supplied_type` and never rewritten; the final `type` is decided from the entity class, and where the two differ `type_reason` says why.
