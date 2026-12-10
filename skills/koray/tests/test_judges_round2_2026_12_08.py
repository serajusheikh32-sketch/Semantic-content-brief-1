"""Plan #156 (2026-12-08, EBC January judges round 2): ISSUE-147 K242 skipped owner facts without the first_party flag,
ISSUE-148 judge_role._rule_core counted 'Google ...' source sentences as rule words. Written before the fix."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "scripts"))
import judge_role as R  # noqa: E402
import process_checks as P  # noqa: E402


def test_k242_checks_owner_facts_without_flag():
    data = {"facts": [{"entity": "Our team", "attribute": "summit success rate", "value": "10 of 10",
                       "source": "own data (owner's answer)"}]}
    ok, msg = P.claim_method_problems(data)
    assert not ok and "denominator" in msg


def test_rule_core_drops_google_source_sentence():
    rule = "Answer every fan-out query on the page. Google's query augmentation treats synonyms as one query."
    core = R._rule_core(rule)
    assert "fan-out" in core and "augmentation" not in core
