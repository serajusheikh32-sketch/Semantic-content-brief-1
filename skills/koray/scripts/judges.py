#!/usr/bin/env python3
"""Judges, one round (U-136, K187; changed 2026-11-02 on the user's request: "judges use ho bas ek baar aur woh puri tarah se
check kare ... errors k sath sath fix bhi").

What no script can decide is checked once, by two fresh agents, each alone on its own half of the packet (no item is judged
twice, so no tokens are spent twice). Every half hides GOLD_IN_PACKET gold items from references/judge_gold.json whose right
answer is known: a judge under GOLD_MIN on them is not counted, and only that half is judged again by a new agent. A judge
that disagrees writes the fix with its verdict; `apply` puts the fixes into the brief only when the old text is found
exactly where the judge says and the fix touches no protected value (a fact value or number, a link, a heading); every
other disagreement goes to the user. After `apply` the validators run again; no second judge round is needed.

What is sent: every PASS/FIXED review claim of a Root, money (Commercial), YMYL or quality-node brief, a SAMPLE share fixed
by the brief's content on another brief, plus always every pairing by meaning from the extractions and every review quote
that shares no word with its rule (K237w).

Run:  python judges.py prompt judges-packet-1.json   (the one prompt of a judge; send it unchanged)
      python judges.py pack  brief.json --ledger ledger.json [--out judges-packet.json]
        writes judges-packet-1.json and judges-packet-2.json (one per judge) and judges-key.json (kept for merge)
        each judge writes {"judge": "<name>", "part": 1|2, "verdicts": {"<id>": {"verdict": "agree" | "disagree",
          "reason": "10+ characters", "fix": <see FIX>}}}
      python judges.py merge judges-key.json judge-1.json judge-2.json [--out judges.json]
                     [--void-gold <gold id> --reason "<the user's words>"]   a gold item found faulty is left out of the score
      python judges.py apply judges.json brief.json [--facts project_facts.json]
      python judges.py edit  brief.json edits.json --reason "<the user's words>" [--facts project_facts.json]
        a change the user decided after the judges: [{"row": N | "why_rank" | "centerpiece" | "competitor_read", "old", "new"}]
        under the same guards as a judge fix; each changed row goes into brief.judges.changes with the user's words (K187)
FIX (only with "disagree"; null when the judge cannot say the fix):
      {"row": N, "old": "exact text now in row N", "new": "the text that replaces it"}            a change in a row
                                                    (old stands once in one step, visual or writer field of the row)
      {"row": "Reference, <TITLE>", "old": …, "new": …}   a change in the Reference section of that exact title
      {"record": {"status": "PASS" | "FIXED" | "N/A", "where": "row N, …", "quote": "…", "why": "…"}}   the rule's review record
Then brief.judges = {"file": "judges.json", "resolved": {"<id>": {"decision": "…", "by": "user", "reason": "…"}}} for
every item judges.json lists under to_user; validate_brief.py --final checks it (K187).
"""
import hashlib
import json
import os
import random
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import judge_role  # noqa: E402
import safe_json  # noqa: E402
GOLD = os.path.join(os.path.dirname(HERE), "references", "judge_gold.json")
SAMPLE = 0.3        # share of review claims a normal brief sends (skill threshold)
GOLD_MIN = 0.95     # a judge must get this share of its gold items right (skill threshold)
GOLD_IN_PACKET = 8  # gold items hidden in every half
REFUSED_MAX = 0.1   # share of a judge's items that may be refused before the judge is sent back (ISSUE-95, as the writer)
JUDGES = 2          # halves of the packet, one judge each
REASON_MIN = 10
# 2026-11-03 (IT1): row text is no longer cut at 1,500 characters — a judge must see the step a quote names, and the cut
# made judges disagree with quotes that sat further down the row. Engine Passage lines (held engine values) are the long
# part of a row; they are sent only when the item's quote is in one of them, the rest are counted in one line.
ENGINE_LINE = re.compile(r"^Passage: AI (answer|Overview) line", re.I)
NUM_RE = re.compile(r"\d[\d,.]*")
LINK_RE = re.compile(r"Anchor:|https?://|(?<!\w)/[a-z0-9-]+/", re.I)
FIX_FIELDS = ("why_rank", "centerpiece")  # ISSUE-150: brief fields outside the rows a judge fix may name
PAIR_RE = re.compile(r'^\s*"?([A-Za-z_]+)"?\s*:\s*"(.*)"\s*$', re.S)  # ISSUE-67: a field copied in its packet form
# ISSUE-151 (b), the user's decision 2026-12-08: process rules whose proof lies in the ledger and the files, not in a row's text,
# are decided by their script check (validate_brief), which fails when the proof is missing. They are not sent to the judges.
SCRIPT_RULES = {"U-137": "K261"}


def load(path):
    try:
        return json.load(open(path, encoding="utf-8-sig"))
    except OSError:
        raise SystemExit(f"cannot read {path}")
    except ValueError:
        raise SystemExit(f"{path} is not JSON")


