# Google ranking research (2026-10-16)

Read this before the Why They Rank step (map Step 3 item 13, brief Step 3 item 0c, U-83) and whenever you tell the user why a page ranks or what to do (U-87). Built from five research passes on Google patents, Google's ranking systems guide, the DOJ trial record, the May 2024 Content Warehouse leak, the 2025–2026 core updates and AI Overview citation studies. The full Hinglish report the user has is `reports/Google ranking patents 2026 27.md` on their laptop.

On 2026-10-17 the five notes, the report and the full text of the eleven ranking patents below were read paragraph by paragraph into `source_ledger.json` (every paragraph a rule or a skip with its reason). What they add to the page and the site is in rules U-116 to U-121 (snippet eligibility, links and spam safety, trust layer and provable claims, dated facts, off-page cited sources, measurement without noise). Two corrections from the full reading: US7346839B2's claims also cover domain legitimacy (renewal length, DNS records) and anchors discounted after a domain changes hands; and the user's `3-ranking-laws-cheat-sheet.md` gives patent numbers and figures (a 30-second "good click", "most content scores 4") that no source here supports — never repeat them as fact.

## Evidence levels — a patent is not proof

| Level | Means | Say it as |
|---|---|---|
| **Confirmed** | Google's own docs, blog or sworn testimony | "Google confirms…" |
| **Court** | DOJ v. Google exhibits, opinions, testimony | "the court record shows…" |
| **Leak** | attribute named in the 2024 API leak; weight and live use unknown | "the leak names an attribute…" |
| **Patent** | a patent describes it; nothing shows it runs | "a Google patent describes…" |
| **Inference** | practitioners' reading | "SEOs read this as…" |

Google Patents' own status field is "an assumption, not a legal conclusion", and an expired patent says nothing about whether the method stopped.

**Labels on our own readings (U-220, 2026-11-09).** The section value table and any page-level reading use four labels, which map onto the levels above: `observed` (seen on the page, in DevTools or in the saved SERP; it says what is there, not why it ranks), `documented` (stated in Google's own text, the court record or a patent: say it at that level, Confirmed, Court, Leak or Patent), `hypothesis` (our reading or a practitioner's, Inference) and `unknown` (no evidence either way; it goes to the limits and unknowns register, U-225). Other tools' labels map the same way: Observed → observed, Documented → documented, Hypothesis → hypothesis, Unknown → unknown. No label ever carries a Google weight: no tool can read Google's internal page or section scores.

## The core of ranking (court record)

DOJ exhibit PXR0356 (call with Google engineer HJ Kim, 2025-02-18, justice.gov/atr/media/1398871/dl):
- The final IR score has three high-level buckets: **"ABC – topicality"** (Anchors, Body, Clicks), **"Navboost"** and **"Quality"**.
- "Q* (page quality (i.e., the notion of trustworthiness)) is incredibly important"; "hugely important even today"; "largely static and largely related to the site rather than the query".
- PageRank is "a single signal relating to distance from a known good source, and it is used as an input to the Quality score".
- "Almost every signal, aside from RankBrain and DeepRank (which are LLM-based) are hand-crafted" — sigmoids with thresholds. Inference: pushing one signal past its threshold saturates; fix the weakest bucket first.

NavBoost "runs on 13 months of Google click-and-query data" (remedies opinion 2025-09-02). Glue is "just another name for navboost" covering all SERP features (Nayak). Glue logs queries, results shown, clicks, hovers and dwell; RankEmbedBERT is trained on search logs plus quality-rater scores (Liz Reid declaration, reported Jan 2026). Patent family: US8661029 "Modifying search result ranking based on implicit user feedback" (long-click / short-click ratio; continuations name HJ Kim).

The leak (CompressedQualitySignals, QualityNsrPQData): `siteAuthority` "applied in Qstar"; also `lowQuality`, `unauthoritativeScore`, `scamness`, `serpDemotion`, `nsrOverrideBid` (manual override); `contentEffort` = "LLM-based effort estimation for article pages"; `hostAge` "to sandbox fresh spam"; `siteFocusScore`, `siteRadius`, `siteEmbeddings`; `exactMatchDomainDemotion`, `productReviewPDemoteSite`; a "Good Quality Travel Sites" whitelist of unclear scope (do not plan around it). Google confirmed the documents are real and warned they are "out-of-context, outdated, or incomplete".

