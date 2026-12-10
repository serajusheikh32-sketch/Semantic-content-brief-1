#!/usr/bin/env python3
"""The cold read of every brief phase B2 to B9 (ISSUE-235, 2026-12-10, the user's request).

The other checks count fields, rows and quotes. Here a fresh agent (cold-reader), which did not build the work, reads the
phase's files with the step's rules and answers four questions. `workflow.py close` stays locked until every answer is
`pass`, quotes the file it judges and gives its reason in its own words, and no file changed after the read.
shortcut: no script can prove anyone understood anything; it only forces a separate reader to explain the work.

The record is `cold-read/<phase>.json` next to the ledger (B4: one per competitor, `B4-<domain>.json`).
`workflow.py cold brief <ledger> <phase>` prints the files, their hashes and the empty form.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ledger as LG  # noqa: E402

QUESTIONS = {
    "CS1": "Understood: does the output say what the source means, or only list and count words?",
    "CS2": "Applied: is each rule of this step, expert rules included, used the way it is meant?",
    "CS3": "Consistent: do any two statements disagree?",
    "CS4": "Usable: can the next step act on this without guessing?",
}
PHASES = ("B2", "B3", "B4", "B5", "B6", "B7", "B8", "B9")
GPTS = {"B2": ("SERP Analysis",), "B3": ("AIO Decision", "LLM Decision"),
        "B5": ("Entity & Attributes", "Frame Semantics", "KD Terms"), "B7": ("Keyword Segregator",)}
RESEARCH = ("context_perspective", "entity_attributes", "kd_terms", "must_cover")
QUOTE_MIN, WHY_MIN, COPY_N = 5, 8, 7


def _competitors(led):
    return [str(c).strip() for c in led.get("competitors") or [] if str(c).strip().lower() != "none"]


def _source_file(led, source, folder):
    for rf in led.get("raw_files") or []:
        for sec in rf.get("sections") or []:
            path = str(sec.get("path") or "").split("#")[0]
            if source.get("name") in (sec.get("added_as") or []) and os.path.exists(path):
                return path
    return os.path.join(folder, source["file"]) if source.get("file") else None


def reads(led, phase, brief_path, folder=None):
    """{record name: [files that reader must read]}. An empty list means the files cannot be found yet; a phase whose
    every input is listed as missing has no entry."""
    brief_path = os.path.abspath(brief_path) if brief_path and os.path.exists(brief_path) else None
    folder = folder or os.path.dirname(brief_path or os.path.abspath("ledger.json"))
    data = json.load(open(brief_path, encoding="utf-8-sig")) if brief_path else {}
    at = lambda f: f if os.path.isabs(f) else os.path.join(folder, f)  # noqa: E731
    missing = {str(m.get("input") or "").strip().lower() for m in led.get("missing_inputs") or []}
    comps = _competitors(led)
    if phase == "B4":
        out = {}
        for c in comps:
            entry = next((x for x in data.get("competitor_read") or [] if c.lower() in str(x.get("url")).lower()), {})
            if str(entry.get("read") or "").lower() == "blocked":
                continue
            rf = entry.get("research_files") or {}
            out["B4-" + re.sub(r"[^A-Za-z0-9.-]+", "-", c).strip("-")] = [at(rf[k]) for k in RESEARCH if rf.get(k)]
        return out
    files, wanted = [], False
    for gpt in GPTS.get(phase, ()):
        if gpt.lower() in missing:
            continue
        wanted = True
        for s in LG.gpt_sources(led, gpt):
            if phase == "B5" and any(c.lower() in str(s.get("name")).lower() for c in comps):
                continue  # the competitors' own lists were read in B4
            files.append(_source_file(led, s, folder))
    if phase == "B6":
        signals = (data.get("devtools") or {}).get("file")
        if brief_path and not signals:
            return {}  # DevTools was not run: K238 and step 3.0f say why
        wanted = True
        if signals:
            md = os.path.splitext(at(signals))[0] + ".md"
            files += [md if os.path.exists(md) else at(signals), brief_path]
    if phase in ("B7", "B8", "B9"):
        wanted = True
        files.append(brief_path)
    return {phase: list(dict.fromkeys(f for f in files if f))} if wanted else {}


def required_files(led, phase, brief_path, folder=None):
    return [f for files in reads(led, phase, brief_path, folder).values() for f in files]


def _rel(path, folder):
    try:
        return os.path.relpath(path, folder).replace("\\", "/")
    except ValueError:  # another drive
        return path


def _same(path, folder):
    return os.path.normcase(os.path.abspath(path if os.path.isabs(path) else os.path.join(folder, path)))


def form(name, files, folder):
    return {"read": name, "reader": "cold-reader agent",
            "files": {_rel(f, folder): LG.sha_file(f) for f in files if os.path.exists(f)},
            "answers": {cid: {"question": q, "result": "pass | fail", "file": "", "quote": f"{QUOTE_MIN}+ words copied from that file",
                              "why": "your reason, in your own words"} for cid, q in QUESTIONS.items()}}


def _words(s):
    return re.findall(r"\w+", str(s or "").lower())


def _strings(v):
    if isinstance(v, dict):
        return [s for x in v.values() for s in _strings(x)]
    if isinstance(v, list):
        return [s for x in v for s in _strings(x)]
    return [str(v)]


def _text(path):
    """The file's words, space-joined, as the reader sees them."""
    ext = os.path.splitext(path)[1].lower()
    if ext in (".xlsx", ".xlsm"):
        from openpyxl import load_workbook
        wb = load_workbook(path, read_only=True, data_only=True)
        raw = " ".join(str(c) for ws in wb for row in ws.iter_rows(values_only=True) for c in row if c is not None)
        wb.close()
    elif ext == ".json":
        raw = " ".join(_strings(json.load(open(path, encoding="utf-8-sig"))))
    else:
        raw = open(path, encoding="utf-8-sig", errors="replace").read()
    return " " + " ".join(_words(raw)) + " "