def full_review(data):
    page = data.get("page") or {}
    return bool(str(page.get("role") or "").lower() == "root" or str(page.get("page_type") or "") == "Commercial"
                or page.get("ymyl") or page.get("quality_node"))


def row_no(where):
    m = re.search(r"\brow (\d+)", str(where or ""), re.I)
    return int(m.group(1)) if m else None


def _ref_name(where):
    return re.sub(r"^reference\s*[,:—-]?\s*", "", str(where or "").strip(), flags=re.I).strip().lower()


def ref_index(data, where):
    """The Reference entry a place names: the exact title after 'Reference,' first, else the longest title inside the place
    (ISSUE-145: 'Reference, META DESCRIPTION NOTE' took 'META DESCRIPTION', the first title found inside it)."""
    w = str(where or "").strip()
    if not w.lower().startswith("reference"):
        return None
    ref = [(k, x) for k, x in enumerate(data.get("reference") or [])
           if isinstance(x, (list, tuple)) and len(x) > 1 and str(x[0]).strip()]
    name = _ref_name(w)
    exact = [k for k, x in ref if str(x[0]).strip().lower() == name]
    if exact:
        return exact[0]
    inside = [(len(str(x[0]).strip()), k) for k, x in ref if str(x[0]).strip().lower() in w.lower()]
    return max(inside)[1] if inside else None


def row_text(data, where, quote=""):
    """The text a claim points at: a whole row (engine Passage lines only when the quote is in them), a Reference entry,
    or a brief field named by a dotted path ('page.reviewer', 'centerpiece.monitor', 'K226 (expert.retrieval)')."""
    n, rows, q = row_no(where), data.get("rows") or [], str(quote or "").strip()
    if n and 1 <= n <= len(rows):
        r = rows[n - 1]
        steps, held = [], 0
        for s in (str(x) for x in r.get("steps") or []):
            if ENGINE_LINE.match(s) and not (q and q in s):
                held += 1
                continue
            steps.append(s)
        if held:
            steps.append(f"[{held} more Passage steps for engine lines (held engine values, VERIFY) are not shown]")
        # ISSUE-66: K145 finds a quote in any field of the row (visual, writer, ...), so the judge sees every field too
        steps += [f"{k}: {v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)}" for k, v in r.items()
                  if k not in ("level", "vector", "steps") and v not in (None, "", [], {})]
        return f"{r.get('level')}: {r.get('vector')}\n" + "\n".join(steps)
    w = str(where or "")
    k = ref_index(data, w)
    if k is not None:
        x = data["reference"][k]
        return f"Reference — {x[0]}: {x[1]}"
    m = re.search(r"\b([a-z_]+(?:\.[a-z_]+)+)\b", w)
    if m:
        cur = data
        for part in m.group(1).split("."):
            cur = cur.get(part) if isinstance(cur, dict) else None
        if cur not in (None, "", [], {}):
            return f"{m.group(1)}: " + (cur if isinstance(cur, str) else json.dumps(cur, ensure_ascii=False))
    # 1.4.1: the review names brief fields as people write them ('Centerpiece, monitor', 'Fact Register', 'why_rank_note',
    # 'Section Map (extractions L19-03 ...)'); without this the judges got no text for them
    alias = {"fact_register": "facts", "section_map": "extractions"}
    head = re.sub(r"\s+field$", "", re.sub(r"\(.*?\)", " ", w).strip().lower()).strip()
    parts = [x.strip().replace(" ", "_") for x in head.split(",") if x.strip()]
    if "extractions" in w.lower():
        parts = ["extractions"]
    if parts:
        key = alias.get(parts[0], parts[0])
        cur = data.get(key)
        for sub in parts[1:]:
            cur = cur.get(sub) if isinstance(cur, dict) else None
        if cur not in (None, "", [], {}):
            label = ".".join([key] + parts[1:])
            return f"{label}: " + (cur if isinstance(cur, str) else json.dumps(cur, ensure_ascii=False))
    return ""


def quotes_of_row(rv, n, data=None):
    """The quotes of the PASS and FIXED review records that point at row n (or, n a Reference place, at that section)."""
    k = ref_index(data or {}, n) if isinstance(n, str) else None

    def here(w):
        if k is not None:
            return ref_index(data, w) == k
        if isinstance(n, str):  # ISSUE-150: a brief field (why_rank, centerpiece) is named in the record's place
            return n.lower() in str(w or "").lower()
        return row_no(w) == n
    return [str(x.get("quote") or "") for s in ("PASS", "FIXED") for x in (rv.get(s) or {}).values()
            if isinstance(x, dict) and x.get("quote") and here(x.get("where"))]


