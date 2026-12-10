import os
import subprocess
import sys


def test_suite_runs_children_in_utf8_mode():
    assert os.environ.get("PYTHONUTF8") == "1"
    r = subprocess.run([sys.executable, "-c", "print('—·')"], capture_output=True,
                       text=True, encoding="utf-8")
    assert r.stdout.strip() == "—·", r.stderr
