#!/usr/bin/env python3
"""Citation audit for every answer engine (U-207): Google AI Overview, ChatGPT, Gemini and Perplexity, one method for all,
on any niche. It explains how each engine cited. It does not write content rules: what one topic shows stays an
observation (U-201, U-194).

Usage:
  python citation_audit.py out.xlsx <answer file> [<answer file> …] [--our <our page URL>] [--html URL=file.html …]
                           [--json out.json]

Each answer file is the aio_audit.py form with an ENGINE line (ANSWER: may stand for AIO:). One file per engine and
question, one S-block per answer line with the links the engine showed for that line:
  ENGINE: Perplexity
  QUERY: <the question asked>
  ANSWER:
  S1: <first line of the answer, copied as shown>
  CITED: <link> <link>
  S2: <next line>                    (no CITED line = the engine wrote it without a source)
A file in the AI Overview form (QUERY: and AIO:, no ENGINE line) is named Google AI Overview by its form. Each row's
s_line is the S-number in the file; line is the running sentence count (one S-block may hold several sentences).

For every answer line (FIELDS):
  - the source and its type (official body, forum or social, video, encyclopedia, other site);
  - the words taken (the longest identical run) and the source sentence closest to the line;
  - the heading above the source passage, its format (paragraph, list item, table row, heading) and its place on the page
    (top, middle or bottom third, and the percentage);
  - the source sentence as subject | predicate | object and the value it holds (EAV);
  - the sentence pattern;
  - the features that likely made it the pick (reasons).
Then the pattern per engine and a comparison of the engines. Pages are fetched once (aio_audit.load_page); a page that
blocks the fetch is saved from the browser and passed with --html. The matching is lexical (aio_audit.py): an estimate
of where the words came from, never proof. Engines change by day, place and person: each file is one sample (U-194).
"""
import json
import os
import re
import sys
from urllib.parse import urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import aio_audit as AA  # noqa: E402

# The fields of every answer line. Locked (U-207): a field may be added, never removed (test CitationAudit).
FIELDS = ("engine", "query", "line", "answer_line", "cited", "cited_urls", "source", "source_type", "our_page",
          "verdict", "match_type", "words_taken", "source_sentence", "heading", "question_heading", "first_after_heading",
          "format", "position", "position_pct", "subject", "predicate", "object", "value", "sentence_pattern",
          "sentence_words", "numbers_not_in_source", "reasons",
          "page_zone",  # 2026-11-13: intro (under H1) / body / before H1, apart from the top-middle-bottom thirds
          "s_line")  # ISSUE-22: the file's own S-number; "line" stays the running sentence count
ENGINES = ("Google AI Overview", "ChatGPT", "Gemini", "Perplexity")
OFFICIAL_RE = re.compile(r"(\.gov(\.[a-z]{2})?$|\.gob\.|\.gouv\.|\.go\.[a-z]{2}$|\.gc\.ca$|\.mil$|\.int$|\.edu(\.[a-z]{2})?$|"
                         r"\.ac\.[a-z]{2}$|(^|\.)(who|un|europa|nhs)\.(int|org|uk|eu)$)")
FORUM_RE = re.compile(r"(^|\.)(reddit|quora|facebook|stackexchange|stackoverflow|tripadvisor|x|twitter|linkedin|instagram|"
                      r"tiktok|pinterest)\.com$")
VIDEO_RE = re.compile(r"(^|\.)(youtube|youtu|vimeo)\.(com|be)$")
ENCYC_RE = re.compile(r"(^|\.)(wikipedia|wikidata|britannica)\.(org|com)$")
MODALS = ("is", "are", "was", "were", "be", "been", "has", "have", "had", "should", "must", "can", "cannot", "may", "might",
          "will", "would", "could", "do", "does", "did", "goes", "lies", "varies")
