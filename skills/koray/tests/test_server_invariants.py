"""koray-seo 3.0.0 changes how commands run, never what the plugin does: these pin the rule files and checks
(of 2.2.0; re-pinned on 2026-11-30 to the 3.1.0 files the user approved on 2026-11-27: U-93 reworded, U-228 new)."""
import asyncio
import hashlib
import json
import os
import re
import subprocess
import sys

import pytest

from server import koray_server as K

KORAY = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILLS = os.path.dirname(KORAY)
PLUGIN = os.path.dirname(SKILLS)
S = os.path.join(KORAY, "scripts")

LOCKED = {   # brief.md, koray_rules.txt and the lock re-based 2026-12-03 with the user's yes (ISSUE-92/93, bridge rules)
    os.path.join(SKILLS, "koray-brief", "references", "brief.md"): "f5345c843c603879",
    os.path.join(SKILLS, "koray-map", "references", "map.md"): "8a88e180a8dfa146",
    os.path.join(SKILLS, "koray-audit", "references", "audit.md"): "ff49b51e2bde805d",
    os.path.join(S, "koray_rules.txt"): "3946fb35b9db9fab",
    os.path.join(S, "koray_rules.lock"): "8018b9e65c378767",
}


def sh(*args):
    return subprocess.run([sys.executable, *args], capture_output=True, text=True, cwd=KORAY, timeout=300)


@pytest.mark.parametrize("path,prefix", LOCKED.items())
def test_locked_files_unchanged(path, prefix):
    assert hashlib.sha256(open(path, "rb").read()).hexdigest()[:16] == prefix


def test_rule_lock_matches():
    assert "the registry matches the lock" in sh(os.path.join(S, "rule_lock.py"), "status").stdout


def test_coverage_unchanged():
    out = sh(os.path.join(S, "check_coverage.py")).stdout
    assert "674 rules" in out and "0 problem(s)" in out


def test_workflow_and_layers_check():
    assert sh(os.path.join(S, "workflow.py"), "check").returncode == 0
    assert sh(os.path.join(S, "layers.py"), "check").returncode == 0


def _tools():
    return {t.name for t in asyncio.run(K.mcp.list_tools())}


def test_skill_names_tools():
    text = open(os.path.join(KORAY, "SKILL.md"), encoding="utf-8").read()
    for name in _tools():
        assert name in text, name


def test_agents_name_only_real_tools():
    names = _tools()
    for f in os.listdir(os.path.join(PLUGIN, "agents")):
        text = open(os.path.join(PLUGIN, "agents", f), encoding="utf-8").read()
        for t in re.findall(r"mcp__plugin_koray-seo_koray__(\w+)", text):
            assert t in names, f"{f}: {t}"
        if re.search(r'python "?\$S/', text.split("---", 2)[2]):
            assert "mcp__plugin_koray-seo_koray__run" in text, f"{f} runs scripts but cannot call run"


def test_mcp_json_points_to_server():
    cfg = json.load(open(os.path.join(PLUGIN, ".mcp.json")))
    args = cfg["mcpServers"]["koray"]["args"]
    assert args[0].endswith("skills/koray/server/koray_server.py")
    assert os.path.isfile(os.path.join(PLUGIN, args[0].replace("${CLAUDE_PLUGIN_ROOT}/", "")))


def test_version_3():
    assert json.load(open(os.path.join(PLUGIN, ".claude-plugin", "plugin.json")))["version"].startswith("3.")


@pytest.mark.parametrize("skill", ["koray-brief", "koray-map", "koray-audit", "koray-expert"])
def test_sub_skills_point_to_the_server(skill):
    text = open(os.path.join(SKILLS, skill, "SKILL.md"), encoding="utf-8").read()
    assert "start_path" in text and "run(script" in text


def test_plugin_description_not_longer_than_2_2_0():
    d = json.load(open(os.path.join(PLUGIN, ".claude-plugin", "plugin.json")))["description"]
    assert len(d) <= 309, len(d)
