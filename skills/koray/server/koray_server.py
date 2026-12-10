#!/usr/bin/env python3
"""koray MCP server (Layer 2 of koray-seo 3.0.0).

Layer 1 (skills, agents, workflow files) says what to do; this server runs it and keeps the record; Layer 3 (the
scripts' data sources and the engines in engines/) does the work. Every tool call becomes an Evidence record and the
tool answers with a summary plus the Evidence id. A session is locked to one path: brief, map or audit (U-134).
"""
import json
import os
import sys

_KORAY = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _KORAY not in sys.path:
    sys.path.insert(0, _KORAY)

try:                                   # mcp 2.x renamed FastMCP to MCPServer; 1.x still works
    from mcp.server.mcpserver import MCPServer as _Server  # noqa: E402
except ImportError:
    from mcp.server.fastmcp import FastMCP as _Server  # noqa: E402

from server import runner  # noqa: E402
from server.evidence import RECORD_DIR, Evidence, redact  # noqa: E402
from server.session import PathLockError, Session  # noqa: E402

mcp = _Server("koray")
STATE = {}          # {"project": <abs project folder>} for this server process


def _session(project):
    return Session(os.path.join(project, RECORD_DIR, "session.json"))


def _move_old_records(project):
    """3.0.0 first wrote its records to <project>/evidence/, where ids.py took them for data files. Move them once."""
    import shutil
    old, new = os.path.join(project, "evidence"), os.path.join(project, RECORD_DIR)
    if os.path.isdir(old) and not os.path.exists(new) and (
            os.path.isfile(os.path.join(old, "session.json")) or os.path.isfile(os.path.join(old, "evidence.json"))):
        shutil.move(old, new)
        return (f"moved the server's records from {old} to {new}; ids.py had given them data IDs: mark those IDs "
                f"'not used' (they were the server's logs, not data)")
    return ""


def _fix_ids_paths(project):
    """ids.json entries that still name evidence/<file> after the move point at .koray/<file> (3.0.2). Only the path
    changes; the status stays what the user set (marking an ID 'not used' remains the user's decision, ids.py data)."""
    sys.path.insert(0, runner.SCRIPTS)
    import ids
    reg = ids.find_register(project)
    if not reg:
        return ""
    folder, fixed = reg["_folder"], []
    for d in reg.get("data") or []:
        f = str(d.get("file") or "").replace("\\", "/")
        if f.startswith("evidence/") and not os.path.exists(os.path.join(folder, f)):
            moved = RECORD_DIR + "/" + f[len("evidence/"):]
            if os.path.exists(os.path.join(folder, moved)):
                d["file"] = moved
                d["moved"] = "server record, moved from evidence/ to .koray/ by start_path (3.0.2)"
                fixed.append(d)
    if not fixed:
        return ""
    ids.save(reg)
    open_ = [d["id"] for d in fixed if d.get("status") not in ("not used", "waived", "done")]
    return (f"ids.json: {len(fixed)} server-record IDs now point at {RECORD_DIR}/ ({fixed[0]['id']} … {fixed[-1]['id']})"
            + (f"; still to mark 'not used' by the user: {', '.join(open_[:12])}{' …' if len(open_) > 12 else ''}"
               if open_ else "; all already marked 'not used'"))


def _require():
    """(path, project, Evidence) of the started session, or PathLockError."""
    project = STATE.get("project")
    if not project:
        raise PathLockError("start_path first: start_path('brief' | 'map' | 'audit', '<project folder>'). "
                            "A resumed or restarted session needs it too: call it again with the same path and "
                            "folder (safe, the lock in <folder>/.koray/session.json stays); never another path "
                            "without the user's reset.")
    cur = _session(project).require()
    return cur["path"], project, Evidence(project)


def _engines_status(ev=None):
    from server.engines import registry
    return registry.status_text(ev)


@mcp.tool()
def start_path(path: str, project_folder: str, reset: bool = False) -> str:
    """Lock this session to one path (brief, map or audit) and its project folder. Call first."""
    moved = _move_old_records(os.path.abspath(project_folder))
    fixed = _fix_ids_paths(os.path.abspath(project_folder))
    moved = "\n".join(x for x in (moved, fixed) if x)
    try:
        state = _session(project_folder).start(path, project_folder, reset)
    except PathLockError as e:
        return f"REFUSED: {e}"
    STATE["project"] = state["project_dir"]
    eid = Evidence(state["project_dir"]).record("start_path", {"path": path, "reset": reset}, [], [], 0,
                                                f"session locked to {path}", "", path)
    return (f"session: {path} path, project {state['project_dir']} (since {state['started']})"
            + (f"\n{moved}" if moved else "") + f"\nevidence: {eid}")


