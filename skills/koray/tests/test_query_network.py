"""Contextual domains, query variants and the answer of every query (2026-11-30; L15, L27, L36, L46, L50, L61, L68, U-30, U-79).
Samples: clinic, software, trek. Each test failed before query_network.py existed."""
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
import draft_check as DC  # noqa: E402
import query_network as QN  # noqa: E402

# niche: entity, main query, two domains [(KD, CD, functional, CL, heading, step, query, canonical quote)]
NICHES = {
    "clinic": ("Dental Implant", "dental implant", [
        ("tooth replacement", "for smokers", "for", "heavy smokers", "Dental Implants for Smokers",
         "Answer plan: a smoker heals 4 weeks later than a non-smoker", "dental implant for smokers", "a smoker heals 4 weeks later"),
        ("tooth replacement", "after tooth extraction", "after", "same-day placement", "Implant After Tooth Extraction",
         "Answer plan: the extraction wound closes before the implant goes in", "dental implant after tooth extraction",
         "the extraction wound closes before the implant")]),
    "software": ("Invoice App", "invoice app", [
        ("billing software", "for freelancers", "for", "one client", "Invoice App for Freelancers",
         "Answer plan: the freelancers plan sends 20 invoices each month", "invoice app for freelancers",
         "the freelancers plan sends 20 invoices"),
        ("billing software", "without internet", "without", "phone only", "Offline Invoices Without Internet",
         "Answer plan: without internet the app stores the invoice on the phone", "invoice app without internet",
         "without internet the app stores the invoice")]),
    "trek": ("Annapurna Circuit Trek", "annapurna circuit trek", [
        ("trek", "with children", "with", "under ten years", "Annapurna Circuit With Children",
         "Answer plan: children walk 4 hours on each trek day", "annapurna circuit trek with children",
         "children walk 4 hours on each"),
        ("trek", "in winter", "in", "January snow", "Annapurna Circuit in Winter",
         "Answer plan: winter snow closes the pass for some days", "annapurna circuit trek in winter",
         "winter snow closes the pass for")]),
}


def case(niche):
    ent, main, doms = NICHES[niche]
    rows = [{"vector": ent, "level": "H1", "zone": "MC", "steps": [f"Answer plan: {ent} is explained in the first two lines"]}]
    items = [{"item": main, "placed_in": "1", "variant": "main", "cd": "macro",
              "answer": f'Answer plan: "{ent} is explained in the first two lines"'}]
    table = []
    for n, (kd, cd, fn, cl, head, step, q, quote) in enumerate(doms, 2):
        rows.append({"vector": head, "level": "H2", "zone": "MC", "steps": [step], "section_terms": [f"term {n}"],
                     "contextual_layer": f"KD {kd} → CD {cd} → CL {cl}"})
        items.append({"item": q, "placed_in": str(n), "variant": "specification", "cd": cd, "answer": f'Answer plan: "{quote}"'})
        table.append({"cd": cd, "kd": kd, "functional": fn, "home": str(n)})
    data = {"page": {"central_entity": ent, "main_keyword": main, "url": "https://x.com/" + main.replace(" ", "-") + "/"},
            "rows": rows, "contextual_domains": table, "reference": [["TITLE TAG", f"{ent}: A Guide"]],
            "query_variants_none": ["equivalent", "follow-up", "generalization", "canonicalization", "translation", "entailment",
                                    "clarification"]}
    return data, {"mode": "brief", "sources": [{"name": "Autosuggest", "kind": "query", "items": items}]}


def q_(led, i):
    return led["sources"][0]["items"][i]


# ---------------------------------------------------------------- K74
@pytest.mark.parametrize("niche", NICHES)
def test_k74_good_passes_and_the_entity_is_not_a_domain(niche):
    data, _ = case(niche)
    assert QN.layer_problems(data) == []
    data["rows"][1]["contextual_layer"] = f"KD x → CD {data['page']['central_entity']} → CL y"
    assert "central entity" in QN.layer_problems(data)[0]