## Systems — the `why_rank` keys

| Key | System | Level | What to look at on a competitor | What we do |
|---|---|---|---|---|
| `topicality` | ABC / T*: words on the page and where, anchors, clicks | Court | entity and attribute terms in title, H1, H2s, body; internal anchors that name the topic | target terms in title, H1/H2, body; descriptive internal anchors |
| `passage` | Passage ranking (US10783156B1 for scoring) | Confirmed (system), Patent (scoring) | a self-contained answer under a descriptive heading; tables and lists kept whole | answer-first passage per H2 (U-82); no "however" openers; no passage crossing a heading |
| `clicks` | NavBoost / Glue | Court | proxies only: intent answered early, title and snippet match the query, a centerpiece that ends the search | honest title/snippet; price, days, dates high on the page; the page that ends the search ("last longest click") |
| `site_quality` | Q*, siteAuthority (site-level, slow) | Court + Leak | trust pages, licence, address, team, refund policy; thin or scaled pages across the site | prune and merge thin pages; trust layer; no AI-scaled page sets |
| `links` | PageRank as distance from trusted seeds (US9165040B1); Reasonable Surfer (US7716225B1, expired) | Confirmed + Court | only from an off-page export: referring domains, who links, link placement | few trusted editorial links (tourism bodies, news, associations); in-body links people click; no paid links, no exact-match bursts |
| `freshness` | Query deserves freshness | Confirmed | real "last updated" dates on fees, seasons, departures | dated updates where the query expects fresh facts |
| `trust_eeat` | E-E-A-T via raters → RankEmbedBERT | Court (raters train models); Google: E-E-A-T is not a direct factor | named authors and guides, credentials, first-hand evidence | named guides with licence; first-hand experience in the sentences |
| `original` | Original content systems, reviews system | Confirmed | own data, own photos, departures, prices, group stats | publish first-party data (U-80 `first_party`) |
| `aio` | AI Overview / AI Mode citation | Patent + Confirmed fan-out | which of its passages the AI Overview cites (`aio_audit.py`) | sub-query passages (U-79), corroborated values (U-80), passage paragraph (U-82) |
| `layout` | Page type and function (visual semantics) | Inference (Koray) | centerpiece above the fold, function the visitor completes | U-67, U-68, U-72 |
| `brand` | Brand demand (US9031929B1 site quality score: queries naming the site vs. clicks) | Patent | only from GSC / off-page data: branded searches | Google Business Profile, reviews, YouTube, PR that makes people search the name |
| `focus` | siteFocusScore, siteRadius | Leak | how far the site strays from its topic | keep the site on one topic; remove or noindex off-topic posts |

Other confirmed systems (Google ranking systems guide, updated 2025-12-10): BERT, RankBrain, neural matching, deduplication, exact-match domain, crisis information, local news, removal-based demotion, reliable information, site diversity, spam detection (SpamBrain). **MUM is "not currently used for general ranking."** Retired into core: Helpful Content (March 2024), Panda (2015), Penguin (2016), Hummingbird.

## Corrections to common SEO claims

- **Information gain** (US11354342B2, granted 2022-06-07; continuation US12013887): a score of what a document adds beyond what *this user* has already seen in a session, mainly for an automated assistant. It is **not** a web-wide originality score and is not confirmed in ranking. "March 2026 rewarded information gain" is commentary, not a Google statement. The advice "give what the top results lack" still holds because original content systems are confirmed.
- **Agent Rank** is US7565358 (expired), not US8244689 (that one is about entity de-duplication).
- **Mentions = links**: US8682892 ("Ranking search results", implied links) is lapsed and patent-only.
- **Hilltop**: no primary source found; treat as historical.
- **Sandbox**: Google denies one; the leak's `hostAge` is documented for fresh spam only. A domain past NavBoost's 13-month window is limited by its accumulated quality and click history, not its age.
- **Links**: SpamBrain neutralises unnatural links and the credit never returns, with no Search Console notice. Buying an expired domain is the "expired domain abuse" spam policy.

