"""ISSUE-68 (2026-12-07): pairings the brief structure forces. A supplementary H3 after the border may tie to the H1
(K168: K20 puts it under the border H2), and FAQ H4s with no bridge tie to the FAQs H3 that names them (K169, Step 5.10)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "scripts"))
import extraction_checks as X  # noqa: E402


def _r(level, vector, zone="MC", steps=None):
    return {"level": level, "vector": vector, "zone": zone, "steps": steps or []}


def _brief(l49, l17=None):
    rows = [
        _r("H1", "Everest Helicopter Tour With Hotel Everest View Landing"),
        _r("H2", "How Long Is the Helicopter Tour?"),
        _r("H3", "Which Stops Does the Tour Make?"),
        _r("H2 (Contextual Border)", "What Should You Wear and Carry on the Helicopter?", zone="BORDER"),
        _r("H3", "Staying a Night at Hotel Everest View", zone="SC"),
        _r("H3", "FAQs About the Helicopter Tour Price and Weather", zone="SC"),
        _r("H4", "Is the Price Per Person?", zone="SC", steps=["Contextual bridge: none — sibling answer."]),
        _r("H4", "Does Bad Weather Cancel the Flight?", zone="SC", steps=["Contextual bridge: none — sibling answer."]),
        _r("H4", "Can the Tour Run in Weather Above 20 Knots?", zone="SC"),
    ]
    data = {"page": {"central_entity": "Everest Helicopter Tour", "entity_short": "Everest"}, "rows": rows,
            "extractions": {"L49-04": l49, "L17-03": l17 or []}}
    res = {}
    j = X.run(data, rows, None, lambda cid, ok, msg, severity="error": res.__setitem__(cid, (ok, msg)))
    return res, j


BASE = [{"row": 3, "parent_span": "Tour", "child_span": "Tour", "same": "word"},
        {"row": 6, "parent_span": "Helicopter", "child_span": "Helicopter", "same": "word"},
        {"row": 7, "parent_span": "Price", "child_span": "Price", "same": "word"},
        {"row": 8, "parent_span": "Weather", "child_span": "Weather", "same": "word"},
        {"row": 9, "parent_span": "Weather", "child_span": "Weather", "same": "word"}]


def test_issue68_sc_h3_ties_to_h1():
    l49 = BASE + [{"row": 5, "parent_span": "Hotel Everest View", "child_span": "Hotel Everest View", "same": "word"}]
    res, j = _brief(l49)
    assert res["K168"][0], res["K168"][1]
    assert not [x for x in j if x["rule"] == "L49-04"]
    # by meaning against the H1: the judges are told which parent was used
    l49 = BASE + [{"row": 5, "parent_span": "Landing", "child_span": "Staying a Night", "same": "synonym",
                   "note": "the night stay follows the landing at the hotel"}]
    res, j = _brief(l49)
    assert res["K168"][0], res["K168"][1]
    assert [x["note"] for x in j if x["row"] == 5][0].startswith("parent is the H1 (supplementary heading after the border, K20)")


def test_issue68_faq_h4_ties_to_faq_container():
    res, j = _brief(BASE + [{"row": 5, "parent_span": "Helicopter", "child_span": "Hotel", "same": "synonym",
                             "note": "the hotel is reached by the helicopter"}])
    assert res["K169"][0], res["K169"][1]
    assert not [x for x in j if x["rule"] == "L17-03"]


def test_issue68_mc_h3_parent_unchanged():
    # a main-content H3 still ties only to its real parent, never to the H1
    l49 = BASE[1:] + [{"row": 3, "parent_span": "Helicopter Tour With", "child_span": "Tour", "same": "word"},
                      {"row": 5, "parent_span": "Hotel Everest View", "child_span": "Hotel Everest View", "same": "word"}]
    res, _ = _brief(l49)
    assert not res["K168"][0]
    assert "row 3" in res["K168"][1]
