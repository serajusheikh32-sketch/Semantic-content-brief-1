"""2026-12-10: one flagged sentence lets the Fix step rewrite its whole paragraph (D13); its numbers stay."""
import test_koray as TK  # noqa: F401  puts the scripts folder on the path
import draft_check as D

PARA = ("Lukla is a town in Nepal. It has one airport at 2,860 m. The airport is very nice and good. "
        "Flights leave in the morning.")
OTHER = "Namche is a market town. Trekkers rest there for a day."
DRAFT = f"# Lukla\n\n## Airport\n\n{PARA}\n\n{OTHER}\n"
QUOTES = ["The airport is very nice and good."]
NEW = ("Trekkers start in Lukla, a Nepali town whose single airport sits at 2,860 m. "
       "Planes take off early, before the wind picks up.")


def d13(after):
    return D.fix_check(D.read_markdown(DRAFT), D.read_markdown(after), QUOTES)["D13"]


def test_whole_paragraph_of_a_flagged_sentence_may_be_rewritten():
    ok, msg, _ = d13(DRAFT.replace(PARA, NEW))
    assert ok, msg


def test_unflagged_paragraph_in_the_same_section_stays_locked():
    ok, msg, _ = d13(DRAFT.replace(PARA, NEW).replace(OTHER, "Namche has a market. Trekkers rest there for a day."))
    assert not ok and "changed without a finding: 'Namche is a market town." in msg


def test_number_lost_in_a_paragraph_rewrite_fails():
    ok, msg, _ = d13(DRAFT.replace(PARA, NEW.replace(" at 2,860 m", " high in the hills")))
    assert not ok and "number lost in a paragraph rewrite: 'It has one airport at 2,860 m." in msg
