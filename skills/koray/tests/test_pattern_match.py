"""ISSUE-130 / ISSUE-135 (plan #105, 2026-12-07): K110 matched terms as substrings ("frost" in "frostbite"), and K133 never
compared a °C value with the °F written next to it. Written before the fix."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "scripts"))
sys.path.insert(0, HERE)
import test_koray as TK  # noqa: E402
import validate_brief as VB  # noqa: E402


def check(b, led, kid):
    return {r["id"]: r for r in VB.run_checks(b, {}, [], None, led, None)}[kid]


def k110(term, step):
    led = TK.aio_ledger()
    led["sources"].append({"name": "SERP Analysis: N-grams", "kind": "ngram", "items": [{"item": term, "placed_in": "2"}]})
    b = TK.brief()
    b["rows"][1]["steps"] = ["Passage: state the duration, 14 days, in one sentence", "Answer plan: " + step]
    return check(b, led, "K110")


def test_k110_whole_word_not_substring():
    for term, step in (("frost", "say how frostbite starts on the toes"), ("lights", "compare the Lukla flights in January"),
                       ("hape", "say what shape the day takes")):
        assert k110(term, step)["status"] == "FAIL", term
    assert k110("frost", "say where frost forms on the tent")["status"] == "PASS"


def test_k110_plural_still_passes():
    assert k110("buffer day", "plan two buffer days for Lukla weather")["status"] == "PASS"
    assert k110("lodge", "name the lodges that stay open")["status"] == "PASS"


def k133(text):
    b = TK.brief()
    b["rows"][2]["steps"] = ["Answer plan: nights at Gorak Shep average " + text]
    return check(b, TK.aio_ledger(), "K133")


def test_temp_f_matches_rounded_c():
    r = k133("-19°C (-3°F)")
    assert r["status"] == "FAIL" and "-19°C is -2°F" in r["detail"], r
    assert k133("-19°C (-2°F)")["status"] == "PASS"
    assert k133("-10°C to -20°C (14°F to -4°F)")["status"] == "PASS"
    assert k133("-10°C to -20°C (14°F to -5°F)")["status"] == "FAIL"
    assert k133("5°C (41°F) by day")["status"] == "PASS"


def test_temp_check_reads_verified_facts():
    b = TK.brief()
    b["facts"].append({"entity": "Gorak Shep", "attribute": "January night", "value": "-21°C (-5°F)", "status": "verified",
                       "source": "x", "last_checked": "2026-12-01", "publish": "state"})
    r = check(b, TK.aio_ledger(), "K133")
    assert r["status"] == "FAIL" and "-21°C is -6°F" in r["detail"], r


def test_k110_variant_or_bracket_term_passes():
    """ISSUE-132: a KD term written with a variant or a bracket passes when one written form is in the row."""
    for term, step in (("Acute Mountain Sickness (AMS)", "explain acute mountain sickness in plain words"),
                       ("Gorekshep (Gorak Shep)", "name the lodges at Gorak Shep"),
                       ("Kala Patthar / Kalapatthar", "time the climb of Kala Patthar")):
        assert k110(term, step)["status"] == "PASS", term


def test_k110_lowercase_bracket_is_not_a_variant():
    """ISSUE-132: a lowercase bracket is a qualifier, not another name: 'day' alone does not place 'temperature range (day / night)'."""
    assert k110("temperature range (day / night)", "say how warm the day gets")["status"] == "FAIL"
