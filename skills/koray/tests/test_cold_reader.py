"""ISSUE-235: a cold reader at every brief step B2 to B9. ISSUE-236: an n-gram step in the competitor read. No network."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
S = os.path.join(os.path.dirname(HERE), "scripts")
sys.path.insert(0, S)
sys.path.insert(0, HERE)
import process_checks as PC  # noqa: E402
import test_koray as TK  # noqa: E402
import workflow as W  # noqa: E402

TEXT = "The page puts the full price for one seat in its first sentence."
WHY = "A buyer learns the cost at once, so the next step can plan that answer first."
PHASES = ("B2", "B3", "B4", "B5", "B6", "B7", "B8", "B9")


def project(tmp_path, competitors=("a.com",)):
    def put(name, text=TEXT):
        (tmp_path / name).write_text(text, encoding="utf-8")
        return name

    sources = [{"name": n, "file": put(f"s{i}.md"), "items": []} for i, n in enumerate((
        "SERP Analysis: Intent", "AIO Decision: Patterns", "LLM Decision: Patterns", "Entity & Attributes: Attributes — topic",
        "Frame Semantics: Contexts", "KD Terms: Terms", "Keyword Segregator: Queries"))]
    reads = [{"url": f"https://{c}/x", "research_files": {k: put(f"{c}-{k}.md") for k in
              ("context_perspective", "entity_attributes", "kd_terms", "must_cover")}} for c in competitors]
    put("signals.md")
    brief = TK.brief()
    brief.update(competitor_read=reads, devtools={"file": "signals.json"}, cold_test_line=TEXT)
    bp = tmp_path / "brief.json"
    bp.write_text(json.dumps(brief), encoding="utf-8")
    led = {"mode": "brief", "competitors": list(competitors), "sources": sources}
    lp = tmp_path / "ledger.json"
    lp.write_text(json.dumps(led), encoding="utf-8")
    return led, str(lp), str(bp)


def write_reads(led, lp, bp, phase):
    import cold_read as CR
    folder = os.path.dirname(lp)
    out = []
    os.makedirs(os.path.join(folder, "cold-read"), exist_ok=True)
    for name, files in CR.reads(led, phase, bp, folder).items():
        rec = CR.form(name, files, folder)
        first = next(iter(rec["files"]))
        for a in rec["answers"].values():
            a.update(result="pass", file=first, quote="puts the full price for one seat", why=WHY)
        path = os.path.join(folder, "cold-read", f"{name}.json")
        json.dump(rec, open(path, "w", encoding="utf-8"))
        out.append(path)
    return out


def cold(led, lp, bp, phase):
    import cold_read as CR
    return " | ".join(CR.problems(led, phase, lp, bp))


def change(path, f):
    rec = json.load(open(path, encoding="utf-8"))
    f(rec)
    json.dump(rec, open(path, "w", encoding="utf-8"))


def test_phase_stays_locked_without_cold_read(tmp_path):
    led, lp, bp = project(tmp_path)
    for pid in PHASES:
        p, _ = W.close_problems("brief", led, pid, {"ledger_path": lp, "brief": bp})
        assert [x for x in p if "cold read missing" in x], pid
    p, _ = W.close_problems("brief", led, "B1", {"ledger_path": lp, "brief": bp})
    assert not [x for x in p if "cold read" in x]


def test_good_cold_read_passes(tmp_path):
    led, lp, bp = project(tmp_path)
    for pid in PHASES:
        write_reads(led, lp, bp, pid)
        assert cold(led, lp, bp, pid) == "", pid


def test_failed_answer_blocks(tmp_path):
    led, lp, bp = project(tmp_path)
    path = write_reads(led, lp, bp, "B2")[0]
    change(path, lambda r: r["answers"]["CS2"].update(result="fail", why="the price rule is only counted, never used"))
    assert "CS2 failed" in cold(led, lp, bp, "B2")


def test_stale_cold_read_blocks(tmp_path):
    led, lp, bp = project(tmp_path)
    write_reads(led, lp, bp, "B2")
    (tmp_path / "s0.md").write_text(TEXT + " A new line.", encoding="utf-8")
    assert "changed after the cold read" in cold(led, lp, bp, "B2")


def test_required_file_not_read_blocks(tmp_path):
    led, lp, bp = project(tmp_path)
    path = write_reads(led, lp, bp, "B3")[0]
    change(path, lambda r: r["files"].pop("s2.md"))
    assert "did not read s2.md" in cold(led, lp, bp, "B3")


def test_input_listed_as_missing_is_not_required(tmp_path):
    led, lp, bp = project(tmp_path)
    led["missing_inputs"] = [{"input": "LLM Decision"}]
    import cold_read as CR
    assert [os.path.basename(f) for f in CR.required_files(led, "B3", bp, str(tmp_path))] == ["s1.md"]


def test_quote_must_be_in_file_and_why_in_own_words(tmp_path):
    led, lp, bp = project(tmp_path)
    path = write_reads(led, lp, bp, "B2")[0]
    change(path, lambda r: r["answers"]["CS1"].update(quote="a sentence nobody ever wrote here"))
    change(path, lambda r: r["answers"]["CS3"].update(why="Good: the page puts the full price for one seat in front."))
    out = cold(led, lp, bp, "B2")
    assert "CS1: the quote is not in" in out and "CS3: `why` copies" in out


def test_b4_needs_one_read_per_competitor(tmp_path):
    led, lp, bp = project(tmp_path, ("a.com", "b.com"))
    paths = write_reads(led, lp, bp, "B4")
    assert sorted(os.path.basename(p) for p in paths) == ["B4-a.com.json", "B4-b.com.json"]
    os.remove(paths[1])
    out = cold(led, lp, bp, "B4")
    assert "cold read missing: B4-b.com" in out and "B4-a.com" not in out


def test_workflow_cold_prints_files_and_form(tmp_path, capsys):
    _led, lp, bp = project(tmp_path)
    assert W.main(["workflow.py", "cold", "brief", lp, "B2", "--brief", bp]) == 0
    out = capsys.readouterr().out
    assert "s0.md" in out and "CS4" in out and "B2.json" in out


def test_cold_read_records_need_no_data_id(tmp_path):
    import ids as IDS
    os.makedirs(tmp_path / "cold-read")
    (tmp_path / "cold-read" / "B2.json").write_text("{}", encoding="utf-8")
    assert IDS.data_files(str(tmp_path)) == []


# ---------------------------------------------------------------- ISSUE-236: n-grams are read, not only counted
def ngram_problems(tmp_path, **kw):
    x = {"agent_version": 4, **kw}
    return " ".join(PC.ngram_use_problems(x, "a.com", PC.norm("It costs INR 90,000 per person for the whole trek.")))


def test_ngram_use_required_on_version_4(tmp_path):
    assert "ngram_use" in ngram_problems(tmp_path)
    good = {"ngram": "per person", "quote": "INR 90,000 per person for the whole", "use": "state our price for one traveller"}
    assert ngram_problems(tmp_path, ngram_use=[good]) == ""
    assert "not inside its quote" in ngram_problems(tmp_path, ngram_use=[{**good, "ngram": "base camp"}])
    assert "not in the page" in ngram_problems(tmp_path, ngram_use=[{**good, "quote": "a quote per person that is invented"}])
    assert "use" in ngram_problems(tmp_path, ngram_use=[{**good, "use": ""}])


def test_version_3_read_still_passes(tmp_path):
    assert ngram_problems(tmp_path, agent_version=3) == ""
