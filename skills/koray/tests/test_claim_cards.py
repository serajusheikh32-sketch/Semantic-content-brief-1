"""Claim cards (2026-11-30): nothing is written from memory. Every claim sentence stands on words the script cut from a page the
tool fetched. The first case is the real one: a true number ("3-4 days", about the way down) was moved to another claim."""
import hashlib
import json
import os
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
S = os.path.join(os.path.dirname(HERE), "scripts")
sys.path.insert(0, S)
import claim_cards as CC  # noqa: E402

TREK = "The ascent takes 7-8 days, while the return is faster at 3-4 days. Plan an extra day of acclimatization for every additional 1,000 m of sleeping altitude gain."
CLINIC = "The board advises patients to wait 8 to 12 weeks before the crown is fitted. Smokers may need longer healing."
SOFT = "Each stored copy is kept for 90 days on the basic plan. The restore of one folder takes a few minutes."
FILL = " <p>The page goes on with other parts of the same subject for its readers.</p>" * 12


def project(tmp_path, pages):
    """A project as ingest_page leaves it: html, text, sources.json and the protected evidence record."""
    html, text, kor = tmp_path / "research-data" / "html", tmp_path / "research-data" / "text", tmp_path / ".koray"
    for d in (html, text, kor):
        d.mkdir(parents=True)
    rec = []
    for name, body in pages.items():
        (html / f"{name}.html").write_text(f"<html><body><h1>{name}</h1><p>{body}</p>{FILL}</body></html>", encoding="utf-8")
        (text / f"{name}.txt").write_text(f"[H1] {name}\n{body}\n" + FILL, encoding="utf-8")
        h = hashlib.sha256((html / f"{name}.html").read_bytes()).hexdigest()
        rec.append({"id": f"E-{len(rec)+1:04d}", "tool": "ingest_page", "files_out": [{"file": str(html / f"{name}.html"), "sha256": h}]})
    (html / "sources.json").write_text(json.dumps({n: f"https://{n}.org/a" for n in pages}), encoding="utf-8")
    (kor / "evidence.json").write_text(json.dumps({"records": rec}), encoding="utf-8")
    return str(tmp_path)


def cut(base, name, start, end, about, kind="official"):
    return CC.cut(base, f"research-data/text/{name}.txt", start, end, about, kind, "2026-11-30")


def check(base, cards, records, sentences=None):
    return CC.problems(sentences or [r["sentence"] for r in records], records, cards, base)


# ---- the real failure
def test_a_true_number_moved_to_another_claim_is_stopped(tmp_path):
    base = project(tmp_path, {"trek": TREK})
    c = cut(base, "trek", "The ascent takes", "at 3-4 days.", "return faster")
    s = "Doctors ask for a rest day every 3-4 days."
    assert any("about" in p for p in check(base, [c], [{"sentence": s, "cards": ["C01"]}]))
    good = "The return is faster and takes 3-4 days."
    assert check(base, [c], [{"sentence": good, "cards": ["C01"]}]) == []


def test_the_right_card_forces_the_right_number(tmp_path):
    base = project(tmp_path, {"trek": TREK})
    c = cut(base, "trek", "Plan an extra day", "altitude gain.", "extra day acclimatization")
    bad = "Plan an extra day of acclimatization every 3-4 days."
    assert any("not in its cards" in p for p in check(base, [c], [{"sentence": bad, "cards": ["C01"]}]))
    ok = "Plan an extra day of acclimatization for every 1,000 m of sleeping altitude."
    assert check(base, [c], [{"sentence": ok, "cards": ["C01"]}]) == []


# ---- any niche
@pytest.mark.parametrize("name,body,start,end,about,right,wrong", [
    ("clinic", CLINIC, "The board advises", "is fitted.", "wait crown", "Patients wait 8 to 12 weeks before the crown.", "Patients wait 3 weeks before the crown."),
    ("soft", SOFT, "Each stored copy", "basic plan.", "stored copy", "Each stored copy stays for 90 days on the basic plan.", "Each stored copy stays for 30 days on the basic plan."),
])
def test_any_topic(tmp_path, name, body, start, end, about, right, wrong):
    base = project(tmp_path, {name: body})
    c = cut(base, name, start, end, about)
    assert check(base, [c], [{"sentence": right, "cards": ["C01"]}]) == []
    assert check(base, [c], [{"sentence": wrong, "cards": ["C01"]}]) != []


