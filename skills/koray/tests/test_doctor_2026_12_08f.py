"""Plugin doctor 2026-12-08 (14:18 run): the watcher's review of zip .6 (ISSUE-158, -161, -156 follow-ups; zip caches).
Made-up data only."""
import datetime
import json
import os
import sys
import zipfile

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "scripts"))
import ledger as L  # noqa: E402
import claim_cards as CC  # noqa: E402
import process_checks as PC  # noqa: E402


def _cc_problems(step):
    return CC.brief_problems({"rows": [{"vector": "H", "steps": [step]}], "claims_map": [], "claim_cards": []}, None)


# ISSUE-163 (ISSUE-158 follow-up): the whole VERIFY clause, to the end of its sentence, is held; a value outside it is not
def test_issue163_verify_with_competing_sourced_values_needs_no_card():
    assert _cc_problems("Answer plan: VERIFY: 4,210 m (per Kalden Park Office) or 4,260 m (per Ridge Atlas).") == []
    assert _cc_problems("Answer plan: VERIFY: 4,210 m (per Kalden Park Office), 4,260 m (per Ridge Atlas) — pick one.") == []


def test_issue163_value_outside_the_verify_clause_still_needs_a_card():
    p = _cc_problems("Answer plan: the permit costs 20 dollars; VERIFY the hut fee")
    assert p and "no card" in p[0], p
    p = _cc_problems("Answer plan: VERIFY: 4,210 m (per Kalden Park Office). The permit costs 20 dollars.")
    assert p and "20 dollars" in p[0], p


# ISSUE-164 (ISSUE-161 follow-up): the Gaps section must be the merged Entity & Attributes one, not SERP Analysis's
def _ledger(tmp_path, gaps_title=None, gaps_as=None, gaps_gpt="Workbook"):
    f = tmp_path / "handoff.xlsx"
    f.write_text("x", encoding="utf-8")
    names = ["Entity & Attributes: Attributes — a.example", "Entity & Attributes: Attributes — merged"]
    raw = [{"gpt": "Entity & Attributes", "file": f.name,
            "sections": [{"title": "Attributes", "path": str(f) + "#A", "added_as": [n]} for n in names]},
           {"gpt": "SERP Analysis", "file": f.name,
            "sections": [{"title": "Gaps", "path": str(f) + "#G", "added_as": ["SERP Analysis findings — a.example"]}]}]
    if gaps_title:
        raw.append({"gpt": gaps_gpt, "file": f.name, "sections": [{"title": gaps_title, "path": str(f) + "#E", "added_as": [gaps_as]}]})
    return {"sources": [{"name": n, "items": []} for n in names], "raw_files": raw}


def test_issue164_serp_analysis_gaps_do_not_count_as_ea_gaps(tmp_path):
    p = PC.research_process_problems({}, _ledger(tmp_path), str(tmp_path))[0]
    assert p and "Gaps" in p[0], p


@pytest.mark.parametrize("title,name,gpt", [("Gaps", "E&A gaps — merged (3 attributes no competitor covers)", "Workbook"),
                                            ("Findings", "Entity & Attributes findings — merged", "Entity & Attributes")])
def test_issue164_merged_ea_gaps_pass(tmp_path, title, name, gpt):
    # the second form is what koray_handoff.py prints for the topic-researcher's Merged file (its Findings sheet is the Gaps table)
    assert PC.research_process_problems({}, _ledger(tmp_path, title, name, gpt), str(tmp_path))[0] == []


def test_issue164_per_competitor_ea_gaps_are_not_the_merged_ones(tmp_path):
    p = PC.research_process_problems({}, _ledger(tmp_path, "Gaps", "E&A gaps — a.example"), str(tmp_path))[0]
    assert p and "Gaps" in p[0], p


# ISSUE-165 (ISSUE-156 follow-up): the part-of-a-sentence match is only for ledgers added before 2026-12-08
def _aio(tmp_path, added):
    lp, ap = str(tmp_path / "ledger.json"), str(tmp_path / "aio-audit.json")
    src = {"name": "AI Overview: Sentences", "kind": "aio", "items": [{"id": "D-0101", "item": "Trail A vs."}]}
    if added:
        src["added"] = added
    json.dump({"mode": "brief", "sources": [src]}, open(lp, "w", encoding="utf-8"))
    json.dump({"sentences": [{"sentence": "Trail A vs. Trail B differ in length.", "match_type": "close", "cited_urls": ""}]},
              open(ap, "w", encoding="utf-8"))
    L.cmd_aio_import(["ledger.py", "aio-import", lp, "--name", "AI Overview: Sentences", ap])
    return json.load(open(lp, encoding="utf-8"))["sources"][0]["items"][0]


def test_issue165_new_ledger_reports_a_trimmed_item(tmp_path, capsys):
    it = _aio(tmp_path, "2026-12-08")
    assert "match_type" not in it
    assert "item not in the audit: Trail A vs." in capsys.readouterr().out


def test_issue165_old_ledger_still_matches_by_part(tmp_path, capsys):
    assert _aio(tmp_path, "")["match_type"] == "close"
    assert "matched as part of" in capsys.readouterr().out  # a wrong part match shows


def test_issue165_add_stamps_the_date(tmp_path):
    led, data = str(tmp_path / "l.json"), tmp_path / "d.csv"
    data.write_text("Keyword\nalpha\n", encoding="utf-8")
    L.main(["ledger.py", "init", led, "--site", "x.example", "--mode", "brief"])
    L.main(["ledger.py", "add", led, "--name", "Autosuggest", "--kind", "query", "--file", str(data), "--col", "Keyword"])
    assert json.load(open(led, encoding="utf-8"))["sources"][0]["added"] == datetime.date.today().isoformat()


# ISSUE-166: the plugin zip carries no test or tool caches
MZ = os.path.join(os.path.dirname(HERE), "..", "..", "..", "make_plugin_zip.py")


@pytest.mark.skipif(not os.path.isfile(MZ), reason="make_plugin_zip.py lives beside the plugin, not in it")
def test_issue166_zip_leaves_out_caches(tmp_path):
    import importlib.util
    spec = importlib.util.spec_from_file_location("make_plugin_zip", MZ)
    mz = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mz)
    src = tmp_path / "p"
    for rel in (".claude-plugin/plugin.json", "skills/a/.pytest_cache/v/x", "skills/a/__pycache__/m.pyc", ".mypy_cache/y",
                ".ruff_cache/z", "skills/a/ok.py"):
        (src / rel).parent.mkdir(parents=True, exist_ok=True)
        (src / rel).write_text("x", encoding="utf-8")
    out = str(tmp_path / "o.plugin")
    assert mz.main(str(src), out) == 0
    assert sorted(zipfile.ZipFile(out).namelist()) == [".claude-plugin/plugin.json", "skills/a/ok.py"]