@pytest.mark.parametrize("bad", ["", "anything", "KD a → CD b", "KD a → CD  → CL c"])
def test_k74_needs_three_parts(bad):
    data, _ = case("clinic")
    data["rows"][1]["contextual_layer"] = bad
    assert "row 2" in QN.layer_problems(data)[0]


def test_k74_parts_without_labels_and_ascii_arrows_are_read():
    data, _ = case("clinic")
    data["rows"][1]["contextual_layer"] = "tooth replacement -> for smokers -> heavy smokers"
    assert QN.layer_problems(data) == []


def test_k74_one_domain_on_most_sections_fails_but_list_items_do_not_count():
    data, _ = case("trek")
    for i in range(4):
        data["rows"].append({"vector": f"Winter Part {i}", "level": "H2", "zone": "MC", "steps": ["s"],
                             "contextual_layer": f"KD trek → CD in winter → CL part {i}"})
    assert any("in winter" in x and "5 of 6" in x for x in QN.layer_problems(data))
    for r in data["rows"][3:]:
        r["list_item"] = True
    assert QN.layer_problems(data) == []


# ---------------------------------------------------------------- K252
@pytest.mark.parametrize("niche", NICHES)
def test_k252_every_domain_has_a_home(niche):
    data, led = case(niche)
    assert QN.domain_problems(data, led) == []
    d = copy.deepcopy(data)
    d["contextual_domains"][0]["home"] = ""
    assert any("no home" in x for x in QN.domain_problems(d, led))
    d["contextual_domains"][0]["home"] = "3"                     # the other domain's row
    assert any("row 3" in x for x in QN.domain_problems(d, led))
    d["contextual_domains"][0]["home"] = "99"
    assert any("99" in x for x in QN.domain_problems(d, led))


def test_k252_home_on_another_page_or_none_with_a_reason():
    data, led = case("software")
    data["contextual_domains"].append({"cd": "for students", "kd": "billing software", "functional": "for", "home": "OTHER:/students/"})
    assert QN.domain_problems(data, led) == []
    data["contextual_domains"][-1]["home"] = "none"
    assert any("reason" in x for x in QN.domain_problems(data, led))
    data["contextual_domains"][-1]["reason"] = "the product is not sold to students"
    assert QN.domain_problems(data, led) == []


def test_k252_a_row_domain_and_a_query_domain_must_be_in_the_table():
    data, led = case("clinic")
    data["contextual_domains"].pop()
    p = QN.domain_problems(data, led)
    assert any("row 3" in x for x in p) and any("after tooth extraction" in x for x in p)


def test_k252_a_query_needs_a_domain_and_sits_in_its_home():
    data, led = case("trek")
    q_(led, 1)["cd"] = ""
    assert any("with children" in x and "cd" in x for x in QN.domain_problems(data, led))
    q_(led, 1)["cd"] = "in winter"                               # placed in row 2, the domain lives in row 3
    assert any("row 2" in x for x in QN.domain_problems(data, led))
    q_(led, 1)["cd"] = "macro"                                   # a specification is never the macro context
    assert any("macro" in x for x in QN.domain_problems(data, led))


def test_k252_missing_table():
    data, led = case("trek")
    del data["contextual_domains"]
    assert "contextual_domains" in QN.domain_problems(data, led)[0]
    assert QN.domain_problems(data, None) != []
    assert QN.domain_problems({"rows": [], "page": {}}, {"sources": []}) == []


def test_k252_dropped_and_other_page_queries_need_no_domain():
    data, led = case("software")
    led["sources"][0]["items"] += [{"item": "weather today", "placed_in": "Drop"},
                                   {"item": "invoice app api", "placed_in": "OTHER:/api/", "variant": "specification"}]
    assert QN.domain_problems(data, led) == []
    assert QN.variant_problems(data, led) == []


