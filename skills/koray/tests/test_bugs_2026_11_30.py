"""Bugs found while briefs and articles were made (2026-11-30). Each test failed before its fix. Samples: clinic, software, trek."""
import copy
import csv
import json
import os
import re
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
S = os.path.join(os.path.dirname(HERE), "scripts")
sys.path.insert(0, S)
sys.path.insert(0, HERE)
import build_brief as BB  # noqa: E402
import draft_check as DC  # noqa: E402
import final_decision as FD  # noqa: E402
import judges as J  # noqa: E402
import ledger as L  # noqa: E402
import process_checks as PC  # noqa: E402
import serp_fetch as SF  # noqa: E402
import validate_brief as VB  # noqa: E402
from server import koray_server as K  # noqa: E402
import test_koray as TK  # noqa: E402

# niche: (must-cover item, row step text, a quote of it, an unrelated row step)
NICHES = {
    "clinic": ("Healing time after the implant in weeks", "Answer plan: the implant needs a healing time of 8 to 12 weeks before the crown",
               "a healing time of 8 to 12 weeks", "Answer plan: the clinic opens at nine and closes late on weekdays"),
    "software": ("Free plan storage limit per user", "Answer plan: the free plan gives each user a storage limit of 5 GB",
                 "gives each user a storage limit", "Answer plan: the support team replies within one working day"),
    "trek": ("Training plan in weeks", "Answer plan: start a training plan of 8 to 12 weeks before the trek",
             "start a training plan of 8 to 12 weeks", "Answer plan: the flight leaves early because of wind later"),
}


def run(script, *args):
    return subprocess.run([sys.executable, os.path.join(S, script), *args], capture_output=True, text=True, encoding="utf-8",
                          env={**os.environ, "PYTHONIOENCODING": "utf-8", "SERPAPI_KEY": ""})


def must_ledger(item, row, answer, **kw):
    return {"mode": "brief", "sources": [{"name": "Competitor Read: Must cover — a.com", "kind": "addition", "items": [
        {"item": item, "placed_in": row, "answer": answer, **kw}]}]}


# ---- must cover -> row (K116)
@pytest.mark.parametrize("niche", NICHES)
def test_must_cover_needs_a_quote_of_its_own_row(niche):
    item, good, quote, other = NICHES[niche]
    rows = [{"steps": [good]}, {"steps": [other]}]

    def check(row, ans, **kw):
        return PC.must_cover_problems(rows, must_ledger(item, row, ans, **kw))
    assert check("1", f'Answer plan: "{quote}"') == []
    assert "quote" in check("1", "Answer plan")[0]                                  # the stamp alone
    assert "not in row 2" in check("2", f'Answer plan: "{quote}"')[0]               # the wrong row
    unrelated = " ".join(other.split()[2:8])
    assert "no word" in check("2", f'Answer plan: "{unrelated}"')[0]                # a quote about something else
    assert check("2", f'Answer plan: "{unrelated}"', answer_why="the opening hours answer this point") == []
    assert check("OTHER:/x/", "") == [] and check("Drop", "") == []


def test_one_quote_cannot_answer_many_must_cover_items():
    rows = [{"steps": ["Answer plan: price and delivery and warranty are stated on one line"]}]
    led = must_ledger("price", "1", "")
    led["sources"][0]["items"] = [{"item": f"price point {i}", "placed_in": "1",
                                   "answer": 'Answer plan: "price and delivery and warranty are"'} for i in range(5)]
    assert any("5 items" in x for x in PC.must_cover_problems(rows, led))


def test_k116_fails_on_the_bare_stamp():
    b, led = TK.brief(), TK.aio_ledger()
    b["rows"][1]["steps"].append("Answer plan: pack a warm layer for every season of the year")
    led["sources"] += must_ledger("Packing by season", "2", "Answer plan")["sources"]

    def k116():
        return {r["id"]: (r["status"], r["detail"]) for r in VB.run_checks(copy.deepcopy(b), {}, [], None, led, None, False)}["K116"]
    assert k116()[0] == "FAIL" and "Packing by season" in k116()[1]
    led["sources"][-1]["items"][0]["answer"] = 'Answer plan: "a warm layer for every season"'
    assert "Packing by season" not in k116()[1]


