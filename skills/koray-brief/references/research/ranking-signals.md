# Ranking lenses — how to judge why a section or page wins

Use these lenses for the ranking rows of Part A, the "Why this page ranks" item of Part C, and
Part D. Each lens names what to look for on the page and what it suggests. They explain
*likely* reasons from visible content — never present them as proof of how Google scored the
page.

## Evidence levels — say claims about Google at the right strength

| Level | Means | Say it as |
|---|---|---|
| Confirmed | Google's own docs, blog or sworn testimony | "Google confirms…" |
| Court | DOJ v. Google record | "the court record shows…" |
| Leak | attribute named in the 2024 API leak; weight and live use unknown | "the leak names…" |
| Patent | a patent describes it; nothing shows it runs | "a Google patent describes…" |
| Inference | practitioners' reading, or your own reading of the page | "this suggests…" |

If the `koray` skill is installed, its `references/ranking-research.md` holds the full
research with sources; read it when you need to cite a specific system.

## The lenses

### 1. Answer position (passage retrieval)
Passage ranking is a confirmed Google system: a section can rank on its own. Look at how many
words sit between the heading and the direct answer, and whether the first sentence reuses the
heading's query terms. An answer in the first sentence, self-contained (no "however," or "as
mentioned above" opener), is easy to retrieve and quote. A three-line warm-up is a weakness.

### 2. Specificity and certainty
Count concrete values: numbers, ranges, dates, named places, conditions ("if you fly in
October…"), cited sources. Count hedges (may, might, generally, it depends) used without a
following condition. Expert text has few hedges and many conditions. Quote one strong and one
weak example.

### 3. Attribute order
Note which attributes of the central entity the page states first (e.g., cost → duration →
difficulty). If the top pages share an order that matches the queries people search (PAA,
autosuggest, AI Overview fan-out when available), the page follows how searchers and Google
break the topic down. A page that buries the most-searched attribute is weaker.

### 4. Question type → answer format, and SERP format fit
Match the question type (definitional, boolean, numeric, comparative, procedural, causal) to
the format used. Numeric and comparative questions are best answered with tables; procedural
ones with numbered steps; boolean ones with yes/no first. If the SERP shows a table or list
snippet and the page has exactly that, it may win on format more than on content — call that
out.

### 5. Consensus vs. differentiator (multi-page only)
Points most competitors share are the minimum to compete, not a reason to rank. Points only
one page has are its differentiators. If the higher-ranked pages carry more differentiators,
that is a strong content explanation. Google confirms original-content systems and asks for
"unique, non-commodity content". (Note: the "information gain" patent describes novelty
relative to what one user already saw in a session, mainly for assistants — don't call it a
confirmed web ranking score.)

### 6. First-hand experience
Look for details only someone who was there could write: specific prices at a named place,
dates, weather on a given day, own photos/data, a named guide or author with credentials.
Generic text that any model could write is the opposite. The January 2025 rater guidelines
rate mostly AI-generated or paraphrased main content with little added value as Lowest.

### 7. Contextual consistency and pruning
Check that title, H1, intro, H2s and conclusion keep the same central entity and its key
n-grams, and that the page does not drift into side topics. Deliberately leaving out
off-topic sections is a strength; long tangents dilute the page.

### 8. Query network coverage
Compare the page's sections with the target and inferred queries (Part B). Pages that answer
the whole cluster of related questions — not only the head keyword — tend to be the page that
ends the search. Clicks feed ranking (NavBoost, court record), and the page that ends the
search earns the last, longest click.

### 9. Outside-the-content reasons
Some pages rank on site authority (Q*, court record: largely site-level), links, brand
searches or freshness. You cannot see these from the content. When a page's content is
ordinary on every lens above yet it ranks high, say: "Content doesn't explain this position —
likely site authority, links or brand; check with backlink and Search Console data."