# ---------------------------------------------------------------- K253
@pytest.mark.parametrize("niche", NICHES)
def test_k253_every_query_has_a_variant(niche):
    data, led = case(niche)
    assert QN.variant_problems(data, led) == []
    q_(led, 1)["variant"] = ""
    assert any("no variant" in x for x in QN.variant_problems(data, led))
    q_(led, 1)["variant"] = "similar"
    assert any("similar" in x for x in QN.variant_problems(data, led))


def test_k253_none_in_data_is_the_computed_list():
    data, led = case("clinic")
    data["query_variants_none"] = ["equivalent"]
    assert any("follow-up" in x for x in QN.variant_problems(data, led))
    data, led = case("clinic")
    data["query_variants_none"].append("specification")
    assert any("specification" in x for x in QN.variant_problems(data, led))


def test_k253_specification_adds_a_word_generalization_does_not():
    data, led = case("trek")
    q_(led, 0)["variant"] = "specification"
    assert any("adds no word" in x for x in QN.variant_problems(data, led))
    data, led = case("trek")
    q_(led, 1)["variant"] = "generalization"
    assert any("narrower" in x for x in QN.variant_problems(data, led))


def test_k253_one_label_for_everything_is_a_stamp():
    data, led = case("software")
    led["sources"][0]["items"] += [{"item": f"invoice app for trade number{i}", "placed_in": "2", "variant": "specification", "cd": "for freelancers"}
                                   for i in range(30)]
    assert any("same label" in x for x in QN.variant_problems(data, led))


def test_k253_other_page_and_dropped_queries_need_no_variant():
    # ISSUE-139: site-wide queries placed on other pages are not this page's variants (U-79)
    data, led = case("software")
    led["sources"][0]["items"] += [{"item": f"pollution in town {i}", "placed_in": "OTHER:/x/"} for i in range(30)]
    assert QN.variant_problems(data, led) == []
    led["sources"][0]["items"].append({"item": "invoice app entails tax", "placed_in": "OTHER:/x/", "variant": "entailment"})
    assert QN.variant_problems(data, led) == []  # entailment must stay on query_variants_none


def test_a_label_on_one_copy_counts_for_all_and_two_labels_conflict():
    data, led = case("software")
    led["sources"].append({"name": "PAA", "kind": "query", "items": [{"item": "Invoice app for freelancers?", "placed_in": "2"}]})
    assert QN.variant_problems(data, led) == [] and QN.domain_problems(data, led) == []
    led["sources"][1]["items"][0]["variant"] = "follow-up"
    assert any("two variants" in x for x in QN.variant_problems(data, led))


# ---------------------------------------------------------------- K254
@pytest.mark.parametrize("niche", NICHES)
def test_k254_every_query_is_answered_or_represented(niche):
    data, led = case(niche)
    assert QN.answer_problems(data, led) == []
    q_(led, 1)["answer"] = "Answer plan"
    assert any("quote" in x for x in QN.answer_problems(data, led))
    q_(led, 1)["answer"] = 'Answer plan: "words that are nowhere in that row"'
    assert any("not in row 2" in x for x in QN.answer_problems(data, led))


def test_k254_the_quote_is_about_the_querys_own_words():
    data, led = case("clinic")
    data["rows"][1]["steps"].append("Answer plan: the clinic opens at nine on weekdays")
    q_(led, 1)["answer"] = 'Answer plan: "the clinic opens at nine on"'
    assert any("no word" in x for x in QN.answer_problems(data, led))
    q_(led, 1)["answer_why"] = "opening hours answer it because it asks for a visit"
    assert QN.answer_problems(data, led) == []


