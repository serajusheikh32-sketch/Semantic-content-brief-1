"""Competitor packet and block check (token budget, plan Task 12). The competitor-reader gets in one call what took many
turns: the suggested main-content cut, the numbered blocks, the English level, the entity relevance and the page's
n-grams, each an Evidence record. block_check then names the blocks its block_map still lacks, with their text, so only
those blocks are read again. Nothing here decides a field of the read; the agent still reads every block."""
import json
import os
import shutil
import sys

from server import runner

sys.path.insert(0, os.path.join(runner.SCRIPTS, "research"))
import research_tools  # noqa: E402

PACKET_CHARS = 1500


def _cr(project):
    d = os.path.join(project, "research-data", "competitor-read")
    os.makedirs(d, exist_ok=True)
    return d


def _step(ev, path, project, script, args, engine=None):
    r = runner.run(path, script, args, project)
    inputs = {"script": script, "args": args, **({"engine": engine} if engine else {})}
    eid = ev.record("prepare_competitor", inputs, r.files_in, r.files_out, r.exit_code, r.stdout, r.stderr, path)
    return eid, r


def prepare(path, project, ev, domain, text_file, main=""):
    cr = _cr(project)
    src = text_file if os.path.isabs(text_file) else os.path.join(project, text_file)
    cut = os.path.join(cr, f"{domain}.txt")
    eids, notes = [], []
    if not os.path.isfile(cut):
        lines = research_tools.article_lines(src)
        with open(cut, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        notes.append(f"cut suggested from {os.path.basename(src)}: {len(lines)} lines (first [H1] to the end marker); "
                     "check it and fix the file if the boilerplate cut is wrong")
        eids.append(ev.record("prepare_competitor", {"step": "cut", "domain": domain}, [src], [cut], 0,
                              notes[-1], "", path))
    else:
        notes.append("your own cut kept")
    blocks_file = os.path.join(cr, f"{domain}-blocks.json")
    eid, r = _step(ev, path, project, "research/research_tools.py", ["blocks", cut, blocks_file])
    eids.append(eid)
    eid, lang = _step(ev, path, project, "language_level.py", [cut, "--json"])
    eids.append(eid)
    sal = None
    if os.environ.get("TEXTRAZOR_KEY", "").strip():
        args = ["salience", cut, "--top", "15", "--out", os.path.join(cr, "entities")] + (["--main", main] if main else [])
        eid, sal = _step(ev, path, project, "entity_check.py", args, engine="textrazor")
        eids.append(eid)
    ng_dir = os.path.join(cr, f"{domain}-ngram-input")
    os.makedirs(ng_dir, exist_ok=True)
    shutil.copyfile(cut, os.path.join(ng_dir, f"{domain}.txt"))
    ng_file = os.path.join(cr, f"{domain}-ngrams.md")
    eid, ng = _step(ev, path, project, "research/research_tools.py",
                    ["ngrams", ng_dir, ng_file, "--top", "30", "--min-pages", "1"])
    eids.append(eid)
    blocks = json.load(open(blocks_file, encoding="utf-8")) if os.path.isfile(blocks_file) else {"blocks": []}
    try:
        level = json.loads(lang.stdout)
    except ValueError:
        level = {"raw": lang.stdout[-300:]}
    packet = {"domain": domain, "cut_file": cut, "blocks_file": blocks_file, "blocks_total": len(blocks["blocks"]),
              "words": blocks.get("total_words"), "language": level, "ngrams_file": ng_file,
              "salience": (sal.stdout[-1200:] if sal else "off: TEXTRAZOR_KEY not set"), "notes": notes,
              "evidence": eids}
    pfile = os.path.join(cr, f"{domain}-packet.json")
    with open(pfile, "w", encoding="utf-8") as f:
        json.dump(packet, f, indent=1, ensure_ascii=False)
    lvl = level[0] if isinstance(level, list) and level else level
    if isinstance(lvl, dict) and "reading_level" not in lvl and lvl and all(isinstance(v, dict) for v in lvl.values()):
        lvl = next(iter(lvl.values()))     # language_level.py --json keys its result by the file path
    lvl = lvl.get("reading_level", "") if isinstance(lvl, dict) else ""
    text = (f"packet: {pfile}\nblocks: {packet['blocks_total']} ({packet['words']} words) in {blocks_file}\n"
            f"reading level: {lvl or 'see packet'}\nn-grams: {ng_file}\nsalience: "
            f"{'in packet' if sal else 'off (no TEXTRAZOR_KEY)'}\n" + "\n".join(notes))
    return text[:PACKET_CHARS], eids


def check_blocks(project, domain, max_blocks=40, cut_chars=300):
    cr = _cr(project)
    blocks = json.load(open(os.path.join(cr, f"{domain}-blocks.json"), encoding="utf-8"))["blocks"]
    read_file = os.path.join(cr, f"{domain}.json")
    bm = {}
    if os.path.isfile(read_file):
        bm = (json.load(open(read_file, encoding="utf-8")).get("competitor_read") or {}).get("block_map") or {}
    missing = [b for b in blocks if b["id"] not in bm]
    if not missing:
        return f"{len(blocks)}/{len(blocks)} blocks mapped", 0
    lines = [f"{len(blocks) - len(missing)}/{len(blocks)} blocks mapped; read only these and add them to block_map:"]
    for b in missing[:max_blocks]:
        lines.append(f"{b['id']} [{b['type']}] {b['text'][:cut_chars]}")
    if len(missing) > max_blocks:
        lines.append(f"more: {len(missing) - max_blocks} (call block_check again after adding these)")
    return "\n".join(lines), len(missing)