def _grams(words):
    return {" ".join(words[i:i + COPY_N]) for i in range(len(words) - COPY_N + 1)}


def _record_problems(name, rec, files, folder):
    p = []
    read = {_same(f, folder): h for f, h in (rec.get("files") or {}).items()}
    texts = {}
    for f in files:
        rel = _rel(f, folder)
        if not os.path.exists(f):
            p.append(f"cold read {name}: {rel} not found")
        elif _same(f, folder) not in read:
            p.append(f"cold read {name}: the reader did not read {rel}")
        elif read[_same(f, folder)] != LG.sha_file(f):
            p.append(f"cold read {name}: {rel} changed after the cold read: start a new reader")
        else:
            texts[_same(f, folder)] = _text(f)
    if p:
        return p
    copied_from = set().union(*(_grams(t.split()) for t in texts.values()))
    for cid, question in QUESTIONS.items():
        a = (rec.get("answers") or {}).get(cid) or {}
        result, why = str(a.get("result") or "").lower(), str(a.get("why") or "").strip()
        if result == "fail":
            p.append(f"cold read {name} {cid} failed: {why[:200] or question} — fix the output, then start a new reader")
            continue
        if result != "pass":
            p.append(f"cold read {name} {cid} has no pass or fail ({question})")
            continue
        text = texts.get(_same(str(a.get("file") or "."), folder))
        quote = _words(a.get("quote"))
        if text is None:
            p.append(f"cold read {name} {cid}: `file` is not one of the files to read")
        elif len(quote) < QUOTE_MIN or f" {' '.join(quote)} " not in text:
            p.append(f"cold read {name} {cid}: the quote is not in {a.get('file')} (copy {QUOTE_MIN}+ words)")
        if len(_words(why)) < WHY_MIN:
            p.append(f"cold read {name} {cid}: `why` needs {WHY_MIN}+ words")
        elif _grams(_words(why)) & copied_from:
            p.append(f"cold read {name} {cid}: `why` copies {COPY_N} words in a row from a file: say it in your own words")
    return p


def problems(led, phase, ledger_path, brief_path):
    """What stops `phase` from closing, as far as its cold read goes."""
    if phase not in PHASES:
        return []
    folder = os.path.dirname(os.path.abspath(ledger_path or "ledger.json"))
    p = []
    for name, files in reads(led, phase, brief_path, folder).items():
        rec_file = os.path.join(folder, "cold-read", f"{name}.json")
        how = f"`workflow.py cold brief <ledger> {phase} --brief brief.json`, then one fresh cold-reader agent"
        if not files:
            p.append(f"cold read missing: {name} — no file to read was found (add --brief brief.json; the phase's outputs "
                     "must be in the ledger and the brief)")
        elif not os.path.exists(rec_file):
            p.append(f"cold read missing: {name} — {how}")
        else:
            try:
                rec = json.load(open(rec_file, encoding="utf-8-sig"))
                p += _record_problems(name, rec, files, folder)
            except (OSError, ValueError, AttributeError, TypeError):
                p.append(f"cold read {name}: cold-read/{name}.json cannot be read as the form — {how}")
    return p


def show(led, phase, ledger_path, brief_path):
    """`workflow.py cold`: what the main conversation hands to the cold-reader."""
    folder = os.path.dirname(os.path.abspath(ledger_path))
    if not brief_path and os.path.exists(os.path.join(folder, "brief.json")):
        brief_path = os.path.join(folder, "brief.json")
    got = reads(led, phase, brief_path, folder)
    if not got:
        print(f"phase {phase} needs no cold read (nothing to read, or every input is listed as missing)")
        return 0
    for name, files in got.items():
        print(f"\n=== one fresh cold-reader agent for {name}\nproject folder: {folder}\nrecord to write: cold-read/{name}.json")
        gone = [f for f in files if not os.path.exists(f)]
        if gone or not files:
            print(f"NOT READY, file(s) not found: {', '.join(gone) or 'none located (add --brief brief.json)'}")
            continue
        print(json.dumps(form(name, files, folder), indent=1, ensure_ascii=False))
    return 0