def _text_slots(row, fields=("steps", "visual", "writer")):
    """(container, key) of every text a judge fix may change in a row: each step, each visual and writer text (ISSUE-143);
    with fields=(name,) every text of that brief field (ISSUE-150)."""
    out = []

    def walk(c, key):
        v = c[key]
        if isinstance(v, str):
            out.append((c, key))
        elif isinstance(v, (list, dict)):
            for k2 in (range(len(v)) if isinstance(v, list) else list(v)):
                walk(v, k2)
    for f in fields:
        if f in row:
            walk(row, f)
    return out


def _flat(s):
    """Text as K145 compares it: no quotation marks, one space, lower case."""
    return re.sub(r"\s+", " ", re.sub(r"[“”‘’\"'`*]", "", str(s or ""))).strip().lower()


def claims(data, rules, need=None):
    """Every review rule recorded PASS or FIXED with its evidence. need: the rules this brief records by review
    (validate_brief.brief_review_ids); a record of any other rule (one its K check decides) is not sent (2026-11-03)."""
    rv = data.get("rule_review") or {}
    out = []
    for status in ("PASS", "FIXED"):
        part = rv.get(status) or {}
        items = part.items() if isinstance(part, dict) else [(x, {}) for x in part]
        for rid, ev in items:
            if need is not None and rid not in need:
                continue
            ev = ev if isinstance(ev, dict) else {"note": str(ev)}
            text = row_text(data, ev.get("where"), ev.get("quote"))
            # ISSUE-151 (a), the user's decision 2026-12-08: the judge gets the text of every row the record names
            more = [n for n in rows_named(" ".join(str(ev.get(k) or "") for k in ("where", "why", "note")), len(data.get("rows") or []))
                    if n != row_no(ev.get("where"))]
            text = "\n\n".join([text] * bool(text) + [row_text(data, f"row {n}", ev.get("quote")) for n in more])
            out.append({"rule": rid, "rule_text": rules.get(rid, ""), "claim": f"{status}: {ev.get('note', '')}".strip(),
                        "where": ev.get("where", ""), "quote": ev.get("quote", ""), "why": ev.get("why", ""),
                        "text": text})
    return out


def rows_named(text, nrows):
    """Every row number a record's text names: 'row 4', 'rows 2-6', 'rows 2, 5 and 7', 'row 1 and row 3' (in order, once)."""
    out = []
    for m in re.finditer(r"\brows?\s+(\d+(?:\s*(?:-|–|to|,|and|&)\s*\d+)*)", str(text or ""), re.I):
        for a, b in re.findall(r"(\d+)(?:\s*(?:-|–|to)\s*(\d+))?", m.group(1)):
            lo, hi = int(a), int(b or a)
            out += [n for n in range(lo, min(hi, nrows) + 1) if 1 <= n <= nrows and n not in out]
    return out


def item_id(x):
    return hashlib.sha1(json.dumps([x.get("rule"), x.get("claim"), x.get("where"), x.get("quote"), x.get("left"),
                                    x.get("right")], ensure_ascii=False).encode("utf-8")).hexdigest()[:12]


def fingerprint(data):
    import validate_brief as VB
    return VB.content_fingerprint([data.get("rows"), data.get("rule_review"), data.get("extractions")])


def state(data):
    """What the judges saw, part by part, so a later change is named and not the whole brief judged again (2026-11-30)."""
    import validate_brief as VB
    h = VB.content_fingerprint
    out = {f"row {i}": h(r) for i, r in enumerate(data.get("rows") or [], 1)}
    for st, part in (data.get("rule_review") or {}).items():
        for rid, rec in (part.items() if isinstance(part, dict) else ((x, {}) for x in part or [])):
            out[str(rid)] = h([st, rec])
    out["extractions"] = h(data.get("extractions"))
    return out


def unseen_changes(data, base, changes):
    """The parts that differ from what the judges saw and that the user did not decide."""
    now = state(data)
    diff = [k for k in sorted(set(now) | set(base)) if now.get(k) != base.get(k)]
    ok = {str(c.get("where") or "").strip().lower() for c in changes or [] if str(c.get("by") or "").lower() == "user"
          and len(str(c.get("reason") or "").strip()) >= REASON_MIN}
    return [k for k in diff if k.lower() not in ok]


