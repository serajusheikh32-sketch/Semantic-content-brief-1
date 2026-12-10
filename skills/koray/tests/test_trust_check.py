"""Trust signals with proof (2026-11-30): Google's helpful content and gen-AI pages; rules U-124, L28-02, U-03, U-119 unchanged.
Samples: clinic, software, trek. Found on a real draft: 'checked by X, who reviewed the safety facts', with no record that X read it."""
import copy
import csv
import json
import os
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
S = os.path.join(os.path.dirname(HERE), "scripts")
sys.path.insert(0, S)
sys.path.insert(0, HERE)
import trust_check as T  # noqa: E402

# niche: author, reviewer, safety sentence, first-hand datum, first-hand sentence
NICHES = {
    "clinic": ("Asha Rai", "Tom Berg Olsen", "A patient with an infection needs a doctor before the implant.",
               "41 of our 45 patients in 2025 kept the implant", "In 2025, 41 of our 45 patients kept the implant."),
    "software": ("Lena Frost", "Omar Haddad", "The yearly plan costs USD 90 and the refund takes 14 days.",
                 "our support desk closed 310 tickets in March", "Our support desk closed 310 tickets in March."),
    "trek": ("Mina Gurung", "Pasang Dorje Lama", "Altitude sickness is dangerous and the permit is required.",
             "our 12 groups slept twice at 3,440 m", "Our 12 groups slept twice at 3,440 m."),
}


