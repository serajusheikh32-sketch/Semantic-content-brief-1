#!/usr/bin/env python3
"""Phase B1 file: `00 - Setup and Inputs` (the user's request, 2026-11-15).

Everything the input phase (B1) collected is saved in one file, each input with its ID, inside the folder
`Final Decision for Content Brief - <topic>`. Phase B2 and every later phase take the B1 answers from this file only.
The file is written by this script, never by hand, and it is saved only after three checks:

  1. checklist   every B1 question has an answer, or is written down as missing with what that limits, or as not applicable
                 with the reason. One empty question and nothing is saved.
  2. read-back   the file is written, read back, and every value is compared with the ledger; the page values are also
                 compared with brief.json when it exists.
  3. counts      every data file an input names is a ledger source whose rows add up:
                 rows in the file = items received + duplicates removed + blank rows + empty rows.

Then the file is shown to the user (it is the Step 2 confirm block) and `confirm` records the user's yes for that exact
version. B1 closes only with a fresh, confirmed file. A later change makes a new version, lists what changed, and needs a
new yes.

Usage:
  python setup_file.py list
  python setup_file.py set     <ledger.json> <key> "<answer>" [--source "<ledger source name>"] [--note "<why no file>"]
  python setup_file.py missing <ledger.json> <key> "<what this limits>"
  python setup_file.py na      <ledger.json> <key> "<why it does not apply>"
  python setup_file.py build   <ledger.json> [--brief brief.json] [--out <folder>]
  python setup_file.py confirm <ledger.json> "<the user's own words>"
  python setup_file.py check   <ledger.json> [--brief brief.json] [--out <folder>]
"""
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import final_decision as FD  # noqa: E402

NAME = "00 - Setup and Inputs"
# (key, question, step, data file expected?, default answer or None, condition)
INPUTS = [
    ("domain", "Website domain", "0", False, None, None),
    ("central_entity", "Central Entity", "0", False, None, None),
    ("source_context", "Source Context (what the business sells and how it earns)", "0", False, None, None),
    ("money_page", "Main money / package page URL", "0", False, None, None),
    ("author", "Author: name, role, credentials", "0", False, None, None),
    ("reviewer", "Reviewer: name, role, credentials", "0", False, None, None),
    ("topical_map", "Topical map: map files, a page list, or none", "0", False, None, None),
    ("noncommodity_pool", "Non-commodity data pool (prices, counts, team, incidents, reviews)", "0", True, None, None),
    ("mode", "Mode: NEW or UPDATE", "1", False, None, None),
    ("sitemap", "Sitemap URL (UPDATE only)", "0", False, None, "update"),
    ("gsc_export", "Search Console export, 12 to 16 months (UPDATE only)", "0", True, None, "update"),
    ("page_url", "Page URL", "1", False, None, None),
    ("main_keyword", "Main keyword", "1", False, None, None),
    ("page_type", "Page type: package page (Commercial) or article (Informational)", "1", False, None, None),
    ("role", "Role: Root / Seed / Node, quality node or not", "1", False, None, None),
    ("country", "Search country for SerpApi", "1", False, "USA", None),
    ("competitor_changes", "Competitor URLs to add or leave out (the top 5 come from SerpApi in B2)", "1", False, None, None),
    ("fanout_queries", "AI Overview fan-out queries", "1", True, None, None),
    ("llm_answers", "ChatGPT, Gemini and Perplexity answers with their cited links", "1", True, None, None),
    ("our_position", "Where our site ranks for the main query now", "1", False, None, None),
    ("keyword_file", "Keyword list with volume (Ahrefs / Semrush / GSC)", "1", True, None, None),
    ("aio_cited_home_pages", "Home page URLs of the sites cited in the AI Overview", "1", False, None, None),
    ("page_noncommodity", "Page-specific non-commodity data the pool does not hold", "1", True, None, None),
    ("reading_level", "Target reading level", "1", False, "B1-B2", None),
]
KEYS = [i[0] for i in INPUTS]
FILE_KEYS = [i[0] for i in INPUTS if i[3]]   # inputs that are data files: answered with their ledger source (ISSUE-117)
BRIEF_KEYS = {"page_url": "url", "page_type": "page_type", "central_entity": "central_entity", "role": "role",
              "main_keyword": "main_keyword"}
# ISSUE-119: answers that brief.json keeps outside `page`: B1 key -> (where in brief.json, its keys)
BRIEF_PATHS = {"mode": ("mode", ("mode",), ("page", "mode")), "reading_level": ("style_targets.reading_level", ("style_targets", "reading_level"))}


def norm(s):
    return re.sub(r"\s+", " ", str(s if s is not None else "")).strip()


