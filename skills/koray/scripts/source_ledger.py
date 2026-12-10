#!/usr/bin/env python3
"""Source Ledger: every paragraph of every source the skill learns from is read and accounted for (C08).

The Data Ledger makes sure no row of the user's data disappears; this does the same for the skill's own sources (Koray's
articles, Google's documentation, patents, research notes). A source is cut into paragraphs by script, and each paragraph
ends in exactly one place:

  rule:<IDs>      the paragraph's point is carried by these registry rules (e.g. rule:U-72,U-77)
  skip:<reason>   no action for the skill, with the reason (an ad, the byline, an example already carried by rule X,
                  a repeat of paragraph N, background with no instruction)
  new:<note>      a point that needs a NEW rule — C08 fails until the rule exists and the paragraph says rule:<ID>

A patent (id "patent:…") records its `assignee` from the patent's own page (U-113): only a patent whose assignee is Google is
called Google's; the check fails on a patent without one.

Usage:
  python source_ledger.py add    LEDGER --id ID --title "..." --url URL --file text.txt [--drop REGEX ...] [--assignee "Google LLC"]
  python source_ledger.py set    LEDGER --id ID --assignee "Google LLC"     (record the owner of a patent already in the ledger)
  python source_ledger.py show   LEDGER --id ID [--open]            (paragraphs with their decisions)
  python source_ledger.py apply  LEDGER --id ID decisions.json      ({"<n>": "rule:U-72", "<n>": "skip: ad"} )
  python source_ledger.py check  LEDGER [--rules koray_rules.txt] [--texts DIR]

The ledger stores each paragraph's number, sha1, word count and first words — not the full text (sources are other
people's copyrighted work). With --texts the check re-reads the saved source text and fails when a paragraph changed.
"""
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
# Lines that are page furniture in a browser-printed PDF, never content.
DEFAULT_DROP = [r"^=== page \d+ ===$", r"^https?://\S+\s+\d+/\d+$", r"^\d{1,2}/\d{1,2}/\d{2},\s+\d{1,2}:\d{2}\s+[AP]M\b",
                r"Toolbar\s", r"^DR N/A", r"^RD \d", r"^AGE \d", r"^Rank [\d.]+K?", r"^\d+\s+\d+Rank"]
END = re.compile(r"[.!?:”\")]\s*$")


def paragraphs(text, drop):
    pats = [re.compile(p) for p in DEFAULT_DROP + list(drop)]
    lines = [l.rstrip() for l in text.splitlines()]
    lines = [l for l in lines if not any(p.search(l.strip()) for p in pats)]
    paras, cur = [], []
    for i, l in enumerate(lines):
        s = l.strip()
        if not s:
            if cur:
                paras.append(" ".join(cur)); cur = []
            continue
        cur.append(s)
        nxt = next((x.strip() for x in lines[i + 1:] if x.strip()), "")
        # a paragraph ends at end punctuation followed by a capital, or at a short title line (heading) before text
        short_title = len(s.split()) <= 12 and not END.search(s) and nxt[:1].isupper() and len(cur) == 1
        if (END.search(s) and nxt[:1].isupper()) or short_title or not nxt:
            paras.append(" ".join(cur)); cur = []
    if cur:
        paras.append(" ".join(cur))
    return [re.sub(r"\s+", " ", p).strip() for p in paras if len(re.findall(r"[A-Za-z]{2,}", p)) >= 2]


def sha(s):
    return hashlib.sha1(s.encode("utf-8")).hexdigest()[:12]


def load(path):
    if not os.path.exists(path):
        return {"sources": []}
    with open(path, encoding="utf-8-sig") as f:
        return json.load(f)


def save(led, path):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(led, f, indent=1, ensure_ascii=False)


def opt(argv, k, default=None):
    return argv[argv.index(k) + 1] if k in argv else default


def find(led, sid):
    if not isinstance(led, dict) or not isinstance(led.get("sources"), list):
        sys.exit("ERROR: not a Source Ledger (no 'sources' list) — create it with `source_ledger.py add`")
    for s in led["sources"]:
        if s["id"] == sid:
            return s
    sys.exit(f"source '{sid}' not in the ledger")


def cmd_add(argv):
    led = load(argv[2])
    sid, f = opt(argv, "--id"), opt(argv, "--file")
    if not sid or not f:
        sys.exit("add needs --id and --file")
    drop = [argv[i + 1] for i, a in enumerate(argv) if a == "--drop"]
    with open(f, encoding="utf-8-sig") as fh:
        paras = paragraphs(fh.read(), drop)
    old = {p["sha"]: p for s in led["sources"] if s["id"] == sid for p in s["paragraphs"]}
    old_assignee = next((s.get("assignee", "") for s in led["sources"] if s["id"] == sid), "")
    led["sources"] = [s for s in led["sources"] if s["id"] != sid]
    items = [{"n": n, "sha": sha(p), "words": len(p.split()), "start": " ".join(p.split()[:10]),
              "use": old.get(sha(p), {}).get("use", "")} for n, p in enumerate(paras, 1)]
    entry = {"id": sid, "title": opt(argv, "--title", ""), "url": opt(argv, "--url", ""),
             "file": os.path.basename(f), "drop": drop, "paragraphs": items,
             "words": sum(i["words"] for i in items)}
    if opt(argv, "--assignee") or old_assignee:
        entry["assignee"] = opt(argv, "--assignee") or old_assignee
    led["sources"].append(entry)
    save(led, argv[2])
    kept = sum(1 for i in items if i["use"])
    print(f"{sid}: {len(items)} paragraphs, {sum(i['words'] for i in items)} words ({kept} decisions kept from before)")