VERB_BASES = ("cost", "take", "require", "need", "include", "offer", "last", "reach", "sit", "range", "start", "begin", "run",
              "give", "mean", "depend", "vary", "allow", "cover", "protect", "cause", "help", "use", "make", "stand", "measure",
              "weigh", "charge", "pay", "recommend", "suggest", "provide", "contain", "remain", "become", "get", "come", "show",
              "list", "state", "say", "report", "operate", "serve", "accept", "support", "work", "happen", "occur", "apply",
              "carry", "hold", "lead", "follow", "see", "receive", "reduce", "increase", "rise", "fall", "drop", "add", "keep",
              "let", "open", "close", "end", "cross", "climb", "fly", "travel", "visit", "stay", "spend", "save", "earn", "sell",
              "buy", "book", "ship", "deliver", "build", "create", "produce", "prevent", "treat", "affect", "change", "set",
              "fit", "suit", "fix", "check", "issue", "ask", "find", "know", "feel", "look", "seem", "appear", "exist",
              "matter", "differ", "equal", "exceed", "average", "total", "stop", "ban", "permit", "limit", "close")
VERB_FORMS = set(MODALS) | {v for b in VERB_BASES for v in (b, b + "s", b + "es", b + "ed", b + "d", b[:-1] + "ies")}
VERB_RE = re.compile(r"^(" + "|".join(sorted(VERB_FORMS, key=len, reverse=True)) + r")$", re.I)
DETERMINERS = {"the", "a", "an", "this", "that", "these", "those", "each", "every", "our", "your", "their", "its", "his", "her",
               "of", "for", "in", "on", "to", "with", "by", "from", "at", "and", "or", "no", "any", "some", "all", "per"}
VALUE_RE = re.compile(r"((?:USD|US\$|\$|€|£|EUR|GBP|INR|Rs\.?|NPR)\s?)?\d[\d,]*(?:\.\d+)?"
                      r"(?:\s?(?:-|–|to)\s?(?:(?:USD|US\$|\$|€|£)\s?)?\d[\d,]*(?:\.\d+)?)?"
                      r"(?:\s?(?:%|percent|(?!(?:per|each|and|or|to|in|of|for|a|an|the|with|by|at|on)\b)[a-zA-Z]{1,12}\b))?")
WORDS_SHORT = 40   # a self-contained passage of up to 40 words (skill threshold, the U-203 short answer)


def source_type(url):
    host = (urlparse(url).hostname or "").lower()
    if not host:
        return ""
    if OFFICIAL_RE.search(host):
        return "official body (by domain)"
    if FORUM_RE.search(host):
        return "forum or social"
    if VIDEO_RE.search(host):
        return "video"
    if ENCYC_RE.search(host):
        return "encyclopedia"
    return "other site (company, publisher or blog: read it)"


def sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"“(])", str(text or "")) if s.strip()]


def closest_sentence(line, passage):
    """The sentence of the passage that shares most content words with the answer line."""
    want = AA.content_set(line)
    best, score = "", -1
    for s in sentences(passage):
        sc = len(want & AA.content_set(s))
        if sc > score:
            best, score = s, sc
    return best


def eav(sentence):
    """Subject | predicate | object and the value of one sentence, by rule (an estimate to read, not a parser)."""
    s = re.sub(r"^\s*(?:[-*•]|\d+[.)])\s*", "", str(sentence or "")).strip()
    s = re.sub(r"^(yes|no)\b[,.:;!]?\s*", "", s, flags=re.I)  # the verdict word is the pattern, not the subject
    label = re.match(r"^([^:]{1,60}):\s+(.+)$", s)
    if label and len(label.group(1).split()) <= 6:
        subj, rest = label.group(1).strip(), label.group(2).strip()
        m = VALUE_RE.search(rest)
        return subj, ":", rest.rstrip("."), (m.group(0).strip() if m else "")
    words = s.rstrip(".").split()
    bare = [re.sub(r"[^\w]", "", w).lower() for w in words]

    def verb_at(i, inflected):
        w = bare[i]
        if i == 0 or not VERB_RE.match(w) or bare[i - 1] in DETERMINERS:
            return False  # 'the permit', 'of costs': a noun after a determiner or preposition
        return (w in MODALS or w not in VERB_BASES) if inflected else True
    vi = next((i for i in range(len(words)) if verb_at(i, True)), None)
    if vi is None:
        vi = next((i for i in range(len(words)) if verb_at(i, False)), None)
    if vi is None:
        m = VALUE_RE.search(s)
        return "", "", s.rstrip("."), (m.group(0).strip() if m else "")
    end = vi + 1
    while end < len(words) and (VERB_RE.match(re.sub(r"[^\w]", "", words[end])) or words[end].lower() in ("not", "be", "been")
                                or re.match(r"^\w+(ed|en)$", words[end].lower())):
        end += 1
    subj, pred, obj = " ".join(words[:vi]), " ".join(words[vi:end]), " ".join(words[end:])
    m = VALUE_RE.search(obj) or VALUE_RE.search(subj)
    return subj, pred, obj, (m.group(0).strip() if m else "")


