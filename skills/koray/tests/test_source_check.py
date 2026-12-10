"""A source is read before it is named (2026-11-30): a draft said a source advises a number its page does not hold. Any niche."""
import json
import os
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
S = os.path.join(os.path.dirname(HERE), "scripts")
sys.path.insert(0, S)
import source_check as SC  # noqa: E402

FILL = " The page goes on with other parts of the same subject for its readers." * 12
PAGES = {
    "clinic": ("The dental board advises patients to wait 8 to 12 weeks before the crown is fitted on the implant.",
               "According to the dental board, patients wait 8 to 12 weeks before the crown.",
               "According to the dental board, patients wait 3 to 4 weeks before the crown."),
    "software": ("The vendor guideline recommends one restore test every 90 days for each stored copy of the data.",
                 "The vendor guideline recommends one restore test every 90 days.",
                 "The vendor guideline recommends one restore test every 30 days."),
    "law": ("Under the Tenancy Act the landlord returns the deposit within 14 days after the keys are handed back.",
            "Under the Tenancy Act the landlord returns the deposit within 14 days.",
            "Under the Tenancy Act the landlord returns the deposit within 7 days."),
}


@pytest.fixture(params=PAGES)
def case(request, tmp_path):
    quote, right, wrong = PAGES[request.param]
    (tmp_path / "page.txt").write_text(quote + FILL, encoding="utf-8")
    entry = {"source": "the page", "url": "https://x.org/a", "file": "page.txt", "quote": quote, "read": "2026-11-30",
             "limits": "it speaks of the usual case only and names no exception"}
    return str(tmp_path), right, wrong, entry


def probs(base, sentence, *entries):
    return SC.problems([sentence], list(entries), base)


def test_a_read_source_passes(case):
    base, right, _w, e = case
    assert probs(base, right, {**e, "sentence": right}) == []


def test_a_source_nobody_read_fails(case):
    base, right, _w, _e = case
    assert "not read" in probs(base, right)[0]


def test_a_number_the_source_does_not_hold_fails(case):
    base, _r, wrong, e = case
    assert "not in the quote" in probs(base, wrong, {**e, "sentence": wrong})[0]


def test_a_quote_that_is_not_on_the_page_fails(case):
    base, _r, wrong, e = case
    assert "not on the saved page" in probs(base, wrong, {**e, "sentence": wrong, "quote": wrong})[0]


@pytest.mark.parametrize("gone,word", [("file", "saved page"), ("limits", "limits"), ("read", "read"), ("url", "url")])
def test_every_part_of_the_reading_is_recorded(case, gone, word):
    base, right, _w, e = case
    assert any(word in p for p in probs(base, right, {**e, "sentence": right, gone: ""}))


def test_a_snippet_is_not_a_page(case, tmp_path):
    base, right, _w, e = case
    (tmp_path / "page.txt").write_text(e["quote"], encoding="utf-8")
    assert any("snippet" in p for p in probs(base, right, {**e, "sentence": right}))


def test_our_own_number_in_the_sentence_is_named_as_ours(case):
    base, right, _w, e = case
    s = right.rstrip(".") + ", and our plan keeps 2 of them."
    assert "2" in probs(base, s, {**e, "sentence": s})[0]
    assert probs(base, s, {**e, "sentence": s, "ours": ["2"]}) == []


def test_an_own_person_needs_who_and_when():
    s = "Maria Lopez, our support lead, recommends a wired line."
    assert SC.problems([s], [{"sentence": s, "own": "Maria Lopez, support lead, in chat 2026-11-30"}], ".") == []
    assert SC.problems([s], [{"sentence": s, "own": "us"}], ".") != []


def test_a_plain_sentence_needs_nothing():
    assert SC.problems(["The plan costs USD 480 a year.", "It renews in January."], [], ".") == []


def test_brief_sentences_are_read_from_the_rows():
    rows = [{"steps": ["Decisive sentence: The vendor guideline recommends one restore test every 90 days.", "Do not cover: research by others",
                       "Answer plan: price → the survey found that 4 of 5 teams never test → renewal"]}]
    got = SC.brief_sentences(rows)
    assert len(got) == 2 and "4 of 5" in got[1]


def test_draft_cli(tmp_path):
    quote, right, wrong = PAGES["law"]
    (tmp_path / "page.txt").write_text(quote + FILL, encoding="utf-8")
    d, m = tmp_path / "d.md", tmp_path / "sources.json"
    e = {"source": "Act", "url": "https://x.org", "file": "page.txt", "quote": quote, "read": "2026-11-30", "limits": "only for written leases, the page says"}
    run = lambda *a: subprocess.run([sys.executable, os.path.join(S, "draft_check.py"), "sources", str(d), *a],  # noqa: E731
                                    capture_output=True, text=True, encoding="utf-8")
    d.write_text("# Deposit\n\n" + wrong + "\n", encoding="utf-8")
    assert run().returncode == 1
    m.write_text(json.dumps([{**e, "sentence": wrong}]), encoding="utf-8")
    assert run("--map", str(m)).returncode == 1
    d.write_text("# Deposit\n\n" + right + "\n", encoding="utf-8")
    m.write_text(json.dumps([{**e, "sentence": right}]), encoding="utf-8")
    r = run("--map", str(m))
    assert r.returncode == 0, r.stdout + r.stderr


def test_brief_check_k250():
    import test_koray as TK
    import validate_brief as VB
    b = TK.brief()
    b["rows"][1]["steps"].append("Decisive sentence: The vendor guideline recommends one restore test every 90 days.")
    res = {r["id"]: r for r in VB.run_checks(b, {}, [], None, TK.aio_ledger(), None, True)}
    assert res["K250"]["status"] == "FAIL" and "not read" in res["K250"]["detail"]
