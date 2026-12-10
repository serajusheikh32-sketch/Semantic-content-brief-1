# Engine pattern library (U-201)

What AI answer engines were seen to cite, kept as patterns with a status. Every row describes **how** an engine took its words: the format, the place on the page, the sentence shape, the heading. A row never says what a page in some niche should contain. The counts come from `citation_audit.py` (U-207), the same audit for every engine and every niche. Engines change every few months, so every row has a date and goes stale. The library feeds the brief's packaging layer only (U-138, layer 3). It never changes a lecture rule, the map's ownership or a fact.

## Status

| Status | When | Effect in a brief (K225) and the scorecard |
|---|---|---|
| confirmed | seen in 2+ topics **and** 2+ engines | required: the brief applies it in a row (`expert.patterns`) or says why it does not fit the page |
| observed | seen in 1 topic | suggestion: apply it when it fits; never forced |
| engine-specific | seen in one engine only (any number of topics) | suggestion, tagged with that engine |
| contradicted | the data showed the opposite | not used; reviewed; a Koray rule is never removed because of it |
| stale | confirmed, but not re-checked for 90 days | suggestion until it is checked again (the script computes this from `Last checked`) |

A row's `Niches` says where it was seen. A pattern seen only in one niche is not called universal: test it in two other niches (a local service, a product or software) first.

Each engine reading is **one sample** (U-194). Seen together is not cause: ranking and brand also decide. A cause needs a before/after test on our own page (U-190): change one thing, capture the same questions again after 4 weeks.

## Patterns

| ID | Pattern | Engines | Topics (queries) | Niches | Status | Last checked | Applies |
|---|---|---|---|---|---|---|---|
| P01 | Answer first: the page's first sentence (or first paragraph) answers the main question directly, with the number when the question asks for one | AIO, Gemini, ChatGPT, Perplexity | EBC trek cost (3), EBC vaccination (3) | travel | confirmed | 2026-10-28 | row |
| P02 | Item heading: each item or sub-question has its own H2/H3 named with the item's words, and its number sits in the first or second sentence under it | AIO, Gemini, Perplexity | EBC trek cost (3), EBC vaccination (2) | travel | confirmed | 2026-10-28 | row |
| P03 | Retrieval first: cited pages were already in the engine's search set; Gemini and AIO cited pages that rank in Google organic | AIO, Gemini | EBC trek cost (3), EBC vaccination (3) | travel | confirmed | 2026-10-28 | retrieval |
| P04 | Question heading in the searcher's own words ("Do I need vaccinations to enter Nepal?"), answered in its first sentence | Perplexity, Gemini | EBC vaccination (2) | travel | observed | 2026-10-28 | row |
| P05 | Rule, legal and health facts: ChatGPT cited only the body that sets the rule (government, CDC, WHO, NHS), never a company restating it | ChatGPT | EBC trek cost (1), EBC vaccination (3) | travel | engine-specific | 2026-10-28 | row |
| P06 | First-hand, place-specific facts the official bodies lack (what is checked at a check post, the health posts on the route) were cited from company pages | Perplexity, Gemini | EBC vaccination (3) | travel | observed | 2026-10-28 | row |
| P07 | Consensus wording: the engine cited the sentence closest to its claim; an outlier value ("4–8 weeks" where every source says "4–6") matched nothing | Gemini | EBC vaccination (2) | travel | observed | 2026-10-28 | row |
| P08 | Tables were not cited in AI Overviews; a sentence before the table that states its key numbers can be | AIO | EBC trek cost (3) | travel | engine-specific | 2026-10-28 | row |
| P09 | Short "label: value" list items near the top (8–20% of the page) were lifted line by line | Perplexity | EBC trek cost (3) | travel | engine-specific | 2026-10-28 | row |
| P10 | A summary box at the top and table rows were the matched passages | ChatGPT | EBC trek cost (3) | travel | engine-specific | 2026-10-28 | row |
| P12 | Long-indexed pages: Perplexity cited pages months older than ours for the same facts | Perplexity | EBC vaccination (3) | travel | engine-specific | 2026-10-28 | retrieval |

## Evidence behind each row

- **P01:**
  - EBC cost: all 4 engines took the intro range from the top 0–7% of the page.
  - Vaccination: every page cited for the entry question opened with a direct answer (Swotah's quick-answer box, Voyax's first paragraph). Gemini cited our direct line "Yes, Nepal allows most travellers to enter and trek to Everest Base Camp without any vaccination".
  - Our page's hedged opening ("depends on 5 traveller factors") was not cited.
- **P02:**
  - EBC cost: 9 of Gemini's 16 chips came from the paragraph under an item H3. AIO built one bullet per item from the item's H2.
  - Vaccination: Gemini's 4 chips on our page came from the Rabies H3 and the without-vaccinations H2. Perplexity cited Himalaya Trekking Nepal's per-vaccine question H3s.
- **P03:**
  - EBC cost: the cited pages nearly all ranked in organic results.
  - Vaccination: Gemini (which grounds on Google) cited our page, which sits near position 4 in Search Console. ChatGPT (Bing) and Perplexity (own index) did not. → U-202.
- **P05:**
  - EBC cost: rules came from the official sources (DNPWC, the municipality, TIMS).
  - Vaccination: ChatGPT cited only the CDC, WHO, NHS, NaTHNaC, GAC and travel.state.gov in all three questions.
  - So a company page needs a fact the official body lacks to be cited (P06). → U-199.
- **P06:**
  - Perplexity cited Swotah's "no vaccination certificate is normally checked at immigration".
  - It also cited Himalaya Trekking Nepal's EBC-only lines (no RIG above Namche, the Pheriche aid post).
  - Gemini cited our permit and evacuation-time lines.
- **P07:** Gemini matched "4–6 weeks" to the one page that said "4-6 weeks". This is the same idea as L56-03 (consensus values with their source). It adds nothing to the lecture rule. It is evidence for it.
- **P08–P10:** only the EBC cost test so far. They wait for a second topic before they can be confirmed.
- **No P11:** a row about what a cost page should list (price tiers) was removed on 2026-10-29. It described content for one niche, not how an engine cites (U-207).
- **Not a pattern to copy:** pages with outdated or wrong facts were still cited (a 3-dose rabies course; a malaria line that conflicts with the CDC). Engines reward a matching passage, not accuracy. Our facts stay correct and sourced (U-48, U-89) whatever an engine cites.

## How to update a row

1. Capture new answers with U-197's method: 3 questions × the engines, one new chat each, every cited page read at its cited section (heading, paragraph, place, format, words, EAV).
2. Run `python scripts/citation_audit.py audit.xlsx <answer files> --our <our URL> --json audit.json`. Read its Engines sheet: format, position, sentence pattern and reasons per engine.
3. Count topics and engines again, then set the status and today's date.
3. A new row gets the next free ID. Rows are never deleted: a wrong one becomes `contradicted`, with its evidence.
4. Re-run the tests: `python tests/test_koray.py`. K225 reads this table, so its format stays exactly as above.