# ---- default deny
def test_a_sentence_without_a_record_is_refused(tmp_path):
    base = project(tmp_path, {"soft": SOFT})
    assert any("no card" in p for p in check(base, [], [], ["The plan is yearly."]))
    assert check(base, [], [{"sentence": "Read the steps below.", "no_claim": True}]) == []


@pytest.mark.parametrize("s", ["The copy stays for 90 days.", "You must renew it.", "It is the safest plan.", "Doctors recommend it.",
                               "This causes infection.", "Every user needs a key.", "It never fails.", "Foreigners need a permit."])
def test_a_claim_cannot_hide_as_no_claim(tmp_path, s):
    base = project(tmp_path, {"soft": SOFT})
    assert any("is a claim" in p for p in check(base, [], [{"sentence": s, "no_claim": True}]))


def test_verify_is_never_written(tmp_path):
    base = project(tmp_path, {"soft": SOFT})
    c = cut(base, "soft", "Each stored copy", "basic plan.", "stored copy")
    assert any("VERIFY" in p for p in check(base, [c], [{"sentence": "Each stored copy stays 90 days (VERIFY).", "cards": ["C01"]}]))


# ---- every kind of source
@pytest.mark.parametrize("kind", ["competitor", "engine"])
def test_a_competitor_or_an_ai_answer_alone_is_not_evidence(tmp_path, kind):
    base = project(tmp_path, {"soft": SOFT, "doc": SOFT})
    a = cut(base, "soft", "Each stored copy", "basic plan.", "stored copy", kind)
    s = "Each stored copy stays for 90 days on the basic plan."
    assert any("evidence" in p for p in check(base, [a], [{"sentence": s, "cards": ["C01"]}]))
    b = {**cut(base, "doc", "Each stored copy", "basic plan.", "stored copy"), "id": "C02"}
    assert check(base, [a, b], [{"sentence": s, "cards": ["C01", "C02"]}]) == []


def test_an_unknown_kind_is_refused(tmp_path):
    base = project(tmp_path, {"soft": SOFT})
    with pytest.raises(ValueError):
        cut(base, "soft", "Each stored copy", "basic plan.", "stored copy", "memory")


# ---- nothing is typed, nothing is made up
def test_words_that_are_not_on_the_page_cannot_be_cut(tmp_path):
    base = project(tmp_path, {"soft": SOFT})
    with pytest.raises(ValueError):
        cut(base, "soft", "Each stored copy is kept for 30", "basic plan.", "stored copy")


def test_about_comes_from_the_page(tmp_path):
    base = project(tmp_path, {"trek": TREK})
    with pytest.raises(ValueError):
        cut(base, "trek", "The ascent takes", "at 3-4 days.", "medicine dosage")


def test_a_page_the_tool_did_not_fetch_is_refused(tmp_path):
    base = project(tmp_path, {"soft": SOFT})
    c = cut(base, "soft", "Each stored copy", "basic plan.", "stored copy")
    h = os.path.join(base, "research-data", "html", "soft.html")
    open(h, "a", encoding="utf-8").write("<p>added by hand</p>")
    s = "Each stored copy stays for 90 days on the basic plan."
    assert any("fetched" in p for p in check(base, [c], [{"sentence": s, "cards": ["C01"]}]))


def test_a_text_file_changed_by_hand_is_refused(tmp_path):
    base = project(tmp_path, {"soft": SOFT})
    t = os.path.join(base, "research-data", "text", "soft.txt")
    body = open(t, encoding="utf-8").read().replace("90 days", "30 days")
    open(t, "w", encoding="utf-8").write(body)
    with pytest.raises(ValueError):
        cut(base, "soft", "Each stored copy", "basic plan.", "stored copy")


def test_a_card_changed_by_hand_is_refused(tmp_path):
    base = project(tmp_path, {"soft": SOFT})
    c = {**cut(base, "soft", "Each stored copy", "basic plan.", "stored copy"), "quote": "Each stored copy is kept for 30 days on the basic plan."}
    assert any("not on its page" in p for p in check(base, [c], [{"sentence": "Each stored copy stays for 30 days on the plan.", "cards": ["C01"]}]))


