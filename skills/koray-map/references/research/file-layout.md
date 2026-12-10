# Research file layout (shared by all 7 research steps)

The user wants every competitor's research in **one Excel workbook per competitor, one or more
tabs per skill** (they open it in Google Sheets), named so it can be found later for another
client. Never leave loose files in Downloads.

`<base>` is `Downloads\SEO Research` on the user's computer. In a sandbox with no Downloads
folder, it is `research\` inside the koray project folder, and every workbook is presented to the
user at the end with the other project files. The `koray-handoff\` workbooks made by
`scripts/research/koray_handoff.py` sit in the same `<Topic>` folder.

```
<base>\<Topic>\
  <Competitor Name> - <Topic>\
    <Competitor Name> - <Topic>.xlsx                    ← what the user opens
    source (md)\
      <Competitor Name> - <Topic> - Context and Perspective.md
      <Competitor Name> - <Topic> - Entity and Attributes.md
      <Competitor Name> - <Topic> - Frame Semantics.md
      <Competitor Name> - <Topic> - KD Terms.md
      <Competitor Name> - <Topic> - Ontology.md
      <Competitor Name> - <Topic> - Page Text.txt       (fetched text, the evidence)
  All Competitors - <Topic>\
    All Competitors - <Topic>.xlsx
    source (md)\
      <Topic> - SERP Analysis.md
      <Topic> - Keyword Segregation.md
      <Topic> - KD Terms.md
      <Topic> - Entity and Attributes (Topic-Based).md
      <Topic> - Entity and Attributes (Merged).md
      <Topic> - Ontology.md
      <Topic> - Frame Semantics.md
      <Topic> - Competitor Differential.md              (Part D)
      <Topic> - N-grams.md
    research data\                                      (html, text, coverage files)
```

Every `.md` path a skill names is inside that folder's `source (md)\`.

## Steps after writing or updating any .md

1. Save the skill's Markdown into `source (md)\` (one file per skill per page; tables stay as
   Markdown tables — the converter turns them into sheet rows).
2. Rebuild the workbook:
   `python -I "scripts/research/md_to_xlsx.py" "<competitor or All Competitors folder>"`
3. Tell the user the .xlsx path (not the .md path) and which tabs were added.

How the converter lays out tabs: `| Field | Analysis |` heading blocks become one row per
heading (`C&P - Headings`); tables with the same header merge into one tab with a Section
column (`E&A - Main`); all other text goes to `<skill> - Notes`; Page Text gets its own tab.
So keep repeated tables under one consistent header row.

## Naming rules

- **Topic** in Title Case, as the target keyword reads: `Everest Base Camp Trek Cost`.
- **Competitor Name** is the brand name in Title Case, not the domain: `nepalhikingteam.com` →
  `Nepal Hiking Team`. Put the domain and URL in the file's header line.
- One page analysed by a skill → that competitor's folder. Topic-only or multi-page output →
  `All Competitors - <Topic>`.
- If a .md already exists, ask before overwriting (or save as `... (v2).md`).
- If the user names a client or project, add it as a level above the topic:
  `<base>\<Client>\<Topic>\...` (in koray, the client is the project's site).
- If the user later connects Google Drive, the same workbook can be uploaded as a Google Sheet
  into a matching Drive folder.