def test_k254_represented_by_a_canonical_of_the_same_domain():
    data, led = case("trek")
    led["sources"][0]["items"].append({"item": "annapurna trek with kids", "placed_in": "2", "variant": "equivalent", "cd": "with children",
                                       "represented_by": "annapurna circuit trek with children"})
    assert QN.answer_problems(data, led) == []
    x = led["sources"][0]["items"][-1]
    x["represented_by"] = "annapurna circuit trek in winter"     # another domain
    assert any("another" in y for y in QN.answer_problems(data, led))
    x["represented_by"] = "a query that is not in the data"
    assert any("not a query" in y for y in QN.answer_problems(data, led))
    x["represented_by"] = "annapurna trek with kids"             # itself
    assert any("itself" in y for y in QN.answer_problems(data, led))


def test_k254_boundary_and_internal_steps_answer_nothing():
    data, led = case("software")
    data["rows"][1]["steps"] = ["Do not cover: " + data["rows"][1]["steps"][0]]
    assert any("not in row 2" in x for x in QN.answer_problems(data, led))


def test_k254_one_quote_carries_three_queries():
    data, led = case("software")
    led["sources"][0]["items"] += [{"item": f"invoice freelancers {w}", "placed_in": "2", "variant": "specification", "cd": "for freelancers",
                                    "answer": q_(led, 1)["answer"]} for w in ("a1", "b2", "c3")]
    assert any("one quote" in x for x in QN.answer_problems(data, led))


# ---------------------------------------------------------------- K255w
@pytest.mark.parametrize("niche", NICHES)
def test_k255_title_h1_and_url_say_the_same(niche):
    data, _ = case(niche)
    assert QN.network_warnings(data) == []
    data["reference"] = [["TITLE TAG", "Welcome to our company"]]
    assert any("title" in x for x in QN.network_warnings(data))


def test_k255_a_term_of_two_domains_and_a_split_domain():
    data, _ = case("trek")
    data["rows"][2]["section_terms"] = ["term 2"]
    assert any("term 2" in x for x in QN.network_warnings(data))
    data["pagewide_terms"] = ["term 2"]
    assert QN.network_warnings(data) == []
    data["rows"].append({"vector": "Children Again", "level": "H2", "zone": "MC", "steps": ["s"], "section_terms": ["z"],
                         "contextual_layer": "KD trek → CD with children → CL food"})
    assert any("apart" in x for x in QN.network_warnings(data))


# ---------------------------------------------------------------- suggest, sheet, set
def test_suggest_reads_the_functional_words(tmp_path):
    _, led = case("clinic")
    got = {x["cd"]: x["queries"] for x in QN.suggest(led, "dental implant")}
    assert "for smokers" in got and "after tooth extraction" in got


def test_sheet_and_ledger_set(tmp_path):
    data, led = case("software")
    for it in led["sources"][0]["items"]:
        for f in ("variant", "cd", "answer"):
            it.pop(f)
    lf, bf, out = tmp_path / "ledger.json", tmp_path / "brief.json", tmp_path / "d.csv"
    lf.write_text(json.dumps(led), encoding="utf-8")
    bf.write_text(json.dumps(data), encoding="utf-8")
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    r = subprocess.run([sys.executable, os.path.join(S, "query_network.py"), "sheet", str(lf), str(bf), str(out)], capture_output=True,
                       text=True, encoding="utf-8", env=env)
    assert r.returncode == 0, r.stderr
    rows = list(csv.DictReader(open(out, encoding="utf-8-sig")))
    assert {x["field"] for x in rows} == {"variant", "cd", "represented_by", "answer"}
    assert all(x["value"] == "" for x in rows)                   # the script never decides a label
    for x in rows:
        x["value"] = {"variant": "specification", "cd": "for freelancers"}.get(x["field"], "")
    with open(out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, ["source", "item", "field", "value"])
        w.writeheader()
        w.writerows({k: x[k] for k in ("source", "item", "field", "value")} for x in rows if x["value"])
    r = subprocess.run([sys.executable, os.path.join(S, "ledger.py"), "set", str(lf), str(out)], capture_output=True, text=True,
                       encoding="utf-8", env=env)
    assert r.returncode == 0, r.stderr
    assert json.load(open(lf, encoding="utf-8"))["sources"][0]["items"][1]["cd"] == "for freelancers"
    r = subprocess.run([sys.executable, os.path.join(S, "query_network.py"), "check", str(lf), str(bf)], capture_output=True, text=True,
                       encoding="utf-8", env=env)
    assert r.returncode == 1 and "K253" in r.stdout


