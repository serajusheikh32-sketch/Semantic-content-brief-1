import json

import pytest

from server import koray_server as K


@pytest.fixture
def project(tmp_path):
    K.STATE.clear()
    K.start_path("brief", str(tmp_path))
    yield tmp_path
    K.STATE.clear()


def test_devtools_partial_needs_reason(project):
    assert K.devtools_record("example", "https://example.com/", "partial").startswith("REFUSED")


def test_devtools_reason_wording_refused(project):
    out = K.devtools_record("example", "https://example.com/", "full",
                            inferred={"centerpiece": "the price box ranks because Google likes it"})
    assert out.startswith("REFUSED") and "patterns only" in out


def test_devtools_record_written(project):
    d = project / "research-data" / "devtools"
    d.mkdir(parents=True)
    (d / "example-mobile.png").write_bytes(b"png")
    out = K.devtools_record("example", "https://example.com/", "full", observed={"h1_px": "312"},
                            inferred={"centerpiece": "price box sits first, a pattern several pages share"})
    rec = json.load(open(d / "visual-evidence.json"))["pages"][0]
    assert rec["status"] == "full" and rec["evidence"] in out and rec["files"][0]["sha256"]
