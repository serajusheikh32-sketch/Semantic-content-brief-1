#!/usr/bin/env python3
"""The judge's role, and the check that a verdict followed it (2026-11-30; the same file in the writer skill).

Why: on the same records one judge agreed and the next disagreed. The old instruction asked the quote alone to prove the rule
and failed "half of a two-part rule", while the gold items were answered from the whole text; and a judge could disagree for
something the rule does not ask. Here both are told one job and one method, and a verdict that does not show its method is sent
back to the same judge, item by item. U-136 is unchanged: one round, hidden gold, 95%.
"""
import re

PART_COVER = 0.6   # skill threshold: an agree's parts hold this share of the rule's content words
STOP = set("a an the of to for on in at by with from and or not no is are be as it its this that each every one".split())

STAGE = {
    "brief": "The text is a PLAN for a writer (a content brief), not a finished page. A rule about the article is met when the plan "
             "tells the writer to do it. Never ask for the finished article, the live page or a measured result.",
    "article": "The text is the published article's draft. A rule about the writing is met by the words that stand in it, not by a "
               "promise.",
}

_ROLE = """YOUR ROLE. You are the evidence judge. You answer one question for each item: does the text shown prove the claim, yes or no?
You are not a reviewer, an editor or an SEO expert here. You do not improve, you do not grade style, you add no requirement of your own, and you use no knowledge from outside the item. "I would write it differently" is never a disagree.

WHAT AN ITEM IS. rule_text = what must be true. claim = what the builder says. quote = a pointer that shows you where to look; it need not hold the whole proof. text (texts[item.text_ref]) = the whole text you judge: the proof may stand anywhere in it, also outside the quote. why = the builder's explanation, if any. Another row or page is never proof.
{stage}

HOW TO DECIDE (a PASS or FIXED claim), always in this order:
1. Is the quote in the text word for word (case and quotation marks aside)? No: disagree, "fault": "quote". A quote about something else, sharing only a word with the rule, is a pointer to the wrong place: look in the whole text anyway.
2. Cut rule_text into its parts, in the rule's own words. An example in brackets, "for example" or "such as" is not a part. A part that is optional, or whose condition does not arise in this text, is "n/a" with the reason.
3. For each part: "yes" with the words of the text that show it, copied; or "no" when no words of the whole text show it. A part that forbids something is "yes" with the sentence where it could have stood, and "no" only when you copy the forbidden words.
4. Every part yes or n/a (at least one yes): agree. Any part no: disagree.
IN DOUBT: if you cannot name the missing part in the rule's own words, agree. If you cannot copy words that show a part, that part is no. Nothing else decides it: not how many you agreed with before, not a wish to be strict or kind.
A pairing by meaning: agree when a reader takes the right side as a part, sign, kind, cause or answer of the left side, as the note says. A kept finding: agree when the reason is true in the text and the reader loses nothing. An N/A claim: agree when the reason is true for this page.

ANSWER for every item id: {{"verdict": "agree" | "disagree", "reason": "10 to 25 words", "parts": [["part in the rule's words", "yes" | "no" | "n/a", "copied words, or the n/a reason"]], "fault": "quote" only for step 1, "fix": …}}. Pairings and kept findings need no parts. A script checks that the parts are in the rule, the copied words are in the text, and the verdict follows from them; an item that fails comes back to you.
{fix}
Judge each item alone, once, fully. Read no other file. Reply with the JSON only."""

FIX = {
    "brief": "FIX, only with disagree: {\"row\": N, \"old\": \"exact text now in row N\", \"new\": \"replacement\"} for a change in the "
             "brief row (the old text stands once in one of its fields: a step, a visual field or a writer field), {\"row\": "
             "\"Reference, <TITLE>\", \"old\": …, \"new\": …} for a change in the Reference section of that exact title, {\"row\": \"why_rank\" or \"centerpiece\", \"old\": …, \"new\": …} for a change in that brief field, or {\"record\": {\"status\": \"PASS|FIXED|N/A\", \"where\": \"row N, …\", \"quote\": \"5+ words copied from that "
             "row\", \"why\": \"how it shows the rule\"}} when only the review record is wrong; null when you cannot say it. Never change a "
             "price, a number, a fact value, a link or a heading: say so in the reason, the user decides.",
    "article": "FIX, only with disagree: the exact sentence that would meet the rule, or null. Never change a number, a fact or a link.",
}


