import json

from server import koray_server as K
from server.engines import intent as I

VEC = {"mera peak cost": [1, 0], "mera peak price": [0.98, 0.2], "mera peak budget": [0.95, 0.3],
       "mera peak height": [0, 1], "how high is mera peak": [0.1, 0.99], "mera peak altitude": [0.05, 1]}


def emb(ts):
    return [VEC[t] for t in ts]


def test_clean_clusters_all_agree():
    r = I.cross_check({"Cost": ["mera peak cost", "mera peak price", "mera peak budget"],
                       "Height": ["mera peak height", "how high is mera peak", "mera peak altitude"]}, embed=emb)
    assert not r["disagree"] and len(r["agree"]) == 6


def test_misplaced_keyword_flagged():
    r = I.cross_check({"Cost": ["mera peak cost", "mera peak price", "mera peak altitude"],
                       "Height": ["mera peak height", "how high is mera peak", "mera peak budget"]}, embed=emb)
    flagged = {d["keyword"]: d["nearest_cluster"] for d in r["disagree"]}
    assert flagged.get("mera peak altitude") == "Height" and flagged.get("mera peak budget") == "Cost"


def test_every_keyword_reported():
    r = I.cross_check({"Cost": ["mera peak cost"], "Height": ["mera peak height", "mera peak altitude"]}, embed=emb)
    assert len(r["agree"]) + len(r["disagree"]) + len(r["unassigned"]) == 3


def test_tool_reads_segregator_output(tmp_path, monkeypatch):
    seg = ("### How much does Mera Peak cost?\nIntent: commercial · Context: cost · Perspective: trekker\n"
           "- mera peak cost (320)\n- mera peak price (90)\n- mera peak altitude (40)\n\n"
           "### How high is Mera Peak?\nIntent: informational · Context: height · Perspective: trekker\n"
           "- mera peak height (500)\n- how high is mera peak (120)\n")
    (tmp_path / "seg.md").write_text(seg, encoding="utf-8")
    monkeypatch.setattr(I, "default_embed", lambda: emb)
    K.STATE.clear()
    K.start_path("brief", str(tmp_path))
    out = K.intent_check("seg.md")
    assert "5 keywords: 4 agree, 1 disagree" in out
    assert json.load(open(tmp_path / ".koray" / "intent-check.json"))["disagree"][0]["keyword"] == "mera peak altitude"
    K.STATE.clear()
