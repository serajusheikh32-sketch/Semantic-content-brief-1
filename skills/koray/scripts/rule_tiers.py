#!/usr/bin/env python3
"""Rule tiers (U-204): every rule of the registry is applied at one step. Nothing is removed; the tier only decides where
the rule is applied and who holds it.

  hard     facts, safety, ownership, links, proof: decided in the brief, locked in the draft by script; never broken.
           The writer's card (`card`) is the hard rules a sentence can break while writing.
  default  structure: headings, order, first sentences, lists, tables, bridges. Decided in the brief's rows, so the writer
           follows the writer cell; checked by the reviewers after the draft.
  soft     style: words, tone, sentence length, repetition. The editor's judgment in the Check step, not the writer's load.

Usage:
  python rule_tiers.py counts                 how many rules each tier holds, per scope
  python rule_tiers.py list hard|default|soft [--scope T]
  python rule_tiers.py card                   the short card the writer reads while writing (hard rules with scope T)
  python rule_tiers.py json out.json          {rule id: tier} for the brief's Writer Rules and the reviewers

The tier comes from the rule's own words by the patterns below (a skill decision, recorded here); OVERRIDES fixes the cases
the words get wrong. A rule's text, scope and checks never change because of its tier.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
RULES = os.path.join(HERE, "koray_rules.txt")
LINE_RE = re.compile(r"^(L\d{2}-\d{2}|U-\d{2,3}) \| ([MBT](?:,[MBT])*) \| (auto:[A-Za-z0-9,]+|review) \| (\S.*)$")
TIERS = ("hard", "default", "soft")
HARD_RE = re.compile(r"\b(facts?|fact register|project_facts|verif\w*|verified|official|primary source|owner[- ]confirmed|"
                     r"own data|our data|invent\w*|fabricat\w*|never state|proof|provable|claims?|credential\w*|licen[cs]\w*|"
                     r"safety|safe|ymyl|medical|health|legal|law|regulat\w*|permit|disclos\w*|sponsored|cloak\w*|spam|"
                     r"ownership|owner page|owns?|cannibal\w*|canonical|noindex|redirect\w*|links? (to|target)|anchor|"
                     r"last checked|dated|date[sd]?\b|consensus value|value[s]? (with|from)|exact (value|number)|"
                     r"numbers? (from|in the brief)|price[sd]?|fees?|schema)\b", re.I)
SOFT_RE = re.compile(r"\b(words?|wording|phras\w*|tone|voice|language|b1|b2|cefr|plain|simple english|readab\w*|"
                     r"sentence length|short sentences?|synonyms?|adjectives?|adverbs?|hedg\w*|modal\w*|vocabulary|style|"
                     r"repeat\w*|repetition|bold|analog\w*|fluff|filler|robotic|hype|dramatic|pronoun\w*|spelling|"
                     r"grammar|natural english|fresh|vary|variation)\b", re.I)
# The words decide most rules; these are decided by what the rule is for (2026-10-29).
OVERRIDES = {
    "U-205": "hard", "U-198": "hard", "U-199": "hard", "U-48": "hard", "U-89": "hard", "U-118": "hard", "U-119": "hard",
    "U-01": "hard", "U-122": "hard", "U-124": "hard", "U-150": "hard", "U-138": "default", "U-204": "default",
    "U-206": "soft", "U-200": "soft", "U-85": "soft", "U-86": "soft", "U-57": "soft", "U-203": "default", "U-207": "default",
    "U-201": "default", "U-202": "default",
    "L19-04": "default", "L56-01": "default", "L76-04": "default", "L17-03": "default", "L84-08": "default", "L77-01": "default",
}


def load(path=RULES):
    out = []
    for ln in open(path, encoding="utf-8"):
        m = LINE_RE.match(ln.strip())
        if m:
            out.append({"id": m.group(1), "scope": set(m.group(2).split(",")), "enforcement": m.group(3), "text": m.group(4)})
    return out


PLAN_RE = re.compile(r"\b(rows?|the brief|brief's|steps?|writer cell|heading vector|vector|ledger|map|node|setup)\b", re.I)
# The writer's card: the hard rules a sentence can break while it is being written. Short on purpose (U-204: rules few,
# voice more); every other rule is already decided in the writer cell or is checked after the draft.
CARD = ("U-205", "U-48", "U-89", "U-118", "U-119", "U-199", "U-100", "U-110", "U-151", "L69-02", "L21-03", "L70-02", "L25-01",
        "U-122", "U-124", "U-150")


def tier(rule):
    if rule["id"] in OVERRIDES:
        return OVERRIDES[rule["id"]]
    if rule["id"] in CARD:
        return "hard"
    head = re.split(r"(?<=[a-z0-9)])\. |: ", rule["text"])[0][:300]  # the rule's own first clause, not its sources or examples
    if PLAN_RE.search(head):
        return "default"  # a rule about the brief's rows or the map is decided in the plan; the writer follows its cell
    h, s = len(HARD_RE.findall(head)), len(SOFT_RE.findall(head))
    if h and h >= s:
        return "hard"
    if s:
        return "soft"
    return "default"


def tiers(rules=None):
    return {r["id"]: tier(r) for r in (rules or load())}


def card(rules=None):
    by = {r["id"]: r for r in rules or load()}
    return [(i, by[i]["text"].split(". ")[0][:220]) for i in CARD if i in by]


def main(argv):
    if len(argv) < 2 or argv[1] not in ("counts", "list", "card", "json"):
        print(__doc__)
        return 2
    rules = load()
    t = tiers(rules)
    if argv[1] == "counts":
        for x in TIERS:
            ids = [r for r in rules if t[r["id"]] == x]
            print(f"{x:8} {len(ids):4}  (with scope T: {sum(1 for r in ids if 'T' in r['scope'])})")
        print(f"total    {len(rules):4}")
        return 0
    if argv[1] == "list":
        want = argv[2] if len(argv) > 2 else ""
        if want not in TIERS:
            print("list needs hard, default or soft")
            return 2
        sc = argv[argv.index("--scope") + 1] if "--scope" in argv and argv.index("--scope") + 1 < len(argv) else None
        for r in rules:
            if t[r["id"]] == want and (not sc or sc in r["scope"]):
                print(f"{r['id']:7} {','.join(sorted(r['scope'])):6} {r['text'][:150]}")
        return 0
    if argv[1] == "card":
        rows = card(rules)
        print(f"Writer card: {len(rows)} hard rules a sentence can break while writing (U-204). Everything else is in the "
              f"writer cell or is checked after the draft.")
        for rid, txt in rows:
            print(f"- {rid}: {txt}")
        return 0
    if len(argv) < 3:
        print("json needs an output path")
        return 2
    json.dump(t, open(argv[2], "w", encoding="utf-8"), indent=1)
    print(f"written {argv[2]}: " + ", ".join(f"{x} {sum(1 for v in t.values() if v == x)}" for x in TIERS))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv))
    except FileNotFoundError as e:
        sys.exit(f"ERROR: file not found: {e.filename}")
