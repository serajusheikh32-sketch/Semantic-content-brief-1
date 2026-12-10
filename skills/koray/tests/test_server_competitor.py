import json
import os

import pytest

from server import koray_server as K

TEXT = ("TITLE: Mera Peak\nHome > Peaks\n[H1] Mera Peak Climbing Guide\n"
        "Mera Peak is the highest trekking peak in Nepal at 6,476 m.\n[H2] Permits\n"
        "- Sagarmatha National Park permit\n| Item | Cost |\n| Permit | USD 250 |\nYou May Also Like\nIsland Peak\n")
AGENTS = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))),
                      "agents")


@pytest.fixture
def project(tmp_path, monkeypatch):
    monkeypatch.delenv("TEXTRAZOR_KEY", raising=False)
    (tmp_path / "research-data" / "text").mkdir(parents=True)
    (tmp_path / "research-data" / "text" / "example.txt").write_text(TEXT)
    K.STATE.clear()
    K.start_path("brief", str(tmp_path))
    yield tmp_path
    K.STATE.clear()


def _read(p):
    return json.load(open(p))


def test_packet_in_one_call(project):
    out = K.prepare_competitor("example.com", "research-data/text/example.txt")
    cr = project / "research-data" / "competitor-read"
    packet = _read(cr / "example.com-packet.json")
    assert packet["blocks_total"] > 0 and len(packet["evidence"]) >= 3
    cut = (cr / "example.com.txt").read_text()
    assert "Home > Peaks" not in cut and "Island Peak" not in cut
    assert len(out) <= 1500 + 200


def test_agent_cut_not_overwritten(project):
    cr = project / "research-data" / "competitor-read"
    cr.mkdir(parents=True)
    (cr / "example.com.txt").write_text("[H1] My own cut\nOnly this.\n")
    K.prepare_competitor("example.com", "research-data/text/example.txt")
    assert (cr / "example.com.txt").read_text().startswith("[H1] My own cut")


def _with_map(project, mapped):
    K.prepare_competitor("example.com", "research-data/text/example.txt")
    cr = project / "research-data" / "competitor-read"
    blocks = _read(cr / "example.com-blocks.json")["blocks"]
    bm = {b["id"]: "C&P: x" for b in blocks[:mapped]}
    (cr / "example.com.json").write_text(json.dumps({"competitor_read": {"block_map": bm}}))
    return blocks


def test_block_check_lists_missing_with_text(project):
    blocks = _with_map(project, 2)
    out = K.block_check("example.com")
    missing = blocks[2]
    assert missing["id"] in out and missing["text"][:20] in out


def test_block_check_complete(project):
    blocks = _with_map(project, 99)
    assert f"{len(blocks)}/{len(blocks)} blocks mapped" in K.block_check("example.com")


def test_competitor_reader_turns():
    t = open(os.path.join(AGENTS, "competitor-reader.md"), encoding="utf-8").read()
    assert "maxTurns: 60" in t and "prepare_competitor" in t and "block_check" in t


def test_packet_summary_names_reading_level(project):
    out = K.prepare_competitor("example.com", "research-data/text/example.txt")
    assert "reading level: see packet" not in out and "reading level: " in out