@mcp.tool()
def status() -> str:
    """The session's path, project folder, last Evidence ids and every engine's state (on / off / failed)."""
    try:
        path, project, ev = _require()
    except PathLockError as e:
        return f"no session: {e}\n{_engines_status()}"
    return f"session: {path} path, project {project}\nlast evidence: {', '.join(ev.last(5)) or 'none'}\n" \
           f"{_engines_status(ev)}"


@mcp.tool()
def run(script: str, args: list[str]) -> str:
    """Run one koray script, e.g. run('workflow.py', ['next','brief','ledger.json']) for `python $S/workflow.py next brief ledger.json`."""
    try:
        path, project, ev = _require()
    except PathLockError as e:
        return f"REFUSED: {e}"
    inputs = {"script": script, "args": list(args)}
    try:
        runner.check_call(path, script, args)
        runner.check_order(path, script, args, project)
    except runner.GuardError as e:
        eid = ev.record("run", inputs, [], [], -1, "", f"REFUSED: {e}", path, note="guard")
        return f"REFUSED: {e}\nevidence: {eid}"
    r = runner.run(path, script, list(args), project)
    eid = ev.record("run", inputs, r.files_in, r.files_out, r.exit_code, r.stdout, r.stderr, path)
    text = ev.summary(eid)
    if r.exit_code != 0:
        err = ev.view(eid, 0, 1500, "stderr")["text"]
        text = f"exit {r.exit_code}\n{text}\n--- stderr ---\n{err}"
        if "Traceback (most recent call last)" in r.stderr or r.exit_code == -9:
            b = _bugs().note_crash(os.path.basename(script), redact(r.stderr), project)
            text += f"\nthe tool crashed; noted as {b['id']} (seen {b['count']} time(s)) for the next fix"
    return f"{text}\nevidence: {eid}"


def _bugs():
    import sys
    if runner.SCRIPTS not in sys.path:
        sys.path.insert(0, runner.SCRIPTS)
    import bug_log
    return bug_log


@mcp.tool()
def note_bug(where: str, what: str, expected: str, got: str) -> str:
    """Note a bug of this plugin that did not crash: a check that flags correct text, passes wrong text, or contradicts a rule or another check. where = the script or check id. Not for a page's own failed check."""
    try:
        path, project, ev = _require()
    except PathLockError as e:
        return f"REFUSED: {e}"
    b = _bugs().note(where, redact(what), redact(expected), redact(got), project)
    eid = ev.record("note_bug", {"where": where, "what": what, "expected": expected, "got": got}, [], [], 0, b["id"], "", path)
    return f"{b['id']} noted (seen {b['count']} time(s))\nevidence: {eid}"


@mcp.tool()
def evidence_view(evidence_id: str, offset: int = 0, limit: int = 2000, part: str = "stdout") -> str:
    """Read a page of a recorded output (part: stdout or stderr), from offset, limit characters."""
    try:
        _, _, ev = _require()
        page = ev.view(evidence_id, offset, limit, part)
    except (PathLockError, KeyError, ValueError) as e:
        return f"REFUSED: {e}"
    more = f"\nnext: evidence_view('{evidence_id}', offset={page['next_offset']})" if page["next_offset"] else ""
    return f"{page['text']}\n[{evidence_id} {part}: {offset}-{offset + len(page['text'])} of {page['total_chars']}]{more}"


@mcp.tool()
def salience(target: str, main: str = "", top: int = 25) -> str:
    """TextRazor entity relevance for a page text or a folder of them (entity_check.py salience)."""
    args = [target] + (["--main", main] if main else []) + ["--top", str(top)]
    return _run_engine("textrazor", "entity_check.py", ["salience"] + args)


def _run_engine(engine, script, args):
    """run() for an engine call: the Evidence record carries the engine name, so status() can show failures."""
    try:
        path, project, ev = _require()
    except PathLockError as e:
        return f"REFUSED: {e}"
    r = runner.run(path, script, args, project)
    eid = ev.record("run", {"script": script, "args": args, "engine": engine}, r.files_in, r.files_out,
                    r.exit_code, r.stdout, r.stderr, path)
    text = ev.summary(eid)
    if r.exit_code != 0:
        text = f"exit {r.exit_code}\n{text}\n--- stderr ---\n{ev.view(eid, 0, 1500, 'stderr')['text']}"
    return f"{text}\nevidence: {eid}"