def cmd_set(argv):
    led = load(argv[2])
    s = find(led, opt(argv, "--id"))
    a = (opt(argv, "--assignee") or "").strip()
    if not a:
        sys.exit("set needs --assignee \"<owner as the patent page gives it>\"")
    s["assignee"] = a
    save(led, argv[2])
    print(f"{s['id']}: assignee = {a}")


def cmd_show(argv):
    led = load(argv[2])
    s = find(led, opt(argv, "--id"))
    texts = opt(argv, "--texts")
    full = None
    if texts:
        with open(os.path.join(texts, s["file"]), encoding="utf-8-sig") as fh:
            full = paragraphs(fh.read(), s.get("drop") or [])
    for p in s["paragraphs"]:
        if "--open" in argv and p["use"]:
            continue
        body = full[p["n"] - 1] if full and p["n"] <= len(full) else p["start"] + " …"
        print(f"[{p['n']}] ({p['use'] or 'OPEN'}) {body}")


def cmd_apply(argv):
    led = load(argv[2])
    s = find(led, opt(argv, "--id"))
    with open(argv[-1], encoding="utf-8-sig") as fh:
        dec = json.load(fh)
    by = {str(p["n"]): p for p in s["paragraphs"]}
    bad = [k for k in dec if k not in by]
    if bad:
        sys.exit(f"paragraph numbers not in {s['id']}: {bad[:10]}")
    for k, v in dec.items():
        by[k]["use"] = str(v).strip()
    save(led, argv[2])
    print(f"{s['id']}: {len(dec)} decisions applied; open {sum(1 for p in s['paragraphs'] if not p['use'])}")


def rule_ids(rules_path):
    ids = set()
    with open(rules_path, encoding="utf-8-sig") as fh:
        for line in fh:
            m = re.match(r"^(L\d{2}-\d{2}|U-\d{2,3}) \|", line.strip())
            if m:
                ids.add(m.group(1))
    return ids


def problems(led, rules_path, texts=None):
    ids = rule_ids(rules_path)
    p = []
    for s in led.get("sources", []):
        if str(s.get("id", "")).startswith("patent:") and not str(s.get("assignee") or "").strip():
            p.append(f"{s['id']}: no assignee — record the owner from the patent's page (`set --assignee`, U-113)")
        if texts:
            fp = os.path.join(texts, s["file"])
            if os.path.exists(fp):
                with open(fp, encoding="utf-8-sig") as fh:
                    now = [sha(x) for x in paragraphs(fh.read(), s.get("drop") or [])]
                if now != [x["sha"] for x in s["paragraphs"]]:
                    p.append(f"{s['id']}: the saved text changed since it was added — run `add` again and re-check the decisions")
        for x in s["paragraphs"]:
            u = x.get("use", "")
            tag = f"{s['id']} [{x['n']}] '{x['start'][:40]}'"
            if not u:
                p.append(f"{tag}: not read (no decision)")
            elif u.startswith("rule:"):
                missing = [r for r in re.split(r"[,\s]+", u[5:].strip()) if r and r not in ids]
                if missing or not u[5:].strip():
                    p.append(f"{tag}: rule ids not in the registry: {missing or 'none given'}")
            elif u.startswith("skip:"):
                if len(u[5:].strip()) < 8:
                    p.append(f"{tag}: skip needs a reason")
            elif u.startswith("new:"):
                p.append(f"{tag}: needs a new rule ({u[4:].strip()[:60]})")
            else:
                p.append(f"{tag}: decision must start with rule:, skip: or new:")
    return p


def cmd_check(argv):
    led = load(argv[2])
    rules = opt(argv, "--rules", os.path.join(HERE, "koray_rules.txt"))
    p = problems(led, rules, opt(argv, "--texts"))
    n = sum(len(s["paragraphs"]) for s in led.get("sources", []))
    for s in led.get("sources", []):
        c = {"rule": 0, "skip": 0, "new": 0, "open": 0}
        for x in s["paragraphs"]:
            k = (x.get("use") or "open:").split(":")[0]
            c[k if k in c else "open"] += 1
        print(f"{s['id']}: {len(s['paragraphs'])} paragraphs — rule {c['rule']}, skip {c['skip']}, new {c['new']}, open {c['open']}")
    for x in p[:40]:
        print("  - " + x)
    print(f"{len(led.get('sources', []))} sources, {n} paragraphs, {len(p)} problem(s)")
    sys.exit(1 if p else 0)


def main(argv):
    if len(argv) < 3 or argv[1] not in ("add", "set", "show", "apply", "check"):
        sys.exit(__doc__)
    {"add": cmd_add, "set": cmd_set, "show": cmd_show, "apply": cmd_apply, "check": cmd_check}[argv[1]](argv)


if __name__ == "__main__":
    import json as _json
    try:
        main(sys.argv)
    except FileNotFoundError as _e:
        sys.exit(f"ERROR: file not found: {_e.filename} — check the path")
    except _json.JSONDecodeError as _e:
        sys.exit(f"ERROR: not valid JSON ({_e.msg} at line {_e.lineno}, column {_e.colno}) — fix the file or rebuild it "
                 f"with the script that wrote it")