def test_a_sum_is_shown(tmp_path):
    base = project(tmp_path, {"road": "The first drive is 360 km, the second drive is 340 km and the last drive is 280 km long."})
    c = cut(base, "road", "The first drive", "km long.", "drive long")
    s = "The whole drive is 980 km long."
    assert check(base, [c], [{"sentence": s, "cards": ["C01"]}]) != []
    assert check(base, [c], [{"sentence": s, "cards": ["C01"], "derived": ["360 + 340 + 280 = 980"]}]) == []
    assert check(base, [c], [{"sentence": s, "cards": ["C01"], "derived": ["300 + 680 = 980"]}]) != []


def test_own_words_need_a_saved_file_with_who_and_when(tmp_path):
    base = project(tmp_path, {"soft": SOFT})
    d = tmp_path / "own-data"
    d.mkdir()
    (d / "owner.txt").write_text("Owner, chat, 2026-11-30\nWe answer every ticket within two hours on weekdays.", encoding="utf-8")
    c = CC.cut(base, "own-data/owner.txt", "We answer every", "on weekdays.", "ticket answer", "own", "2026-11-30")
    assert check(base, [c], [{"sentence": "We answer every ticket within two hours on weekdays.", "cards": ["C01"]}]) == []
    with pytest.raises(ValueError):
        CC.cut(base, "research-data/text/soft.txt", "Each stored copy", "basic plan.", "stored copy", "own", "2026-11-30")


# ---- the blind reader and its exam
def blind(tmp_path):
    base = project(tmp_path, {"clinic": CLINIC, "soft": SOFT, "trek": TREK})
    cards = [cut(base, "clinic", "The board advises", "is fitted.", "wait crown"),
             {**cut(base, "soft", "Each stored copy", "basic plan.", "stored copy"), "id": "C02"},
             {**cut(base, "trek", "The ascent takes", "at 3-4 days.", "return faster"), "id": "C03"}]
    recs = [{"sentence": "Patients wait 8 to 12 weeks before the crown.", "cards": ["C01"]},
            {"sentence": "Each stored copy stays for 90 days.", "cards": ["C02"]}, {"sentence": "The return is faster at 3-4 days.", "cards": ["C03"]}]
    return base, cards, recs


def test_the_blind_packet_hides_the_draft_and_plants_lies(tmp_path):
    base, cards, recs = blind(tmp_path)
    packet, key = CC.pack(recs, cards, base)
    assert len(key["lies"]) == CC.LIES and len(packet["items"]) == len(recs) + CC.LIES
    assert not any(k in packet["items"][0] for k in ("lie", "cards", "about"))
    for x in packet["items"]:
        assert len(x["page"].split()) > 15
    true = {r["sentence"] for r in recs}
    assert all(x["sentence"] not in true for x in packet["items"] if x["id"] in key["lies"])


def test_a_reader_that_misses_one_lie_does_not_count(tmp_path):
    base, cards, recs = blind(tmp_path)
    packet, key = CC.pack(recs, cards, base)
    v = {x["id"]: {"verdict": "no" if x["id"] in key["lies"] else "full", "line": "copied from the page"} for x in packet["items"]}
    assert CC.merge(key, v, recs, cards, base)["problems"] == []
    miss = dict(v)
    miss[key["lies"][0]] = {"verdict": "full", "line": "x"}
    assert any("missed" in p for p in CC.merge(key, miss, recs, cards, base)["problems"])


def test_half_true_is_a_failure(tmp_path):
    base, cards, recs = blind(tmp_path)
    packet, key = CC.pack(recs, cards, base)
    v = {x["id"]: {"verdict": "no" if x["id"] in key["lies"] else "partly", "line": "half"} for x in packet["items"]}
    assert any("partly" in p for p in CC.merge(key, v, recs, cards, base)["problems"])


def test_a_result_for_another_text_does_not_count(tmp_path):
    base, cards, recs = blind(tmp_path)
    packet, key = CC.pack(recs, cards, base)
    v = {x["id"]: {"verdict": "no" if x["id"] in key["lies"] else "full", "line": "copied"} for x in packet["items"]}
    recs[0]["sentence"] = "Patients wait 8 weeks before the crown."
    assert any("another version" in p for p in CC.merge(key, v, recs, cards, base)["problems"])


# ---- the user's lock
def test_the_script_picks_the_sentences_the_user_checks(tmp_path):
    base, cards, recs = blind(tmp_path)
    a, b = CC.spot(recs, cards), CC.spot(list(recs), cards)
    assert a == b and 0 < len(a) <= CC.SPOT
    for x in a:
        assert x["sentence"] and x["quotes"][0]["quote"] and x["quotes"][0]["where"] and x["quotes"][0]["read"]