def role(stage):
    return _ROLE.format(stage=STAGE[stage], fix=FIX[stage])


def flat(s):
    return re.sub(r"\s+", " ", re.sub(r"[“”‘’\"'`*]", "", str(s or ""))).strip().lower()


def _in(part, whole):
    p = flat(part).strip(" .,;:()")
    return bool(p) and p in flat(whole)


def _words(s):
    return {w for w in re.findall(r"[a-z0-9]+", flat(s)) if w not in STOP}


NOTE_START = ("in the study", "the study", "the paper", "evidence:", "writer check:", "it extends", "measured", "source:", "sources:",
              "script check:", "check:", "example:", "e.g.", "google")  # "Google ..." sentences are sources/reasons (ISSUE-148)


def _rule_core(rule):
    """The rule's requirement: without bracketed examples, its 'because/since' reasons and the study, evidence and check notes
    (ISSUE-95, same as the writer's copy: a judge that tests every requirement was refused for skipping the rationale)."""
    s = str(rule or "")
    while re.search(r"\([^()]*\)", s):
        s = re.sub(r"\([^()]*\)", " ", s)
    s = re.sub(r"\b(?:because|since)\b[^.;]*", " ", s, flags=re.I)
    keep = [x for x in re.split(r"(?<=[.;])\s+", s) if not x.strip().lower().startswith(NOTE_START)]
    return " ".join(keep)


def verdict_problem(item, v):
    """What is wrong with the way this verdict was reached, or None."""
    claim, rule, text = str(item.get("claim") or ""), str(item.get("rule_text") or ""), str(item.get("text") or "")
    if not claim.startswith(("PASS", "FIXED")) or not rule or not text:
        return None
    quote_ok = not str(item.get("quote") or "").strip() or _in(item.get("quote"), text)
    parts = v.get("parts")
    if v.get("verdict") == "disagree" and v.get("fault") == "quote":
        return None if not quote_ok else "fault quote, but the quote is in the text"
    if not isinstance(parts, list) or not parts or not all(isinstance(x, list) and len(x) == 3 and all(isinstance(y, str) for y in x)
                                                          and x[1] in ("yes", "no", "n/a") for x in parts):
        return "parts missing: [[part in the rule's words, yes | no | n/a, copied words or the n/a reason]]"
    for part, met, ev in parts:
        if not (_in(part, rule) or _in(part, _rule_core(rule))):
            return f"'{part}' is not in the rule's own words"  # whole part: a cut part reads as the judge's mistake
        if met == "yes" and not _in(ev, text):
            return f"'{ev[:50]}' is not in the text"
        if met == "n/a" and len(ev.strip()) < 10:
            return f"'{part[:50]}': n/a needs its reason"
    no = [x for x in parts if x[1] == "no"]
    if v.get("verdict") == "disagree":
        return None if no else "disagree, but no part is 'no'"
    if not quote_ok:
        return "agree, but the quote is not in the text"
    if no:
        return f"agree, but '{no[0][0][:50]}' is 'no'"
    if not any(x[1] == "yes" for x in parts):
        return "every part is n/a: then the claim is not PASS"
    need = _words(_rule_core(rule))
    if need and len(need & _words(" ".join(x[0] for x in parts))) < PART_COVER * len(need):
        return "the parts do not cover the whole rule"
    return None


def prompt(packet, answer, judge, part=None):
    """The one prompt every judge gets, unchanged: what differs between two judges must not be what they were told."""
    p = f', "part": {part}' if part else ""
    return (f"You are the evidence judge of this packet. Read only this file, all of it: {packet}\nFollow its \"instructions\" field exactly; it "
            f"holds your role, the method and the answer form. Work through the items in order, in batches, skipping none; some are test "
            f"items, judge them the same way. Write {answer} as valid UTF-8 JSON: {{\"judge\": \"{judge}\"{p}, \"verdicts\": {{\"<item id>\": "
            f"{{…}}}}}}. Open no other file. When done, check that every item id has a verdict and reply only with the counts of agree and "
            f"disagree.")
