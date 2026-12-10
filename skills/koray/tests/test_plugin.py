"""koray-seo plugin structure (2026-10-30): orchestrator + sub-skills + agents around one shared core.

These tests guard what the single skill did not have: the routing, the sub-skills' names, the agents' limits (they never
write the ledger), the --layer passes of workflow.py, and the word-for-word home of every former SKILL.md section.
"""
import glob
import json
import os
import re
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
CORE = os.path.dirname(HERE)                       # skills/koray
S = os.path.join(CORE, "scripts")
PLUGIN = os.path.dirname(os.path.dirname(CORE))    # plugin root

def path_doc(name):
    """2026-11-14: each path's procedure lives in its own skill folder (koray-brief, koray-map, koray-audit)."""
    return os.path.join(os.path.dirname(os.path.dirname(S)), {"brief.md": "koray-brief", "map.md": "koray-map", "audit.md": "koray-audit"}[name],
                        "references", name)

SUBS = ("koray-map", "koray-brief", "koray-audit", "koray-expert")
AGENTS = ("aio-analyst", "competitor-reader", "topic-researcher", "citation-analyst", "brief-verifier", "cold-reader")
in_plugin = os.path.exists(os.path.join(PLUGIN, ".claude-plugin", "plugin.json"))


def front(path):
    text = open(path, encoding="utf-8").read()
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    return (m.group(1) if m else ""), text


def wf(*args):
    return subprocess.run([sys.executable, os.path.join(S, "workflow.py"), *args], capture_output=True, text=True,
                          encoding="utf-8")


@unittest.skipUnless(in_plugin, "runs inside the koray-seo plugin layout only")
class PluginLayout(unittest.TestCase):
    def test_manifest(self):
        m = json.load(open(os.path.join(PLUGIN, ".claude-plugin", "plugin.json"), encoding="utf-8"))
        self.assertEqual(m["name"], "koray-seo")
        self.assertRegex(m["version"], r"^\d+\.\d+\.\d+$")

    def test_every_sub_skill_exists_and_points_to_the_core(self):
        for name in SUBS:
            fm, text = front(os.path.join(PLUGIN, "skills", name, "SKILL.md"))
            self.assertIn(f"name: {name}", fm)
            desc = re.search(r"^description: (.*)$", fm, re.M).group(1)
            self.assertLessEqual(len(desc.encode("utf-8")), 1024, name)
            self.assertIn("Load the `koray` skill first", text, name)
            self.assertIn("$S/", text, name)

    def test_orchestrator_routes_to_each_sub_skill(self):
        _, text = front(os.path.join(CORE, "SKILL.md"))
        for name in ("koray-map", "koray-brief", "koray-audit", "koray-expert"):
            self.assertIn(name, text)
        self.assertLess(len(text), 12000, "the orchestrator stays thin; detail lives in references/")

    def test_agents_never_write_the_ledger(self):
        for name in AGENTS:
            fm, text = front(os.path.join(PLUGIN, "agents", f"{name}.md"))
            self.assertIn(f"name: {name}", fm)
            self.assertIn("tools:", fm)
            self.assertIn("<example>", fm)
            self.assertRegex(text, r"never touch the ledger|change nothing", name)
            body = text.split("---", 2)[2]
            for forbidden in ("record_step.py", "workflow.py\" close", "ledger.py\" add", "rule_lock.py", "build_brief.py"):
                self.assertNotIn(forbidden, body, f"{name} must not run {forbidden}")

    def test_brief_verifier_cannot_edit(self):
        fm, _ = front(os.path.join(PLUGIN, "agents", "brief-verifier.md"))
        tools = re.search(r"^tools: (.*)$", fm, re.M).group(1)
        self.assertNotIn("Write", tools)
        self.assertNotIn("Edit", tools)

    def test_brief_names_its_agents_at_their_phases(self):
        _, text = front(os.path.join(PLUGIN, "skills", "koray-brief", "SKILL.md"))
        for needle in ("B4", "competitor-reader", "B5", "topic-researcher", "B3", "citation-analyst", "Step 7", "brief-verifier", "--layer koray",
                       "--layer expert", "Agents never touch the ledger"):
            self.assertIn(needle, text)


class LayerPasses(unittest.TestCase):
    """workflow.py step … --layer koray|expert (2026-10-30). Without --layer the output is unchanged."""

    def test_koray_pass_holds_expert_only_lines_and_block(self):
        out = wf("step", "brief", "3.0c", "--layer", "koray").stdout
        self.assertIn("Koray rules", out)
        self.assertNotIn("AIO / LLM expert rules", out)
        self.assertNotIn("Expert layer (U-138)", out)
        self.assertIn("held for the expert pass", out)

    def test_expert_pass_prints_only_the_expert_block(self):
        out = wf("step", "brief", "5", "--layer", "expert").stdout
        self.assertIn("AIO / LLM expert rules", out)
        self.assertNotIn("--- Koray rules", out)

    def test_no_layer_prints_both_as_before(self):
        out = wf("step", "brief", "5").stdout
        self.assertIn("--- Koray rules", out)
        self.assertIn("AIO / LLM expert rules", out)
        self.assertNotIn("held for the expert pass", out)

    def test_bad_layer_is_refused(self):
        self.assertNotEqual(wf("step", "brief", "5", "--layer", "both").returncode, 0)
        self.assertEqual(wf("phases", "brief", "--layer", "koray").returncode, 2)

    def test_koray_pass_is_shorter(self):
        full, kor = wf("step", "brief", "5").stdout, wf("step", "brief", "5", "--layer", "koray").stdout
        self.assertLess(len(kor), len(full))