# ---- must cover -> draft
def test_must_cover_is_traced_to_the_draft():
    item, _g, quote, _o = NICHES["clinic"]
    led = must_ledger(item, "1", f'Answer plan: "{quote}"')
    draft = "# Implants\n\nThe implant needs a healing time of 8 to 12 weeks before the crown."

    def probs(m):
        return DC.must_cover_problems(draft, led, m)
    assert "not recorded" in probs({})[0]
    assert probs({item: {"quote": "needs a healing time of 8 to 12 weeks"}}) == []
    assert "not in the draft" in probs({item: {"quote": "the crown is fitted on the same day"}})[0]
    assert probs({item: {"left_out": "the sibling page on recovery owns this fact"}}) == []
    assert "15" in probs({item: {"left_out": "no"}})[0]
    led["sources"][0]["items"][0]["placed_in"] = "Drop"
    assert probs({}) == []


# ---- block map (K234)
BLOCKS = [{"id": "B001", "type": "paragraph",
           "text": "The annual licence costs USD 480 for one team and renews every January unless it is cancelled by email."},
          {"id": "B002", "type": "paragraph",
           "text": "Refunds reach the original card within ten working days after the cancellation request is confirmed by support."}]


def test_block_map_note_must_come_from_its_block():
    def probs(**m):
        return PC.block_map_problems("x", BLOCKS, m)
    assert probs(B001="C&P: Price; E&A: annual licence USD 480", B002="C&P: Refunds; E&A: refund in ten working days") == []
    assert "B001" in probs(B001="x", B002="x")[0]
    assert "B002" in probs(B001="C&P: Price; E&A: licence 480", B002="C&P: Price; E&A: A106; triple T106")[0]   # a range note
    assert probs(B001="C&P: Price; E&A: licence 480", B002="repeat of B001: same table printed twice") != []  # not a repeat
    same = [BLOCKS[0], dict(BLOCKS[0], id="B002")]
    assert PC.block_map_problems("x", same, {"B001": "E&A: licence 480", "B002": "repeat of B001: printed twice"}) == []


# ---- ledger set / missing / place: the records are written by the tool, so the user pastes nothing
def make_ledger(tmp_path):
    p = str(tmp_path / "led.json")
    json.dump({"mode": "brief", "site": "x.com", "page": "/p/", "sources": [{"name": "KD Terms: Terms", "kind": "ngram", "items": [
        {"item": "healing time"}, {"item": "zebra parade"}]}], "missing_inputs": [], "steps_done": []}, open(p, "w", encoding="utf-8"))
    return p


def test_ledger_set_writes_allowed_fields_only(tmp_path):
    p = make_ledger(tmp_path)
    c = tmp_path / "d.csv"
    c.write_text("source,item,field,value\nKD Terms: Terms,healing time,placed_in,1\n", encoding="utf-8")
    r = run("ledger.py", "set", p, str(c))
    assert r.returncode == 0, r.stdout + r.stderr
    assert json.load(open(p, encoding="utf-8"))["sources"][0]["items"][0]["placed_in"] == "1"
    before = open(p, encoding="utf-8").read()
    for bad in ("KD Terms: Terms,healing time,item,changed", "KD Terms: Terms,unknown,placed_in,1", "Nope,healing time,placed_in,1"):
        c.write_text("source,item,field,value\nKD Terms: Terms,zebra parade,placed_in,1\n" + bad + "\n", encoding="utf-8")
        assert run("ledger.py", "set", p, str(c)).returncode != 0
        assert open(p, encoding="utf-8").read() == before      # all or nothing


def test_ledger_missing_is_recorded_once(tmp_path):
    p = make_ledger(tmp_path)
    for effect in ("no demand data", "no demand data for the map"):
        assert run("ledger.py", "missing", p, "GSC export", effect).returncode == 0
    assert [m["effect"] for m in json.load(open(p, encoding="utf-8"))["missing_inputs"]] == ["no demand data for the map"]


def test_place_never_defaults_to_a_row(tmp_path):
    p = make_ledger(tmp_path)
    b, out = tmp_path / "brief.json", tmp_path / "place.csv"
    json.dump({"rows": [{"vector": "Implant cost", "steps": ["Answer plan: price per tooth"]},
                        {"vector": "Healing time after the implant", "steps": ["Answer plan: weeks of healing"]}]},
              open(b, "w", encoding="utf-8"))
    before = open(p, encoding="utf-8").read()
    r = run("ledger.py", "place", p, str(b), str(out))
    assert r.returncode == 0, r.stdout + r.stderr
    got = {x["item"]: x["value"] for x in csv.DictReader(open(out, encoding="utf-8-sig"))}
    assert got == {"healing time": "2", "zebra parade": ""} and open(p, encoding="utf-8").read() == before


