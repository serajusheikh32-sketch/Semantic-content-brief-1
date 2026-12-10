"""BUG-8f8c7e and BUG-f2d4da, found on a real brief on 2026-12-01. No network, no key."""
import json
import os
import sys

import pytest

S = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts")
sys.path.insert(0, S)
import ledger as LG  # noqa: E402
import serp_fetch as SF  # noqa: E402

AIO = ("QUERY: dental visit cost\nAIO:\n"
       "S1: A dental visit costs $80 to $200. Ask the clinic first.\nCITED: https://a.com/cost https://b.com/fees\n"
       "S2: Cleaning: Takes about 45 minutes.\nCOMPETITORS:\nhttps://a.com/cost\nhttps://c.com/x\n")


def write(tmp_path, text):
    p = tmp_path / "x-aio.txt"
    p.write_text(text, encoding="utf-8")
    return str(p)


def test_aio_file_gives_only_its_sentences(tmp_path):
    assert LG.sentences_of(write(tmp_path, AIO)) == [
        "A dental visit costs $80 to $200.", "Ask the clinic first.", "Cleaning: Takes about 45 minutes."]


def test_aio_file_items_match_what_aio_audit_calls_a_sentence(tmp_path):
    import aio_audit as AA
    p = write(tmp_path, AIO)
    audit = AA.split_sentences(AA.read_input(p)["aio_text"])
    assert [LG.sent_key(x) for x in LG.sentences_of(p)] == [LG.sent_key(x) for x in audit]


def test_older_aio_form_without_s_blocks(tmp_path):
    p = write(tmp_path, "AIO:\nOne fact here. Two facts here.\nCITED:\nhttps://a.com/x\n")
    assert LG.sentences_of(p) == ["One fact here.", "Two facts here."]


def test_plain_text_is_read_as_before(tmp_path):
    p = write(tmp_path, "- First point here.\nSecond point here. Third point.\n")
    assert LG.sentences_of(p) == ["First point here.", "Second point here.", "Third point."]


def serp(results_for=""):
    info = {"query_displayed": "dental visit"}
    if results_for:
        info["results_for"] = results_for
    return {"search_information": info, "organic_results": [{"link": "https://a.com/x"}]}


def requests_of(monkeypatch, tmp_path, *args):
    """The parameters of every SerpApi request one run of the script makes; only the network call is replaced."""
    sent = []
    monkeypatch.setenv("SERPAPI_KEY", "test")
    monkeypatch.setattr(SF, "_serpapi_get", lambda params, key: sent.append(params) or (serp() if params["engine"] == "google" else {}))
    monkeypatch.setattr(SF.urllib.request, "urlopen", lambda *a, **k: (_ for _ in ()).throw(OSError("no network in tests")))
    assert SF.main(["serp_fetch.py", "dental visit", *args, "--out", str(tmp_path)]) == 0
    return sent


def test_us_search_is_pinned_to_the_country(monkeypatch, tmp_path):
    sent = requests_of(monkeypatch, tmp_path, "--device", "mobile")
    assert sent[0]["location"] == "United States"


def test_location_option_wins(monkeypatch, tmp_path):
    assert requests_of(monkeypatch, tmp_path, "--location", "Canada", "--gl", "ca")[0]["location"] == "Canada"


def test_another_country_without_location_sends_none(monkeypatch, tmp_path):
    assert "location" not in requests_of(monkeypatch, tmp_path, "--gl", "it")[0]


def test_location_is_kept_in_the_saved_fetch(monkeypatch, tmp_path):
    requests_of(monkeypatch, tmp_path)
    saved = json.load(open(next(tmp_path.glob("*-fetch.json")), encoding="utf-8"))
    assert saved["location"] == "United States"


@pytest.mark.parametrize("where,warned", [("East Austin, Austin", True), ("", False)])
def test_localised_result_is_warned_about(tmp_path, capsys, where, warned):
    p = tmp_path / "save.json"
    p.write_text(json.dumps({"serp": serp(where), "ai_overview": {}}), encoding="utf-8")
    assert SF.main(["serp_fetch.py", "dental visit", "--json", str(p), "--out", str(tmp_path / "o")]) == 0
    out = capsys.readouterr().out
    assert ("WARNING: Google localised this result" in out) is warned
    if warned:
        assert where in out
        saved = json.load(open(next((tmp_path / "o").glob("*-fetch.json")), encoding="utf-8"))
        assert any(where in w for w in saved["warnings"])


def test_rebuild_of_a_fetch_made_without_a_location_does_not_claim_one(tmp_path):
    p = tmp_path / "save.json"
    p.write_text(json.dumps({"serp": serp(), "ai_overview": {}}), encoding="utf-8")
    SF.main(["serp_fetch.py", "dental visit", "--json", str(p), "--out", str(tmp_path / "o")])
    assert json.load(open(next((tmp_path / "o").glob("*-fetch.json")), encoding="utf-8"))["location"] == ""
