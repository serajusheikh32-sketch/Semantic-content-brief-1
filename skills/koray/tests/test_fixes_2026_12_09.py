"""ISSUE-16 (ISSUE-LOG.md): AI Overview list links are lost. Written before the fix."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "scripts"))
import serp_fetch as S  # noqa: E402

REFS = [{"index": i, "link": f"https://r{i}.com/"} for i in range(5)]


def norm(blocks):
    return S.serpapi_normalize({}, {"text_blocks": blocks, "references": REFS})["aio"]


def test_list_items_without_refs_inherit_the_list_citation():
    out = norm([{"type": "list", "list": [{"snippet": "a"}, {"snippet": "b"}, {"snippet": "c"},
                                          {"snippet": "d", "reference_indexes": [0, 3]}]}])
    assert all(b["links"] == ["https://r0.com/", "https://r3.com/"] for b in out)
    assert [b.get("link_src", {}) for b in out[:3]] == [{"https://r0.com/": "list", "https://r3.com/": "list"}] * 3
    assert not out[3].get("link_src")


def test_sublist_items_inherit_parent_item_refs():
    out = norm([{"type": "list", "list": [{"title": "Ops", "reference_indexes": [1],
                                           "list": [{"snippet": "x"}, {"snippet": "y", "reference_indexes": [2]}]},
                                          {"title": "Bare", "list": [{"snippet": "z"}]}]}])
    assert out[1]["links"] == ["https://r2.com/"] and out[1]["link_src"] == {"https://r2.com/": "list"}  # last sub-item's
    assert out[2]["links"] == ["https://r2.com/"] and not out[2].get("link_src")
    assert out[4]["links"] == ["https://r1.com/"] and out[4]["link_src"] == {"https://r1.com/": "list"}  # parent's, last cited


def test_snippet_links_are_carried_and_google_redirect_unwrapped():
    out = norm([{"type": "list", "list": [{"snippet": "a", "snippet_links": [
        {"link": "https://google.com/url?q=x&url=https%3A%2F%2Freal.com%2Fp&ved=1"},
        {"link": "https://plain.com/z"}]}]}])
    assert out[0]["links"] == ["https://real.com/p", "https://plain.com/z"]
    assert out[0]["link_src"] == {"https://real.com/p": "inline", "https://plain.com/z": "inline"}


def test_item_with_own_refs_is_not_overwritten():
    out = norm([{"type": "list", "reference_indexes": [4],
                 "list": [{"snippet": "a", "reference_indexes": [1]}, {"snippet": "b"}]}])
    assert out[0]["links"] == ["https://r1.com/"] and not out[0].get("link_src")
    assert out[1]["links"] == ["https://r1.com/"] and out[1]["link_src"]


def test_aio_txt_marks_list_level_links():
    res = {"aio": [{"text": "a", "links": ["https://r0.com/"], "link_src": {"https://r0.com/": "list"}},
                   {"text": "b", "links": ["https://r1.com/"]}], "organic": []}
    t = S.aio_text("q", res)
    assert "CITED: https://r0.com/ [list-level]" in t and "CITED: https://r1.com/\n" in t


def test_old_files_still_parse(tmp_path):
    import aio_audit as A
    for k, line in enumerate(("CITED: https://r0.com/ [list-level]", "CITED: https://r0.com/")):
        f = tmp_path / f"a{k}.txt"
        f.write_text(chr(10).join(["QUERY: q", "AIO:", "S1: hello world", line, ""]), encoding="utf-8")
        assert A.read_input(str(f))["groups"][0]["cited"] == ["https://r0.com/"]
