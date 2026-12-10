import os
import re

import pytest

from server import koray_server as K

SKILLS = os.path.join(os.path.dirname(__file__), "..", "..")


@pytest.fixture(autouse=True)
def fresh():
    K.STATE.clear()
    yield
    K.STATE.clear()


def _since(out):
    return re.search(r"since ([^)]+)\)", out).group(1)


def test_refusal_tells_a_resumed_session_what_to_do(tmp_path):
    K.start_path("brief", str(tmp_path))
    K.STATE.clear()  # a new server process
    out = K.run("workflow.py", ["steps", "brief"])
    for w in ("start_path first", "same path", "resum", ".koray/session.json"):
        assert w in out


def test_restart_start_path_keeps_the_lock(tmp_path):
    first = K.start_path("brief", str(tmp_path))
    K.STATE.clear()
    again = K.start_path("brief", str(tmp_path))
    assert "session: brief path" in again and _since(again) == _since(first)
    assert "start_path first" not in K.run("workflow.py", ["steps", "brief"])


def test_resume_with_a_different_path_is_refused(tmp_path):
    K.start_path("brief", str(tmp_path))
    K.STATE.clear()
    assert K.start_path("map", str(tmp_path)).startswith("REFUSED: this project is locked to the brief path")


@pytest.mark.parametrize("name", ["koray", "koray-brief", "koray-map", "koray-audit", "koray-expert"])
def test_skills_tell_resume(name):
    with open(os.path.join(SKILLS, name, "SKILL.md"), encoding="utf-8") as f:
        t = f.read()
    assert re.search(r"resumed or restarted session[^.]*start_path", t)