def sentence_pattern(sentence, fmt=""):
    s = str(sentence or "").strip()
    low = s.lower()
    tags = []
    if re.match(r"^(yes|no)\b", low):
        tags.append("yes/no answer")
    if re.match(r"^(if|when|for|unless|once|before|after)\b[^,]{0,80},", low):
        tags.append("condition first")
    if re.match(r"^[^:]{1,60}:\s", s) and len(s.split(":")[0].split()) <= 6:
        tags.append("label: value")
    if re.search(r"\b(is|are|was|were|means|refers to)\s+(a|an|the)\b", low):
        tags.append("definition")
    if re.search(r"\d", s) and VALUE_RE.search(s):
        tags.append("range" if re.search(r"\d\s?(-|–|to)\s?(?:(?:USD|US\$|\$|€|£)\s?)?\d", s) else "number fact")
    if re.search(r"\b(than|versus|vs\.?|compared|more|less|cheaper|higher|lower)\b", low):
        tags.append("comparison")
    if re.search(r"\b(according to|says|reports|recommends|states)\b", low):
        tags.append("attributed to a source")
    if re.match(r"^(use|take|book|bring|ask|check|get|avoid|choose|start|plan|make|keep|do not|don't)\b", low):
        tags.append("instruction")
    if fmt in ("list item", "table cell"):
        tags.append(fmt)
    return ", ".join(tags) or "plain statement"


def reasons(row, phrase_pages):
    """Features of the picked passage that likely made it the pick: observed, never proof (U-194, U-201)."""
    out = []
    if row.get("match_type") in ("copy", "close"):
        out.append(f"{row['match_type']}: the engine reused the page's own words ({row.get('longest_run', 0)} in a row)")
    if row.get("google_highlight"):
        out.append("Google highlighted this passage (#:~:text)")
    if row.get("first_after_heading") == "yes":
        out.append("first block under its heading (answer right after the heading)")
    if row.get("question_heading") == "yes":
        out.append("its heading is a question")
    head = AA.content_set(str(row.get("heading") or "").split(" > ")[-1])
    if head and len(head & AA.content_set(row.get("sentence", ""))) >= 2:
        out.append("the heading names the line's subject")
    if row.get("numbers_on_page"):
        out.append(f"holds the line's number ({row['numbers_on_page']})")
    if row.get("page_zone") == "intro (under H1)":
        out.append("in the intro right under the H1, before the first H2")
    if row.get("source_position") == "top":
        out.append("top third of the page")
    if row.get("source_format") in ("list item", "table cell"):
        out.append("a list item or table cell: one fact in one unit")
    if 0 < len(str(row.get("source_sentence") or "").split()) <= WORDS_SHORT:
        out.append(f"the source sentence stands alone in {len(row['source_sentence'].split())} words")
    shared = [p.strip() for p in str(row.get("shared_phrases") or "").split(";") if p.strip()]
    common = [p for p in shared if phrase_pages.get(p, 0) >= 2]
    if common:
        out.append(f"consensus wording, also on other cited pages ('{common[0]}')")
    if row.get("numbers_not_in_source"):
        out.append("the engine changed or merged numbers (drift): not taken word for word")
    if row.get("verdict") == "no cited passage found":
        out.append("no cited page states it: written by the engine, or the source was not read")
    return "; ".join(out)


