import json
import math

import pytest

from server import koray_server as K
from server.engines import semantic as S

VEC = {
    "altitude sickness": [1.0, 0.0, 0.0],
    "AMS symptoms": [0.95, 0.31, 0.0],
    "acute mountain sickness": [0.97, 0.2, 0.1],
    "Lukla flight": [0.0, 1.0, 0.0],
    "flight to Lukla": [0.05, 0.99, 0.0],
    "Mera Peak permit": [0.0, 0.0, 1.0],
    "tea house": [0.5, 0.5, 0.7],
}


def fake_embed(texts):
    return [VEC[t] for t in texts]


def items(names):
    return [{"text": t, "source": "kd"} for t in names]


def test_every_item_kept():
    groups = S.group(items(list(VEC)), embed=fake_embed)
    assert sum(len(g["members"]) for g in groups) == len(VEC)


def test_same_meaning_grouped():
    groups = S.group(items(list(VEC)), embed=fake_embed)
    by = {m["text"]: g["id"] for g in groups for m in g["members"]}
    assert by["altitude sickness"] == by["AMS symptoms"]
    assert by["Lukla flight"] == by["flight to Lukla"]
    assert by["Mera Peak permit"] != by["altitude sickness"]


def test_no_chain_merge():
    a, b, c = [1.0, 0.0], [math.cos(0.45), math.sin(0.45)], [math.cos(0.9), math.sin(0.9)]
    vec = {"A": a, "B": b, "C": c}
    groups = S.group(items(["A", "B", "C"]), embed=lambda ts: [vec[t] for t in ts], threshold=0.88)
    by = {m["text"]: g["id"] for g in groups for m in g["members"]}
    assert by["A"] != by["C"]


def test_order_stable():
    one = S.group(items(list(VEC)), embed=fake_embed)
    two = S.group(items(list(VEC)), embed=fake_embed)
    assert one == two and one[0]["members"][0]["text"] == "altitude sickness"


def test_tool_proves_counts(tmp_path, monkeypatch):
    K.STATE.clear()
    K.start_path("brief", str(tmp_path))
    (tmp_path / "terms.md").write_text("| # | Term |\n|---|---|\n" + "".join(f"| {i} | {t} |\n" for i, t in enumerate(VEC, 1)))
    monkeypatch.setattr(S, "default_embed", lambda: fake_embed)
    out = K.semantic_groups("terms.md", column="Term")
    assert "7 items in = 7 items in groups" in out
    data = json.load(open(tmp_path / ".koray" / "semantic-groups.json"))
    assert data["threshold_note"].startswith("skill threshold")
    K.STATE.clear()
