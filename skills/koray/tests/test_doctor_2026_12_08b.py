"""Plugin doctor 2026-12-08 (second run): the nine fixes of the 12:02 run, undone by the watcher, done again test first.
ISSUE-124, 137, 141, 136, 134, 69/91, 150, 67 (packet form), 151 (CSI in the packet). Made-up data only."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "scripts"))
sys.path.insert(0, HERE)
import test_koray as TK  # noqa: E402
import validate_brief as VB  # noqa: E402
import process_checks as PC  # noqa: E402
import source_check as SC  # noqa: E402
import link_check as LC  # noqa: E402
import trace_view as TV  # noqa: E402
import claim_cards as CC  # noqa: E402
import judges as J  # noqa: E402


def checks(b):
    return {r["id"]: r for r in VB.run_checks(b, {}, [], None, TK.aio_ledger(), None)}


def test_issue124_k60_k77_run_for_uppercase_update():
    b = TK.brief()
    b["mode"] = "UPDATE"
    res = checks(b)
    assert "K60" in res and "K77" in res


def test_issue137_sibling_reviews_skip_backups(tmp_path):
    me = tmp_path / "brief.json"
    me.write_text(json.dumps({"rule_review": {"PASS": {}}}), encoding="utf-8")
    (tmp_path / "brief.before-judges.json").write_text(json.dumps({"rule_review": {"PASS": {"L01-01": {}}}}), encoding="utf-8")
    assert PC.sibling_reviews(str(tmp_path), str(me)) == []


def test_issue141_advice_alone_is_not_a_source():
    assert not SC.CUE.search("The sleeping-bag advice is in the gear section.")
    assert SC.CUE.search("The ranger's advice is to carry two litres.")
    assert SC.CUE.search("Follow the advice from the park office.")
    assert SC.CUE.search("The guide advises an early start.")


def test_issue136_relative_link_joined_with_page_url(tmp_path):
    links = tmp_path / "links.json"
    links.write_text(json.dumps({"https://example.org/trails/ridge/": [{"to": "/trails/ridge-map/", "anchor": "ridge map"}]}),
                     encoding="utf-8")
    got = LC.planned_links({"page": {"url": "https://example.org/trails/ridge/"}, "rows": []}, str(links))
    assert got[0]["url"] == "https://example.org/trails/ridge-map/"


def test_issue136_relative_page_url_matches_and_uses_site(tmp_path):
    links = tmp_path / "links.json"
    links.write_text(json.dumps({"/trails/ridge/": [{"to": "/trails/ridge-map/", "anchor": "ridge map"}]}), encoding="utf-8")
    got = LC.planned_links({"page": {"url": "/trails/ridge/"}, "site": "example.org", "rows": []}, str(links))
    assert got[0]["url"] == "https://example.org/trails/ridge-map/"


def test_issue134_repeated_item_texts_get_own_ids(tmp_path):
    led = {"sources": [{"name": "Competitor A", "items": [{"item": "as in first step", "placed_in": "2"},
                                                          {"item": "as in first step", "placed_in": "3"},
                                                          {"item": "unique text", "placed_in": "2"}]}]}
    data = {"rows": [{"vector": "One"}, {"vector": "Two"}, {"vector": "Three"}]}
    ids = [x["id"] for x in TV.collect(led, data, str(tmp_path), None)["items"]]
    assert len(set(ids)) == 3


def test_issue69_sentence_opening_with_a_name_is_no_superlative():
    assert not CC.is_claim("Bardonest Valley Trail opens in May.")
    assert CC.is_claim("Highest passes close first.")  # a first word before a lower-case word stays a superlative
    assert CC.is_claim("It is the coldest month on the ridge.")


def _jd(fix, rule="U-1"):
    return {"to_fix": ["a1"], "to_user": [], "results": {"a1": {"fix": fix}}, "items": {"a1": {"rule": rule}}}


def test_issue150_fix_on_why_rank_applies():
    data = {"rows": [{"vector": "H", "steps": ["s"]}],
            "why_rank": [{"our_action": "earn two links from hiking forums to this page", "system": "links"}]}
    jd = _jd({"row": "why_rank", "old": "earn two links from hiking forums",
              "new": "earn two editorial links from hiking forums"})
    applied, sent = J.apply(jd, data)
    assert applied == ["a1"], sent
    assert data["why_rank"][0]["our_action"].startswith("earn two editorial links")


def test_issue150_field_fix_keeps_guards():
    data = {"rows": [{"vector": "H", "steps": ["s"]}], "why_rank": ["earn two links from forums", "earn two links from forums"]}
    applied, sent = J.apply(_jd({"row": "why_rank", "old": "earn two links", "new": "earn two good links"}), data)
    assert not applied and "2 times" in sent[0][1]
    data = {"rows": [{"vector": "H", "steps": ["s"]}], "secret": ["abc def ghi"]}
    applied, sent = J.apply(_jd({"row": "secret", "old": "abc", "new": "xyz"}), data)
    assert not applied and "valid row" in sent[0][1]


def test_issue67_fix_in_packet_field_form_changes_that_field():
    data = {"rows": [{"vector": "H", "steps": ["s"],
                      "visual": {"component": "image", "purpose": "show the paragraph", "placement": "after the paragraph"}}]}
    jd = _jd({"row": 1, "old": '"placement": "after the paragraph"', "new": '"placement": "after the sentence on the view"'})
    applied, sent = J.apply(jd, data)
    assert applied == ["a1"], sent
    v = data["rows"][0]["visual"]
    assert v["placement"] == "after the sentence on the view" and v["purpose"] == "show the paragraph"


def test_issue151_packet_outline_holds_page_setup(monkeypatch):
    b = TK.brief()
    b["page"].update({"central_entity": "Forest Ridge Trail", "csi_predicate": "hike in spring",
                      "source_context": "a guiding company"})
    out = J.build(b, TK.aio_ledger(), judgments=[])
    o = out["packets"][0]["outline"]
    assert "Forest Ridge Trail" in o and "hike in spring" in o and "a guiding company" in o
    proofs = [out["proof"][i]["text"] for i in out["item_ids"] if out["proof"][i]["text"]]
    assert all("hike in spring" in t for t in proofs)


def test_issue150_judge_prompt_names_field_fixes():
    import judge_role
    assert '"why_rank" or "centerpiece"' in judge_role.role("brief")


def test_issue104_segregator_clusters_are_not_lost(tmp_path):
    import subprocess
    md = tmp_path / "seg.md"
    md.write_text("# Keyword Segregator\n\n## Ridge trail permits\nIntent: informational · context: rules · perspective: hiker\n"
                  "Heading decision: H2\n- ridge trail permit cost (40)\n- ridge trail permit online\n\n"
                  "## Ridge trail weather\nIntent: informational · context: season · perspective: hiker\n"
                  "Heading decision: H2\n- ridge trail weather in may\n", encoding="utf-8")
    s = os.path.join(os.path.dirname(HERE), "scripts", "research", "koray_handoff.py")
    r = subprocess.run([sys.executable, s, str(md), "--gpt", "Keyword Segregator", "--out", str(tmp_path / "h.xlsx")],
                       capture_output=True, text=True, encoding="utf-8", env={**os.environ, "PYTHONUTF8": "1"})
    assert "Queries 3 rows" in r.stdout, r.stdout + r.stderr
    assert "NOT IN THE LEDGER" not in r.stdout, r.stdout


def _chart_checks(placed):
    led = TK.aio_ledger()
    led.setdefault("sources", []).append({"name": "Bing: queries", "kind": "query",
                                          "items": [{"item": "ridge trail height chart", "placed_in": placed}]})
    return {r["id"]: r for r in VB.run_checks(TK.brief(), {}, [], None, led, None)}


def test_issue110_chart_query_placed_on_another_page_needs_no_chart():
    res = _chart_checks("OTHER:/ridge-height/")
    assert "chart" not in res["K133"]["detail"]
    assert "K163" not in res or res["K163"]["status"] == "PASS"
    res = _chart_checks("3")
    assert "chart" in res["K133"]["detail"] and res["K163"]["status"] == "FAIL"


def test_issue28_check_that_did_not_run_says_why(tmp_path):
    import workflow as WF
    b = TK.brief()
    b["page"].pop("page_type", None)
    b.pop("mode", None)
    bp = tmp_path / "brief.json"
    bp.write_text(json.dumps(b), encoding="utf-8")
    p, _info = WF.close_problems("brief", TK.aio_ledger(), "B3", {"brief": str(bp), "ledger_path": str(tmp_path / "ledger.json")})
    line = next(x for x in p if x.startswith("K230: did not run"))
    assert "page.page_type" in line and "mode" in line


def test_issue56_validate_brief_runs_isolated(tmp_path):
    import subprocess
    s = os.path.join(os.path.dirname(HERE), "scripts", "validate_brief.py")
    r = subprocess.run([sys.executable, "-I", s, "--help"], cwd=str(tmp_path), capture_output=True, text=True,
                       encoding="utf-8", env={**os.environ, "PYTHONUTF8": "1"})
    assert "ModuleNotFoundError" not in r.stderr, r.stderr


def test_issue64_aio_split_keeps_vs_and_colon_lead_in():
    import aio_audit as AA
    got = AA.split_sentences("Refund vs. Reschedule: a refund returns the fee. Here is how it usually works:\n"
                             "- You ask within 14 days.\n- The fee comes back in a week.")
    assert got == ["Refund vs. Reschedule: a refund returns the fee.",
                   "Here is how it usually works: You ask within 14 days.", "The fee comes back in a week."], got


def _k231(above):
    b = TK.brief()
    b["competitor_read"] = [{"url": "https://example.org/a", "read": "full", "above_fold": above}]
    b["centerpiece"] = {"competitors": [{"url": "https://example.org/a", "method": "competitor read",
                                         "elements": ["facts", "image"]}]}
    return checks(b)["K231"]


def test_issue44_k231_reads_dict_above_fold_as_shown_elements():
    assert _k231({"facts": "box with 4 values", "image": "hero photo", "comparison": "none", "form": False})["status"] == "PASS"
    assert _k231(["facts", "image"])["status"] == "PASS"
    assert _k231({"facts": "box", "comparison": "table"})["status"] == "FAIL"


def test_issue120_agent_file_must_be_the_read_json_in_the_project(tmp_path):
    proj, other = tmp_path / "proj", tmp_path / "plugin"
    (proj / "research-data" / "competitor-read").mkdir(parents=True)
    other.mkdir()
    (other / "competitor-reader.md").write_text("agent", encoding="utf-8")
    good = proj / "research-data" / "competitor-read" / "example.org.json"
    good.write_text("{}", encoding="utf-8")
    x = {"url": "https://example.org/a", "read": "full", "reader": "competitor-reader agent"}
    bad = PC.competitor_depth_problems({"competitor_read": [dict(x, agent_file=str(other / "competitor-reader.md"))]}, str(proj))
    ok = PC.competitor_depth_problems({"competitor_read": [dict(x, agent_file="research-data/competitor-read/example.org.json")]},
                                      str(proj))
    assert any("agent_file" in m for m in bad)
    assert not any("agent_file" in m for m in ok)


def test_issue99_setup_file_without_ledger_says_init_first(tmp_path, capsys):
    import setup_file as SF
    assert SF.main(["setup_file.py", "set", str(tmp_path / "ledger.json"), "page_type", "Informational"]) == 1
    assert "ledger.py init" in capsys.readouterr().out


def test_issue67_record_fix_with_json_key_quote_goes_to_user():
    data = {"rows": [{"vector": "H", "steps": ["s"]}],
            "devtools": {"method": "screenshot of the first screen", "url": "https://example.org/a"}}
    rec = {"status": "PASS", "where": "devtools", "quote": '"method": "screenshot of the first screen"', "why": "shows the method"}
    applied, sent = J.apply(_jd({"record": rec}, rule="U-9"), data)
    assert not applied and "K145" in sent[0][1], sent
    rec["quote"] = "screenshot of the first screen"
    applied, sent = J.apply(_jd({"record": rec}, rule="U-9"), data)
    assert applied == ["a1"], sent


def test_issue108_k179_skips_owned_query_lists_and_internal_checks():
    import extraction_checks as EX
    rows = [{"vector": "Ridge Trail in May", "level": "H1", "steps": ["Short answer: the ridge trail and its glacier walk open in May."]}]
    for k in range(7):
        rows.append({"vector": f"Ridge Question {k}?", "level": "H2",
                     "steps": ["Section job: Owns query: 'ridge trail glacier walk'", "Internal check: glacier words stay out",
                               "Answer plan: say the opening hours."]})
    rows.append({"vector": "Ridge Question Last?", "level": "H2",
                 "steps": ["Answer plan: the glacier walk needs a guide."], "connection": 'Anchor: "Glacier Walk Guide" -> /glacier-walk/'})
    seen = {}
    EX.run({"page": {"central_entity": "Ridge Trail", "main_keyword": "ridge trail in may"}, "rows": rows}, rows, None,
           lambda cid, ok, msg, severity="error": seen.__setitem__(cid, (ok, msg)))
    assert "K179" in seen and "named in" not in seen["K179"][1], seen.get("K179")