class FormerSkillSections(unittest.TestCase):
    """Every section of the single skill's SKILL.md lives word for word in one reference file."""

    HOMES = {
        "## First question — always": "run-protocol.md", "## How to ask": "run-protocol.md", "## Gates": "run-protocol.md",
        "## Live data by API (U-125)": "live-data.md", "## One rule list": "rule-list.md",
        "## Where the rule details live": "rule-list.md", "## Project folder": "data-intake.md",
        "## Data intake protocol — every time data arrives": "data-intake.md",
        "## What each Custom GPT holds, and where each part goes": "data-intake.md",
        "## The three filters (lecture 16) — all three, never two": "data-intake.md",
        "## The three types (lecture 19) — from the entity class": "data-intake.md",
        "## Reference files": "files-and-scripts.md", "## Scripts": "files-and-scripts.md",
    }

    def test_each_section_has_its_home(self):
        for head, f in self.HOMES.items():
            text = open(os.path.join(CORE, "references", f), encoding="utf-8").read()
            self.assertIn(head, text, f)

    def test_workflow_files_point_to_the_new_homes(self):
        for f, needle in (("brief.md", "references/data-intake.md"), ("map.md", "references/data-intake.md"),
                          ("audit.md", "references/live-data.md")):
            head = open(path_doc(f), encoding="utf-8").read()[:600]
            self.assertIn(needle, head)


if __name__ == "__main__":
    unittest.main()


class PathsKeepTheirOwnFolders(unittest.TestCase):
    """2026-11-14 (the user's request): a brief reads only koray-brief/, a map only koray-map/, an audit only koray-audit/.
    The user's plugins are copied into the brief's and the map's folder; the copies' plugin sections must stay identical."""

    SK = os.path.dirname(CORE)
    SHARED = ("serp-analyzer.md", "context-perspective-analyzer.md", "attributes-triples.md", "kd-terms.md",
              "frame-semantics.md", "keyword-segregator.md")

    def plugin_block(self, path):
        text = open(path, encoding="utf-8").read()
        i = text.find("## The user's plugin:")
        if i < 0:  # Context & Perspective and Frame Semantics are the plugin from top to bottom: the whole file must match
            return text
        j = text.find("\n## ", i + 5)
        return text[i: j if j > 0 else len(text)]

    def test_plugin_copies_do_not_drift(self):
        for f in self.SHARED:
            b = self.plugin_block(os.path.join(self.SK, "koray-brief", "references", "research", f))
            m = self.plugin_block(os.path.join(self.SK, "koray-map", "references", "research", f))
            self.assertEqual(b, m, f"{f}: the brief's and the map's copy of the plugin differ - change both")

    def test_each_path_owns_its_files(self):
        ex = lambda *p: os.path.exists(os.path.join(self.SK, *p))  # noqa: E731
        self.assertTrue(ex("koray-brief", "references", "brief.md") and ex("koray-map", "references", "map.md")
                        and ex("koray-audit", "references", "audit.md"))
        for f in ("brief.md", "map.md", "audit.md", "research"):
            self.assertFalse(ex("koray", "references", f), f"{f} must not sit in the shared core")
        self.assertTrue(ex("koray-map", "references", "research", "ontology-builder.md"))
        self.assertFalse(ex("koray-brief", "references", "research", "ontology-builder.md"))   # map only
        brief_readme = open(os.path.join(self.SK, "koray-brief", "references", "research", "README.md"), encoding="utf-8").read()
        self.assertNotIn("ontology-builder.md", brief_readme)
        self.assertIn("12 steps", brief_readme)
        self.assertIn("ontology-builder.md", open(os.path.join(self.SK, "koray-map", "references", "research", "README.md"), encoding="utf-8").read())

    def test_brief_agents_read_only_the_briefs_copy(self):
        for a in ("competitor-reader", "topic-researcher"):
            text = open(os.path.join(PLUGIN, "agents", a + ".md"), encoding="utf-8").read()
            self.assertIn('B="$(dirname "$K")/koray-brief/references/research"', text)
            self.assertNotIn("koray-map", text.replace("never read the map's folder", ""))

    def test_sub_skills_name_their_own_folder_only(self):
        for skill, own in (("koray-brief", "koray-brief/"), ("koray-map", "koray-map/"), ("koray-audit", "koray-audit/")):
            text = open(os.path.join(self.SK, skill, "SKILL.md"), encoding="utf-8").read()
            self.assertIn("This path reads only its own folder", text)
            self.assertIn(own, text)