# ---------------------------------------------------------------- gates
def test_the_checks_run_in_the_validator():
    import test_koray as TK
    import validate_brief as VB
    res = {r["id"]: r for r in VB.run_checks(TK.brief(), {}, [], None, TK.aio_ledger(), None, True)}
    assert res["K74"]["status"] == "FAIL"
    assert {"K252", "K253", "K254", "K255w"} <= set(res) and {"K252", "K253", "K254", "K255w"} <= VB.IMPLEMENTED_K
    assert res["K252"]["status"] == "FAIL"                       # final check: no table
    res = {r["id"]: r for r in VB.run_checks(TK.brief(), {}, [], None, TK.aio_ledger(), None, False)}
    assert res["K252"]["status"] != "FAIL"                       # while the brief is being built it warns


def test_bad_data_never_crashes():
    data, led = case("clinic")
    for bad in (None, 5, "x", [], {}, [None], [5], {"a": 1}):
        d, le = copy.deepcopy(data), copy.deepcopy(led)
        d["contextual_domains"] = bad
        d["query_variants_none"] = bad
        d["reference"] = bad
        d["pagewide_terms"] = bad
        d["rows"][1]["section_terms"] = bad
        d["rows"][1]["contextual_layer"] = bad
        q_(le, 1).update(cd=bad, variant=bad, represented_by=bad, answer=bad)
        assert isinstance(QN.domain_problems({**d, "rows": [bad, *d["rows"][1:]]}, le) + QN.network_warnings({**d, "rows": [bad]}), list)
        for f in (QN.domain_problems, QN.variant_problems, QN.answer_problems):
            assert isinstance(f(d, le), list)
        assert isinstance(QN.layer_problems(d), list) and isinstance(QN.network_warnings(d), list)


# ---------------------------------------------------------------- the draft
def test_d21_asks_the_draft_to_answer_each_canonical_query():
    _, led = case("trek")
    text = "Children walk 4 hours on each trek day. Winter snow closes the pass for some days. Annapurna Circuit Trek goes around a massif."
    good = {"annapurna circuit trek": {"quote": "Annapurna Circuit Trek goes around a massif"},
            "annapurna circuit trek with children": {"quote": "Children walk 4 hours on each trek day"},
            "annapurna circuit trek in winter": {"quote": "Winter snow closes the pass for some days"}}
    assert DC.must_cover_problems(text, led, good) == []
    bad = {k: v for k, v in good.items() if "winter" not in k}
    assert any("in winter" in x for x in DC.must_cover_problems(text, led, bad))


def test_d25_a_sections_own_words_stay_in_it():
    brief = {"pagewide_terms": ["implant"], "rows": [
        {"vector": "Implant", "level": "H1"}, {"vector": "Healing", "level": "H2", "section_terms": ["osseointegration", "implant"]},
        {"vector": "Price", "level": "H2", "section_terms": ["instalment"]}, {"vector": "Care", "level": "H2", "section_terms": ["floss"]},
        {"vector": "Risks", "level": "H2", "section_terms": ["infection"]}]}

    def blocks(price):
        out = []
        for h, t in (("Implant", "An implant replaces a root."), ("Healing", "Osseointegration holds the implant."), ("Price", price),
                     ("Care", "Floss around the implant. " + price), ("Risks", "An infection loosens the implant. " + price)):
            out += [{"type": "h", "text": h, "level": 2}, {"type": "p", "text": t}]
        return out
    assert DC.term_spread(blocks("The implant has an instalment plan."), brief)      # instalment sits in three sections
    ok = blocks("The implant has an instalment plan.")
    ok[-1]["text"], ok[-3]["text"] = "An infection loosens the implant.", "Floss around the implant."
    assert DC.term_spread(ok, brief) == []
    ok[3]["text"] = "Bone holds the implant."
    assert any("osseointegration" in x for x in DC.term_spread(ok, brief))            # promised, never written