@mcp.tool()
def ingest_page(urls: list[str] = [], files: list[str] = [], out_dir: str = "research-data") -> str:
    """Fetch pages (Firecrawl if FIRECRAWL_API_KEY is set, else the urllib fetch) or take saved HTML files, then make the heading-tagged text with research_tools.py html2text."""
    import shutil
    from server.engines import firecrawl as F
    try:
        path, project, ev = _require()
    except PathLockError as e:
        return f"REFUSED: {e}"
    out_abs = out_dir if os.path.isabs(out_dir) else os.path.join(project, out_dir)
    hdir = os.path.join(out_abs, "html")
    os.makedirs(hdir, exist_ok=True)
    lines = []
    tdir = os.path.join(out_abs, "text")
    def _snap(d):
        return {f: open(os.path.join(d, f), "rb").read() for f in os.listdir(d)} if os.path.isdir(d) else {}
    html_before, text_before = _snap(hdir), _snap(tdir)
    for url in urls:
        name = F.page_name(url, urls, hdir)
        site_file = os.path.join(hdir, F.page_name(url, [url]) + ".html")
        target = os.path.join(hdir, name + ".html")
        key = os.environ.get("FIRECRAWL_API_KEY", "").strip()
        note = ""
        if key:
            try:
                html = F.fetch_html(url, key)
                with open(target, "w", encoding="utf-8") as f:
                    f.write(html)
                note = "firecrawl"
            except F.EngineError as e:
                note = f"fallback: {e}"
        else:
            note = "fallback: no FIRECRAWL_API_KEY"
        out = ""
        if note != "firecrawl":
            kept = None
            if site_file != target and os.path.isfile(site_file):  # the plain fetch writes the site's name: keep the first page
                kept = open(site_file, "rb").read()
                kept_txt = os.path.join(out_abs, "text", os.path.basename(site_file)[:-5] + ".txt")
                kept_t = open(kept_txt, "rb").read() if os.path.isfile(kept_txt) else None
            code, out = F.fallback_fetch(out_abs, url)
            if kept is not None:
                got = open(site_file, "rb").read()
                if got != kept:
                    open(target, "wb").write(got)
                open(site_file, "wb").write(kept)
                if kept_t is not None:
                    open(kept_txt, "wb").write(kept_t)
            if code != 0 or "FAILED" in out:
                note += f"; urllib fetch failed too: {out.strip()[:200]}"
        if os.path.isfile(target):
            F.register_page(hdir, name, url)
        eid = ev.record("ingest_page", {"url": url, "out_dir": out_dir}, [], [target], 0, out, "", path, note=note)
        lines.append(f"{name}: {note}\nevidence: {eid}")
    for src in files:
        src_abs = src if os.path.isabs(src) else os.path.join(project, src)
        base = os.path.splitext(os.path.basename(src_abs))[0]
        target = os.path.join(hdir, base + ".html")
        if os.path.abspath(src_abs) != os.path.abspath(target) and os.path.isfile(target)                 and base in F.page_sources(hdir) and open(target, "rb").read() != open(src_abs, "rb").read():
            n = 2  # the name holds another URL's page: this file gets its own name, nothing is overwritten
            while os.path.exists(os.path.join(hdir, f"{base}-file-{n}.html")):
                n += 1
            target = os.path.join(hdir, f"{base}-file-{n}.html")
        if os.path.abspath(src_abs) != os.path.abspath(target):
            shutil.copyfile(src_abs, target)
        eid = ev.record("ingest_page", {"file": src}, [src_abs], [target], 0, "", "", path, note="saved file")
        lines.append(f"{os.path.basename(target)}: saved file\nevidence: {eid}")
    after = _snap(hdir)
    changed = sorted(f for f, b in after.items() if f.lower().endswith((".html", ".htm")) and html_before.get(f) != b)
    r = F.html2text(out_abs, project, changed)
    for f, b in text_before.items():  # the plain fetch converts the whole folder: put back the text of every page not touched now
        if f[:-4] + ".html" not in changed and f[:-4] + ".htm" not in changed:
            open(os.path.join(tdir, f), "wb").write(b)
    eid = ev.record("run", {"script": "research/research_tools.py", "args": ["html2text", hdir]}, [], [],
                    r.exit_code, r.stdout, r.stderr, path, note="html2text")
    lines.append(f"html2text: {r.stdout.strip()[:800]}\nevidence: {eid}")
    return "\n".join(lines)