def build(data, ledger, judgments=None):
    """The packets and their key. judgments: the pairings extraction_checks accepted; when None the brief is checked here
    to get them (validate_brief passes its own, so the check never runs itself)."""
    import validate_brief as VB
    import process_checks as PC
    rule_list = list(VB.load_rules(None) or [])
    rules = {r["id"]: r["text"] for r in rule_list}
    if judgments is None:
        VB.run_checks(json.loads(json.dumps(data)), ledger=ledger, rules=rule_list)
        judgments = VB.LAST_JUDGMENTS
    # ISSUE-151 (b): a process rule is proven by its script check (which fails without the proof), never by a judge
    items = [x for x in claims(data, rules, set(VB.brief_review_ids(rule_list, data))) if x["rule"] not in SCRIPT_RULES]
    for j in judgments:
        items.append({"rule": j["rule"], "rule_text": rules.get(j["rule"], ""), "claim": "pairing by meaning",
                      "left": j["left"], "right": j["right"], "note": j["note"], "where": f"row {j['row']}",
                      "text": row_text(data, f"row {j['row']}")})
    for x in items:
        x["id"] = item_id(x)
    fp = fingerprint(data)
    seed = int(fp[:8], 16)
    if not full_review(data):
        unrelated = set(PC.unrelated_quotes(data, rules))
        rnd = random.Random(seed)
        review = [x for x in items if x["claim"] != "pairing by meaning" and x["rule"] not in unrelated]
        keep = set(x["id"] for x in rnd.sample(review, max(1, round(len(review) * SAMPLE)))) if review else set()
        items = [x for x in items if x["claim"] == "pairing by meaning" or x["rule"] in unrelated or x["id"] in keep]
    gold = load(GOLD)["items"]
    g = random.Random(seed + 1).sample(gold, min(GOLD_IN_PACKET * JUDGES, len(gold)))
    order = list(items)
    random.Random(seed + 2).shuffle(order)
    # ISSUE-95 (second fault): a rule about the brief's order needs its headings; sent once per packet, not in every text
    outline = "BRIEF HEADINGS (in the brief's order):\n" + "\n".join(f"{r.get('level')}: {r.get('vector')}"
                                                                     for r in data.get("rows") or [])
    pg = data.get("page") or {}
    setup = [f"{k.replace('_', ' ')}: {pg[k]}" for k in ("central_entity", "csi_predicate", "source_context", "macro_context")
             if isinstance(pg.get(k), str) and pg[k].strip()]
    if setup:  # ISSUE-151: a rule about the CSI, entity or source context needs the page setup it is judged against
        outline = "PAGE SETUP: " + "; ".join(setup) + "\n" + outline
    parts, key_parts = [], []
    for k in range(JUDGES):
        mine = order[k::JUDGES]
        gk = g[k * GOLD_IN_PACKET:(k + 1) * GOLD_IN_PACKET] or g[:GOLD_IN_PACKET]
        mixed = list(mine) + [{a: b for a, b in x.items() if a not in ("answer", "why")} for x in gk]  # gold answers stay hidden
        random.Random(seed + 3 + k).shuffle(mixed)
        parts.append({"part": k + 1, "outline": outline, **shared_texts(mixed), "instructions": INSTRUCTIONS})
        key_parts.append({"part": k + 1, "item_ids": sorted(x["id"] for x in mine), "gold_ids": sorted(x["id"] for x in gk)})
    key = {"brief_page": (data.get("page") or {}).get("url"), "full": full_review(data), "fingerprint": fp,
           "item_ids": sorted(x["id"] for x in items), "parts": key_parts, "state": state(data),
           "items": {x["id"]: {"rule": x["rule"], "where": x.get("where", ""), "claim": x["claim"]} for x in items}}
    used = {g_ for kp in key_parts for g_ in kp["gold_ids"]}
    proof = {x["id"]: {f: x.get(f, "") for f in ("rule_text", "claim", "quote", "text")} for x in items + [x for x in gold if x["id"] in used]}
    for x in items:  # the method check accepts words copied from the outline the judge was shown
        if proof[x["id"]]["text"]:
            proof[x["id"]]["text"] += "\n" + outline
    return {"packets": parts, "key": key, "item_ids": key["item_ids"], "proof": proof}


def shared_texts(items):
    """Each row text goes into the packet once (2026-11-03, token cost): {"texts": {"T1": text}, "items": [... "text_ref"]}.
    The same text gets the same key, so a row many rules point at is sent once; nothing is cut from the text."""
    keys, texts, out = {}, {}, []
    for x in items:
        x = dict(x)
        t = x.pop("text", "")
        if t:
            if t not in keys:
                keys[t] = f"T{len(keys) + 1}"
                texts[keys[t]] = t
            x["text_ref"] = keys[t]
        out.append(x)
    return {"texts": texts, "items": out}


INSTRUCTIONS = judge_role.role("brief") + ("\nOUTLINE: the packet's \"outline\" lists the brief's headings in order; for a rule "
                                            "about the order or the headings of the brief it is part of every item's text.")


