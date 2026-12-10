"""ISSUE-30 / ISSUE-35 (ISSUE-LOG.md): competitor page text and the suggested cut. Written before the fix."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "scripts", "research"))
import research_tools as RT  # noqa: E402


def cut(tmp_path, text):
    p = tmp_path / "page.txt"
    p.write_text(text, encoding="utf-8")
    return RT.article_lines(str(p))


def test_heading_with_line_break_keeps_text():
    text, _ = RT.html_to_text("<h1>T</h1><h2 class='x'>\n Departures &amp; Availability </h2><p>a</p>"
                              "<h3><br>Note</h3><p>b</p><h3> </h3><p>c</p>")
    lines = text.splitlines()
    assert "[H2] Departures & Availability" in lines
    assert "[H3] Note" in lines
    assert not any(ln.strip() in ("[H1]", "[H2]", "[H3]") for ln in lines)


def test_form_and_footer_cut(tmp_path):
    h = ("<h1>Trek</h1><p>Main text.</p><form><label>Name *</label><select><option>Afghanistan</option>"
         "<option>Zimbabwe</option></select></form><p>More text.</p><footer><p>Copyright Footer Co</p></footer>")
    text, _ = RT.html_to_text(h)
    assert "Afghanistan" not in text and "Name *" not in text
    body = "\n".join(cut(tmp_path, text))
    assert "Main text." in body and "More text." in body
    assert "Footer Co" not in body


def test_enquiry_heading_before_faq_keeps_faq(tmp_path):
    lines = cut(tmp_path, "TITLE: t\n[H1] Trek\nIntro.\n[H2] Make an Enquiry\n- Name *\n- Email *\n"
                          "[H2] FAQ\n[H3] Is it hard?\nYes.\n")
    assert "[H2] FAQ" in lines and "Yes." in lines
    assert "- Name *" not in lines and "[H2] Make an Enquiry" not in lines


def test_calendar_section_skipped(tmp_path):
    lines = cut(tmp_path, "TITLE: t\n[H1] Trek\nIntro.\n[H2] Upcoming Departure Dates\n- January\n- February\n"
                          "[H3] March 2027\nBook Now\n[H2] Preparation\nTrain well.\n")
    assert "- January" not in lines and "[H3] March 2027" not in lines
    assert "[H2] Preparation" in lines and "Train well." in lines


def test_quoted_angle_bracket_attribute():
    text, _ = RT.html_to_text('<div x-data="{ if ($refs.content.scrollHeight > 600) open = true }">Text</div>')
    assert text.splitlines()[1:] == ["Text"]