def case(niche, tmp):
    au, rv, safe, datum, hand = NICHES[niche]
    draft = (f"<!-- title: Guide of {hand.split()[0]} work -->\n# Guide\n\nWritten by {au}, content writer. Reviewed by {rv}, specialist.\n\n"
             f"## Facts\n\n{safe} {hand}\n\nThis page was drafted with AI help; {au} checked it.\n")
    (tmp / "draft.md").write_text(draft, encoding="utf-8")
    for n, did, words in ((au, "wrote", "I wrote the sections and checked the numbers"), (rv, "read", "I read the whole page and it is right")):
        (tmp / f"{n}.txt").write_text(f"{n}, 2026-11-30: {words}.", encoding="utf-8")
        (tmp / f"{n}.html.txt").write_text(f"About us. {n} works here. " + "Our team has worked in this field for many years and answers questions. " * 8,
                                           encoding="utf-8")
    people = [{"name": n, "photo": "real", "page": {"url": "https://x.com/about", "file": f"{n}.html.txt"},
               "proof": {"date": "2026-11-30", "file": f"{n}.txt", "words": w, "did": d}}
              for n, w, d in ((au, "I wrote the sections and checked the numbers", ["written", "checked"]),
                              (rv, "I read the whole page and it is right", ["reviewed"]))]
    trust = {"people": people, "ai": {"used": True}, "schema": {"none": "no structured data on this page yet"},
             "sheet": {"file": "sheet.csv", "by": rv, "date": "2026-11-30", "confirmed": {"by": "user", "reason": "they sent me the sheet today"}},
             "first_hand": {"2": {"quote": hand}}, "google": {}}
    for q, _t, want, kind in T.GOOGLE:
        trust["google"][q] = {"answer": want, "quote": safe if int(q[1:]) % 3 == 0 else hand if int(q[1:]) % 3 == 1 else f"drafted with AI help; {au} checked it"} \
            if kind == "quote" else {"answer": want, "note": f"the owner's work shows it for point {q}"}
    rows = [{"level": "H1", "vector": "Guide"}, {"level": "H2", "vector": "Facts", "non_commodity": datum}]
    with open(tmp / "sheet.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["kind", "sentence", "verdict", "note"])
        for k, s in T.sensitive(T.draft_sentences(str(tmp / "draft.md"))):
            w.writerow([k, s, "right", ""])
    return trust, {"rows": rows}


def probs(trust, brief, tmp):
    return T.problems(str(tmp / "draft.md"), trust, brief, str(tmp))


def edit(tmp, a, b):
    t = (tmp / "draft.md").read_text(encoding="utf-8")
    assert a in t
    (tmp / "draft.md").write_text(t.replace(a, b), encoding="utf-8")


@pytest.mark.parametrize("niche", NICHES)
def test_a_complete_record_passes(niche, tmp_path):
    assert probs(*case(niche, tmp_path), tmp_path) == []


# ---- who
@pytest.mark.parametrize("niche", NICHES)
def test_reviewed_by_needs_that_persons_own_words(niche, tmp_path):
    t, b = case(niche, tmp_path)
    rv = NICHES[niche][1]
    (tmp_path / f"{rv}.txt").unlink()
    assert any(rv in x and "file" in x for x in probs(t, b, tmp_path))
    (tmp_path / f"{rv}.txt").write_text(f"{rv}: another thing", encoding="utf-8")
    assert any("words" in x for x in probs(t, b, tmp_path))
    t2, b2 = case(niche, tmp_path)
    t2["people"][1]["proof"]["did"] = ["written"]
    assert any(rv in x and "reviewed" in x for x in probs(t2, b2, tmp_path))
    t2["people"] = t2["people"][:1]
    assert any("not in people" in x for x in probs(t2, b2, tmp_path))


@pytest.mark.parametrize("line", ["Edited by Jon Alder Smith.", "Jon Alder Smith, who reviewed the safety facts, agrees.", "Checked by our team.",
                                  "It was drafted with AI help and checked by Jon Alder Smith, who reviewed the facts."])
def test_every_way_of_claiming_a_person_is_found(line, tmp_path):
    t, b = case("trek", tmp_path)
    edit(tmp_path, "## Facts", line + "\n\n## Facts")
    assert any("not in people" in x or "name the person" in x for x in probs(t, b, tmp_path))


def test_a_body_that_reviews_is_not_our_person_when_declared(tmp_path):
    t, b = case("software", tmp_path)
    edit(tmp_path, "## Facts", "The Data Protection Board reviewed the rule.\n\n## Facts")
    assert probs(t, b, tmp_path)
    t["not_people"] = ["Data Protection Board"]
    assert probs(t, b, tmp_path) == []


def test_the_page_needs_an_author_who_exists(tmp_path):
    t, b = case("clinic", tmp_path)
    edit(tmp_path, "Written by Asha Rai, content writer. ", "")
    assert any("byline" in x for x in probs(t, b, tmp_path))
    t, b = case("clinic", tmp_path)
    (tmp_path / "Asha Rai.html.txt").write_text("a page about other people " * 20, encoding="utf-8")
    assert any("Asha Rai" in x and "page" in x for x in probs(t, b, tmp_path))
    t, b = case("clinic", tmp_path)
    t["people"][0]["photo"] = "AI-generated"
    assert any("photo" in x for x in probs(t, b, tmp_path))


# ---- how
def test_ai_use_is_said(tmp_path):
    t, b = case("software", tmp_path)
    edit(tmp_path, "drafted with AI help", "drafted")
    assert any("AI" in x for x in probs(t, b, tmp_path))
    t["ai"] = {"used": True, "not_needed": "a table of plan limits only", "by": "user"}
    assert probs(t, b, tmp_path) == []
    t["ai"] = {}
    assert any("ai.used" in x for x in probs(t, b, tmp_path))


# ---- the reviewer's sheet
@pytest.mark.parametrize("niche", NICHES)
def test_every_sensitive_sentence_was_read_by_the_expert(niche, tmp_path):
    t, b = case(niche, tmp_path)
    edit(tmp_path, "## Facts\n\n", "## Facts\n\nThe fee is USD 777 and insurance is mandatory. ")
    assert any("777" in x and "sheet" in x for x in probs(t, b, tmp_path))


@pytest.mark.parametrize("verdict", ["wrong", "unsure", "", "maybe"])
def test_a_wrong_or_unsure_sentence_is_not_published(verdict, tmp_path):
    t, b = case("trek", tmp_path)
    s = (tmp_path / "sheet.csv").read_text(encoding="utf-8-sig").replace(",right,", f",{verdict},", 1)
    (tmp_path / "sheet.csv").write_text(s, encoding="utf-8-sig")
    assert any("Altitude sickness" in x for x in probs(t, b, tmp_path))


def test_the_sheet_is_the_experts_and_the_user_says_so(tmp_path):
    t, b = case("clinic", tmp_path)
    for ch, word in (({"confirmed": {}}, "user"), ({"by": "Nobody Known"}, "sheet.by"), ({"date": "soon"}, "date"), ({"file": "x.csv"}, "sheet")):
        t2 = copy.deepcopy(t)
        t2["sheet"].update(ch)
        assert any(word in x for x in probs(t2, b, tmp_path)), ch


# ---- what the search result shows
def test_title_alt_and_schema_say_only_what_the_page_says(tmp_path):
    t, b = case("trek", tmp_path)
    edit(tmp_path, "<!-- title: Guide", "<!-- title: 99 Guide")
    assert any("title" in x and "99" in x for x in probs(t, b, tmp_path))
    t, b = case("trek", tmp_path)
    edit(tmp_path, "## Facts", "![Map up to 8,848 m](m.png)\n\n## Facts")
    assert any("alt" in x and "8848" in x for x in probs(t, b, tmp_path))
    t, b = case("trek", tmp_path)
    (tmp_path / "s.json").write_text(json.dumps({"@type": "Article", "author": {"@type": "Person", "name": "Invented Name"}, "offers": {"price": 55}}))
    t["schema"] = {"file": "s.json"}
    p = probs(t, b, tmp_path)
    assert any("Invented Name" in x for x in p) and any("55" in x for x in p)
    t["schema"] = {}
    assert any("schema" in x for x in probs(t, b, tmp_path))


# ---- first-hand
@pytest.mark.parametrize("niche", NICHES)
def test_first_hand_data_of_the_brief_reaches_the_page(niche, tmp_path):
    t, b = case(niche, tmp_path)
    t["first_hand"] = {}
    assert any("row 2" in x for x in probs(t, b, tmp_path))
    t["first_hand"] = {"2": {"quote": "words that are not in the draft"}}
    assert any("not in the draft" in x for x in probs(t, b, tmp_path))
    t["first_hand"] = {"2": {"quote": "This page was drafted with AI help"}}
    assert any("shares" in x for x in probs(t, b, tmp_path))
    t["first_hand"] = {"2": {"left_out": "short"}}
    assert any("reason" in x for x in probs(t, b, tmp_path))
    t["first_hand"] = {"2": {"left_out": "the owner withdrew this number on 2026-11-30"}}
    assert probs(t, b, tmp_path) == []
    b["rows"][1]["non_commodity"] = "none — a definition"
    t["first_hand"] = {}
    assert probs(t, b, tmp_path) == []


# ---- Google's questions
def test_every_question_has_an_answer_with_proof(tmp_path):
    t, b = case("software", tmp_path)
    ids = [q for q, *_ in T.GOOGLE]
    assert len(ids) == len(set(ids)) >= 25
    q = next(x[0] for x in T.GOOGLE if x[3] == "quote")
    n = next(x[0] for x in T.GOOGLE if x[3] == "note")
    for change, word in (({q: None}, q), ({q: {"answer": "yes", "quote": "not a quote of the draft at all"}}, "not in the draft"),
                         ({q: {"answer": "no", "quote": ""}}, "answer"), ({n: {"answer": T.want(n), "note": "ok"}}, n)):
        t2 = copy.deepcopy(t)
        t2["google"].update(change)
        assert any(word in x for x in probs(t2, b, tmp_path)), change
    t2 = copy.deepcopy(t)
    t2["google"][q] = {"answer": "no", "accepted": {"by": "user", "reason": "we know, it is planned for January"}}
    assert probs(t2, b, tmp_path) == []
    for x in T.GOOGLE:
        if x[3] == "note":
            t["google"][x[0]]["note"] = "the same stamped note for every question"
    assert any("same note" in x for x in probs(t, b, tmp_path))


# ---- shapes, command line, gates
def test_bad_shapes_are_named_not_crashed(tmp_path):
    t, b = case("trek", tmp_path)
    for k in list(t):
        for bad in (None, 5, "x", [], {}, [None], {"a": 1}):
            assert isinstance(probs({**t, k: bad}, b, tmp_path), list)
    assert probs({}, b, tmp_path) and probs([], {}, tmp_path)


def test_cli(tmp_path):
    t, b = case("clinic", tmp_path)
    (tmp_path / "trust.json").write_text(json.dumps(t), encoding="utf-8")
    (tmp_path / "brief.json").write_text(json.dumps(b), encoding="utf-8")

    def run(*a):
        return subprocess.run([sys.executable, os.path.join(S, "trust_check.py"), *map(str, a)], capture_output=True, text=True, encoding="utf-8",
                              env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    r = run("check", tmp_path / "draft.md", tmp_path / "trust.json", "--brief", tmp_path / "brief.json")
    assert r.returncode == 0 and "PASS" in r.stdout, r.stdout + r.stderr
    (tmp_path / "Tom Berg Olsen.txt").unlink()
    r = run("check", tmp_path / "draft.md", tmp_path / "trust.json", "--brief", tmp_path / "brief.json")
    assert r.returncode == 1 and "[FAIL] D26" in r.stdout
    r = run("sheet", tmp_path / "draft.md", tmp_path / "new.csv")
    rows = list(csv.DictReader(open(tmp_path / "new.csv", encoding="utf-8-sig")))
    assert r.returncode == 0 and rows and all(x["verdict"] == "" for x in rows)          # the script never gives the verdict
    r = run("template", tmp_path / "draft.md")
    assert r.returncode == 0 and set(json.loads(r.stdout)["google"]) == {q for q, *_ in T.GOOGLE}


def test_k256_in_the_brief():
    import test_koray as TK
    import validate_brief as VB

    def k256(b, final):
        return {r["id"]: r for r in VB.run_checks(b, {}, [], None, TK.aio_ledger(), None, final)}["K256"]
    b = TK.brief()
    assert k256(b, True)["status"] == "FAIL" and k256(b, False)["status"] != "FAIL"
    b["page"].update(author="Asha Rai", author_page="https://x.com/author/asha-rai/")
    assert k256(b, True)["status"] == "PASS"
    b["page"]["author"] = "DATA NEEDED from the owner"
    assert k256(b, True)["status"] == "FAIL"
    b["page"]["author"] = "Asha Rai"
    b["rows"][1]["steps"].append("Byline: Reviewed by Tom Berg Olsen")
    assert k256(b, True)["status"] == "FAIL" and "Tom Berg Olsen" in k256(b, True)["detail"]
    b["page"]["reviewer"] = "Tom Berg Olsen, specialist"
    assert k256(b, True)["status"] == "PASS"
    assert "K256" in VB.IMPLEMENTED_K


# ---- found on real drafts
@pytest.mark.parametrize("s, got", [
    ("This page was drafted with AI help, written by the author Mina Gurung and reviewed by our guide, Pasang Dorje Lama.",
     [("written", "Mina Gurung"), ("reviewed", "Pasang Dorje Lama")]),
    ("Lena Frost checked and edited it.", [("checked", "Lena Frost"), ("edited", "Lena Frost")]),
    ("These 10 services are in Alder Clinic's own price (last checked October 2026).", []),
    ("The Data Plan Limits page explains where each one is checked.", []),
    ("Omar Haddad, support lead, reviewed the plan facts.", [("reviewed", "Omar Haddad")]),
    ("Medically reviewed by Tom Berg Olsen.", [("reviewed", "Tom Berg Olsen")]),
    ("Fact-checked by Asha Rai.", [("fact-checked", "Asha Rai")]),
])
def test_claims_about_people_are_read_right(s, got):
    out = T.claims_about_people([s], [])
    assert [(a, next((n for _a, n in got if n in w), w)) for a, w, _ in out] == got


# ---- each door has its own test
def test_brief_doors():
    ok = {"page": {"author": "Asha Rai", "author_page": "https://x.com/a/", "reviewer": "Tom Berg Olsen, specialist"},
          "rows": [{"steps": ["Byline: Reviewed by Tom Berg Olsen"]}]}
    assert T.brief_problems(ok) == []
    for change, word in (({"author": ""}, "page.author:"), ({"author": "to be named"}, "page.author:"), ({"author_page": ""}, "author_page"),
                         ({"reviewer": ""}, "reviewed by Tom Berg Olsen"), ({"reviewer": "Tom Berg Olsen, DATA NEEDED"}, "placeholder")):
        d = copy.deepcopy(ok)
        d["page"].update(change)
        assert any(word in x for x in T.brief_problems(d)), change


def test_proof_doors(tmp_path):
    t, b = case("trek", tmp_path)
    t["people"][1]["proof"]["date"] = "last week"
    assert any("proof.date" in x for x in probs(t, b, tmp_path))
    t, b = case("trek", tmp_path)
    (tmp_path / "Pasang Dorje Lama.txt").write_text("I read the whole page and it is right.", encoding="utf-8")   # who wrote this?
    assert any("the name must stand" in x for x in probs(t, b, tmp_path))
    t, b = case("trek", tmp_path)
    q = next(x[0] for x in T.GOOGLE if x[3] == "note")
    t["google"][q]["answer"] = "maybe"
    assert any("no answer yes or no" in x for x in probs(t, b, tmp_path))
    t, b = case("trek", tmp_path)
    b["rows"] += [{"level": "H2", "vector": f"S{i}", "non_commodity": "our groups slept twice high up"} for i in range(3)]
    t["first_hand"].update({str(n): t["first_hand"]["2"] for n in (3, 4, 5)})
    assert any("one quote proves rows" in x for x in probs(t, b, tmp_path))