def merge(key, judge_files, void=None, prev=None):
    """void = {gold id: reason}: a gold item found faulty after the round (its known answer does not hold for the text the
    judge was given) is left out of the score, on the user's word; it is recorded in the result, never silently.
    prev = the judges.json of an earlier merge of the same packing: its attempts per half are kept (ISSUE-121)."""
    gold = {x["id"]: x for x in load(GOLD)["items"]}
    void = {k: v for k, v in (void or {}).items()}
    p, judges, by_part, again, refused = [], [], {}, set(), {}
    same = prev and prev.get("fingerprint") == key.get("fingerprint")
    attempts = {str(k): list(v) for k, v in ((prev or {}).get("attempts") or {}).items()} if same else {}
    for g_, why_ in void.items():
        if not any(g_ in kp["gold_ids"] for kp in key["parts"]):
            p.append(f"--void-gold {g_}: not a gold item of this round")
        if len(str(why_ or "").strip()) < 20:
            p.append(f"--void-gold {g_}: needs --reason with the user's words (20+ characters)")
    for f in judge_files:
        j = load(f)
        name, part = str(j.get("judge") or "").strip(), j.get("part")
        kp = next((x for x in key["parts"] if x["part"] == part), None)
        if kp is None:
            p.append(f"{f}: 'part' must be one of {[x['part'] for x in key['parts']]}")
            continue
        v = j.get("verdicts") or {}
        miss = [i for i in kp["item_ids"] + kp["gold_ids"] if i not in v]
        bad = [i for i, x in v.items() if str((x or {}).get("verdict")) not in ("agree", "disagree")
               or len(str((x or {}).get("reason") or "").strip()) < REASON_MIN]
        if not name or miss or bad:
            p.append(f"{f}: judge name {'missing' if not name else name}, {len(miss)} items unanswered, {len(bad)} answers "
                     f"without agree/disagree or a {REASON_MIN}+ character reason")
            continue
        why = {i: w for i in v if (w := judge_role.verdict_problem((key.get("proof") or {}).get(i) or {}, v[i]))}
        # ISSUE-95: a few refused verdicts send only their items to the user; many, or any on a gold item, send the judge back
        if why and (any(i in kp["gold_ids"] for i in why) or len(why) > REFUSED_MAX * max(1, len(kp["item_ids"]))):
            p.append(f"{f}: {len(why)} verdicts do not follow the method; the same judge corrects only these: "
                     + "; ".join(f"{i}: {w}" for i, w in list(why.items())[:40]))
            again.add(part)
            continue
        refused[part] = why
        scored = [i for i in kp["gold_ids"] if i not in void]
        right = sum(1 for i in scored if v[i]["verdict"] == gold[i]["answer"])
        acc = right / len(scored) if scored else 1.0
        att = attempts.setdefault(str(part), [])
        if name not in [x["judge"] for x in att]:
            att.append({"judge": name, "gold_missed": [i for i in scored if v[i]["verdict"] != gold[i]["answer"]]})
        jj = {"judge": name, "part": part, "file": os.path.basename(f), "gold_right": right, "gold_total": len(scored),
              "gold_void": [i for i in kp["gold_ids"] if i in void],
              "gold_accuracy": round(acc, 3), "counted": acc >= GOLD_MIN, "verdicts": v}
        judges.append(jj)
        if jj["counted"]:
            by_part[part] = jj
    names = [j["judge"] for j in judges]
    if len(set(names)) != len(names):
        p.append("two judge files carry the same judge name — each half needs its own fresh agent")
    rerun = [x["part"] for x in key["parts"] if x["part"] not in by_part]
    # ISSUE-121: a gold item that two new judges of one half both missed may itself be wrong: stop, the user decides
    stuck = {}
    for part in set(rerun) - again:
        att = [x for x in attempts.get(str(part)) or [] if x["gold_missed"]]
        twice = sorted({g_ for x in att for g_ in x["gold_missed"] if sum(g_ in y["gold_missed"] for y in att) >= 2} - set(void))
        if twice:
            stuck[part] = twice
            p.append(f"half {part}: gold item {', '.join(twice)} missed by {len(att)} new judges "
                     f"({', '.join(x['judge'] for x in att)}) — it may be wrong; start no more judges: the user decides "
                     f"(merge again with --void-gold <id> --reason \"<the user's words>\", or say the gold answer holds)")
    if set(rerun) - again - set(stuck):
        p.append(f"half {', '.join(map(str, sorted(set(rerun) - again - set(stuck))))} has no counted judge (gold under {round(GOLD_MIN * 100)}% or missing): "
                 f"give only that packet to a new agent")
    results, to_fix, to_user = {}, [], []
    for kp in key["parts"]:
        jj = by_part.get(kp["part"])
        for i in kp["item_ids"]:
            if not jj:
                continue
            v = jj["verdicts"][i]
            if i in refused.get(kp["part"], {}):
                results[i] = {"status": "refused", "judge": jj["judge"], "reason": refused[kp["part"]][i], "fix": None}
                to_user.append(i)
                continue
            results[i] = {"status": v["verdict"], "judge": jj["judge"], "reason": v.get("reason"), "fix": v.get("fix")}
            if v["verdict"] == "disagree":
                (to_fix if isinstance(v.get("fix"), dict) else to_user).append(i)
    return {"packet_items": key["item_ids"], "fingerprint": key["fingerprint"], "state": key.get("state"), "items": key.get("items") or {},
            "judges": [{k: v for k, v in j.items() if k != "verdicts"} for j in judges], "results": results,
            "to_fix": to_fix, "to_user": to_user, "rerun_parts": rerun, "applied": [], "problems": p,
            "void_gold": void, "attempts": attempts, "stuck_gold": stuck,
            "method_refused": {pt: w for pt, w in refused.items() if w}}


