import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "scripts"))
import entity_check as E  # noqa: E402


def fake(text, key):
    ents = [{"entityId": "Mera Peak", "matchedText": "Mera Peak", "wikidataId": "Q1435453", "relevanceScore": 0.9,
             "confidenceScore": 5.1, "type": ["Mountain"]},
            {"entityId": "Mera Peak", "matchedText": "Mera", "wikidataId": "Q1435453", "relevanceScore": 0.8},
            {"entityId": "Nepal", "matchedText": "Nepal", "wikidataId": "Q837", "relevanceScore": 0.4}]
    if "Sagarmatha" in text:
        ents.append({"entityId": "Sagarmatha National Park", "matchedText": "Sagarmatha National Park",
                     "wikidataId": "Q29221", "relevanceScore": 0.5})
    return {"response": {"entities": ents}}


def test_salience_mocked(tmp_path, monkeypatch, capsys):
    pages = tmp_path / "pages"
    pages.mkdir()
    (pages / "a.txt").write_text("TITLE: t\nHome > Peaks\n[H1] Mera Peak Guide\nMera Peak is in Nepal.\n"
                                 "- Sagarmatha National Park permit\nYou May Also Like\nIsland Peak\n")
    (pages / "b.txt").write_text("TITLE: t\n[H1] Mera\nMera Peak sits in Nepal.\n")
    sent = []
    monkeypatch.setattr(E, "textrazor", lambda t, k: (sent.append(t), fake(t, k))[1])
    monkeypatch.setenv("TEXTRAZOR_KEY", "x")
    monkeypatch.chdir(tmp_path)
    assert E.main(["e", "salience", "pages", "--main", "Mera Peak"]) == 0
    out = capsys.readouterr().out
    assert "Home > Peaks" not in sent[0] and "Island Peak" not in sent[0]
    assert "MAIN 'Mera Peak': rank 1" in out and "across 2 pages" in out
    assert "1/2  0.250  0.500  Sagarmatha National Park" in out
