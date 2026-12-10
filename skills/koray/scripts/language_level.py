#!/usr/bin/env python3
"""Language and reading level of a page's body text (U-84, U-86).

Usage:
  python language_level.py page1.txt [page2.txt ...] [--keep "<main entity>,<term to keep>"] [--json]
  python language_level.py draft.txt --target B1-B2 [--keep "..."]      (our draft: lists what to simplify)

Reads plain text (one page per file; save the competitor's body text, not the menu or footer). For each file it prints:
language, words, sentences, average sentence length, Flesch Reading Ease, Flesch-Kincaid grade, share of hard words,
an estimated CEFR band and the hard words the page uses most.

The CEFR band is an ESTIMATE from the Flesch-Kincaid grade (a skill threshold, not a CEFR standard): grade < 6 = A2-B1,
6-8 = B1, 8-10 = B2, 10-12 = C1, 12+ = C2. A hard word has three or more syllables and is not an everyday word; terms the
page must keep (entity names, permits, medical terms) are passed with --keep and never counted as hard.
With --target, every sentence longer than the target's limit and every hard word with a plain replacement is listed.
--target reads the file as our own Markdown draft: a table row is never a sentence, a byline/date line is metadata, a link
counts as its anchor text, and a word that occurs only in a heading or a quote (locked wording) gets no replacement advice.
Without --target the text is measured exactly as before, so competitor_read values stay comparable (K124).
"""
import json
import os
import re
import sys

BANDS = [(6, "A2-B1"), (8, "B1"), (10, "B2"), (12, "C1"), (99, "C2")]
# Skill thresholds for our own text: the longest average sentence and the highest FK grade a target band allows.
TARGETS = {"A2-B1": (14, 6), "B1": (16, 8), "B1-B2": (18, 10), "B2": (20, 10)}
MAX_SENTENCE = {"A2-B1": 20, "B1": 22, "B1-B2": 25, "B2": 28}
# Three-syllable words a B1 reader knows. They are not counted as hard.
EVERYDAY = set("""
about above across after again against already also although always another anyone anything around because become before
begin behind below between beautiful company condition different difficult easily family general government holiday however
important including information interest interesting machine medical minute natural normally officially often already
possible probably quality really several special station strategy temperature together tomorrow understand usually various
yesterday everyone everything everywhere family itinerary altitude animal average camera chocolate computer continue
dangerous decision department develop energy example exercise experience favorite hospital internet location monitor
necessary newspaper opinion organize original passenger personal popular position potato problem quantity radio regular
remember restaurant security September October November December January February umbrella vacation video wonderful
another everybody whatever whenever area idea period serious series similar typical family terrible industry equipment
""".split())
# Advanced words and a plain replacement the writer can use (U-85). Not exhaustive: the list grows with each audit.
PLAIN = {
    "utilize": "use", "utilise": "use", "commence": "start", "commencement": "start", "approximately": "about",
    "numerous": "many", "facilitate": "help", "endeavor": "try", "endeavour": "try", "embark": "start", "embarking": "starting",
    "subsequently": "later", "prior": "before", "sufficient": "enough", "insufficient": "not enough", "additional": "more",
    "demonstrate": "show", "purchase": "buy", "assistance": "help", "obtain": "get", "require": "need", "requirement": "need",
    "individuals": "people", "majority": "most", "magnificent": "beautiful", "breathtaking": "beautiful", "exhilarating": "exciting",
    "unparalleled": "unique", "quintessential": "typical", "myriad": "many", "plethora": "many", "traverse": "cross",
    "traversing": "crossing", "ascend": "climb", "ascent": "climb", "descend": "go down", "descent": "way down",
    "terminate": "end", "accommodation": "place to stay", "consequently": "so", "nevertheless": "still", "furthermore": "also",
    "moreover": "also", "therefore": "so", "regarding": "about", "commensurate": "equal", "ameliorate": "improve",
    "exacerbate": "make worse", "paramount": "most important", "pivotal": "key", "meticulous": "careful", "meticulously": "carefully",
    "nestled": "set", "delve": "look", "embark on": "start", "unforgettable": "memorable", "comprehensive": "full",
    "predominantly": "mostly", "frequently": "often", "inclement": "bad", "precipitation": "rain or snow", "commodious": "roomy",
}
STOP = set("the a an and or of to in on for with at by from is are was were be been it this that these those as".split())
DEVANAGARI = re.compile(r"[ऀ-ॿ]")


