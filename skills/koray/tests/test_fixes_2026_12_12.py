import pytest

from test_server_hook import guard


@pytest.mark.parametrize("cmd", ['python "$S/scratch_tmp.py"', "python $R/mine.py", "python $S/nope/x.py"])
def test_scratch_script_under_S_is_allowed(cmd):
    assert guard("Bash", command=cmd)[0] == 0


@pytest.mark.parametrize("cmd", ["python $S/ledger.py", 'python "$S/research/koray_handoff.py"', "python ${S}/workflow.py"])
def test_real_koray_script_under_S_still_blocked(cmd):
    assert guard("Bash", command=cmd)[0] == 2
