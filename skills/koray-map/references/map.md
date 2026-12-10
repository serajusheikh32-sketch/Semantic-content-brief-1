# Topical Map workflow

Read SKILL.md first (first question), then `references/data-intake.md` (data intake protocol, the three filters, the three types) and `references/run-protocol.md` (the gates). This file is the map path only. Rule IDs such as `L83-06` point to `scripts/koray_rules.txt`; to read a lecture's rules run `grep "^L83-" scripts/koray_rules.txt`.

The output is an .xlsx the team works from, a Data Ledger .xlsx, and four JSON files (`ownership.json`, `pages.json`, `links.json`, `ledger.json`) that the brief workflow reads, so every page's brief knows which topics it owns, which it may only touch, and exactly which links it carries.

**Nothing may be skipped.** Each step names the rule IDs it applies. The validator refuses to build the map until every automatic check passes and every map review rule is recorded PASS, FIXED or N/A with a reason (U-11).

## Step 1 — Ask for the inputs (always first)

Ask **one question per message**, in the order below, each with one example answer and marked mandatory or optional. Items already in the conversation, in memory or in the project folder are listed once as "already have" and not asked again. Never invent search-demand numbers; the GPT outputs are made by the built-in research steps from the user's inputs (U-137), never typed from memory; if a mandatory item is missing, the map waits for it.

Every item that is data (7–16) is asked for **as a file** (.xlsx, .csv, .tsv, .txt, .md or .docx). The moment it arrives, run the data intake protocol from SKILL.md: `ledger.py add`, report the row count, show what goes where, and add its sheet to the Data Ledger (U-15, U-16).

**A. Business (mandatory)**
1. Website domain
2. Central Entity (e.g., Everest Base Camp Trek, Dental Implants, Project Management Software — or a wider one such as Nepal Trekking)
3. Source Context — what the business sells and how it earns; the services that bring the most revenue (L05-05)
4. Topical border — what is inside and outside the map. If the user doesn't know, propose one and confirm it (L83-01)
5. Brand word vs functional synonyms (e.g., "trek" vs "hike, trekking"; "app" vs "software, tool") — propose them if the user hasn't chosen (L81-01)
6. Does the site already have live pages? yes / no — recorded as `setup["Existing site"]` (U-21)

**B. Demand data (mandatory)**
7. Keyword export (Ahrefs / Semrush / GSC) or Google Autosuggest + People Also Ask lists for the Central Entity. Popularity is judged only from this data.

**C. Custom GPT outputs and AI Overview (all mandatory — U-26; items 8–13 made by the built-in research steps — U-137)**

Ask the user only for the competitor URLs that rank in the USA (item 17, now needed for item 12) and the home page URLs of the sites cited in the AI Overview; item 7 is the keyword list with volume. Then read `koray-map/references/research/README.md` and run its steps in order with the Central Entity as the topic (Entity & Attributes topic-based first), telling the user after each one what came out. Item 14 comes from `serp_fetch.py` or the user, as before.
8. **SERP Analysis** for the Central Entity and its main queries: n-grams, entity relationships, intent, attributes, ontology
9. **Frame Semantics** for the Central Entity: frame elements and contexts
10. **Entity & Attributes** for the Central Entity
11. **Keyword Segregator**: queries with cluster, intent, context and perspective
12. **Context & Perspective**, one per competitor: headings, angles, intents covered, additions
13. **Semantic Triples**: the EAV statements
14. **AI Overview** text, fan-out queries and cited URLs for the Central Entity and its main queries

Each research output goes through `scripts/research/koray_handoff.py`, then `ledger.py split`, and every section becomes its own source (SKILL.md: data intake protocol, and the section on what each Custom GPT holds). If the user does not have one of these, list it in `missing_inputs` with what it limits; the user sees it in the gate.

**D. Existing site (mandatory if the site already has pages)**
15. Sitemap URL — fetch every page's title and headings yourself
16. Google Search Console export, 12–16 months (pages and queries), to keep pages that already earn clicks. With a Search Console login on the machine, `python scripts/gsc.py export <site> --days 486` writes it (query + page CSV, U-125); the site audit's speed check is `scripts/pagespeed.py <url> --runs 3`, mobile and desktop (U-123), and its technical check is `scripts/site_audit.py run <site> --crawl --max-pages 50` (SEOmator, U-131); Bing's side is `scripts/bing.py queries / pages / crawl <site>` (U-130)