def protected_values(data, facts):
    vals = set()
    for f in list(data.get("facts") or []) + list(facts or []):
        if isinstance(f, dict):
            for k in ("value", "values"):
                for x in (f.get(k) if isinstance(f.get(k), list) else [f.get(k)]):
                    vals |= {n.rstrip(".,") for n in NUM_RE.findall(str(x or ""))}
    return vals


def _k145(data, rid, st, rec):
    """What K145 would say about this one record, with the brief as it stands now."""
    import validate_brief as VB
    one = {k: rec[k] for k in ("where", "quote", "why", "note") if rec.get(k)}
    return VB.review_quote_problems({st: {rid: one}}, data, data.get("rows") or [])


def edit(data, edits, reason, facts=None):
    """A change the USER decided after the judges (ISSUE-153/154): [{"row": N | "<field>", "old", "new"}] goes in under the same
    guards as a judge fix (old text once, no number, fact value, link or heading changed, no quoted text removed), and each
    changed row is recorded in brief.judges.changes with the user's words, so K187 knows the user decided it."""
    if len(str(reason or "").strip()) < REASON_MIN:
        raise SystemExit(f"edit needs --reason with the user's words ({REASON_MIN}+ characters)")
    ids = [f"edit-{k}" for k in range(len(edits))]
    jd = {"to_fix": list(ids), "to_user": [], "results": {i: {"fix": e} for i, e in zip(ids, edits)}, "items": {}}
    applied, sent = apply(jd, data, facts, fields=FIX_FIELDS + ("competitor_read",))
    ch = data.setdefault("judges", {}).setdefault("changes", [])
    for i in applied:
        n = jd["results"][i]["fix"]["row"]
        where = f"row {n}" if isinstance(n, int) else str(n)
        rec = {"where": where, "by": "user", "reason": str(reason).strip()}
        if rec not in ch:  # ISSUE-162: a later change of the same row keeps its own words
            ch.append(rec)
    return [jd["results"][i]["fix"] for i in applied], [(jd["results"][i]["fix"], w) for i, w in sent]