@mcp.tool()
def ingest_llm_answer(engine: str, query: str, text: str, links: list[str] = [], surface: str = "app",
                      out_dir: str = "llm-answers") -> str:
    """Save a ChatGPT, Gemini or Perplexity answer (copied from the app, or read in the user's browser) as an answer file for the citation-analyst; [n] markers map to links[n-1]."""
    from server.engines import llm_answers as L
    try:
        path, project, ev = _require()
    except PathLockError as e:
        return f"REFUSED: {e}"
    a = L.parse_pasted(engine, query, text, links, surface)
    f = L.write_answer_file(a, os.path.join(project, out_dir))
    eid = ev.record("ingest_llm_answer", {"engine": a.engine, "query": query, "surface": surface}, [], [f], 0,
                    open(f, encoding="utf-8").read(), "", path, note=f"surface: {surface}")
    return f"{a.engine}: {len(a.lines)} lines, {sum(1 for ln in a.lines if ln.cited)} with a source → {f}\nevidence: {eid}"


@mcp.tool()
def fetch_llm_answer(engine: str, query: str, confirm_cost: bool = False, out_dir: str = "llm-answers") -> str:
    """Get an API answer with citations from gemini or perplexity (free) or openai / dataforseo (paid, off until their key is set; confirm_cost=True to spend)."""
    from server.engines import llm_answers as L
    try:
        path, project, ev = _require()
    except PathLockError as e:
        return f"REFUSED: {e}"
    inputs = {"engine": engine, "query": query, "confirm_cost": confirm_cost}
    try:
        a = L.fetch(engine, query, confirm_cost)
    except L.EngineError as e:
        eid = ev.record("fetch_llm_answer", inputs, [], [], 0, "", str(e), path, note="not fetched")
        return f"{e}\nevidence: {eid}"
    except Exception as e:  # network or API error: recorded, never raised
        eid = ev.record("fetch_llm_answer", inputs, [], [], 1, "", f"{type(e).__name__}: {e}", path, note="failed")
        return f"failed: {type(e).__name__}: {str(e)[:300]}\nevidence: {eid}"
    f = L.write_answer_file(a, os.path.join(project, out_dir))
    eid = ev.record("fetch_llm_answer", inputs, [], [f], 0, open(f, encoding="utf-8").read(), "", path,
                    note=f"surface: {a.surface}, model {a.model}")
    return f"{a.engine} ({a.surface}, {a.model}): {len(a.lines)} lines → {f}\nevidence: {eid}"


@mcp.tool()
def semantic_groups(input_file: str, column: str = "", out: str = ".koray/semantic-groups.json") -> str:
    """Group items of the same meaning (KD terms, headings) from a Markdown table, CSV or list; nothing is removed, the merge step still decides."""
    import json
    from server.engines import semantic as S
    try:
        path, project, ev = _require()
    except PathLockError as e:
        return f"REFUSED: {e}"
    src = input_file if os.path.isabs(input_file) else os.path.join(project, input_file)
    dst = out if os.path.isabs(out) else os.path.join(project, out)
    items = S.read_items(src, column)
    groups = S.group(items, embed=S.default_embed())
    n_in, n_out = len(items), sum(len(g["members"]) for g in groups)
    with open(dst, "w", encoding="utf-8") as f:
        json.dump({"input": src, "threshold": S.SAME_MEANING,
                   "threshold_note": "skill threshold, not a Koray rule", "model": S.MODEL,
                   "items_in": n_in, "items_in_groups": n_out, "groups": groups}, f, indent=1, ensure_ascii=False)
    shared = [g for g in groups if len(g["members"]) > 1]
    lines = [f"{g['id']}: " + " | ".join(m["text"] for m in g["members"]) for g in shared[:30]]
    text = (f"{n_in} items in = {n_out} items in groups; {len(groups)} groups, {len(shared)} with more than one item\n"
            + "\n".join(lines) + (f"\n… {len(shared) - 30} more in {dst}" if len(shared) > 30 else ""))
    eid = ev.record("semantic_groups", {"input": input_file, "column": column, "engine": "fastembed"}, [src], [dst],
                    0 if n_in == n_out else 1, text, "", path)
    return f"{text}\nevidence: {eid}"