def syllables(w):
    w = w.lower()
    if len(w) <= 3:
        return 1
    w = re.sub(r"(?:[^laeiouy]es|ed|[^laeiouy]e)$", "", w)
    w = re.sub(r"^y", "", w)
    return max(1, len(re.findall(r"[aeiouy]{1,2}", w)))


def sentences(text):
    parts = re.split(r"(?<=[.!?])\s+|\n{2,}|\n(?=[A-Z0-9•\-])", text)
    return [s.strip() for s in parts if len(re.findall(r"[A-Za-z]+", s)) >= 3]


METADATA = re.compile(r"^\s*(?:written by|by [A-Z]|last (?:updated|checked)|published|reviewed by|author:)", re.I)
TABLE_SEP = re.compile(r"^\s*\|?\s*:?-{2,}")


def draft_parts(text):
    """Our own Markdown draft (--target): headings lose their #, each table row is one item (never a sentence), and the byline
    or date line is metadata. Returns (prose_text, table_rows, metadata_lines, locked_text). Headings and quotes are locked
    wording (the brief fixes headings; L21-04 keeps quotes verbatim), so plain-word advice skips words found only there."""
    prose, rows, meta, locked = [], [], [], []
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)  # a link counts as its anchor text, never its URL
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("|"):
            if not TABLE_SEP.match(s.strip("|").strip()):
                rows.append(" ".join(c.strip() for c in s.strip("|").split("|")))
            continue
        m = re.match(r"^#{1,6}\s+(.*)", s)
        if m:
            locked.append(m.group(1))
            prose.append(m.group(1) if re.search(r"[.!?]$", m.group(1)) else m.group(1) + ".")
            continue
        if METADATA.match(s):
            meta.append(s)
            continue
        prose.append(line)
    body = "\n".join(prose)
    locked += re.findall(r"[\"“]([^\"”]+)[\"”]", body)
    return body, rows, meta, " ".join(locked)


def language(text):
    letters = re.findall(r"[^\W\d_]", text)
    if not letters:
        return "unknown"
    dev = len(DEVANAGARI.findall(text)) / len(letters)
    if dev > 0.3:
        return "Hindi (Devanagari)"
    words = [w.lower() for w in re.findall(r"[A-Za-z']+", text)]
    eng = sum(1 for w in words if w in STOP) / max(1, len(words))
    if eng > 0.12:
        us = len(re.findall(r"\b\w{3,}iz(ed|ing|ation)\b|\b(color|center|meters?|favorite|traveling|traveled|organize|realize)\b", text, re.I))
        uk = len(re.findall(r"\b\w{3,}is(ed|ing|ation)\b|\b(colour|centre|metres?|favourite|travelling|travelled|organise|realise)\b", text, re.I))
        return "English (" + ("US spelling" if us > uk else "UK spelling" if uk > us else "spelling unclear") + ")"
    if re.search(r"\b(hai|nahi|kaise|kya|aur|mein|ke liye)\b", text, re.I):
        return "Hinglish (Latin script)"
    return "unknown (not English)"


def band(grade):
    for top, b in BANDS:
        if grade < top:
            return b
    return "C2"


def analyse(text, keep=()):
    keep_l = {k.lower() for k in keep}
    keep_words = {w for k in keep_l for w in re.findall(r"[a-z']+", k)}
    sents = sentences(text)
    words = re.findall(r"[A-Za-z][A-Za-z'-]*", text)
    nw, ns = len(words), max(1, len(sents))
    syl = sum(syllables(w) for w in words)
    asl, asw = nw / ns, syl / max(1, nw)
    fre = 206.835 - 1.015 * asl - 84.6 * asw
    fk = 0.39 * asl + 11.8 * asw - 15.59
    hard = {}
    for w in words:
        lw = w.lower().strip("'-")
        if lw in keep_words or lw in EVERYDAY or w[0].isupper() and w.lower() not in PLAIN:
            continue
        if syllables(lw) >= 3 or lw in PLAIN:
            hard[lw] = hard.get(lw, 0) + 1
    nh = sum(hard.values())
    return {"language": language(text), "words": nw, "sentences": len(sents), "avg_sentence_words": round(asl, 1),
            "flesch_reading_ease": round(fre, 1), "fk_grade": round(fk, 1), "hard_word_pct": round(100 * nh / max(1, nw), 1),
            "reading_level": band(fk) + " (estimate)",
            "hard_words": [w for w, _ in sorted(hard.items(), key=lambda kv: (-kv[1], kv[0]))[:20]],
            "_sents": sents, "_hard": hard}