def apply(jd, data, facts=None, fields=FIX_FIELDS):
    """Put the judges' fixes into the brief: (applied, sent_to_user) with reasons."""
    rows, nums = data.get("rows") or [], protected_values(data, facts)
    fact_nums = {n for n in nums if len(n.replace(",", "")) >= 3}  # a fix may not drop or add a fact value either
    rv = data.setdefault("rule_review", {})
    applied, sent = [], []
    before = state(data)
    # 1.4.1: row fixes first, then record fixes, so a record's quote is checked against the row text it will finally sit in
    order = sorted(jd.get("to_fix") or [], key=lambda i: "record" in ((jd["results"][i].get("fix") or {})))
    for i in order:
        r = jd["results"][i]
        fx, it = r.get("fix") or {}, (jd.get("items") or {}).get(i) or {}
        why = None
        if "record" in fx:
            rec, rid = fx["record"] or {}, it.get("rule")
            st = str(rec.get("status") or "")
            if not rid or st not in ("PASS", "FIXED", "N/A"):
                why = "record fix without a rule or a status PASS / FIXED / N/A"
            elif st != "N/A" and len(_flat(rec.get("quote")).split()) < 5:
                why = "the record fix's quote is shorter than 5 words (K145)"
            elif st != "N/A" and rec.get("quote") and _flat(rec["quote"]) not in _flat(row_text(data, rec.get("where"), rec.get("quote"))):
                # 1.4.1: a record fix whose quote is not in its place would fail K145 after apply; the user decides it
                why = "the record fix's quote is not word for word in the place it names"
            elif st != "N/A" and _k145(data, rid, st, rec):
                # ISSUE-67: a quote copied from the packet's JSON form ('"url": "…"') passes the text above but not K145
                why = "the record fix's quote fails K145: " + _k145(data, rid, st, rec)[0]
            else:
                for s in ("PASS", "FIXED", "N/A"):
                    if isinstance(rv.get(s), dict):
                        rv[s].pop(rid, None)
                rv.setdefault(st, {})[rid] = (str(rec.get("why") or rec.get("note") or "") if st == "N/A" else
                                              {k: rec[k] for k in ("where", "quote", "why", "note") if rec.get(k)})
        else:
            n, old, new = fx.get("row"), str(fx.get("old") or ""), str(fx.get("new") or "")
            ref = ref_index(data, n) if isinstance(n, str) else None
            if ref is not None and str(data["reference"][ref][0]).strip().lower() != _ref_name(n):
                ref = None  # ISSUE-143: a judge fix names the Reference section by its exact title
            field = n.strip().lower() if isinstance(n, str) and n.strip().lower() in fields else None
            if field and not isinstance(data.get(field), (list, dict)):
                field = None
            if not ((isinstance(n, int) and 1 <= n <= len(rows)) or ref is not None or field) or not old or not new:
                why = "row fix without a valid row, old and new text"
            elif {x.rstrip(".,") for x in NUM_RE.findall(old)} != {x.rstrip(".,") for x in NUM_RE.findall(new)}:
                why = "the fix changes a number or a fact value"  # numbers and fact values are the user's
            elif any(f in old for f in fact_nums) and old.count(" ") < 3:
                why = "the fix rewrites a fact value's own wording"
            elif LINK_RE.search(old) or LINK_RE.search(new):
                why = "the fix touches a link"
            else:
                # ISSUE-143: the old text may stand in any one text field of the row, or in the named Reference section
                if ref is not None:
                    slots, head, place = [(data["reference"][ref], 1)], str(data["reference"][ref][0]), n
                elif field:
                    slots, head, place, n = _text_slots(data, (field,)), "", field, field
                else:
                    slots, head, place = _text_slots(rows[n - 1]), str(rows[n - 1].get("vector") or ""), f"row {n}"
                hits = [(c, k) for c, k in slots if old in c[k]]
                po, pn = PAIR_RE.match(old), PAIR_RE.match(new)
                if not hits and po and pn and po.group(1) == pn.group(1) and po.group(2) and pn.group(2):
                    # ISSUE-67: '"placement": "after the paragraph"' is a change to that one field's value only
                    slots = [(c, k) for c, k in slots if k == po.group(1)]
                    old, new = po.group(2), pn.group(2)
                    hits = [(c, k) for c, k in slots if old in c[k]]
                if old in head:
                    why = "the fix changes the heading"
                elif len(hits) != 1 or hits[0][0][hits[0][1]].count(old) != 1:
                    why = f"the old text is found {sum(c[k].count(old) for c, k in slots)} times in {place}'s text fields (needs exactly 1)"
                elif any(_flat(q) in _flat(hits[0][0][hits[0][1]]) and _flat(q) not in _flat(hits[0][0][hits[0][1]].replace(old, new))
                         for q in quotes_of_row(rv, n, data)):
                    # 1.4.1: the fix would remove text another review record quotes, so that record would fail K145
                    why = f"the fix removes text that another review record quotes in {place}"
                else:
                    c, k = hits[0]
                    if isinstance(c, tuple):  # a Reference entry read from JSON is a list; a tuple is replaced whole
                        data["reference"][ref] = c = list(c)
                    c[k] = c[k].replace(old, new)
        if why:
            sent.append((i, why))
            jd["to_user"].append(i)
        else:
            applied.append(i)
        jd["to_fix"].remove(i)
    jd["applied"] = list(jd.get("applied") or []) + applied
    jd["sent_to_user"] = dict(jd.get("sent_to_user") or {}, **{i: w for i, w in sent})
    # only what the judges' own fixes changed is added to what they saw; any other change waits for the user (judges.changes)
    after = state(data)
    base = dict(jd.get("state_after") or jd.get("state") or before)
    for k in set(after) | set(before):
        if after.get(k) != before.get(k):
            base.pop(k, None)
            if k in after:
                base[k] = after[k]
    jd["state_after"] = base
    if base == after:
        jd["fingerprint_after"] = fingerprint(data)
    return applied, sent


def k187(data, ledger, folder, judgments):
    """(ok, message) for validate_brief --final: judges.json belongs to this brief (as packed, or as it stood right after
    `apply`), every half has a counted judge, every fix is applied, and the user decided the rest."""
    jd = data.get("judges") or {}
    f = str(jd.get("file") or "").strip()
    if not f:
        return False, ("judges.file missing — run judges.py pack, give each half to its own fresh agent, merge, apply, and "
                       "set brief.judges.file (U-136)")
    path = f if os.path.isabs(f) else os.path.join(folder or ".", f)
    if not os.path.exists(path):
        return False, f"judges.file '{f}' not found"
    got = load(path)
    p = [x for x in got.get("problems") or [] if "has no counted judge" not in x]
    now = fingerprint(data)
    if now not in (got.get("fingerprint"), got.get("fingerprint_after")):
        if sorted(got.get("packet_items") or []) != build(data, ledger, judgments)["item_ids"]:
            base = got.get("state_after") or got.get("state")
            left = unseen_changes(data, base, jd.get("changes")) if base else None
            if left is None:
                p.append("judges.json was made for another version of the brief — pack and judge again")
            elif left:
                p.append(f"judges.json was made for another version of the brief — changed after the judges without the user's "
                         f"decision: {', '.join(left[:12])}; record it in judges.changes [{{where, by: user, reason}}] with the "
                         f"user's words, or pack and judge again")
    if got.get("rerun_parts"):
        p.append(f"half {got['rerun_parts']} has no counted judge — give only that packet to a new agent and merge again")
    if got.get("to_fix"):
        p.append(f"{len(got['to_fix'])} judge fixes not applied — run judges.py apply")
    res = jd.get("resolved") or {}
    open_ = [i for i in got.get("to_user") or [] if not (str((res.get(i) or {}).get("by") or "").lower() == "user"
                                                         and len(str((res.get(i) or {}).get("reason") or "").strip()) >= REASON_MIN
                                                         and str((res.get(i) or {}).get("decision") or "").strip())]
    if open_:
        p.append(f"{len(open_)} items the judges disagreed with and could not fix have no user decision: {', '.join(open_[:8])}")
    n = len(got.get("packet_items") or [])
    return (not p), ("; ".join(p) or f"{n} items judged once by {len(got.get('judges') or [])} judges; "
                     f"{len(got.get('applied') or [])} fixes applied; {len(got.get('to_user') or [])} decided by the user")