# ---------------------------------------------------------------- each door has its own test
def msgs(data, led):
    return " | ".join(QN.domain_problems(data, led))


def test_table_doors():
    data, led = case("clinic")
    t = data["contextual_domains"]
    for change, word in (({"kd": ""}, "kd is empty"), ({"functional": "quickly"}, "not a functional word"), ({"home": "3"}, "is written for the CD")):
        d = copy.deepcopy(data)
        d["contextual_domains"][0].update(change)
        assert word in msgs(d, led)
    d = {**data, "contextual_domains": t + [copy.deepcopy(t[0])]}
    assert "listed twice" in msgs(d, led)


def test_query_domain_doors():
    data, led = case("software")
    for change, word in (({"cd": ""}, "no cd"), ({"cd": "macro"}, "is not macro"), ({"cd": "macro", "variant": "equivalent"}, "macro belongs to row 1")):
        le = copy.deepcopy(led)
        q_(le, 1).update(change)
        assert word in msgs(data, le)
    le = copy.deepcopy(led)
    le["sources"].append({"name": "PAA", "kind": "query", "items": [{**q_(le, 1), "cd": "without internet"}]})
    assert "two cds" in msgs(data, le)


def test_answer_doors():
    data, led = case("trek")
    le = copy.deepcopy(led)
    q_(le, 1)["answer"] = 'Answer plan: "children walk 4 hours"'                  # four words
    assert any("answer needs a quote" in x for x in QN.answer_problems(data, le))
    le = copy.deepcopy(led)
    base = {"placed_in": "2", "variant": "equivalent", "cd": "with children"}
    le["sources"][0]["items"] += [{**base, "item": "kids annapurna", "represented_by": "annapurna circuit trek with children"},
                                  {**base, "item": "young kids annapurna", "represented_by": "kids annapurna"}]
    assert any("canonical one" in x for x in QN.answer_problems(data, le))
    le = copy.deepcopy(led)
    le["sources"][0]["items"].append({**base, "cd": "in winter", "item": "kids annapurna", "represented_by": "annapurna circuit trek with children"})
    assert any("another row or contextual domain" in x for x in QN.answer_problems(data, le))


# ---------------------------------------------------------------- ways round the checks, found by probing them
@pytest.mark.parametrize("niche", NICHES)
def test_row_one_is_no_domains_home(niche):
    data, led = case(niche)
    q_(led, 1)["placed_in"] = "1"
    data["contextual_domains"][0]["home"] = "1,2"
    assert "row 1 is the macro context" in msgs(data, led)


@pytest.mark.parametrize("niche", NICHES)
@pytest.mark.parametrize("label", ["equivalent", "canonicalization", "translation"])
def test_a_narrower_query_is_not_called_the_same(niche, label):
    data, led = case(niche)
    q_(led, 1).update(variant=label, cd="macro", placed_in="1")
    assert any("narrower" in x for x in QN.variant_problems(data, led))


@pytest.mark.parametrize("niche", NICHES)
def test_a_domain_is_made_of_words_its_section_uses(niche):
    data, _ = case(niche)
    for cd in (data["page"]["central_entity"] + " package", "section 2", "context one"):
        d = copy.deepcopy(data)
        d["rows"][1]["contextual_layer"] = f"KD a → CD {cd} → CL x"
        assert any("row 2" in x and "no word" in x for x in QN.layer_problems(d)), cd
