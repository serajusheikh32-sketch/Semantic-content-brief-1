"""Plan #127 (2026-12-07): run with `python -I`, the validator ignored PYTHONUTF8, printed to the Windows code page
(cp1252) and crashed in layers.print_passes on '→'. conftest forces UTF-8, so these tests swap in a cp1252 stdout.
Written before the fix."""
import io
import json
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "scripts"))
import validate_brief  # noqa: E402
import validate_map  # noqa: E402

RES = [{"id": "K1", "status": "WARN", "detail": "row 2 → row 3 — moved"}]


def _cp1252_stdout(monkeypatch):
    out = io.TextIOWrapper(io.BytesIO(), encoding="cp1252")
    monkeypatch.setattr(sys, "stdout", out)
    return out


@pytest.mark.parametrize("mod", [validate_brief, validate_map])
def test_validate_brief_prints_on_cp1252_stdout(mod, monkeypatch, tmp_path):
    p = tmp_path / "brief.json"
    p.write_text(json.dumps({}), encoding="utf-8")
    monkeypatch.setattr(mod, "run_checks", lambda *a, **k: RES)
    out = _cp1252_stdout(monkeypatch)
    with pytest.raises(SystemExit) as e:
        mod.main([mod.__name__ + ".py", str(p)])
    assert e.value.code == 0
    out.flush()
    assert "row 2 → row 3 — moved" in out.buffer.getvalue().decode("utf-8")