@mcp.tool()
def intent_check(segregator_file: str, out: str = ".koray/intent-check.json") -> str:
    """Cross-check the Keyword Segregator clusters by meaning; lists keywords closer to another cluster. The Segregator output stays the source."""
    import json
    from server.engines import intent as I
    try:
        path, project, ev = _require()
    except PathLockError as e:
        return f"REFUSED: {e}"
    src = segregator_file if os.path.isabs(segregator_file) else os.path.join(project, segregator_file)
    dst = out if os.path.isabs(out) else os.path.join(project, out)
    clusters = I.read_segregator(src)
    r = I.cross_check(clusters, embed=I.default_embed())
    n = sum(len(v) for v in clusters.values())
    with open(dst, "w", encoding="utf-8") as f:
        json.dump({"input": src, "margin": I.MARGIN, "margin_note": "skill threshold, not a Koray rule",
                   "keywords": n, **r}, f, indent=1, ensure_ascii=False)
    text = (f"{n} keywords: {len(r['agree'])} agree, {len(r['disagree'])} disagree, {len(r['unassigned'])} alone in "
            f"their cluster\n" + "\n".join(f"  {d['keyword']}: in '{d['segregator_cluster']}', closer to "
                                            f"'{d['nearest_cluster']}' (+{d['margin']})" for d in r["disagree"][:30]))
    eid = ev.record("intent_check", {"input": segregator_file, "engine": "fastembed"}, [src], [dst], 0, text, "", path)
    return f"{text}\nevidence: {eid}"


@mcp.tool()
def prepare_competitor(domain: str, text_file: str, main: str = "") -> str:
    """Competitor-reader, one call: main-content cut (kept if you made one), numbered blocks, English level, entity relevance and n-grams, as a packet file."""
    from server.engines import competitor as C
    try:
        path, project, ev = _require()
    except PathLockError as e:
        return f"REFUSED: {e}"
    text, eids = C.prepare(path, project, ev, domain, text_file, main)
    return f"{text}\nevidence: {', '.join(eids)}"


@mcp.tool()
def block_check(domain: str) -> str:
    """Which blocks of a competitor page the read's block_map still lacks, with their text, so only those are read again."""
    from server.engines import competitor as C
    try:
        path, project, ev = _require()
        text, missing = C.check_blocks(project, domain)
    except (PathLockError, OSError, KeyError, ValueError) as e:
        return f"REFUSED: {e}"
    eid = ev.record("block_check", {"domain": domain}, [], [], 0 if missing == 0 else 1, text, "", path,
                    note=f"missing {missing}")
    return f"{text}\nevidence: {eid}"


@mcp.tool()
def devtools_record(page_key: str, url: str, status: str, reason: str = "", observed: dict = {},
                    inferred: dict = {}) -> str:
    """Record one DevTools page: status full / partial / blocked (with reason), observed measurements and inferred patterns, with the hash of its extractor JSON and screenshot."""
    from server.engines import devtools_record as D
    try:
        path, project, ev = _require()
        D.check(status, reason, inferred)
    except (PathLockError, D.RecordError) as e:
        return f"REFUSED: {e}"
    eid = ev.record("devtools_record", {"page_key": page_key, "url": url, "status": status}, [], [], 0,
                    f"{page_key}: {status} {reason}".strip(), "", path)
    target, files = D.write(project, page_key, url, status, reason, observed, inferred, eid)
    return f"{page_key}: {status}, {len(observed)} observed, {len(inferred)} inferred, {len(files)} files hashed → {target}\nevidence: {eid}"


@mcp.tool()
def gap_check(ledger: str = "ledger.json", audit: str = "audit.json", limit: int = 40) -> str:
    """What this path still lacks, with each gap's own text and where it sits (ledger items, GPT sections, steps, data IDs, competitor blocks, audit gate), plus what is unknown or only inferred. Read only what it lists."""
    import json
    from server.engines import gaps as G
    try:
        path, project, ev = _require()
    except PathLockError as e:
        return f"REFUSED: {e}"
    g = G.collect(path, project, ev, ledger, audit)
    dst = os.path.join(project, RECORD_DIR, "gaps.json")
    with open(dst, "w", encoding="utf-8") as f:
        json.dump(g, f, indent=1, ensure_ascii=False)
    text = G.summary(g, limit)
    eid = ev.record("gap_check", {"ledger": ledger, "audit": audit}, [], [dst], 0, text, "", path,
                    note=f"missing {len(g['missing'])}, unknown {len(g['unknown'])}, inferred {len(g['inferred'])}")
    return f"{text}\nfull list: {dst}\nevidence: {eid}"


if __name__ == "__main__":
    mcp.run()
