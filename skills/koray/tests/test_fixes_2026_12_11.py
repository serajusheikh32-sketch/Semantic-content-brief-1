"""ISSUE-17 (2026-12-07): number words are numbers; a footer div is not page text."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "scripts"))
import aio_audit as AA  # noqa: E402


def _page(html, tmp_path):
    f = tmp_path / "p.html"
    f.write_text(html, encoding="utf-8")
    return AA.load_page("https://x.invalid/p", {"https://x.invalid/p": str(f)})


def test_number_words_read_as_numbers():
    n = AA.norm_numbers("It costs forty-five hundred to sixty-five hundred dollars, or two thousand five hundred more.")
    assert {"4500", "6500", "2500"} <= n
    assert AA.norm_numbers("Call one of the three agents") == set()  # small common words are not numbers
    assert "4500" in AA.norm_numbers("It costs $4,500 per year")


def test_digits_vs_words_no_false_drift(tmp_path):
    body = "<h1>Price</h1><p>The crown costs $4,500 to $6,500 in most clinics across the whole country today.</p>" + \
        "<p>Other words fill the page here so that it reads like a real page for the readers.</p>"
    pg = _page(f"<html><body>{body}</body></html>", tmp_path)
    s = "The crown costs forty-five hundred to sixty-five hundred dollars in most clinics across the whole country."
    d = AA.block_details(pg, 1, s)
    assert d["numbers_not_in_source"] == "" and d["drift_hint"] == ""
    s2 = "The crown costs $4,500 to $6,500 in most clinics across the whole country."
    pg2 = _page("<html><body><h1>Price</h1><p>The crown costs forty-five hundred to sixty-five hundred dollars in most "
                "clinics across the whole country today.</p></body></html>", tmp_path)
    assert AA.block_details(pg2, 1, s2)["numbers_not_in_source"] == ""


def test_footer_div_words_not_counted(tmp_path):
    main = "<h1>Title</h1><p>" + "word " * 20 + "</p>"
    foot = "<div class='site-footer'><p>" + "foot " * 100 + "</p></div>"
    pg = _page(f"<html><body>{main}{foot}</body></html>", tmp_path)
    assert pg["words"] == 21
    pg = _page(f"<html><body>{main}<div id='footer'><p>{'foot ' * 100}</p></div></body></html>", tmp_path)
    assert pg["words"] == 21
    # a class that only starts with footer- is main content, not cut
    pg = _page(f"<html><body>{main}<div class='footer-note-x'><p>{'keep ' * 10}</p></div></body></html>", tmp_path)
    assert pg["words"] == 31