## AI Overview citations

- Patents: US11663201B2 (eight query-variant types), US11769017B1 (sources from the query plus related, recent and implied queries; a summary portion is linked to a document whose embedding is close enough; confidence from the number and trust of verifying sources), US12158907B1 (passages summarised with title and headers; themes ranked by how many documents mention them). Google confirms fan-out: "multiple related searches across subtopics and data sources"; a page needs only to be indexed and snippet-eligible.
- **Not only top-10 pages are cited.** Ahrefs (March 2026, 863K SERPs): 37.9% of citations from the main query's top 10, 31.2% from 11–100, 31.0% beyond 100 (July 2025: ~76% top 10, different method). seoClarity (Oct 2025): position 1 cited ~43%, position 20 ~7%; 90% of AI Overviews include at least one top-10 URL. Travel (SEOZoom, Italy): over half of citations from outside the top 10.
- AI Mode and AI Overviews share only 13.7% of cited URLs; 45% of AI Overview citations change between generations — sample citations repeatedly.
- One B2B study (TripleDart, 1,000 queries): 64% of citations from the first 40% of a page; comparison tables helped; word count, FAQ schema and domain rating showed no effect. Borderline effects, not travel — a direction, not a law.
- YouTube is the most-cited domain in AI Overviews; Reddit and TripAdvisor are heavy in travel answers.
- An AI Overview cuts the top result's CTR by roughly 58% (Ahrefs, Feb 2026); the fall levelled off in early 2026 (Seer). Brand searches are the traffic an AI Overview does not take.

## 2025–2026 updates

Core: March 2025, June 2025, December 2025, March 2026 (Mar 27–Apr 8), May 2026 (May 21–Jun 2). Spam: Aug 2025, Mar 2026, Jun 2026, Aug 2026, Sep 2026. Since December 2025 Google says smaller core updates run all the time unannounced.
- June 2025: small sites and 2023 HCU victims recovered; pages with first-hand experience improved.
- **March 2026, travel:** OTAs and aggregators fell (TripAdvisor −44.8, Expedia −32.7, Yelp −33.1 Sistrix points; Skyscanner, Viator down); direct operators rose (Accor +40%, Wyndham +34%). Amsive: queries routed "past the OTA layer and toward operators directly"; winners sold a product or service and had proprietary assets. May 2026 partly reversed it for category-defining marketplaces.
- Rater guidelines January 2025: main content mostly AI-generated, copied or paraphrased with little added value is Lowest; exaggerated creator claims can be Low (a "since 2011" claim on a newer domain needs proof). September 2025: AI Overview rating examples added.
- Google (May 2025): "unique, non-commodity content" for both AI features and blue links. Danny Sullivan: "We don't want it to be only the very big things rank well."

## Gaps

No niche-specific AI Overview or core-update study was found for any niche checked so far; whether a SERP feature (for example Google Things to do self-serve listings) is fully live in a given market is checked per project, never assumed. Exhibit-level details (Q* scale, NavBoost field names) were not all checked in primary documents.

## Main sources

justice.gov/atr/media/1398871/dl (PXR0356) · developers.google.com/search/docs/appearance/ranking-systems-guide · developers.google.com/search/docs/appearance/ai-features · developers.google.com/search/docs/essentials/spam-policies · caselaw.findlaw.com/court/us-dis-crt-dis-col/117668348.html (remedies opinion) · google-api-content-warehouse.hexdocs.pm (leak docs) · patents.google.com: US6285999, US9165040B1, US7716225B1, US9031929B1, US8682892B1, US7346839B2, US10783156B1, US10235423B2, US11354342B2, US7565358B2, US11663201B2, US11769017B1, US12158907B1 · ahrefs.com/blog/ai-overview-citations-top-10 · seoclarity.net/research/aio-rankings-overlap · ahrefs.com/blog/ai-overviews-vs-ai-mode · tripledart.com/research/how-ai-overview-chooses-what-to-cite · amsive.com (March 2026 core update analysis) · status.search.google.com
