"""Natural read (2026-12-10, ISSUE-225/226): a source named all over the page (D26), a bridge step copied into the
article (D27), one source or value sent to many rows (K257w), and one cold read of the whole page before the score gate."""
import json

import test_koray as TK  # puts the scripts folder on the path
import draft_check as D

FACTS = [{"source": "Open-Meteo Historical Weather API (ERA5), 2016-2025; Mount Elegance Treks, owner's answers"},
         {"source": "CDC, Preventing Frostbite (https://www.cdc.gov/x); AI Overview S1"},
         {"source": "Nepal Tourism Board rule page and The Himalayan Times 10 Mar 2023"}]
PAGE = {"page": {"brand": "Mount Elegance Treks"}, "facts": FACTS}


def article(n, extra=""):
    said = " ".join(f"Open-Meteo puts stop {i} below freezing." for i in range(n))
    return D.read_markdown(f"# Trek\n\n{said}\n\n{extra}")


def test_d26_source_named_too_often():
    r = D.check(article(8), PAGE)["D26"]
    assert not r[0] and "Open-Meteo" in r[1] and "8" in r[1]
    assert D.check(article(3), PAGE)["D26"][0]
    # the brand, a table and its captions are not counted
    extra = ("Mount Elegance Treks lends bags. Mount Elegance Treks lends poles. Mount Elegance Treks plans days. "
             "Mount Elegance Treks books flights.\n\n*Night temperatures (Open-Meteo estimates)*\n\n"
             "| Stop | Open-Meteo |\n|---|---|\n| A | 1 |\n\nSource: Open-Meteo estimates for January.")
    assert D.check(article(3, extra), PAGE)["D26"][0]
    # the facts file counts too, and WHO is not the word "who"
    who = D.read_markdown("# T\n\nPeople who walk. Those who rest. Guides who know. Anyone who asks.")
    assert D.check(who, None, [{"source": "WHO, ultraviolet radiation"}])["D26"][0]


def test_d22w_never_asks_for_the_same_source_again():
    b = D.read_markdown("# T\n\n" + "The path is long and the air is thin. " * 25)
    assert "same source" in D.check(b)["D22w"][1]


BRIDGE = "Contextual bridge: no week of January is measured as warmer, so the cold at each stop has its own number."


def test_d27_copied_bridge():
    brief = {"page": {}, "rows": [{"steps": [BRIDGE]}, {"steps": ["Contextual bridge: none, the next H3 answers a separate question."]}]}
    copied = D.read_markdown("# T\n\nNo week of January is measured as warmer, so the cold at each stop differs.")
    assert not D.check(copied, brief)["D27"][0]
    own = D.read_markdown("# T\n\nEvery January week is cold, and each stop has a different night temperature.")
    assert D.check(own, brief)["D27"][0]
    # the instruction behind "none" is no sentence for the reader, so it is not compared
    assert D.check(D.read_markdown("# T\n\nNone, the next H3 answers a separate question."), brief)["D27"][0]


def test_same_source_in_many_rows_warns():
    def run(n):
        b = TK.brief()
        b["facts"] = [{"entity": "Gorak Shep", "attribute": "night temperature", "value": "-19°C",
                       "source": "Open-Meteo January averages"}]
        for r in b["rows"][:n]:
            r["steps"] = list(r.get("steps") or []) + ["Write: nights reach -19°C (Open-Meteo)."]
        return _validate(b)
    got = run(4)
    assert got["K257w"][0] == "WARN" and "Open-Meteo" in got["K257w"][1] and "19" in got["K257w"][1]
    assert "K257w" not in run(3)


def _validate(b):
    import validate_brief as V
    got = {}
    V.repeat_across_rows(b, b["rows"], lambda cid, ok, msg, severity="error": got.__setitem__(
        cid, ("PASS" if ok else "WARN" if severity == "warn" else "FAIL", msg)))
    return got


QUOTE = "Every stop on the trail is below freezing at night."


def cold(**over):
    r = {cid: {"result": "pass", "evidence": QUOTE} for cid in D.COLD_READ}
    r.update(over)
    return r


def test_cold_read_missing_or_failed_blocks_score(tmp_path, capsys):
    assert D.cold_read_problems(cold(), D.norm(QUOTE)) == []
    assert len(D.cold_read_problems({}, D.norm(QUOTE))) == 4
    failed = cold(CR2={"result": "fail", "evidence": QUOTE, "missing": "reads like a template"})
    assert any("CR2" in p for p in D.cold_read_problems(failed, D.norm(QUOTE)))
    invented = cold(CR1={"result": "pass", "evidence": "words that are nowhere in this draft"})
    assert any("CR1" in p for p in D.cold_read_problems(invented, D.norm(QUOTE)))
    assert set(D.COLD_READ) <= set(D.template())
    # a failed answer is a finding, so the Fix step may rewrite the whole paragraph it quotes
    assert QUOTE.rstrip(".") in D.finding_quotes(failed)
    # the score command's gate says it, in the full run and in the human pass
    (tmp_path / "d.md").write_text(f"# T\n\n{QUOTE}\n", encoding="utf-8")
    (tmp_path / "b.json").write_text(json.dumps({"page": {}, "rows": []}), encoding="utf-8")
    for layer in ([], ["--layer", "human"]):
        assert D.main(["x", "score", str(tmp_path / "d.md"), "--brief", str(tmp_path / "b.json")] + layer) == 1
        assert "cold read CR1" in capsys.readouterr().out