**E. Optional**
17. Competitor domains (up to 5) — fetch their sitemaps/menus/headings to find attributes; never copy their map (L03-01)
18. Authors/reviewers and their YMYL credentials (L28-03)
19. Competitors' off-page data for Why They Rank (U-83): an Ahrefs / Semrush export per competitor domain — Domain Rating or Authority Score, referring domains, organic traffic, top pages, branded keywords. Add it with `ledger.py add … --name "Off-page: Ahrefs" --kind finding --meta "<metric columns>"` and place every item `SETUP` with the reason "Why They Rank". Without it the links and brand rows say `not supplied`.

## Step 2 — Confirm the setup

Restate in one short block: Central Entity, Source Context, Central Search Intent ("Know & Buy", "Know & Book", L04-01), topical border, brand and functional synonyms, main revenue attributes, the Source-Context type (store/booking, clinic/expert, affiliate/review) and the section order it implies (L82-01, L83-02, L25-05). Proceed unless the user corrects it.

Expert-layer setup (U-138: these add to the setup and never change the lines above), recorded in `setup`: the audiences and the tasks each comes to do (U-152); the provider location, content locations and serving area (U-156); the Entity Home page (U-164) and the separate entities with their `@id`s (U-166); the owner-approved positioning sentence and the claim-type → corroboration map (U-168). Ask for any of them you cannot read from the site, one question at a time; a missing one goes to `missing_inputs`.

