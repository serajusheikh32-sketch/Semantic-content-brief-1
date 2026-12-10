"""Judge disagreements and loops (2026-12-07, plan #78): ISSUE-66 (packet hides fields K145 reads), ISSUE-95 Koray part
(one refused verdict threw out the whole judge; rationale counted as rule words), ISSUE-121 (a failed half could be
re-run forever on the same faulty gold item), and the brief's heading list for order rules."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "scripts"))
import judge_role as R  # noqa: E402
import judges as J  # noqa: E402

RULE = "First sentence exact and definitive, no modality (may/might); then expansion of evidence."
GOLD = {x["id"]: x for x in json.load(open(J.GOLD, encoding="utf-8"))["items"]}
G1 = sorted(GOLD)[0]


def item(n):
    return {"rule_text": RULE, "claim": "PASS", "quote": f"The trek takes {n} days.",
            "text": f"First sentence: The trek takes {n} days. Next: Two rest days fall at 3,440 m."}


def agree(n):
    return {"verdict": "agree", "reason": "both parts are in the text", "parts": [
        ["First sentence exact and definitive, no modality", "yes", f"The trek takes {n} days."],
        ["then expansion of evidence", "yes", "Two rest days fall at 3,440 m."]]}


def gold_answer(right):
    a = GOLD[G1]["answer"]
    return {"verdict": a if right else ("disagree" if a == "agree" else "agree"), "reason": "read the text and the rule",
            "fault": "quote"}


def write(tmp_path, name, part, verdicts):
    f = tmp_path / f"{name}.json"
    f.write_text(json.dumps({"judge": name, "part": part, "verdicts": verdicts}), encoding="utf-8")
    return str(f)


def test_judges_row_text_shows_every_field_k145_reads():
    data = {"rows": [{"level": "H2", "vector": "Cost", "steps": ["Answer plan: the price"],
                      "visual": {"spec": "a table of the three seasons with prices"}, "writer": "keep the order"}]}
    t = J.row_text(data, "row 1")
    assert "a table of the three seasons with prices" in t and "keep the order" in t and "Answer plan: the price" in t


def test_judge_role_rule_core_drops_rationale():
    core = R._rule_core("Put the answer first because Google's layout-aware model reads the top block. Evidence: study X.")
    assert "answer first" in core and "layout" not in core and "study" not in core


def test_judges_merge_few_refused_keeps_judge(tmp_path):
    ids = [f"i{n}" for n in range(20)]
    k = {"fingerprint": "f", "item_ids": ids, "parts": [{"part": 1, "item_ids": ids, "gold_ids": [G1]}],
         "proof": {i: item(n) for n, i in enumerate(ids)}}
    v = {i: agree(n) for n, i in enumerate(ids)}
    v["i3"] = {"verdict": "agree", "reason": "looks fine to me"}        # 1 of 20 refused: 5%
    v[G1] = gold_answer(True)
    res = J.merge(k, [write(tmp_path, "a", 1, v)])
    assert res["problems"] == [] and res["rerun_parts"] == []
    assert "i3" in res["to_user"] and res["results"]["i3"]["status"] == "refused"
    assert res["results"]["i4"]["status"] == "agree"


def test_judges_merge_stops_after_second_gold_miss(tmp_path):
    k = {"fingerprint": "f", "item_ids": ["i1"], "parts": [{"part": 1, "item_ids": ["i1"], "gold_ids": [G1]}],
         "proof": {"i1": item(1)}}
    first = J.merge(k, [write(tmp_path, "a", 1, {"i1": agree(1), G1: gold_answer(False)})])
    assert any("new agent" in x for x in first["problems"])                    # first miss: one more judge
    second = J.merge(k, [write(tmp_path, "b", 1, {"i1": agree(1), G1: gold_answer(False)})], prev=first)
    assert not any("new agent" in x for x in second["problems"])               # second miss: stop
    assert any(G1 in x and "--void-gold" in x for x in second["problems"])
    assert [a["judge"] for a in second["attempts"]["1"]] == ["a", "b"]
    other = J.merge({**k, "fingerprint": "g"}, [write(tmp_path, "b", 1, {"i1": agree(1), G1: gold_answer(False)})], prev=first)
    assert any("new agent" in x for x in other["problems"])                    # another brief version starts fresh


def test_judges_packet_has_heading_outline():
    data = {"page": {"url": "/a/", "ymyl": True},
            "rows": [{"level": "H1", "vector": "Heli Tour", "zone": "MC", "steps": []},
                     {"level": "H2", "vector": "Cost", "zone": "MC", "steps": ["Answer plan: x y z and the cost table"]}],
            "rule_review": {"PASS": {"L25-01": {"where": "row 2", "quote": "x y z"}}}}
    b = J.build(data, None, [])
    for pk in b["packets"]:
        assert "H1: Heli Tour" in pk["outline"] and "H2: Cost" in pk["outline"]
        assert all("H1: Heli Tour" not in t for t in pk["texts"].values() if not t.startswith("H1"))  # sent once, not per text
    assert all("H1: Heli Tour" in b["proof"][i]["text"] for i in b["item_ids"])  # the method check may use its words