# ---- crashes
def test_xlsx_takes_dict_and_list_cells():
    from openpyxl import Workbook
    ws = Workbook().active
    BB.body_row(ws, [{"H1": "no price"}, ["a", "b"], "t"])
    assert "no price" in ws["A1"].value and ws["B1"].value == "a; b"


def test_handoff_makes_its_out_folder(tmp_path):
    md, out = tmp_path / "t.md", tmp_path / "new" / "h.xlsx"
    md.write_text('## Must cover\n\n| Item | Why | Evidence | Found by |\n|---|---|---|---|\n| price | gap | "x" | 3.0 |\n', encoding="utf-8")
    r = run("research/koray_handoff.py", str(md), "--gpt", "Competitor Read", "--tag", "a.com", "--out", str(out))
    assert out.exists(), r.stdout + r.stderr


def test_final_decision_folder_from_a_full_url(tmp_path):
    f = FD.out_folder(str(tmp_path / "l.json"), {"page": "https://x.com/a/b/"})
    assert not set('<>:"|?*') & set(os.path.basename(f))
    os.makedirs(f)
    assert FD.out_folder(str(tmp_path / "l.json"), {"page": "/a/b/"}).endswith("- a-b")       # old names stay


@pytest.mark.parametrize("img", ["map.jpg", ["map.jpg"], 5])
def test_image_in_a_wrong_form_is_a_finding_not_a_crash(img):
    b = TK.brief()
    b["rows"][0]["visual"] = {"component": "image", "purpose": "shows the place", "image": img}
    res = {r["id"]: r for r in VB.run_checks(b, {}, [], None, None, None, False)}
    assert "image" in res["K133"]["detail"]


def test_section_read_takes_a_folder(tmp_path):
    d, b = tmp_path / "t", tmp_path / "brief.json"
    d.mkdir()
    (d / "a.txt").write_text("[H1] Price\nThe price is USD 5 per seat.\n", encoding="utf-8")
    json.dump({"rows": [{"vector": "Price", "steps": []}]}, open(b, "w", encoding="utf-8"))
    r = run("section_read.py", str(b), str(d))
    assert "Traceback" not in r.stderr, r.stderr


def test_ngrams_takes_one_file(tmp_path):
    f, out = tmp_path / "a.txt", tmp_path / "o.md"
    f.write_text("[H1] Price\nhealing time matters and healing time varies\n", encoding="utf-8")
    r = run("research/research_tools.py", "ngrams", str(f), str(out), "--min-pages", "1")
    assert "Traceback" not in r.stderr, r.stderr
    assert out.exists()


@pytest.mark.parametrize("a", [["--help"], ["-h"], ["some query", "--autosugest"]])
def test_serp_fetch_never_searches_on_help_or_an_unknown_option(a, monkeypatch):
    monkeypatch.setitem(SF.PROVIDERS, "serpapi", lambda *x: pytest.fail("a paid search ran"))
    assert SF.main(["serp_fetch.py", *a]) == 2


def test_second_fetch_of_a_day_keeps_the_first(tmp_path):
    res = {"aio": [], "organic": ["https://a.com"], "paa": ["q1"], "fetched": "2026-11-30 10:00", "provider": "serpapi"}
    o = {"gl": "us", "hl": "en", "device": "desktop"}
    SF.write_files("k", res, o, str(tmp_path))
    SF.write_files("k", dict(res, paa=["q2"], fetched="2026-11-30 17:44"), o, str(tmp_path))
    texts = sorted(open(tmp_path / f, encoding="utf-8").read().strip() for f in os.listdir(tmp_path) if f.endswith("-paa.txt"))
    assert texts == ["q1", "q2"]


def test_second_url_of_a_domain_keeps_the_first(tmp_path):
    from server.engines import firecrawl as F
    one, two = "https://a.com/one/", "https://a.com/two/"
    name = F.page_name(one, [one])
    d = tmp_path / "html"
    d.mkdir()
    (d / (name + ".html")).write_text("x", encoding="utf-8")
    (d / "sources.json").write_text(json.dumps({name: one}), encoding="utf-8")
    assert F.page_name(one, [one], str(d)) == name
    assert F.page_name(two, [two], str(d)) != name


