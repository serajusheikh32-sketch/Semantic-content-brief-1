import os
import sys

S = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts")
sys.path.insert(0, S)
sys.path.insert(0, os.path.join(S, "research"))


def test_kd_group_header_row_is_not_a_term():
    """ISSUE-133: a KD Terms group header row (only Term and Found in filled) is not a term."""
    import koray_handoff as KH
    from md_to_xlsx import parse
    md = ("| # | Term | Found in | Definition | Importance (1–10) |\n|---|---|---|---|---|\n"
          "| 1 | **Places on the route** | a.com | | |\n"
          "| 2 | Namche Bazaar | a.com | Sherpa town at 3,440 m | 9 |\n"
          "| 3 | **Preparation** | b.com | Getting fit before the trek | 8 |\n")
    terms = KH.kd_terms(parse(md))["Terms"]
    assert [t["Item"] for t in terms] == ["Namche Bazaar", "Preparation"]
    assert terms[0]["Group"] == "Places on the route"