The expert checks (A35–A50, `expert_checks.py`) read these setup keys and node fields; each rule stays on the review list for the reading (PARTIAL_AUTO):
- `Money URL prefixes` (the site's own money-page folders, e.g. `/products/`, `/plans/`, `/treatments/`, `/tours/`) when money pages live outside this map, so A33w (L38-04) can recognise the root's first link as a money page.
- `Brand`; `Audiences` `[{audience, tasks: [{task, to}]}]` (A35, U-152); `Locations` `{provider, content, serving}` (A39, U-156); `Lexical relations` `{hypernym, hyponyms, meronyms, synonyms, siblings: [{term, to}]}` (A38, U-155); `Brand questions` `[{question, to}]` covering what is, pricing, reviews, alternatives/vs, legit, book or contact (A43, U-162).
- `Entity Home` (a node URL, the homepage, or a URL in `Brand pages` `{about, contact, reviews}` when the brand pages live outside this map) and `Entities` `[{name, type, home, @id, relation, qualifier}]` (A44, A45, U-163, U-164, U-166); `Positioning` (one owner-approved sentence) and `Corroboration map` `{subjective, category, location, objective}` (A46, U-168); `Brand images` `{logo: <one file>, people}` (A50, U-170).
- `Site tasks` (a list) names U-150, U-160, U-165, U-167, U-169, U-172, U-174, U-183, U-190 and U-194, and every AI-visibility task says `fast lane` or `slow lane` (A47).
- On every content node (Commercial or Informational): `persona`, `need_state` (research / compare / decide / use), `job` (A35); `followups` `[{question, to}]` or `"none — <reason>"` (A36, U-153); `grounding` likely / memory (A41, U-159). `to` is a node id, `H3:<topic>` from `h3_topics`, or `border — <reason>`.
- No year in a URL; a Move, Redirect or Merge in `existing_pages` lands on a node of the same topic, never the homepage (A37, U-154, U-187). Sibling nodes with one `class` and `facts_fields` share those fields in order (A40, U-157). A48w warns when an ownership topic's nearest page by TF-IDF is not its owner, and lists content nodes that own no topic (U-175). `why_rank` per engine and `why_rank_pairs` as in the brief (A49). Fan-out source names as in the brief (A42, U-161).

## Step 3 — Attribute inventory and filter

1. **Raw map first (L81-11, L31-01):** list every attribute of the Central Entity from the demand data, the GPT outputs, competitors and the existing site as raw Entity + Attribute pairs (L03-03), then annotate them with predicates, adjectives and context terms. Cover: root, rare and unique attributes, typed and prioritised Unique → Root → Rare (L19-01); attributes that are explicit or only implied in a query (L31-02); derived attributes (altitude → safety/medical, L29-01); states — too much / optimum / none — and variables (L31-03); types and sub-types (hypernym → hyponyms, L81-05); components (meronyms); brands and entity classes with sibling brands (L62-05); comparisons, antonyms and both extremes (benefits and risks, L45-02); siblings; history, origin and essence (L81-09); local use cases (L81-06); alternatives and competitors (L81-07).
2. **SERP Analysis — every item of every part is placed (U-08).**
   - N-grams: into titles, H1s and the sitewide n-gram list (`SETUP`, L05-01).
   - Entity relationships: each becomes a link in the link map, an ownership touch, or a node.
   - Intent: sets each node's page type (package page = Commercial, article = Informational) and the section order.
   - Attributes: the three filters and a type, then a node or an H3 topic.
   - Ontology: sets parent → child nodes.
3. **Frame Semantics (U-09).** Every frame element (Traveler, Destination, Duration, Cost, Means, Risk…) and every context becomes an attribute of a node, an H3-only topic, or is dropped with a reason.
4. **Context & Perspective (one per competitor).**
   - Headings: show which topics competitors give a page or a section.
   - Angles: an angle with its own demand becomes a node or an H3 topic.
   - Intents covered: checked against the node list.
   - Additions: each becomes a node or an H3 topic, or is dropped with a reason.
5. **Semantic Triples.** Each triple's attribute has an owner node; the triples are the start of the site's fact set (L65-01).
6. **Entity & Attributes.** Every attribute goes into the raw map and through the Filter and Type steps below.
7. **Keyword Segregator.** Each cluster maps to a node; the intent label sets the node's page type; the context and perspective labels tell apart clusters that share words but need different pages.
8. **AI Overview.**
   - Sentences: break each into entity | attribute | value, record which cited source confirms the value, and give each attribute an owner node.
   - Fan-out queries: join the demand data.
   - Cited URLs: competitors to check. `scripts/aio_audit.py` traces each AI Overview sentence to the cited passage it is closest to and lists the pages' formats and schema (see `koray-brief/references/brief.md`, Step 3 item 8); use it for the map's main queries too.

   - Query variants (U-79): give each query of the Central Entity's main queries a `variant` field on its ledger item — equivalent, follow-up, generalization, canonicalization, translation, entailment, specification or clarification (Google's query-variant patent). A type with no query in the data is reported "none in data" in the gate block; never invent one. Every follow-up and specification variant gets a node or an H3 topic.
   - Themes (U-81): a topic that at least half of the read competitors give a heading to is a theme (Google's thematic-search design ranks a theme by how many distinct documents mention it). Every theme gets a node or an H3 topic, or Drop with a reason. A theme never sets the type (U-14) and never replaces the three filters.
   - Fan-out by source (U-161): sub-queries an engine really ran are `fan-out (<engine>, <date>)`; LLM-generated ones are `synthetic (<tool>, <date>)`, never volume and never a node on their own. Each main query also gets its `grounding` label, likely or memory (U-159), and its follow-up questions after an AI answer (U-153).
   - Citation audit (U-207): when answers of Google AI Overview, ChatGPT, Gemini or Perplexity are supplied, run `citation_audit.py` on them, as in brief Step 1 item 7b. Every answer line gets its source, the words taken, the heading, the format, its place on the page, the EAV triple, the sentence pattern and the likely reason. Each engine's pattern goes to `references/engine-patterns.md`. It informs the nodes; it never overrides the map's ownership.

   In each of these steps an item ends as a node id, `H3:<topic>`, `SETUP` (with what it sets), `BORDER` or Drop with a reason.
9. **Filter (L16-01, L15-04, U-13) — all three, never two.** Every attribute gets **Prominence**, **Popularity** and **Relevance**, each yes/no with one line of written evidence (definitions in SKILL.md). All three yes = primary attribute. Popular but not relevant = Drop. Decision: **Keep** (own page), **H3 only** (covered inside a parent page because demand, depth or SERP strength is too low, L09-04) or **Drop** (with reason). Repeat attributes that strengthen the business vector.
10. **Type (L19-01, U-14):** every attribute is **Root**, **Rare** or **Unique**, judged from the entity class, never from how many competitors mention it. The map is complete only when all three types are covered. Priority and batch order follow Unique → Root → Rare.
11. **Context weighting (L34-03, L05-05):** attributes that matter more for this business get more nodes and higher priority.
12. **True class (L82-03, L83-04):** classify each attribute by what it really is ("glasses for bald men" is style, not demographic) and use the correct attribute for the entity class (motor vs engine; trek grade vs climbing grade).
13. **Why They Rank (U-83, A26) — site level.** Read `references/ranking-research.md` first. For every declared competitor, write one `why_rank` row per ranking system — at least `topicality`, `passage`, `clicks`, `site_quality`, `links`, `freshness`, `trust_eeat`, `original`; `aio`, `layout`, `brand`, `focus` where the data shows them — with `observed` (what the competitor's site shows: its topic coverage from Context & Perspective and its sitemap, how its pages answer, trust pages, update dates, first-hand data, its AI Overview citations, its off-page numbers), `source`, `our_status` (ahead / equal / behind / unknown) and, where behind or unknown, `our_action` with `home` = a node id (the node that closes the gap) or `SITE: <task>`. `source` is the exact name of a Data Ledger source or `site read: <competitor domain>` for pages of that site you fetched and read; A26 fails on any other, and on an `observed` shorter than six words. Links and brand demand come only from an `Off-page: …` or GSC source; otherwise `not supplied — <what that limits>`. Each pattern is what likely helps the site, never the reason it ranks (U-58). A gap that needs a page becomes a node; the builder writes the **Why They Rank** sheet with the plan sorted strongest evidence first (U-87). When AI engine results exist, add per engine whether each competitor was retrieved and cited (U-176); compare competitors in pairs with the evidence (U-177); the optional co-citation run (U-178) and Deep Research sub-query audit (U-179) feed the same sheet, only after the user agrees any cost.

## Step 4 — Core and Outer sections

- **Core** = Central Entity + Source Context, deep on the monetized attributes: every type, condition and variation (L03-04, L04-01). **Outer** = Central Entity + "Know": flat and high level — culture, geography, history, people, comparison entities (L04-04, L83-05). Outer's job is traffic, historical data and relevance proof. Every Outer node links to at least one Core node (L04-03), and each Outer attribute feeds a specific Core page through meaning (L05-04).
- **Source Context sets order and depth (L82-01, L83-02, L25-05, L05-03):** a sales/booking business puts products, packages and brands first; an expert/clinic business puts health, safety and conditions first; an affiliate/review business puts reviews, comparisons, alternatives and price ranges first. Record the order in `setup["Section order"]`.
- **Commercial engine (L82-02):** the most expensive or most technical component of the offer gets the deepest cluster with material/technical definition nodes. In a commercial Source Context every sub-part node carries its price attribute (L83-06).
- **Classifications at the centre (L81-02):** the main classifications (types, grades, routes) sit at the centre of the map; group sections by their closeness to the Source Context (L81-10).
- **Core–Outer border (L81-07, L81-08, L82-07):** alternatives and competitor entities form the border; define competitor entities; the primary comparison entity, brands, disambiguation nodes and comparative entities sit in Outer.
- **YMYL depth (L82-05, L29-01):** where the Source Context supports it, add deep domain nodes (anatomy, conditions) and mark every YMYL node `ymyl: true` and `expert_author_required: true` (L28-03).
- **Quality nodes (L34-01, L05-02, L29-03):** 5–10 of the strongest Core/YMYL pages, linked one click from the homepage.
- **Plan (L03-02, L03-01):** state how the map uses Vastness, Depth and Momentum; the map is designed to change perception, not copied from the SERP.

## Step 5 — Generate nodes

- One node = one macro context = one page with its own brief (L06-02, L03-05). The raw pair is Entity + Attribute.
- Tightly bound comparisons (searched together as "A vs B") = one page (L30-03); antonyms (hot/cold, safe/dangerous) = separate pages that link each other (L30-04).
- State before attribute: /altitude-sickness/ then /altitude-sickness/symptoms/; /tooth-decay/ then /tooth-decay/stages/ (L30-05). The tree roots on the primary derived attribute branch (L30-02).
- Hypernym → hyponyms as parent → children (L81-05). Exact query predicates can be nodes, written as the exact phrase (L81-04).
- Bridge nodes connect one cluster to the next (L30-07). Related nodes sit next to each other (L81-03). Tightly bound clusters are marked in the map (L31-04).
- Selection-guide clusters (which product or service suits which need, level, season or budget) connect informational nodes to commercial intent (L82-04).
- Disambiguation nodes tell the knowledge graph which meaning of the entity you cover (Everest the mountain vs other "Everest" meanings; Python the language vs the snake) (L82-07). Some entities are defined twice — in context and generically (L83-05).
- History, origin, essence and generic definitions of related entities sit at the Outer edge (L81-09).
- Names stay exact: a number or punctuation mark changes the meaning (14-day vs 12-day) (L83-07).
- Start lean: fewer consolidated pages first (L30-06); a tight Root → Seed → Node cluster (≈27 pages) can outrank giants, so publish clusters complete (L28-01).
- Classes of sibling entities (several treks, regions) share one brief template — 80–90% identical, same H2 positions, zero-volume attributes kept in position, 10–20% entity-specific attributes; record the class on each node; the class can be bulk-tested as a sensing network (L26-01, L26-02, L26-03, L26-04). The network extends to sibling entities and up to class level (L04-05).
- Stick to the planned map; no random unrelated pages (L27-03).
- Low-demand, low-depth topics are H3-only topics on a parent page (L09-04).
- **Layout and function (U-72, U-73, U-74 — Koray's visual semantics).** A topical map defines the page type and functional layout, not only entities and attributes. Every node records `layout`: the page type its query type needs, the function the visitor completes there (compare, filter, calculate, book, follow steps) and the centerpiece component. Take the query type from the Keyword Segregator intent label (U-30). Koray's examples: experience query → forum-style page; local service query → directory or listing page; price query → hybrid page (immediate answer, then providers, comparison, quote); instructional query → step-by-step guide with few service elements. A query type that needs no layout of its own gets no page (H3 topic, L09-04); nodes with the same layout, function and macro context are merged. A function the site does not perform yet is written `to build` (U-74).
- **Expert-layer node checks (U-138, under the lecture rules above):** run the lexical-relation pass on the Central Entity — hypernym, hyponyms, meronyms, synonyms, siblings — each to a node, an H3 topic or the border (U-155); give the brand's own questions (what is the brand, pricing, reviews, alternatives, is it legit, how to book) an owner node or H3 (U-162); record each target query's persona, need state and job, and send a query that fits no audience or task to the Relevance filter (U-152); check each target query's nearest page by text similarity against its owner and list pages far from every cluster for a prune-or-merge decision — the map decides, the measure flags (U-175).

## Step 6 — Hierarchy and URLs

- Root → Seed → Node (L07-05). Roots may be the Core hub and an Outer hub.
- The parent folder decides the macro context and title (L07-01); relevance starts at the URL (L30-01), and a clean path forms the contextual crawl path (L07-06).
- URLs: lowercase, hyphenated, the raw concept (not the title, L06-04), no word repeated in the path (L07-02), slugs 1–2 words where possible (L10-01); shorter URLs are preferred canonicals (L10-05). Core flat and close to the root; Outer may nest.
- A slug word shared across two branches means those two pages must link (L07-03).
- URL permanence (U-154): an established URL is never moved to an unrelated topic; recurring and seasonal pages keep one URL updated each cycle. Sibling entity pages share one title/H1 pattern, facts-box field order and units (U-157).

## Step 7 — Titles, meta, images

- **Processed title** per node with a named technique: conjunction/conditional synonym, context expansion, plural set + attributes, hypernym + hyponyms (L06-01); numeric value for list pages; colon encapsulation; conditional synonyms (L46-01). Core titles repeat contextual terms (cost, permit, package, itinerary, booking) (L06-03) and the CSI n-grams appear sitewide (L05-01). Map node → title → meta → headings keep the same macro context (L09-02).
- **Meta description** in the page's heading order: macro context → main attributes → most probable instances → service attribute → micro context last (L08-01). Same-class pages share one description template (L08-03).
- **Image file**: max 3 words, no stop words, may reorder (ebc-permits.jpg) (L10-02, L32-01).
- **Planning columns** kept for every node: URL, description, image, alt, publication date, published/status (L09-05).
- **Snippet layer and brand pages (U-146, U-163, U-170):** inside the title rules above, the meta description also names the brand, the category and one owner-confirmed differentiator; the brand pages (About, Contact, Team, Reviews, each main service) have distinct titles and descriptions; one logo file and one primary photo per person are used everywhere.

## Step 8 — Ownership and links

- **Ownership (U-02):** every kept attribute and main question has exactly one owner node; list which pages may only touch it (partial answer + link).
- **H3-only topics:** each has a parent page and a reason (L09-04). A topic that is also in Ownership has the same page in both places, and no topic is called "FAQ" — list the actual questions as separate H3 topics (U-20). On a package page the brief groups those questions under its FAQs H3 as H4 questions (U-24); the map still lists each question.
- **Every live page gets a node or an action (U-21).** A live URL that fits no node is never left out silently: give it a node, or Merge / Redirect / Remove with the target.
- **Link map** (page level): Outer → Core (L04-03); root and attribute pages connected with equity flowing toward the root (L17-04); cross ("X") links between pages that are each other's micro context (L09-03, L08-02); antonym pairs; hubs link their most important child from the top (L23-03); shared-word branches (L07-03). Every link has a reason, an anchor and a position (U-18): `MC-H2` (on a main-content H2), `MC-H3` (on a main-content H3/H4), `SC` (supplementary content) or `WAIT`. High-priority links sit on H2s with distance, lower-priority ones on H3/H4 or in SC (L23-05). **A page has at most 5 `MC-H2` links** — this number is a skill threshold built on L23-02 ("links are few and spaced"); the lectures give no number, say so whenever you mention it (U-19). **No main-content link to an unpublished page (L62-07):** when the target's status is not Green, the position is `SC` or `WAIT`, and `when_live` holds the position it moves to once the target is published. The brief workflow copies these links exactly, so decide them here. Reciprocal links are not mandatory — route equity to the page that needs it (L80-01). When an anchor or H1 changes, list the linking pages to update (L24-05).
- **Data first (L65-01):** the attribute list, facts and ownership form the site's structured data set before any writing.

## Step 9 — Priority and production

- **Publishing order (L29-02, L83-03):** Root and money pages → YMYL quality nodes (they classify the site with the authorities) → taxonomy nodes (types, components, brands — they grow queries and impressions; clicks follow) → remaining Core by revenue → Outer.
- Batch 1 ≈ 20 high-quality pages published together, then patternless batches with varied days, times and volume; no mass AI dumps (L33-01, L33-02, L11-01). Put `batch` on every node. Launch outside core updates (L11-02); every crawl must find fresh, accurate, structured content (L11-03); expect a staircase, then a spike at a core update (L11-04). Publish the network structure first so imitators reinforce it (L31-05).
- When a target goes live, add links on the earlier pages pointing to it (L33-03).
- Status colour for every node: Black no brief, Orange brief ready, Yellow writing, Blue written/scheduled, Green published (L12-01); content sprints run on these colours (L28-04). Existing live pages start Green.
- **Site tasks from the ranking research (U-116 to U-121).** The map's setup lists them as `SITE:` tasks in this order, each with its evidence level (U-87): (1) prune or merge thin and near-duplicate pages ('X in N days' or 'X in <city>' variants made from one template, off-topic posts) — scaled content is a spam target and site quality is site-level (U-117, Court/Confirmed); (2) the trust layer — registration and licences, trade-body membership, street address, the named team with their credentials, refund and cancellation terms, and proof for every company claim such as the founding year (U-118, U-103); (3) snippet eligibility of every page type (U-116); (4) dated facts on fee, rule and price pages (U-119); (5) off-page sources — a video per main product or service with chapters named after its sub-queries, disclosed forum answers, reviews after each order or job, the Business Profile (U-120); (6) a few trusted editorial links at a steady pace, never bought, exchanged or from expired domains (U-117); (7) measurement — AI Overview captured 2–3 times, AI Mode separately, branded queries in Search Console, no overhaul during a rollout (U-121, L11-02).
- **Site tasks from the expert layer (U-138), after the seven above:** entity schema on the Entity Home (U-165); brand + topic demand work (U-167); press and mentions hub (U-169); review platforms (U-172); the "How did you hear about us?" question with AI assistants as options (U-174); honest comparisons and no manufactured independence (U-150); a fact change published everywhere at once (U-183); AI visibility reported as a rate with a range (U-194); every AI-visibility task marked fast lane or slow lane (U-160); a change meant as a test with hypothesis and control (U-190). Technical items for the developer (raw HTML holds the content, time to first byte for AI fetchers, early answer, no headings in the navigation, dates that agree) come from the audit path's A9 (U-184, U-185, U-186). What the key pages show in a browser (visual semantics, first screen, speed, rendered headings) comes from the audit path's A11 DevTools check (U-223).
- **Existing site:** map every live URL to Keep, Update (brief in the koray skill's UPDATE mode), Merge, Redirect (301), Move (wrong parent folder) or Remove. Never drop a page that earns clicks without a redirect.

## Step 10 — Review, validate, build

1. Run the scripts from this skill's `scripts/` folder (set `S=<skill folder>/scripts`). Do not rewrite them. `python $S/check_coverage.py` must pass first. The validator and the builder also check the registry themselves (R01): a changed lecture rule line, or an empty or malformed registry, stops the build.
2. Write the map as JSON (shape below). Go through every map rule in `koray_rules.txt` (scope M) that has no automatic A check and record it in `rule_review`: PASS with where it shows **and a quote from there** (`{"where": "node CO1", "quote": "<5+ words copied from node CO1>"}`), FIXED (what changed, where, the new text quoted) or N/A (why, 15+ characters; A34, U-128). A PASS without evidence fails the review check (U-11), and so does a PASS that names no node id, sheet, field, setup item or check id.
3. **Place every ledger item** (node id, `H3:<topic>`, `BORDER`, `SETUP` or `Drop` with a reason) and fill the three filters and the type on every query and attribute. Then run `python $S/ledger.py gate ledger.json --nodes map.json`. An `H3:<topic>` placement must name a topic that is in the map's `h3_topics`.
4. **Pre-build gate (U-22) — mandatory, never skipped.** Show the user the gate block: per source how many items came in and where they went, the rows that were not added and why, the competitors expected, the files set aside, which steps were done (every step is recorded in the ledger's `steps_done` by id — `1`, `2`, `3.1` … `3.13`, `4` … `9`, see `ledger.py steps`; a step that does not apply is recorded `done: false` with the reason, and a step missing from the list closes the gate), which inputs are missing and what that limits. Wait for the user's yes, then set `gate.shown` and `gate.confirmed_by_user` in the ledger and `approved_fingerprint` in `map.json` to the value printed by `python $S/validate_map.py map.json --ledger ledger-map.json --fingerprint`. If the map or the ledger changes after that, the build refuses until the user is asked again.
5. Run `python $S/build_map.py map.json <project>/<Site>-Topical-Map.xlsx <project>/ownership.json --ledger ledger.json`. It also writes `pages.json` and `links.json` for the brief workflow. The script refuses to build while any check fails. Fix and rerun; never build the xlsx by hand. Then `python $S/ledger.py build ledger.json <project>/<Site>-Data-Ledger.xlsx`.
6. Copy the map xlsx, the Data Ledger xlsx, `map.json`, `ledger.json`, `ownership.json`, `pages.json` and `links.json` to `/mnt/user-data/outputs/` and present them. The user keeps these files: they are the project folder every later brief reads.
7. Reply briefly in Hinglish: nodes (Core/Outer), quality nodes, YMYL nodes needing an expert author, batch 1, items read vs placed per source, primary attributes, Root/Rare/Unique counts, SERP findings and frame elements mapped vs dropped, dropped attributes worth noting, live pages without a node, waiting links, warnings. Ask which page to brief first.

**Updating an existing map.** Change `map.json` (nodes, ownership, links) and rebuild the same workbook; the change lands in the existing sheets. Never deliver a change as an extra patch sheet. When a page is published, set its status to Green, move its `WAIT` links to their `when_live` position, rebuild, and list the pages whose briefs now gain a link (L33-03).

**Map JSON shape**

```json
{
  "setup": {"Website": "…", "Central Entity": "…", "Source Context": "…", "Central Search Intent": "…", "Topical border": "…", "Section order": "…", "Brand synonym": "app", "Functional synonyms": "software, tool", "Existing site": "yes"},
  "attribute_filter": [{"attribute": "…", "type": "Root", "prominence": "yes", "prominence_evidence": "…", "popularity": "yes", "popularity_evidence": "720 searches/mo", "relevance": "yes", "relevance_evidence": "…", "decision": "Keep", "reason": "…"}],
  "nodes": [{"id": "S1", "section": "Core", "layer": "Seed", "parent": "R1", "raw_pair": "project management app + pricing", "title": "…", "h1": "…", "url": "/project-management-app/pricing/", "macro_context": "…", "node_type": "attribute", "page_type": "Commercial", "layout": "hybrid price page: immediate price answer, then plan comparison and trial form; centerpiece = price facts box + trial button", "meta_description": "…", "image_file": "pm-app-pricing.jpg", "alt_text": "…", "quality_node": true, "ymyl": false, "expert_author_required": false, "batch": 1, "priority": 2, "status": "Black", "class": "", "rules": "L03-03, L07-01"}],
  "ownership": [{"attribute": "price per user", "owner": "S1", "touch_pages": "R1, plans"}],
  "h3_topics": [{"topic": "phone charging cost", "parent_page": "S1", "reason": "no demand, no depth (L09-04)"}],
  "links": [{"from": "O1", "to": "R1", "position": "MC-H2", "anchor": "…", "reason": "Outer → Core (L04-03)"}, {"from": "R1", "to": "O1", "position": "SC", "when_live": "MC-H3", "anchor": "…", "reason": "touch → owner; target not published (L62-07)"}],
  "existing_pages": [{"url": "/blog/old-post/", "action": "Update", "node": "S1", "notes": "320 clicks/yr"}],
  "why_rank": [{"competitor": "rival.com", "system": "original", "observed": "a live price calculator with team size and billing period on every plan page", "source": "site read: rival.com", "our_status": "behind", "our_action": "add a price calculator to every plan node", "home": "S1"},
               {"competitor": "rival.com", "system": "links", "observed": "DR 52, 1,240 referring domains", "source": "Off-page: Ahrefs", "our_status": "behind", "our_action": "earn 2-4 editorial links a month from tourism bodies and travel media", "home": "SITE: link building"}],
  "rule_review": {"PASS": {"L03-01": {"where": "Setup: Vastness, Depth, Momentum", "quote": "<5+ words copied from that Setup row>"}}, "FIXED": {"L30-06": {"note": "merged two thin nodes", "where": "node CO2", "quote": "<5+ words of the merged node>"}}, "N/A": {"L82-02": "a booking site, not a product store: no components"}}
}
```

`parent` is null for Root nodes. `existing_pages` only when the site has live pages. SERP Analysis and Frame Semantics items are not typed into the map JSON: they live in the Data Ledger, one source per component, and A23 checks their placement. `page_type` on a node is `Commercial` (package page) or `Informational` (article); the brief reads it.

## Red flags — stop and fix

| Thought | Reality |
|---|---|
| "No SERP/Frame GPT output, I'll infer it" | Mandatory input. Ask; the map waits. |
| "I read the GPT output, I have the gist" | Split it by script. Every section is a source; every row is placed. |
| "This GPT is only for briefs" | All seven inputs are mandatory on both paths (U-26). |
| "The AI Overview is just a summary" | Every sentence is an EAV with an owner node (U-32). |
| "This rule doesn't matter for this site" | Record it N/A with the reason. |
| "YMYL page, but any writer can do it" | `expert_author_required: true` on every YMYL node. |
| "The validator is too strict, build by hand" | Never. Fix the map. |
| "Popularity and Relevance are enough" | Three filters, always. Prominence too, with evidence. |
| "Both competitors have it, so it is Root" | Type comes from the entity class, not from competitors. |
| "The user pasted the data, I'll retype it" | Ask for the file. The script reads every row. |
| "This live page fits no node, skip it" | Give it a node or an action. Never silent. |
| "Their DR is probably about 50" | Links and brand come from the user's export or say `not supplied`. Never estimate (U-83). |
| "They rank because of their FAQ" | A pattern likely helps; it is never the reason. Name the system and its evidence level (U-58, U-87). |
