"""Fixes of 2026-12-03 (First Himalayan heli article): ISSUE-69/91, 78, 85, 91 stale quotes. No network, no key."""
import json
import os
import subprocess
import sys

S = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts")
sys.path.insert(0, S)
import claim_cards as CC  # noqa: E402
import draft_check as DC  # noqa: E402


def test_a_name_ending_in_est_is_not_a_superlative():
    assert not CC.is_claim("Besides the heli tour, you can see Everest on foot.")
    assert not CC.is_claim("The tour starts in Budapest with a walk.")
    assert CC.is_claim("Kala Patthar gives the clearest view.")
    assert CC.is_claim("Highest landings come first on this route.")


def test_fixcheck_reads_the_findings_list_inside_reviews_json():
    reviews = {"findings": [{"quote": "Flights leave only in safe weather", "result": "fail"}],
               "KR1": {"result": "partial", "evidence": "the morning gives the best weather"}}
    q = DC.finding_quotes(reviews)
    assert "Flights leave only in safe weather" in q
    assert "the morning gives the best weather" in q


def _draft(tmp_path, text):
    p = tmp_path / "d.md"
    p.write_text(text, encoding="utf-8")
    return str(p)


def test_a_stale_review_quote_keeps_the_score_and_blocks_the_gate():
    text = "The tour takes one morning from Kathmandu and back."
    reviews = {"KR1": {"result": "pass", "evidence": "the tour takes two mornings from Kathmandu"}}
    rows, _by = DC.score({}, reviews, DC.norm(text))
    row = [r for r in rows if r[0] == "KR1"][0]
    assert row[2] == "pass" and row[4].startswith("STALE QUOTE")
    rows, _by = DC.score({}, {"KR1": {"result": "pass", "evidence": "two words"}}, DC.norm(text))
    assert [r for r in rows if r[0] == "KR1"][0][2] == "fail"


def test_d01_accepts_a_number_from_a_claim_card(tmp_path):
    d = _draft(tmp_path, "# T\n\nCall us on +977 9849278890 to book the tour.\n")
    facts = tmp_path / "f.json"
    facts.write_text("{}", encoding="utf-8")
    cards = tmp_path / "c.json"
    run = lambda *a: subprocess.run([sys.executable, os.path.join(S, "draft_check.py"), "check", d, "--facts", str(facts), *a],  # noqa: E731
                                    capture_output=True, text=True, encoding="utf-8", env={**os.environ, "PYTHONUTF8": "1"}).stdout
    assert "[FAIL] D01" in run()
    cards.write_text(json.dumps([{"id": "C1", "quote": "WhatsApp +977 9849278890", "kind": "own"}]), encoding="utf-8")
    assert "[PASS] D01" in run("--cards", str(cards))
    cards.write_text(json.dumps([{"id": "C1", "quote": "WhatsApp +977 9849278890", "kind": "competitor"}]), encoding="utf-8")
    assert "[FAIL] D01" in run("--cards", str(cards))
