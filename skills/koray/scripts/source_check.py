#!/usr/bin/env python3
"""A source is read in full before a sentence uses its name (2026-11-30; the checks of U-89, U-199 and U-205 on any topic).

Every sentence that says what a source says (according to, advises, recommends, guideline, study, under the … Act) has a
record: {"sentence", "source", "url", "file": the saved text of the whole page, "quote": the page's own words, "read": date,
"limits": what the page says against or around the claim, "ours": [numbers of the sentence that are our own]}.
The script checks that the page is saved, the quote is on it and every number of the sentence is in the quote. Whether the
sentence says what the quote means is the reader's and the judges' work. Our own person's words: {"sentence", "own": "who,
role, when"}.
"""
import datetime
import os
import re

CUE = re.compile(r"\b(according to|as (?:stated|reported|listed|advised|defined) by|advises?|advised|(?:'s|’s) advice|advice (?:from|of)|recommends?|recommended|"
                 r"recommendations?|guidelines?|states that|reports that|stud(?:y|ies)|research(?:ers)?|survey|found that|"
                 r"says that|under the .{0,40}\b(?:rules?|acts?|law|regulations?|code))\b", re.I)
LABELS = ("decisive sentence:", "first sentence:", "short answer:", "answer plan:", "limits:")
QUOTE_MIN, PAGE_MIN = 6, 120  # words; a search snippet is shorter than a page


def norm(t):
    return re.sub(r"\s+", " ", re.sub(r"[“”‘’\"'`*_]", "", str(t or ""))).strip().lower()


def numbers(t):
    return {re.sub(r"[,.]+$", "", n).replace(",", "") for n in re.findall(r"\d[\d,.]*", str(t or ""))}


def brief_sentences(rows):
    out = []
    for r in rows or []:
        for s in r.get("steps") or []:
            s = str(s)
            lab = next((x for x in LABELS if s.lower().startswith(x)), None)
            if lab:
                out += [x.strip() for x in re.split(r"\s*→\s*|(?<=[.!?])\s+", s[len(lab):]) if CUE.search(x)]
    return out


def problems(sentences, reads, base):
    by = {norm(x.get("sentence")): x for x in reads or [] if isinstance(x, dict)}
    p = []
    for s in sentences:
        if not CUE.search(s):
            continue
        name = f"'{s[:70]}'"
        x = by.get(norm(s))
        if x is None:
            p.append(f"{name}: names a source that is not read — save the whole page, read it and record it (source_reads)")
            continue
        if "own" in x:
            if len(str(x["own"]).split()) < 3:
                p.append(f"{name}: own needs who said it, their role and when")
            continue
        miss = [k for k in ("source", "url") if len(str(x.get(k) or "").strip()) < 3]
        if miss:
            p.append(f"{name}: {' and '.join(miss)} missing")
        try:
            datetime.date.fromisoformat(str(x.get("read")))
        except ValueError:
            p.append(f"{name}: read needs the date the page was read (YYYY-MM-DD)")
        if len(str(x.get("limits") or "").strip()) < 15:
            p.append(f"{name}: limits needs what the page says against or around this claim (15+ characters), so the whole page is read")
        f = str(x.get("file") or "")
        f = f if not f or os.path.isabs(f) else os.path.join(base or ".", f)
        if not f or not os.path.isfile(f):
            p.append(f"{name}: the saved page of the source is missing (file)")
            continue
        with open(f, encoding="utf-8-sig", errors="replace") as h:
            page = norm(h.read())
        if len(page.split()) < PAGE_MIN:
            p.append(f"{name}: the saved page has {len(page.split())} words — a snippet is not the page")
        q = norm(x.get("quote"))
        if len(q.split()) < QUOTE_MIN or q not in page:
            p.append(f"{name}: the quote ({QUOTE_MIN}+ words) is not on the saved page")
            continue
        left = numbers(s) - numbers(q) - {n for v in x.get("ours") or [] for n in numbers(v)}
        if left:
            p.append(f"{name}: {', '.join(sorted(left))} not in the quote of the source — correct the sentence, or list our own numbers in ours")
    return p
