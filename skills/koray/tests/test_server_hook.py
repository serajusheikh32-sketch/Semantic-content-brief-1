import json
import os
import subprocess
import sys

import pytest

GUARD = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))),
                     "hooks", "guard.py")


def guard(tool, **inp):
    p = subprocess.run([sys.executable, GUARD], input=json.dumps({"tool_name": tool, "tool_input": inp}),
                       capture_output=True, text=True, timeout=30)
    return p.returncode, p.stderr


BLOCK = [
    ("Bash", {"command": "cd /p && mv old.json " + "ledger" + ".json"}),
    ("Bash", {"command": "ls; rm -f " + "ids" + ".json"}),
    ("Edit", {"file_path": "/p/ledger.json", "old_string": "a", "new_string": "b"}),
    ("Write", {"file_path": r"C:\p\evidence\evidence.json", "content": "{}"}),
    ("Bash", {"command": 'python $S/research/record_step.py ledger.json 3.2 "x" true "n"'}),
    ("Bash", {"command": 'python "C:/Users/S/.claude/plugins/koray-seo/skills/koray/scripts/workflow.py" next brief l.json'}),
    ("Bash", {"command": r"echo {} > C:\p\ids.json"}),
    ("Bash", {"command": "python -c \"import json;open('ledger.json','w')\""}),
    ("Bash", {"command": "sed -i s/a/b/ ledger.json"}),
]
ALLOW = [
    ("Bash", {"command": "python3 - <<'EOF'\nimport shutil\nshutil.move(a, b)  # records: " + "session" + ".json\nEOF"}),
    ("Bash", {"command": "grep -n 'copy of the " + "ledger" + ".json' notes.md"}),
    ("Bash", {"command": "cat ledger.json"}),
    ("Bash", {"command": "grep -c S1 aio.txt"}),
    ("Write", {"file_path": "/p/notes.md", "content": "x"}),
    ("Write", {"file_path": "/p/brief.json", "content": "{}"}),
    ("Read", {"file_path": "/p/ledger.json"}),
]


@pytest.mark.parametrize("tool,inp", BLOCK)
def test_blocked(tool, inp):
    code, err = guard(tool, **inp)
    assert code == 2 and err.strip()


@pytest.mark.parametrize("tool,inp", ALLOW)
def test_allowed(tool, inp):
    assert guard(tool, **inp)[0] == 0
