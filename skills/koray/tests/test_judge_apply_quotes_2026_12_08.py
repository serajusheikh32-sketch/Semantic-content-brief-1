"""Plan #154 (2026-12-08, EBC January judges): ISSUE-143 judge fixes outside a row's steps (visual, writer, Reference),
ISSUE-144 K145 quotes across two fields, ISSUE-145 Reference lookup by title, ISSUE-146 stale extractive summary,
and the refusal message cut at 50 characters. Written before the fix."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "scripts"))
import judge_role as R  # noqa: E402
import judges as J  # noqa: E402
import validate_brief as V  # noqa: E402


def _jd(fix, rule="L49-03"):
    return {"to_fix": ["a"], "to_user": [], "results": {"a": {"fix": fix}}, "items": {"a": {"rule": rule}}}


def test_judge_fix_applies_in_visual_field():
    data = {"rows": [{"level": "H2", "vector": "Is It Safe?", "steps": ["Answer plan: yes, with a slow pace"],
                      "visual": {"spec": "4 bullets; each bullet a risk + the step that reduces it"}}]}
    jd = _jd({"row": 1, "old": "each bullet a risk + the step that reduces it",
              "new": "each bullet a risk, how serious it is, + the step that reduces it"})
    applied, sent = J.apply(jd, data)
    assert applied == ["a"] and sent == []
    assert data["rows"][0]["visual"]["spec"] == "4 bullets; each bullet a risk, how serious it is, + the step that reduces it"


def test_judge_fix_applies_in_reference_section():
    data = {"rows": [], "reference": [["MONITOR", "watch rankings"],
                                      ["MONITOR AND OFF-PAGE (U-121, U-120)", "video with transcript; no bought reviews or mentions."]]}
    jd = _jd({"row": "Reference, MONITOR AND OFF-PAGE (U-121, U-120)", "old": "no bought reviews or mentions.",
              "new": "complete the Google Business Profile; no bought reviews or mentions."}, rule="U-120")
    applied, sent = J.apply(jd, data)
    assert applied == ["a"] and sent == []
    assert data["reference"][1][1] == "video with transcript; complete the Google Business Profile; no bought reviews or mentions."
    assert data["reference"][0][1] == "watch rankings"
    # another record's quote in that section is still protected
    data["rule_review"] = {"PASS": {"U-121": {"where": "Reference, MONITOR AND OFF-PAGE (U-121, U-120)",
                                              "quote": "video with transcript; complete the Google"}}}
    jd = _jd({"row": "Reference, MONITOR AND OFF-PAGE (U-121, U-120)", "old": "video with transcript;", "new": "a video;"})
    applied, sent = J.apply(jd, data)
    assert applied == [] and "quotes" in sent[0][1]


def test_review_quote_across_two_fields_fails():
    rows = [{"level": "H2", "vector": "Worth It?", "steps": ["Answer plan: yes"],
             "visual": {"placement": "after the answer paragraph on the page"}, "content_type": "opinionated, structured"}]
    data = {"rows": rows}
    rv = {"PASS": {"U-76": {"where": "row 1", "quote": "answer paragraph on the page opinionated, structured"}}}
    assert any("U-76" in x for x in V.review_quote_problems(rv, data, rows))
    rv = {"PASS": {"U-77": {"where": "row 1", "quote": "after the answer paragraph on the page"}}}
    assert V.review_quote_problems(rv, data, rows) == []
    data["reference"] = [["TITLE TAG", "one permanent URL"], ["NOTE", "kept for every January season"]]
    rv = {"PASS": {"U-154": {"where": "Reference, TITLE TAG", "quote": "one permanent URL kept for every"}}}
    assert any("U-154" in x for x in V.review_quote_problems(rv, data, rows))


def test_row_text_meta_description_note_not_meta_description():
    data = {"reference": [["META DESCRIPTION", "Plan the January trek."], ["META DESCRIPTION NOTE", "Keep it under 155 characters."]]}
    assert "Keep it under 155" in J.row_text(data, "Reference, META DESCRIPTION NOTE")
    assert "Plan the January trek" in J.row_text(data, "Reference, META DESCRIPTION")


def test_extractive_summary_matches_row_first_sentences():
    rows = [{"level": "H1", "vector": "T", "steps": ["First sentence: the short answer, no modal verb."]},
            {"level": "H2", "vector": "A", "steps": ["First sentence: 'Yes, it is worth it if …' — opens Yes."]},
            {"level": "H2", "vector": "B", "steps": ["First sentence: entity + effect — 'January is colder than December and as cold as February.'"]}]

    def data(summary):
        return {"rows": rows, "reference": [["EXTRACTIVE SUMMARY", summary]]}
    good = "1. A January trek plan. 2. Yes, it is worth it if you plan for cold. 3. January is colder than December and as cold as February. — storyline"
    assert V.summary_problems(data(good)) == []
    stale = "2. Yes, it is worth it if you plan for cold. 3. January is colder than December and February. — storyline"
    p = V.summary_problems(data(stale))
    assert len(p) == 1 and "row 3" in p[0]
    assert V.summary_problems(data("2. No, skip it. 3. January is colder than December and as cold as February.")) != []
    assert "K259" in V.IMPLEMENTED_K


def test_refusal_message_shows_whole_part():
    long_part = "when an expert rule and a lecture rule seem to disagree, the lecture rule wins"
    item = {"claim": "PASS", "rule_text": "Something else entirely.", "text": "some text", "quote": ""}
    msg = R.verdict_problem(item, {"verdict": "agree", "reason": "x" * 12, "parts": [[long_part, "yes", "some text"]]})
    assert long_part in msg