def cell(v):
    return norm(v).replace("|", "/") or "—"


def load(path):
    return json.load(open(path, encoding="utf-8-sig"))


def save(led, path):
    import safe_json
    safe_json.write(path, led)


def entries(led):
    """Every input with its ID (I-01 …), the stored answer and the default where the user said nothing."""
    got = led.get("b1_inputs") or {}
    update = norm((got.get("mode") or {}).get("value")).upper().startswith("UPDATE")
    out = []
    for n, (key, label, step, wants_file, default, cond) in enumerate(INPUTS, 1):
        e = dict(got.get(key) or {})
        if not e and default is not None:
            e = {"status": "answered", "value": default, "note": "default, the user did not change it"}
        if not e and cond == "update" and not update:
            e = {"status": "not applicable", "value": "", "note": "UPDATE mode only"}
        out.append({"id": f"I-{n:02d}", "key": key, "label": label, "step": step, "wants_file": wants_file, **e})
    return out


def data_ids(ledger_path):
    """file name -> D-ID from ids.json next to the ledger, when it exists."""
    p = os.path.join(os.path.dirname(os.path.abspath(ledger_path)), "ids.json")
    try:
        return {os.path.basename(d["file"]): d["id"] for d in load(p).get("data", [])}
    except (OSError, ValueError, KeyError):
        return {}


def source_of(led, name):
    return next((s for s in led.get("sources", []) if norm(s.get("name")).lower() == norm(name).lower()), None)


def checklist_problems(led):
    p = []
    for e in entries(led):
        st = e.get("status")
        if not st:
            p.append(f"{e['id']} {e['label']}: no answer — `set`, `missing` or `na`")
        elif st == "answered" and not norm(e.get("value")):
            p.append(f"{e['id']} {e['label']}: the answer is empty")
        elif st == "answered" and e["wants_file"] and not norm(e.get("source")) and len(norm(e.get("note"))) < 10:
            p.append(f"{e['id']} {e['label']}: this input is a data file — add it with `ledger.py add` and name it with "
                     f"`set … --source \"<ledger source>\"`, or say with `--note` (10+ characters) why it is not a file")
        elif st == "missing" and len(norm(e.get("note"))) < 10:
            p.append(f"{e['id']} {e['label']}: missing, but what it limits is not written (10+ characters)")
        elif st == "not applicable" and len(norm(e.get("note"))) < 5:
            p.append(f"{e['id']} {e['label']}: not applicable needs its reason")
    return p


def count_problems(led):
    p = []
    for e in entries(led):
        if e.get("status") != "answered" or not e.get("source"):
            continue
        for name in [x for x in str(e["source"]).split("||") if norm(x)]:
            s = source_of(led, name)
            if not s:
                p.append(f"{e['id']} {e['label']}: its data file is not in the ledger as source '{norm(name)}' — `ledger.py add` it first")
                continue
            if "rows_in_file" in s:
                parts = sum(int(s.get(k) or 0) for k in ("duplicates_removed", "blank_item_rows", "empty_rows"))
                if int(s.get("rows_in_file") or 0) != int(s.get("received") or 0) + parts:
                    p.append(f"{e['id']} {norm(name)}: {s.get('rows_in_file')} rows in the file, but {s.get('received')} received + "
                             f"{parts} duplicates / blank / empty rows — some rows are not accounted for")
            if int(s.get("received") or 0) != len(s.get("items") or []):
                p.append(f"{e['id']} {norm(name)}: received {s.get('received')} but {len(s.get('items') or [])} items are listed")
    return p


def brief_problems(led, data):
    page = (data or {}).get("page") or {}
    got = {e["key"]: e for e in entries(led)}
    p = []
    checks = [(key, f"page.{bk}", page.get(bk)) for key, bk in BRIEF_KEYS.items()]
    for key, (label, *paths) in BRIEF_PATHS.items():
        val = None
        for path in paths:
            cur = data or {}
            for k in path:
                cur = cur.get(k) if isinstance(cur, dict) else None
            if cur:
                val = cur
                break
        checks.append((key, label, val))
    for key, where, val in checks:
        a, b = norm(got[key].get("value")).lower(), norm(val).lower()
        if a and b and a not in b and b not in a:
            p.append(f"{got[key]['id']} {got[key]['label']}: the answer is '{got[key].get('value')}' but brief.json {where} is '{val}'")
    return p


