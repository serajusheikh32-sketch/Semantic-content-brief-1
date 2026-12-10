"""How much of a problem list a check prints (2026-11-03, user's request: every FAIL in full in one run, so a brief is not
fixed twenty problems at a time). FULL is the default; `validate_brief.py --short` turns the old short lists back on."""
FULL = True


def cut(xs, n):
    """The list to print: all of it, or its first n items with --short."""
    xs = list(xs)
    return xs if FULL else xs[:n]


def more_at(n):
    """The length above which a check says '… N more': never in a full run."""
    return 10 ** 9 if FULL else n


def whole(v):
    """A whole number from a brief field, or 0: a value that is no number is a finding of its own check, never a crash."""
    return int(v) if str(v).isdigit() else 0