def our_status(row, our):
    if not our:
        return ""
    o = AA.clean_url(our)
    cited = [AA.clean_url(u) for u in str(row.get("cited_urls") or "").split()]
    if o in cited:
        return "cited"
    if str(row.get("better_on_competitor") or "").startswith(o):
        return "not cited, but our page states it more closely"
    return "not cited"


def audit_file(path, saved, our=None):
    data = AA.read_input(path)
    if not data["aio_text"]:
        raise ValueError(f"{os.path.basename(path)}: no ANSWER: (or AIO:) text")
    # ISSUE-22: an AIO: file has no ENGINE: line; an ANSWER: file without one stays "unknown engine" (K230 then reports it)
    engine = data.get("engine") or ("Google AI Overview" if data.get("form") == "AIO:" else "unknown engine")
    if our:
        data["competitors"] = list(data.get("competitors") or []) + [our]
    res = AA.audit(data, saved)
    pp = {r["phrase"]: r["cited_pages_with_it"] for r in res.get("phrases", [])}
    lines = []
    for r in res["sentences"]:
        src_sent = closest_sentence(r["sentence"], r.get("passage", "")) if r.get("passage") else ""
        r["source_sentence"] = src_sent
        subj, pred, obj, val = eav(src_sent)
        lines.append({
            "engine": engine, "query": data["query"], "line": r["n"], "answer_line": r["sentence"],
            "cited": r.get("cited", ""), "cited_urls": r.get("cited_urls", ""), "source": r.get("source", ""),
            "source_type": source_type(r.get("source", "")), "our_page": our_status(r, our),
            "verdict": r.get("verdict", ""), "match_type": r.get("match_type", ""),
            "words_taken": r.get("run_text", "") or r.get("shared_phrases", ""), "source_sentence": src_sent,
            "heading": r.get("heading", ""), "question_heading": r.get("question_heading", ""),
            "first_after_heading": r.get("first_after_heading", ""), "format": r.get("source_format", ""),
            "position": r.get("source_position", ""), "position_pct": r.get("position_pct", ""),
            "page_zone": r.get("page_zone", ""),
            "subject": subj, "predicate": pred, "object": obj, "value": val,
            "sentence_pattern": sentence_pattern(src_sent, r.get("source_format", "")) if src_sent else "",
            "sentence_words": len(src_sent.split()) if src_sent else 0,
            "numbers_not_in_source": r.get("numbers_not_in_source", ""), "reasons": reasons(r, pp),
            "s_line": r.get("block", "")})
    return {"engine": engine, "query": data["query"], "file": os.path.basename(path), "lines": lines, "pages": res["pages"]}


def count(rows, key, split=False):
    out = {}
    for r in rows:
        vals = [v.strip() for v in str(r.get(key) or "").split(";" if key == "reasons" else ",")] if split else [r.get(key)]
        for v in vals:
            if v:
                k = re.sub(r"\s*\(.*$|:.*$", "", v) if key == "reasons" else v
                out[k] = out.get(k, 0) + 1
    return dict(sorted(out.items(), key=lambda kv: -kv[1]))


