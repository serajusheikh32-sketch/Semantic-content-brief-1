"""ISSUE-111 (K207 counted only queries in a row) and the K230 s_line regression (ISSUE-LOG.md). Written before the fix."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "scripts"))
import citation_audit  # noqa: E402
import expert_checks as X  # noqa: E402

SYN = {"name": "synthetic (Qforia, 2026-12-01)", "kind": "query"}


def led(*sources):
    return {"sources": [dict(s, items=[{"text": t, "placed_in": w} for t, w in its]) for s, its in sources]}


def test_k207_update_row_kept_from_live_page_passes():
    ledger = led((SYN, [("ebc in january", "6"), ("is january cold", "14")]))
    assert X.fanout_problems(ledger, 20, real_rows={"6", "14"}) == []


def test_k207_aio_sentence_in_row_counts_as_real():
    ledger = led((SYN, [("ebc in january", "7")]),
                 ({"name": "AI Overview (Google, 2026-12-01)", "kind": "aio"}, [("January is cold.", "7")]))
    assert X.fanout_problems(ledger, 20) == []


def test_k207_new_row_with_only_synthetic_still_fails():
    ledger = led((SYN, [("ebc in january", "5")]),
                 ({"name": "AI Overview (Google, 2026-12-01)", "kind": "aio"}, [("January is cold.", "7")]))
    p = X.fanout_problems(ledger, 20, real_rows={"6"})
    assert p and "5" in p[-1]


def audit(tmp_path, drop):
    fields = [f for f in citation_audit.FIELDS if f != drop]
    line = {f: "x" for f in fields}
    d = {"fields": fields, "audits": [{"engine": e, "lines": [line]} for e in X.CITATION_ENGINES]}
    p = tmp_path / "audit.json"
    p.write_text(json.dumps(d), encoding="utf-8")
    return X.citation_audit_problems({"file": str(p)})


def test_k230_old_audit_without_s_line_passes(tmp_path):
    ok, msg = audit(tmp_path, "s_line")
    assert ok, msg


def test_k230_other_missing_field_still_fails(tmp_path):
    ok, msg = audit(tmp_path, "answer_line")
    assert not ok and "answer_line" in msg