def main(argv):
    a = argv[1:]

    def opt(k):
        if k in a:
            i = a.index(k)
            v = a[i + 1]
            del a[i:i + 2]
            return v
        return None
    out, ledp, factp, opt_reason = opt("--out"), opt("--ledger"), opt("--facts"), opt("--reason") if "--void-gold" not in a else None
    void = {}
    while "--void-gold" in a:
        g_ = opt("--void-gold")
        void[g_] = opt("--reason") or ""
    led = load(ledp) if ledp else None
    if len(a) == 2 and a[0] == "pack":
        b = build(load(a[1]), led)
        out = out or os.path.join(os.path.dirname(os.path.abspath(a[1])), "judges-packet.json")
        base = os.path.splitext(out)[0]
        keyf = base.replace("-packet", "") + "-key.json"
        files = []
        for pk in b["packets"]:
            fn = f"{base}-{pk['part']}.json"
            safe_json.write(fn, pk)
            files.append(fn)
        safe_json.write(keyf, {**b["key"], "proof": b["proof"]})
        k = b["key"]
        print(f"{len(k['item_ids'])} items to judge once ({'every claim' if k['full'] else f'a {round(SAMPLE * 100)}% sample plus every unrelated quote'}), "
              f"split into {len(files)} halves, each with {GOLD_IN_PACKET} hidden gold items:")
        for fn, kp in zip(files, k["parts"]):
            print(f"  {fn}: {len(kp['item_ids'])} items — give it to its own fresh agent")
        print(f"{keyf} stays with the merge")
        return 0
    if len(a) == 2 and a[0] == "prompt":
        m = re.search(r"-packet-(\d+)\.json$", a[1])
        n = int(m.group(1)) if m else 1
        print(judge_role.prompt(os.path.abspath(a[1]), os.path.join(os.path.dirname(os.path.abspath(a[1])), f"judge-{n}.json"), f"judge-{n}", n))
        return 0
    if len(a) >= 3 and a[0] == "merge":
        key = load(a[1])
        if "parts" not in key:
            raise SystemExit(f"{a[1]} is not a judges key file of this version (judges.py pack writes <name>-key.json)")
        out = out or os.path.join(os.path.dirname(os.path.abspath(a[1])), "judges.json")
        res = merge(key, a[2:], void, load(out) if os.path.exists(out) else None)  # earlier attempts of this packing (ISSUE-121)
        safe_json.write(out, res)
        for j in res["judges"]:
            print(f"{j['judge']} (half {j['part']}): gold {j['gold_right']}/{j['gold_total']} — {'counted' if j['counted'] else 'NOT counted'}")
        for x in res["problems"]:
            print("PROBLEM:", x)
        acc = len(res["results"]) - len(res["to_fix"]) - len(res["to_user"])
        print(f"{acc} accepted, {len(res['to_fix'])} with a fix (run apply), {len(res['to_user'])} to the user; wrote {out}")
        return 1 if res["problems"] else 0
    if len(a) == 3 and a[0] == "apply":
        jd, data = load(a[1]), load(a[2])
        bak = os.path.splitext(a[2])[0] + ".before-judges.json"
        if not os.path.exists(bak):
            shutil.copyfile(a[2], bak)
        applied, sent = apply(jd, data, load(factp) if factp else None)
        safe_json.write(a[2], data)
        safe_json.write(a[1], jd)
        print(f"{len(applied)} fixes applied to {a[2]} (backup {os.path.basename(bak)}); {len(sent)} sent to the user:")
        for i, why in sent:
            print(f"  {i}: {why}")
        print("now run validate_brief.py again; then ask the user about every item under to_user")
        return 0
    if len(a) == 3 and a[0] == "edit":  # judges.py edit brief.json edits.json --reason "<the user's words>"
        data, edits = load(a[1]), load(a[2])
        import time
        bak = os.path.splitext(a[1])[0] + time.strftime(".before-edit-%Y%m%d-%H%M%S.json")
        shutil.copyfile(a[1], bak)
        done, sent = edit(data, edits, opt_reason, load(factp) if factp else None)
        safe_json.write(a[1], data)
        print(f"{len(done)} edits applied to {a[1]} (backup {os.path.basename(bak)}); {len(sent)} refused:")
        for fx, why in sent:
            print(f"  row {fx.get('row')}: {why} — old: {str(fx.get('old'))[:60]}")
        return 1 if sent else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