def target_report(res, target, skip=(), locked=""):
    """skip: table rows (never sentences). locked: heading and quote text; a word found there and nowhere else in the prose
    is locked wording, so no plain replacement is suggested for it."""
    lim_avg, lim_grade = TARGETS[target]
    out = []
    if res["avg_sentence_words"] > lim_avg:
        out.append(f"average sentence {res['avg_sentence_words']} words > {lim_avg} for {target}: split long sentences")
    if res["fk_grade"] > lim_grade:
        out.append(f"FK grade {res['fk_grade']} > {lim_grade} for {target}: use shorter, everyday words")
    skip_n = {re.sub(r"\W+", " ", s).strip().lower() for s in skip}
    long_ = [s for s in res["_sents"] if len(s.split()) > MAX_SENTENCE[target]
             and re.sub(r"\W+", " ", s).strip().lower() not in skip_n]
    for s in long_[:25]:
        out.append(f"long sentence ({len(s.split())} words): {s[:140]}")
    locked_l = re.findall(r"[a-z']+", locked.lower())
    for w in sorted(res["_hard"], key=lambda w: -res["_hard"][w]):
        if w in PLAIN:
            in_locked = locked_l.count(w)
            if in_locked and in_locked >= res["_hard"][w]:
                continue
            out.append(f"'{w}' ({res['_hard'][w] - in_locked}×) → '{PLAIN[w]}'")
    return out


def main(argv):
    args = [a for a in argv[1:]]
    if not args or args[0] in ("-h", "--help"):
        sys.exit(__doc__)
    keep, target, as_json, files = [], None, False, []
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--keep":
            keep = [k.strip() for k in args[i + 1].split(",") if k.strip()]; i += 2; continue
        if a == "--target":
            target = args[i + 1].upper().replace("–", "-"); i += 2; continue
        if a == "--json":
            as_json = True; i += 1; continue
        files.append(a); i += 1
    if target and target not in TARGETS:
        sys.exit(f"--target must be one of {', '.join(TARGETS)}")
    results = {}
    for f in files:
        text = open(f, encoding="utf-8", errors="replace").read()
        if target:
            body, rows, meta, locked = draft_parts(text)
            r = analyse(body + "".join("\n\n" + row + "." for row in rows), keep)
            r["to_fix"] = target_report(r, target, skip=[row + "." for row in rows], locked=locked)
            r["skipped"] = f"{len(rows)} table rows (not sentences), {len(meta)} metadata lines (byline/date)"
        else:
            r = analyse(text, keep)
        results[f] = r
    if as_json:
        # Paste these fields into the competitor_read entry as they are: the validator measures the text_file again (K124).
        print(json.dumps({f: {"text_file": os.path.basename(f), **{k: v for k, v in r.items() if not k.startswith("_")}}
                          for f, r in results.items()}, indent=1, ensure_ascii=False))
        return
    for f, r in results.items():
        print(f"== {f}")
        for k in ("language", "words", "sentences", "avg_sentence_words", "flesch_reading_ease", "fk_grade", "hard_word_pct", "reading_level"):
            print(f"  {k}: {r[k]}")
        print("  hard_words: " + ", ".join(r["hard_words"]))
        if target:
            print(f"  skipped: {r['skipped']}")
            fixes = r["to_fix"]
            print(f"  target {target}: " + ("meets the target" if not fixes else f"{len(fixes)} to fix"))
            for x in fixes:
                print("   - " + x)


if __name__ == "__main__":
    import json as _json
    try:
        main(sys.argv)
    except FileNotFoundError as _e:
        sys.exit(f"ERROR: file not found: {_e.filename} — check the path")
    except _json.JSONDecodeError as _e:
        sys.exit(f"ERROR: not valid JSON ({_e.msg} at line {_e.lineno}, column {_e.colno}) — fix the file or rebuild it "
                 f"with the script that wrote it")