def test_a_broken_write_keeps_the_old_file(tmp_path):
    import safe_json
    p = str(tmp_path / "x.json")
    safe_json.write(p, {"a": 1})
    with pytest.raises(TypeError):
        safe_json.write(p, {"a": object()})
    assert json.load(open(p, encoding="utf-8")) == {"a": 1} and os.listdir(tmp_path) == ["x.json"]
    with pytest.raises(TypeError):
        L.save({"a": object()}, p)
    assert json.load(open(p, encoding="utf-8")) == {"a": 1}


def test_score_passes_the_ledger_to_the_brief_checks(tmp_path, monkeypatch):
    seen = []
    monkeypatch.setattr(DC.EC, "brief_checks", lambda data, rows, ledger, add, *a, **k: seen.append(ledger))
    for n, v in (("b.json", {"page": {}, "rows": []}), ("l.json", {"mode": "brief", "sources": []})):
        json.dump(v, open(tmp_path / n, "w", encoding="utf-8"))
    (tmp_path / "d.md").write_text("# T\n\nText here for the page.\n", encoding="utf-8")
    DC.main(["draft_check.py", "score", str(tmp_path / "d.md"), "--brief", str(tmp_path / "b.json"), "--ledger", str(tmp_path / "l.json")])
    assert seen == [{"mode": "brief", "sources": []}]


# found by feeding wrong types to the validator (2026-11-30): each one crashed
@pytest.mark.parametrize("where,value", [
    (("rows", 2, "level"), ["a"]), (("rows", 0), True),
    (("rows", 0, "steps", 0), {}), (("claims",), {"a": 1}), (("claims",), ["text"]), (("claims",), [{"markers": 5}]),
    (("claims",), [{"uses": [None]}]), (("facts",), [True]), (("expert",), {"followups": ["text"]}), (("expert",), {"followups": True}),
    (("expert",), {"slots": [None]}), (("section_read",), {"rows": [""]}), (("centerpiece",), {"intents": 5})])
def test_a_wrong_shape_is_named_not_a_crash(where, value):
    b = TK.brief()
    o = b
    for k in where[:-1]:
        o = o[k]
    o[where[-1]] = value
    with pytest.raises(SystemExit) as e:
        VB.run_checks(b, {}, [], None, TK.aio_ledger(), None, False)
    assert str(where[0]) in str(e.value)


@pytest.mark.parametrize("value", [{"a": 1}, "text", "130-200"])
def test_a_word_limit_that_is_no_number_is_a_finding(value):
    b = TK.brief()
    b["rows"][1]["word_limit"] = value
    res = {r["id"]: r for r in VB.run_checks(b, {}, [], None, TK.aio_ledger(), None, False)}
    assert any(r["status"] == "FAIL" and "row 2" in r["detail"] for r in res.values())


def test_a_right_shape_runs():
    assert VB.shape_problems(TK.brief()) == []


# ---- judges
@pytest.mark.parametrize("where", ["centerpiece field", "Centerpiece", "Fact Register (facts field)", "page.thesis field"])
def test_judges_get_the_text_of_a_named_field(where):
    data = {"centerpiece": {"decision": "a price table first"}, "facts": [{"value": "a price"}], "page": {"thesis": "a price thesis"}}
    assert "price" in J.row_text(data, where)


def test_gold_never_rewards_an_announcement():
    for g in json.load(open(J.GOLD, encoding="utf-8"))["items"]:
        assert not (g["answer"] == "agree" and "which the next H2 covers" in g["text"])


def judged(tmp_path):
    data = {"rows": [{"vector": "A", "steps": ["Answer plan: one"]}, {"vector": "B", "steps": ["Answer plan: two"]}],
            "rule_review": {"PASS": {"L01-01": {"where": "row 1", "quote": "one"}}}, "extractions": [], "page": {}}
    jd = {"fingerprint": "x", "packet_items": ["i1"], "to_fix": [], "to_user": [], "results": {}, "items": {}, "judges": [{}]}
    J.apply(jd, data)
    json.dump(jd, open(tmp_path / "judges.json", "w", encoding="utf-8"))
    data["judges"] = {"file": "judges.json"}
    return data


