import pytest

from server.session import PathLockError, Session


def make(tmp_path):
    return Session(str(tmp_path / ".koray" / "session.json"))


def test_start_then_current(tmp_path):
    s = make(tmp_path)
    s.start("brief", str(tmp_path))
    assert s.current()["path"] == "brief"


def test_second_path_refused(tmp_path):
    s = make(tmp_path)
    s.start("brief", str(tmp_path))
    with pytest.raises(PathLockError, match="brief"):
        make(tmp_path).start("map", str(tmp_path))


def test_reset_allows_switch(tmp_path):
    s = make(tmp_path)
    s.start("brief", str(tmp_path))
    assert s.start("audit", str(tmp_path), reset=True)["path"] == "audit"


def test_same_path_twice_ok(tmp_path):
    s = make(tmp_path)
    first = s.start("map", str(tmp_path))
    assert s.start("map", str(tmp_path))["started"] == first["started"]


def test_unknown_path_refused(tmp_path):
    with pytest.raises(PathLockError):
        make(tmp_path).start("blog", str(tmp_path))


def test_require_without_start(tmp_path):
    with pytest.raises(PathLockError, match="start_path first"):
        make(tmp_path).require()