def stale_missing_problems(led):
    """ISSUE-118: an input written down as missing that the ledger now holds (a source of that name with items)."""
    p = []
    for m in led.get("missing_inputs") or []:
        name = norm(m.get("input")).lower()
        if not name:
            continue
        for s in led.get("sources", []):
            n = norm(s.get("name")).lower()
            if (n == name or n.startswith(name + ":") or n.startswith(name + " ")) and s.get("items"):
                p.append(f"missing input '{norm(m.get('input'))}' is in the ledger now as '{norm(s.get('name'))}': remove the stale "
                         f"entry with `ledger.py missing <ledger> \"{norm(m.get('input'))}\" --remove` (or reword what is still missing)")
                break
    return p


def rows(led, ledger_path):
    ids = data_ids(ledger_path)
    out = []
    for e in entries(led):
        files, n = [], []
        for name in [x for x in str(e.get("source") or "").split("||") if norm(x)]:
            s = source_of(led, name) or {}
            f = norm(s.get("file"))
            files.append(f"{ids.get(f, 'D-??')} {f} ({norm(name)})" if f else norm(name))
            n.append(f"{s.get('rows_in_file')} in the file, {s.get('received')} unique" if "rows_in_file" in s else str(s.get("received", "")))
        out.append({"ID": e["id"], "Step": e["step"], "Input": e["label"], "Answer": e.get("value", ""),
                    "Status": e.get("status", ""), "Note": e.get("note", ""), "Data file": "; ".join(files), "Rows": "; ".join(n)})
    return out


COLS = ["ID", "Step", "Input", "Answer", "Status", "Note", "Data file", "Rows"]