# ---- a reviewer's "no source" is closed only with a card
def test_a_no_source_finding_needs_a_card():
    f = {"id": "F14", "problem": "The claim has no dated source and no URL.", "resolution": "fixed: the wording is better now"}
    assert "F14" in CC.finding_problems([f])[0]
    assert CC.finding_problems([{**f, "resolution": "fixed with card C14"}]) == []
    assert CC.finding_problems([{"id": "F2", "problem": "The heading is too long.", "resolution": "shortened"}]) == []


# ---- gates
def test_k251_in_the_brief():
    import test_koray as TK
    import validate_brief as VB
    b = TK.brief()
    b["rows"][1]["steps"].append("Decisive sentence: Each stored copy is kept for 90 days.")
    res = {r["id"]: r for r in VB.run_checks(b, {}, [], None, TK.aio_ledger(), None, True)}
    assert res["K251"]["status"] == "FAIL" and "90 days" in res["K251"]["detail"]


def test_cli_round(tmp_path):
    base = project(tmp_path, {"soft": SOFT})
    run = lambda *a: subprocess.run([sys.executable, os.path.join(S, "claim_cards.py"), *a], capture_output=True, text=True,  # noqa: E731
                                    encoding="utf-8", cwd=base, env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    r = run("cut", "cards.json", "research-data/text/soft.txt", "Each stored copy", "basic plan.", "stored copy", "official", "2026-11-30")
    assert r.returncode == 0 and "C01" in r.stdout, r.stdout + r.stderr
    d = tmp_path / "draft.md"
    d.write_text("# Backup\n\nEach stored copy stays for 90 days on the basic plan.\n", encoding="utf-8")
    assert run("check", "draft.md", "cards.json", "map.json").returncode == 1
    r = run("skeleton", "draft.md")
    m = json.loads(r.stdout)
    m[0]["cards"] = ["C01"]
    (tmp_path / "map.json").write_text(json.dumps(m), encoding="utf-8")
    r = run("check", "draft.md", "cards.json", "map.json")
    assert r.returncode == 0, r.stdout + r.stderr


# ---- my own attempts to get past it
@pytest.mark.parametrize("about", ["days", "return", "takes days", "3-4 days"])
def test_a_loose_about_cannot_carry_the_number_elsewhere(tmp_path, about):
    base = project(tmp_path, {"trek": TREK})
    with pytest.raises(ValueError):
        cut(base, "trek", "The ascent takes", "at 3-4 days.", about)


def test_the_writer_gate_needs_the_blind_reading(tmp_path):
    w = os.path.join(os.path.expanduser("~"), "ClaudeProjects", "writer-skill", "semantic-content-writer", "scripts")
    if not os.path.isdir(w):
        pytest.skip("writer skill not on this computer")
    sys.path.insert(0, w)
    import article_check as AC
    base, cards, recs = blind(tmp_path)
    for n, v in (("cards.json", cards), ("map.json", recs)):
        (tmp_path / n).write_text(json.dumps(v), encoding="utf-8")
    d = tmp_path / "d.md"
    d.write_text("# T" + chr(10) * 2 + " ".join(r["sentence"] for r in recs) + chr(10), encoding="utf-8")
    A = {"claim_cards": "cards.json", "claims_map": "map.json"}
    P = lambda x: os.path.join(base, x) if x else x  # noqa: E731
    assert "blind" in AC.card_gate(A, {"rows": []}, P, S, str(d))[-1]
    packet, key = CC.pack(recs, cards, base)
    v = {x["id"]: {"verdict": "no" if x["id"] in key["lies"] else "full", "line": "copied"} for x in packet["items"]}
    (tmp_path / "b.json").write_text(json.dumps(CC.merge(key, v, recs, cards, base)), encoding="utf-8")
    A["blind"] = "b.json"
    assert AC.card_gate(A, {"rows": []}, P, S, str(d)) == []
    v[key["lies"][0]]["verdict"] = "full"
    (tmp_path / "b.json").write_text(json.dumps(CC.merge(key, v, recs, cards, base)), encoding="utf-8")
    assert "lies found 4 of 5" in AC.card_gate(A, {"rows": []}, P, S, str(d))[-1]
