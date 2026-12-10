"""The judge's role: one job, one method, an answer the script can check (2026-11-30). Found on real rounds: the packet's old
instruction ("half of a two-part rule fails") contradicted its own gold item, so one judge read the quote and another the row."""
import json
import os
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
S = os.path.join(os.path.dirname(HERE), "scripts")
sys.path.insert(0, S)
import judge_role as R  # noqa: E402
import judges as J  # noqa: E402

RULE = "First sentence exact and definitive, no modality (may/might); then expansion of evidence."
NICHES = {
    "clinic": ("A crown is fitted 12 weeks after the implant.", "Healing is checked by X-ray at week 6."),
    "software": ("The free plan stores 5 GB.", "Each extra 1 TB costs USD 4 a month."),
    "trek": ("The trek takes 12 days.", "Two rest days fall at 3,440 m and 4,410 m."),
}


def item(niche):
    a, b = NICHES[niche]
    return {"rule_text": RULE, "claim": "PASS", "quote": a, "text": f"First sentence: {a} Next: {b}"}


def agree(niche):
    a, b = NICHES[niche]
    return {"verdict": "agree", "reason": "both parts are in the text", "parts": [
        ["First sentence exact and definitive, no modality", "yes", a], ["then expansion of evidence", "yes", b]]}


@pytest.mark.parametrize("niche", NICHES)
def test_the_proof_is_the_whole_text_and_not_only_the_quote(niche):
    assert R.verdict_problem(item(niche), agree(niche)) is None


@pytest.mark.parametrize("niche", NICHES)
def test_an_agree_shows_every_part(niche):
    v = agree(niche)
    v["parts"][1][2] = "words that are nowhere in that text"
    assert "not in the text" in R.verdict_problem(item(niche), v)
    v = agree(niche)
    v["parts"][1] = ["then expansion of evidence", "no", ""]
    assert "agree" in R.verdict_problem(item(niche), v)
    v = agree(niche)
    v["parts"] = v["parts"][1:]
    assert "whole rule" in R.verdict_problem(item(niche), v)
    v["parts"] = []
    assert "parts" in R.verdict_problem(item(niche), v)


@pytest.mark.parametrize("niche", NICHES)
def test_a_disagree_names_the_missing_part_in_the_rules_own_words(niche):
    v = {"verdict": "disagree", "reason": "I would write it in another way", "parts": [["the tone should be warmer", "no", ""]]}
    assert "rule's own words" in R.verdict_problem(item(niche), v)
    v["parts"] = [["then expansion of evidence", "yes", NICHES[niche][1]]]
    assert "no part" in R.verdict_problem(item(niche), v)
    v["parts"] = [["then expansion of evidence", "no", ""]]
    assert R.verdict_problem(item(niche), v) is None


def test_quote_not_in_the_text_is_enough_to_disagree_and_the_script_checks_it():
    it = item("trek")
    v = {"verdict": "disagree", "reason": "the quote is not there", "fault": "quote", "parts": []}
    assert "quote is in the text" in R.verdict_problem(it, v)
    it["quote"] = "The trek takes 99 days."
    assert R.verdict_problem(it, v) is None
    assert "not in the text" in R.verdict_problem(it, agree("trek"))                    # and nobody agrees with it


def test_a_part_that_does_not_apply_gives_its_reason():
    it = {**item("clinic"), "rule_text": RULE + " A list keeps context words."}
    v = agree("clinic")
    v["parts"].append(["A list keeps context words", "n/a", ""])
    assert "n/a" in R.verdict_problem(it, v)
    v["parts"][2][2] = "the section has no list"
    assert R.verdict_problem(it, v) is None
    v["parts"] = [["First sentence exact and definitive, no modality", "n/a", "does not apply here"], ["then expansion of evidence", "n/a", "does not apply here"],
                  v["parts"][2]]
    assert "every part" in R.verdict_problem(it, v)                                      # n/a everywhere is not an agree


def test_pairings_and_kept_findings_need_only_the_reason():
    assert R.verdict_problem({"claim": "pairing by meaning", "rule_text": "x", "text": "y"}, {"verdict": "agree", "reason": "a child of it"}) is None
    assert R.verdict_problem({"claim": "kept: a name", "rule_text": "x", "text": "y"}, {"verdict": "disagree", "reason": "an excuse"}) is None


def test_bad_shapes_are_named_not_crashed():
    for p in (None, 5, "x", [None], [["a"]], [["a", "b", "c", "d"]], [[1, 2, 3]], {}):
        assert R.verdict_problem(item("trek"), {"verdict": "agree", "reason": "r" * 12, "parts": p})


def test_the_role_text_says_what_the_job_is_and_is_not():
    t = R.role("brief")
    for s in ("evidence judge", "not a reviewer", "pointer", "whole text", "plan", "parts", "doubt"):
        assert s in t.lower(), s
    assert "half of a two-part rule" not in J.INSTRUCTIONS and "evidence judge" in J.INSTRUCTIONS.lower()
    assert "published article" in R.role("article").lower() and R.role("article") != t


def test_the_gold_agrees_with_the_method():
    """Every gold PASS item can be answered by the method: its quote is in its text, so 'agree' has proof to show."""
    for x in json.load(open(J.GOLD, encoding="utf-8"))["items"]:
        if x["claim"].startswith("PASS"):
            assert J._flat(x["quote"]).rstrip(".") in J._flat(x["text"]) or x["answer"] == "disagree", x["id"]


def test_pack_prompt_and_merge(tmp_path):
    k = {"fingerprint": "f", "item_ids": ["i1"], "parts": [{"part": 1, "item_ids": ["i1"], "gold_ids": []}], "proof": {"i1": item("software")}}
    (tmp_path / "judges-key.json").write_text(json.dumps(k), encoding="utf-8")

    def merged(v):
        f = tmp_path / "judge-1.json"
        f.write_text(json.dumps({"judge": "a", "part": 1, "verdicts": {"i1": v}}), encoding="utf-8")
        return J.merge(k, [str(f)])
    assert merged(agree("software"))["problems"] == []
    bad = merged({"verdict": "agree", "reason": "looks fine to me"})["problems"]
    assert any("i1" in x and "same judge" in x for x in bad)
    assert not any("new agent" in x for x in bad)                                         # a correction is not a new judge
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    r = subprocess.run([sys.executable, os.path.join(S, "judges.py"), "prompt", str(tmp_path / "judges-packet-1.json")],
                       capture_output=True, text=True, encoding="utf-8", env=env)
    assert r.returncode == 0 and "judges-packet-1.json" in r.stdout and "judge-1.json" in r.stdout and "only" in r.stdout.lower()


def test_pack_puts_the_proof_in_the_key(tmp_path):
    import test_koray as TK
    b = TK.brief()
    b["rule_review"] = {"PASS": {"L43-02": {"where": "row 2", "quote": "state the duration, 14 days, in one sentence"}}}
    b["page"]["role"] = "root"
    f = tmp_path / "brief.json"
    f.write_text(json.dumps(b), encoding="utf-8")
    r = subprocess.run([sys.executable, os.path.join(S, "judges.py"), "pack", str(f)], capture_output=True, text=True, encoding="utf-8",
                       env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    assert r.returncode == 0, r.stderr
    k = json.load(open(tmp_path / "judges-key.json", encoding="utf-8"))
    ids = {i for p in k["parts"] for i in p["item_ids"] + p["gold_ids"]}
    assert ids == set(k["proof"]) and all("answer" not in x for x in k["proof"].values())