def test_k187_accepts_a_change_the_user_decided_and_names_any_other(tmp_path, monkeypatch):
    monkeypatch.setattr(J, "build", lambda *a, **k: {"item_ids": ["another"]})
    data = judged(tmp_path)

    def k187():
        return J.k187(data, None, str(tmp_path), [])
    assert k187()[0]
    data["rows"][1]["steps"] = ["Answer plan: two, as the owner corrected it"]
    assert not k187()[0] and "row 2" in k187()[1]
    data["judges"]["changes"] = [{"where": "row 2", "by": "user", "reason": "the owner corrected the value"}]
    assert k187()[0]
    data["rule_review"]["PASS"]["L01-01"]["quote"] = "two"
    assert not k187()[0] and "L01-01" in k187()[1]
    data["judges"]["changes"].append({"where": "L01-01", "by": "builder", "reason": "I changed it on my own"})
    assert not k187()[0]


def test_apply_again_does_not_stamp_an_unseen_change(tmp_path, monkeypatch):
    monkeypatch.setattr(J, "build", lambda *a, **k: {"item_ids": ["another"]})
    data = judged(tmp_path)
    data["rows"][0]["steps"] = ["Answer plan: changed after the judges"]
    jd = json.load(open(tmp_path / "judges.json", encoding="utf-8"))
    J.apply(jd, data)
    json.dump(jd, open(tmp_path / "judges.json", "w", encoding="utf-8"))
    assert not J.k187(data, None, str(tmp_path), [])[0]


# ---- bug notes
@pytest.fixture
def session(tmp_path, monkeypatch):
    monkeypatch.setenv("KORAY_BUGS", str(tmp_path / "bugs.json"))
    K.STATE.clear()
    K.start_path("brief", str(tmp_path))
    import bug_log
    yield bug_log
    K.STATE.clear()


def test_crash_is_noted_by_itself(session, monkeypatch):
    from server import runner
    err = 'Traceback (most recent call last):\n  File "C:\\\\x\\\\ids.py", line 7, in f\nKeyError: \'rows\'\n'
    monkeypatch.setattr(runner, "run", lambda *a, **k: runner.RunResult(1, "", err))
    out = K.run("ids.py", ["scan", "."])
    K.run("ids.py", ["scan", "."])
    b = session.load()
    assert len(b) == 1 and b[0]["count"] == 2 and b[0]["script"] == "ids.py" and "KeyError" in b[0]["error"] and "BUG-" in out


def test_a_failed_check_is_not_a_bug(session):
    K.run("workflow.py", ["step", "brief", "no-such-step"])
    assert session.load() == []


def test_logic_bug_is_noted_and_closed_only_with_its_test(session):
    note = ("W19", "month read as a verb", "a month is not a modal verb", "flagged 'in May'")
    assert "BUG-" in K.note_bug(*note)
    b = session.load()[0]
    assert b["status"] == "open" and b["project"]
    with pytest.raises(ValueError):
        session.close(b["id"], "")
    session.close(b["id"], "test_month")
    assert session.load()[0]["status"] == "fixed"
    K.note_bug(*note)
    assert session.load()[0]["status"] == "open"                       # it came back


def test_new_code_names_no_niche():
    for f in ("bug_log.py", "safe_json.py"):
        assert not re.search(r"trek|everest|nepal|kailash|mount elegance|lukla", open(os.path.join(S, f), encoding="utf-8").read(), re.I)


# ---- D22w: the voice, measured against Koray's own 29 water articles (2026-11-30)
FLAT = ["The plan costs USD 480 a year for one team of users.", "The setup takes two days for the whole team at work.",
        "The support desk answers in ten hours on each weekday.", "The backup runs at two in the night on each server."] * 8
VOICED = ["The plan costs more than a basic one because it keeps every file for a full year, which is what most clinics are asked for by law.",
          "It renews in January.", "Maria Lopez, who runs the support desk, says most teams need two days to set it up.",
          "If you move a large archive, however, plan a week, since the first copy runs at night while the servers are free.",
          "They finish sooner with a wired line.",
          "According to the 2025 storage survey, one in five teams never tests a restore, so a copy nobody opened is not a backup yet."] * 6


def voice(sentences):
    got = {}
    DC.voice_checks([{"type": "p", "text": " ".join(sentences)}], lambda c, ok, m, severity="error": got.__setitem__(c, (ok, m, severity)))
    return got["D22w"]


def test_a_flat_voice_is_named_and_a_living_one_passes():
    ok, msg, sev = voice(FLAT)
    assert not ok and sev == "warn"
    for want in ("reasons", "named sources", "pronoun", "length"):
        assert want in msg
    assert voice(VOICED)[0], voice(VOICED)[1]


def test_a_short_text_is_not_measured():
    assert voice(FLAT[:4])[0]