def fingerprint(rws, missing):
    return hashlib.sha256(json.dumps([rws, missing], sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]


def read_back(path):
    """The table of the written file as {ID: row}."""
    out = {}
    for ln in open(path, encoding="utf-8").read().splitlines():
        if ln.startswith("| I-"):
            c = [x.strip() for x in ln.strip().strip("|").split("|")]
            out[c[0]] = dict(zip(COLS, c))
    return out


def build(ledger_path, brief_path=None, out=None):
    led = load(ledger_path)
    data = load(brief_path) if brief_path and os.path.exists(brief_path) else {}
    p = checklist_problems(led) + count_problems(led) + brief_problems(led, data) + stale_missing_problems(led)
    if p:
        print(f"{NAME} is NOT saved ({len(p)} problem(s)):")
        for x in p:
            print("  -", x)
        return 1
    rws = rows(led, ledger_path)
    missing = [{"input": norm(m.get("input")), "effect": norm(m.get("effect") or m.get("limits") or m.get("note"))}
               for m in led.get("missing_inputs", [])]
    fp = fingerprint(rws, missing)
    meta = led.get("b1_file") or {}
    if meta.get("fingerprint") != fp:
        old = meta.get("snapshot") or {}
        changed = [r["ID"] for r in rws if old and (old.get(r["ID"]) or {}) != {k: r[k] for k in ("Answer", "Status", "Note", "Data file", "Rows")}]
        meta = {"version": int(meta.get("version") or 0) + 1, "fingerprint": fp, "changed": changed if old else [],
                "snapshot": {r["ID"]: {k: r[k] for k in ("Answer", "Status", "Note", "Data file", "Rows")} for r in rws},
                "confirmed_by_user": False, "confirmed_fingerprint": "", "user_words": ""}
    folder = FD.out_folder(ledger_path, led, out)
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, NAME + ".md")
    n_ans = sum(r["Status"] == "answered" for r in rws)
    lines = [f"# Setup and inputs (phase B1), version {meta['version']}", "",
             "Final Decision for Content Brief. Written by setup_file.py from the ledger; never edited by hand.",
             "Phase B2 and every later phase take the B1 answers from this file only.", "",
             f"{len(rws)} inputs: {n_ans} answered, {sum(r['Status'] == 'missing' for r in rws)} missing, "
             f"{sum(r['Status'] == 'not applicable' for r in rws)} not applicable.", ""]
    if meta.get("changed"):
        lines += [f"Changed since version {meta['version'] - 1}: {', '.join(meta['changed'])}. Phases that used the old value must be looked at again.", ""]
    lines += ["| " + " | ".join(COLS) + " |", "|" + "|".join("---" for _ in COLS) + "|"]
    lines += ["| " + " | ".join(cell(r[c]) for c in COLS) + " |" for r in rws]
    if missing:
        lines += ["", "## Missing inputs and what each one limits", "", "| Input | Effect |", "|---|---|"]
        lines += [f"| {cell(m['input'])} | {cell(m['effect'])} |" for m in missing]
    lines += ["", f"{FD.MARK}{fp} -->"]
    open(path, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    back = read_back(path)  # check 2: what was written is what the ledger holds
    bad = [r["ID"] for r in rws if any(cell(r[c]) != (back.get(r["ID"]) or {}).get(c) for c in COLS)]
    if bad or len(back) != len(rws):
        os.remove(path)
        print(f"{NAME} is NOT saved: the file read back differs from the ledger at {', '.join(bad) or 'the row count'}")
        return 1
    led["b1_file"] = meta
    save(led, ledger_path)
    print(f"{path}: version {meta['version']}, {len(rws)} inputs read back and matched, {n_ans} answered. "
          f"Show this file to the user as the Step 2 confirm block, then `setup_file.py confirm`.")
    return 0


def confirm(ledger_path, words):
    led = load(ledger_path)
    meta = led.get("b1_file") or {}
    if not meta.get("fingerprint"):
        sys.exit("no B1 file yet: run `setup_file.py build` first")
    if len(norm(words)) < 2:
        sys.exit("give the user's own words")
    meta.update({"confirmed_by_user": True, "confirmed_fingerprint": meta["fingerprint"], "user_words": norm(words)})
    led["b1_file"] = meta
    save(led, ledger_path)
    print(f"{NAME} version {meta['version']} confirmed by the user: \"{norm(words)}\"")
    return 0


def problems(ledger_path, brief_path=None, out=None):
    """What still blocks phase B1 (workflow.py close)."""
    led = load(ledger_path)
    data = load(brief_path) if brief_path and os.path.exists(brief_path) else {}
    p = checklist_problems(led) + count_problems(led) + brief_problems(led, data) + stale_missing_problems(led)
    if p:
        return [f"{NAME}: {x}" for x in p]
    meta = led.get("b1_file") or {}
    path = os.path.join(FD.out_folder(ledger_path, led, out), NAME + ".md")
    missing = [{"input": norm(m.get("input")), "effect": norm(m.get("effect") or m.get("limits") or m.get("note"))}
               for m in led.get("missing_inputs", [])]
    fp = fingerprint(rows(led, ledger_path), missing)
    if not os.path.exists(path) or meta.get("fingerprint") != fp or f"{FD.MARK}{fp} -->" not in open(path, encoding="utf-8").read():
        return [f"{NAME}: the file is missing or older than the ledger — `setup_file.py build`, show it to the user, then `confirm`"]
    if not meta.get("confirmed_by_user") or meta.get("confirmed_fingerprint") != fp:
        return [f"{NAME}: version {meta.get('version')} is not confirmed by the user — show the file, then `setup_file.py confirm <ledger> \"<their words>\"`"]
    return []


def put(ledger_path, key, status, value="", note="", source=""):
    if key not in KEYS:
        sys.exit(f"unknown input '{key}'. Keys: {', '.join(KEYS)}")
    led = load(ledger_path)
    led.setdefault("b1_inputs", {})[key] = {"status": status, "value": norm(value), "note": norm(note), "source": source}
    save(led, ledger_path)
    print(f"{key}: {status}" + (f" = {norm(value)}" if value else "") + (f" ({norm(note)})" if note else ""))
    return 0


def main(a):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    opt = lambda k: a[a.index(k) + 1] if k in a else None  # noqa: E731
    cmd = a[1] if len(a) > 1 else ""
    if cmd == "list":
        for n, i in enumerate(INPUTS, 1):
            print(f"I-{n:02d}  {i[0]:22} step {i[2]}  {i[1]}" + (f"  [default: {i[4]}]" if i[4] else "") + ("  [data file]" if i[3] else ""))
        return 0
    if cmd in ("set", "missing", "na", "build", "confirm", "check") and len(a) >= 3 and not os.path.exists(a[2]):
        print(f'{a[2]}: no ledger yet: run `ledger.py init "{a[2]}" --site <domain> --mode brief --page <url>` first (ISSUE-99, ISSUE-155)')
        return 1
    if cmd == "set" and len(a) >= 5:
        return put(a[2], a[3], "answered", a[4], note=opt("--note") or "", source=opt("--source") or "")
    if cmd == "missing" and len(a) >= 5:
        return put(a[2], a[3], "missing", note=a[4])
    if cmd == "na" and len(a) >= 5:
        return put(a[2], a[3], "not applicable", note=a[4])
    if cmd == "build" and len(a) >= 3:
        return build(a[2], opt("--brief"), opt("--out"))
    if cmd == "confirm" and len(a) >= 4:
        return confirm(a[2], a[3])
    if cmd == "check" and len(a) >= 3:
        p = problems(a[2], opt("--brief"), opt("--out"))
        print("\n".join(f"  - {x}" for x in p) if p else f"{NAME}: saved, fresh and confirmed by the user")
        return 1 if p else 0
    sys.exit(__doc__)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
