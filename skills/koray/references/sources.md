# Sources behind the rule list

Read this when a user asks where a rule comes from, or when the transcript, the registry and an AI summary seem to disagree.

## 1. Lecture transcripts (L01–L85)

`references/transcripts/` holds the audio transcripts of the course videos (Whisper small.en, made on 2026-10-14 from the user's own copies). `INDEX.md` lists the files. Every lecture rule in `scripts/koray_rules.txt` was compared with its lecture's transcript on 2026-10-14:

- No rule contradicted the transcript.
- 28 rules were reworded because they narrowed or overstated what Koray says, and 48 rules were added for instructions the old list missed (including Lectures 1 and 2, which had no rules).
- Numbers the lectures do not give are marked "skill threshold" in the rule itself: 70–80% macro context (L22-01), 80–90% identical template, 10–20% entity-specific and 30–50 test pages (L26), 5–10 quality nodes (L34-01), at most 5 linked main-content H2s (U-19).
- Rules the skill added on its own are marked "skill rule" or "the skill's reading": L22-02, L24-01's heading levels, L25-06, L31-05.

The transcripts are audio only. Whatever Koray showed on screen (sheets, whiteboards, slides) is not in them, so a rule that is "not heard" is not removed for that reason alone. Example: L09-04's "depth" is on the whiteboard, not in the audio.

## 2. The first registry and the AI summaries

The first registry was built from AI summaries of Lectures 3–85 (a chat export, "Koray Course.pdf"). Checked against the transcripts, the summaries are mostly faithful, but they:

- **added** words and numbers that the rules then copied: "revenue" (L05-05), "must link" (L07-03), "1–2 lines" (L21-06), "70–80%" and "ends on the broader hub" (L22), "mostly H2 / mostly H3" and "bold the time units" (L24), "80–90% / 10–20% / 30–50" (L26), "5–10 quality nodes" (L34-01), "exact number in the anchor" (L37-07), "first sentence = entity + reason + effect" (L48-01). All are reworded or marked now;
- **left out** points that therefore never became rules (most of the 48 added rules). Lecture 9 was summarised from whiteboard frames only;
- contain **worked examples with invented values** (EBC costs, litres of water per altitude, organ water percentages). Never use them as facts.

## 3. Visual semantics (U-63 to U-78)

Koray Tuğberk Gübür, "Visual semantics: the missing piece of topical authority", Search Engine Land, 14 July 2026 (the user has the article as a PDF). The points the skill uses:

- Visual semantics is "a meaning model for segmenting, classifying, and understanding documents by working alongside textual semantics". Google weighs what a page can do, not only what it says.
- The centerpiece annotation is the page's primary content; Google's DOJ documents show it extracted from roughly the first 400 characters, and broken by share-button HTML (U-77).
- Helpful means functional: relevance is the entity match, responsiveness is whether the user can complete the task (compare, filter, calculate, book, buy). Imitated functions are "misleading functionality" under Google's spam policy (U-74).
- "A proper topical map shouldn't define only entities, attributes, predicates, and contextual relationships. It should also define the page type and functional layout" (U-72). Query types and layouts: experience → forum style; local service → directory/listing; price → hybrid; instructional → step-by-step guide. Pages that need no own layout are pruned, similar ones merged (U-73).
- Above the fold = macro context (main content); below the fold = micro context (supplementary content, most internal links).
- Content types: factual (expertise queries), opinionated (experience queries), structured (symptoms, benefits), unstructured (definitions, processes); techniques: visualization, commercialization, contextualization, verbalization (U-75, U-76).
- Formula: ((historical data × topical coverage) ÷ cost of retrieval) × right visual annotations.
- Case study: moving a calculator from the bottom to the top of a 100,000-page converter site gave +30.5% clicks and +98.6% impressions while CTR fell from 4.1% to 2.7% (U-78).
- Centerpiece research method (U-67, U-68): augment the query into intents, read 8–10 ranking pages above the fold, list the common elements, build the centerpiece from the intents, monitor click data. Source: Semantic SEO Podcast ep. 32 (2026-08-20) and Martin Splitt on the centerpiece annotation (2021).

**Read in full on 2026-10-16.** The article (saved by the user as a 52-page PDF, "koray visual transcript.pdf") is in `references/source_ledger.json`: 259 paragraphs, 141 carried by rules, 118 skipped with a reason (ads, captions, navigation, background, case-study detail, site-level subdomain experiments). The full read added U-95 (source type and function), U-96 (SERP result-type mix), U-97 (2 MB HTML budget, checked against Google's own post by Gary Illyes, 31 March 2026), U-98 (component per attribute) and U-99 (ChatGPT fan-out). The patents and papers the article names are in `to_read`.

Two patents the article names were then read in full (claims and description) and are in the source ledger:
- **US11238058B2** "Search and retrieval of structured information cards": its claims are about email search (a card filled from emails sent to the user). It supports only the card idea — fixed fields that answer without opening the document (U-64, U-66). It is not evidence about web-page layout.
- **US12393768B2** "Layout-aware multimodal pretraining for multimodal document understanding" (Bendersky, Najork): web pages are cut by HTML tags into typed blocks (header, paragraph, list, table, image, caption) read in top-to-bottom order; font size and boldness are read as importance; neighbouring blocks explain each other; the model checks that images fit their text. This gave U-101.

Four more patents the article names were read in full on 2026-10-17:
- **WO2020033805A1** "Website representation vector to generate search results and classify website" (an application): a site's vector per knowledge domain, compared with expert / apprentice / layperson or quality clusters; only the authoritative cluster is searched for a domain query; a domain's vector can come from a subdomain or section. The application names text, images and links, not layout (Koray's reading adds layout). Gave U-102.
- **US8392394B1** "Merging search results": a business entity = unique title + address + telephone (or URL + title); its homepage is the authority page; results for one entity are clustered; business and aggregator results are separated; a quick-scan column compares rating and price. The patent never says "Twiddler". Gave U-103.
- **US8346791B1** "Search augmentation" (Bharat, Shukla; expired): synthetic queries from titles, anchor text and business listings; place, brand and people's names are not transformed into synonyms. Gave U-104.
- **US11403301B2** "Search result ranking and presentation": the modifier in a query (superlative, range, "by", subjective, soft property) sets the ranking property; the property type sets the presentation (map, timeline, chart, gallery); aliases point to one entity. Gave U-105.

Google's own "AI Overviews and AI Mode in Search" (May 2025) was also read in full: 68 paragraphs, and it gave U-100 (YMYL evidence and expert advice).

Note: the user's file "Visual Semantics.pdf" is not this article; it is Google's DeViSE paper (Frome et al., 2013), also in `to_read`.

## 4. AI Overview citation (U-31, U-69 to U-71, U-79 to U-82)

Google patents, read on Google Patents on 2026-10-14 (description sections; a patent shows a design, not proof of what runs today):

| Patent | Status | What the skill takes from it |
|---|---|---|
| US11769017B1 "Generative summaries for search results" | granted 2023-09-26 | Sources come from the query, related queries, recent queries and implied queries; snippets are picked by term overlap or embedding distance; each summary portion is linked to a document whose content embedding is close enough ("verification"); confidence grows with the number and trust of verifying documents, and a low-confidence summary is not shown (U-31, U-80, U-82) |
| US12158907B1 "Thematic search" | granted 2024-12-03 | Passages (usually paragraphs) are summarised with title, headings and neighbouring passages as context; summaries are clustered into themes; a theme ranks by how many distinct documents mention it (U-81, U-82) |
| US11663201B2 "Generating query variants using a trained generative model" | granted 2023-05-30 | Eight variant types: equivalent, follow-up, generalization, canonicalization, language translation, entailment, specification, clarification; answers to variants corroborate each other (U-79) |
| US20240289407A1 "Search with stateful chat" | published 2024-08-29, pending | Synthetic queries from an LLM, the user's session state, query classification choosing summary / next step / clarification (AI Mode background) |
| US20250124067A1 "Text ranking with pairwise ranking prompting" | published 2025-04-17, pending | An LLM compares two passages for a query; background for writing passages that win a direct comparison |

Not Google's, although SEO articles often call them AI Overview patents: US20240256582A1 (Glean Technologies) and US20240020538A1 (SuSea / You.com).

U-69 to U-71 (open slots, place in the passage, reconciled ranges) come from the user's own reading of three EBC AI Overviews against their cited pages.

## 5. Ranking research and simple language (U-80 and U-82 additions, U-83 to U-87)

The ranking research of 2026-10-16 is summarised in `references/ranking-research.md`, with every system's evidence level and source: Google's ranking systems guide, DOJ exhibit PXR0356 and the remedies opinion (court), the 2024 Content Warehouse leak, the patents, the 2025–2026 core updates and the AI Overview citation studies. U-83 (Why They Rank) and U-87 (evidence levels) apply it; the U-80 `first_party` exception comes from Google's confirmed original content systems; the U-82 additions come from US10783156B1 (passage scoring) and one 2026 citation study (TripleDart, a direction only).

U-84 to U-86 (language read, simple language at B1-B2, draft check) are the user's own method: read every competitor page top to bottom, note its language and how advanced its words are, and write our page in simple English while the Koray rules decide what is said. The CEFR band in `language_level.py` is an estimate from the Flesch-Kincaid grade and the 18-word sentence limit for B1-B2 is a skill threshold; neither is a CEFR standard.

## 6. Papers Koray's visual semantics article names, read in full (2026-10-17)

Each paper is in `source_ledger.json`, paragraph by paragraph. Two claims of the article do not match the papers, and the skill follows the papers:

- **"Are LLMs Reliable Rankers?" (arXiv 2510.06732).** The article presents it as "algorithmic authorship", meaning writing to predefined sentence structures, and says "Rank anything first" raised rankings by 20% to 60%. The paper is an adversarial attack instead. It appends an optimized token suffix to one product description so that small open-source LLM rerankers list the product first (mean rank from 5.5 to about 2.4–4.4). On GPT-5.1 it barely worked (5.76), and the paper gives no 20–60% figure. The skill therefore takes U-122 from it: no text written to steer an AI ranker. Koray's algorithmic authorship rules rest on his lectures (L13, L76), not on this paper.
- **Gemini Embedding 2 (arXiv 2605.27295).** The paper describes a multimodal embedding model offered through an API. It reads document layout and embedded text. It does not say that Google Search uses the model, and it does not compare two layouts of one page. The article's statement that "layout changes produce different vector representations" is Koray's inference (evidence level Inference, U-87).
- DeViSE (2013), VIPS (Microsoft 2003), the clicks–attention–satisfaction paper (Google 2016) and Neural Design Network (Google 2020) support existing rules (L10-04, U-101, U-114, U-78, U-68). They add no rule.
- **Twiddlers, `max_total` and `BlogCategorizer`.** The article attributes these to "Google's DOJ documents". In fact they come from Google's internal "Twiddler Quick Start Guide – Superroot" (2018), leaked in 2019. All 44 liability-trial exhibits on justice.gov were scanned, and none of the four words appears in them. The evidence level is Leak, not Court.
- **Centerpiece annotation.** The source is Martin Splitt's remark in a Duda webinar, as written up by SEJ. Splitt said boilerplate and related-product links are weighted differently, and an off-topic section gets less consideration. The DOJ image the article shows (centerpiece extraction interrupted by share buttons) has not been found yet and stays on to_read.
- **"AI-generated content page" (US12536233B1).** The article says the patent uses "visual segmentation". The text names conversion rate, bounce rate, CTR and design or content quality for the landing page score. "Visual segmentation" is not in it.

## 7. Claims in other sources corrected by the full reading (2026-10-17)

- **Mike King on US20240362093A1.** He says it "builds a narrow, query-specific document set and picks citations by how directly a passage supports the answer, not by rank". In the patent, the custom corpus is a third-party or personal document collection reached through an API, chosen by embedding distance. It says nothing about web ranking or AI Mode citations.
- **The user's `3-ranking-laws-cheat-sheet.md`:**
  - It calls US8595225 "NavBoost". That patent is Google's per-topic popularity patent. Its only time figure is an example of "less than 20 seconds" for a funnel page, not a "30-second good click". NavBoost's ancestor is the implicit-feedback family, US8661029B1 and its continuations, where a long click depends on the query type.
  - It calls US11816176 Google's "information gain" patent. That patent belongs to Locker 20 Inc and covers an online-shopping browser extension. Google's information gain patent is US11354342B2.
  - It says "most content scores 4" on originalContentScore. No source supports this figure.