def patterns(audits):
    """The pattern per engine: counts over the answer lines whose source passage was found."""
    by = {}
    for a in audits:
        by.setdefault(a["engine"], []).append(a)
    out = {}
    for eng, aa in by.items():
        rows = [x for a in aa for x in a["lines"]]
        found = [x for x in rows if x["verdict"] in ("match", "weak match")]
        out[eng] = {"questions": len(aa), "lines": len(rows), "lines_with_a_link": sum(1 for x in rows if x["cited"] == "yes"),
                    "lines_traced_to_a_passage": len(found),
                    "source_type": count(rows, "source_type"), "format": count(found, "format"),
                    "position": count(found, "position"), "match_type": count(found, "match_type"),
                    "sentence_pattern": count(found, "sentence_pattern", split=True),
                    "reasons": count(found, "reasons", split=True),
                    "first_after_heading": sum(1 for x in found if x["first_after_heading"] == "yes"),
                    "question_heading": sum(1 for x in found if x["question_heading"] == "yes"),
                    "median_source_sentence_words": sorted(x["sentence_words"] for x in found)[len(found) // 2] if found else 0,
                    "our_page": count(rows, "our_page"),
                    "domains": count([{"d": urlparse(x["source"]).hostname or ""} for x in rows if x["source"]], "d")}
    return out


def summary_lines(pat):
    out = []
    for eng, p in pat.items():
        n = p["lines_traced_to_a_passage"]
        top = lambda d: next(iter(d), "-")  # noqa: E731
        out.append(f"{eng}: {p['questions']} question(s), {p['lines']} lines, {n} traced to a passage. Most from a "
                   f"{top(p['format'])} in the {top(p['position'])} of the page ({p['format'].get(top(p['format']), 0)}/{n}); "
                   f"match mostly {top(p['match_type'])}; sources mostly {top(p['source_type'])}; "
                   f"{p['first_after_heading']}/{n} were the first block under their heading; "
                   f"median source sentence {p['median_source_sentence_words']} words; top reason: {top(p['reasons'])}.")
    return out


def write_xlsx(audits, pat, out):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    wb = Workbook()
    lines = [x for a in audits for x in a["lines"]]
    measures = ["questions", "lines", "lines_with_a_link", "lines_traced_to_a_passage", "source_type", "format", "position",
                "match_type", "sentence_pattern", "reasons", "first_after_heading", "question_heading",
                "median_source_sentence_words", "our_page", "domains"]
    engines = list(pat)
    comp = [{"measure": m, **{e: json.dumps(pat[e][m], ensure_ascii=False) if isinstance(pat[e][m], dict) else pat[e][m]
                              for e in engines}} for m in measures]
    sheets = [("Lines", lines, list(FIELDS)), ("Engines", comp, ["measure"] + engines),
              ("Summary", [{"summary": s} for s in summary_lines(pat)], ["summary"])]
    first = True
    for title, rows, cols in sheets:
        ws = wb.active if first else wb.create_sheet(title)
        ws.title, first = title, False
        ws.append(cols)
        for c in ws[1]:
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor="1F3864")
        for r in rows:
            ws.append([AA.safe(r.get(c, "")) for c in cols])
        for row in ws.iter_rows(min_row=2):
            for c in row:
                c.alignment = Alignment(wrap_text=True, vertical="top")
        for i, c in enumerate(cols):
            ws.column_dimensions[get_column_letter(i + 1)].width = 60 if c in (
                "answer_line", "source_sentence", "words_taken", "reasons", "summary", "object") else 22
        ws.freeze_panes = "B2"
    ws = wb.create_sheet("Notes")
    for t in __doc__.strip().splitlines():
        ws.append([t])
    ws.column_dimensions["A"].width = 140
    wb.save(out)


def main(argv):
    files, saved, jpath, our, i = [], {}, None, None, 2
    if len(argv) < 3:
        print(__doc__)
        return 2
    while i < len(argv):
        a = argv[i]
        if a == "--html" and i + 1 < len(argv):
            u, f = argv[i + 1].rsplit("=", 1)  # last "=": the URL may hold "?a=b"
            saved[AA.clean_url(u)] = f
            i += 2
        elif a == "--json" and i + 1 < len(argv):
            jpath = argv[i + 1]
            i += 2
        elif a == "--our" and i + 1 < len(argv):
            our = argv[i + 1]
            i += 2
        else:
            files.append(a)
            i += 1
    audits = [audit_file(f, saved, our) for f in files]
    pat = patterns(audits)
    write_xlsx(audits, pat, argv[1])
    if jpath:
        json.dump({"fields": list(FIELDS), "audits": audits, "patterns": pat, "summary": summary_lines(pat)},
                  open(jpath, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for s in summary_lines(pat):
        print(s)
    missing = [e for e in ENGINES if e not in pat]
    if missing:
        print("not in this audit: " + ", ".join(missing) + " (U-207 reads all four engines, or the brief records why not)")
    print(f"written: {argv[1]}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv))
    except FileNotFoundError as e:
        sys.exit(f"ERROR: file not found: {e.filename}")
    except ValueError as e:
        sys.exit(f"ERROR: {e}")
