#!/usr/bin/env python3
"""Regression tests for the Koray skill: every test breaks one thing on purpose and expects the scripts to refuse.

Run:  python tests/test_koray.py            (from the skill folder; writes tests/RESULTS.txt)
Each test builds its own small files in a temp folder. Nothing here touches koray_rules.txt.
"""
import csv
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import contextlib
import io
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
S = os.path.join(os.path.dirname(HERE), "scripts")

def path_doc(name):
    """2026-11-14: each path's procedure lives in its own skill folder (koray-brief, koray-map, koray-audit)."""
    return os.path.join(os.path.dirname(os.path.dirname(S)), {"brief.md": "koray-brief", "map.md": "koray-map", "audit.md": "koray-audit"}[name],
                        "references", name)

sys.path.insert(0, S)
import ledger as L  # noqa: E402
import validate_brief as VB  # noqa: E402
import validate_map as VM  # noqa: E402

ALL_GPTS = list(L.COMPONENTS)


def write_csv(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows(rows)


class Base(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.up = os.path.join(self.d, "uploads")
        os.makedirs(self.up)
        L.UPLOADS_DIR = self.up
        self.led = os.path.join(self.d, "led.json")
        self.cli("init", self.led, "--site", "x.com", "--mode", "brief", "--page", "/ebc/")

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def cli(self, *args, ok=True):
        r = subprocess.run([sys.executable, os.path.join(S, "ledger.py"), *args], capture_output=True, text=True,
                           env={**os.environ, "KORAY_UPLOADS": self.up})
        if ok:
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r

    def load(self):
        return json.load(open(self.led, encoding="utf-8"))

    def save(self, led):
        json.dump(led, open(self.led, "w", encoding="utf-8"))

    def finish(self, led, skip_gpts=True):
        """Place and filter everything, record every step, waive every GPT — so that only the thing under test can fail."""
        for s in led["sources"]:
            for it in s["items"]:
                it["placed_in"] = it.get("placed_in") or "2"
                for f in ("prominence", "popularity", "relevance"):
                    it[f], it[f + "_evidence"] = "yes", "e"
                it["type"] = it.get("type") or "Root"
        if skip_gpts:
            led["missing_inputs"] = [{"input": g, "effect": "test"} for g in ALL_GPTS]
        led.setdefault("competitors", [])
        led["steps_done"] = [{"id": i, "step": "t", "done": True} for i in L.REQUIRED_STEPS["brief"]]
        return led

    def problems(self, led=None, rows=10):
        return L.gate_problems(led or self.load(), nrows=rows)[0]

    def assertProblem(self, text, probs):
        self.assertTrue(any(text in p for p in probs), f"expected a problem containing '{text}', got: {probs}")


class Intake(Base):
    def test_clean_ledger_passes(self):
        f = os.path.join(self.up, "q.csv"); write_csv(f, [["Query"], ["a"], ["b"]])
        self.cli("add", self.led, "--name", "Autosuggest", "--kind", "query", "--file", f)
        led = self.finish(self.load()); self.save(led)
        self.assertEqual(self.problems(), [])

    def test_one_of_1000_queries_unplaced(self):
        f = os.path.join(self.up, "q.csv"); write_csv(f, [["Query"]] + [[f"q{i}"] for i in range(1000)])
        self.cli("add", self.led, "--name", "Keywords", "--kind", "query", "--file", f)
        led = self.finish(self.load()); led["sources"][0]["items"][784]["placed_in"] = ""; self.save(led)
        self.assertProblem("1 item(s) have no placement", self.problems())

    def test_uploaded_file_never_registered(self):
        open(os.path.join(self.up, "forgotten.txt"), "w").write("x\n")
        led = self.finish(self.load()); self.save(led)
        self.assertProblem("uploaded file 'forgotten.txt' is not in the ledger", self.problems())

    def test_double_space_file_name_still_matches(self):
        # 2026-10-16: an upload named "N Grams ... Families  .xlsx" (two spaces) stayed "not in the ledger" after it was added.
        f = os.path.join(self.up, "N Grams  Families .csv"); write_csv(f, [["Query"], ["ebc age limit"]])
        self.cli("add", self.led, "--name", "Keywords", "--kind", "query", "--file", f)
        led = self.finish(self.load()); self.save(led)
        self.assertFalse([p for p in self.problems() if "is not in the ledger" in p])

    def test_second_sheet_ignored(self):
        from openpyxl import Workbook
        wb = Workbook(); wb.active.title = "PAA"; wb.active.append(["Q"]); wb.active.append(["a?"])
        w2 = wb.create_sheet("Related"); w2.append(["Q"]); w2.append(["b"])
        f = os.path.join(self.up, "serp.xlsx"); wb.save(f)
        self.assertNotEqual(self.cli("add", self.led, "--name", "PAA", "--kind", "query", "--file", f, ok=False).returncode, 0)
        self.cli("add", self.led, "--name", "PAA", "--kind", "query", "--file", f, "--sheet", "PAA")
        led = self.finish(self.load()); self.save(led)
        self.assertProblem("section 'Related'", self.problems())

    def test_same_query_two_pages_both_kept(self):
        f = os.path.join(self.up, "gsc.csv"); write_csv(f, [["Query", "Page", "Clicks"], ["ebc cost", "/a/", 5], ["ebc cost", "/b/", 9]])
        self.cli("add", self.led, "--name", "GSC Queries", "--kind", "query", "--file", f, "--col", "Query", "--meta", "Page,Clicks")
        self.assertEqual(len(self.load()["sources"][0]["items"]), 2)

    def test_same_query_two_pages_unread_columns_flagged(self):
        f = os.path.join(self.up, "gsc.csv"); write_csv(f, [["Query", "Page"], ["ebc cost", "/a/"], ["ebc cost", "/b/"]])
        self.cli("add", self.led, "--name", "GSC Queries", "--kind", "query", "--file", f, "--col", "Query")
        led = self.finish(self.load()); self.save(led)
        self.assertProblem("repeat an item but differ in ['Page']", self.problems())

    def test_blank_item_column_with_data(self):
        f = os.path.join(self.up, "k.csv"); write_csv(f, [["Query", "Volume"], ["a", 1], ["", 300]])
        self.cli("add", self.led, "--name", "Keywords", "--kind", "query", "--file", f, "--col", "Query")
        led = self.finish(self.load()); self.save(led)
        self.assertProblem("rows have data but an empty item column (file rows 3)", self.problems())

    def test_physical_row_numbers_survive_blank_lines(self):
        f = os.path.join(self.up, "k.csv"); open(f, "w").write("Keyword,Volume\ncost,100\n\nduration,200\n")
        _, rows = L.read_table(f)
        self.assertEqual([r["__row__"] for r in rows], [2, 4]); self.assertEqual(L.READ_INFO["empty_rows"], 1)

    def test_duplicate_headers_and_extra_cells_kept(self):
        f = os.path.join(self.up, "k.csv"); open(f, "w").write("K,V,V\na,1,2,EXTRA\n")
        h, rows = L.read_table(f)
        self.assertEqual(h, ["K", "V", "V (2)", "extra col 4"]); self.assertEqual(rows[0]["extra col 4"], "EXTRA")

    def test_comma_in_text_file_is_not_a_column_break(self):
        f = os.path.join(self.up, "n.txt"); open(f, "w").write("best time, spring and autumn\nlukla flight\n")
        _, rows = L.read_table(f)
        self.assertEqual([r["item"] for r in rows], ["best time, spring and autumn", "lukla flight"])

    def test_gpt_source_without_split(self):
        f = os.path.join(self.up, "ng.list"); open(f, "w").write("lukla flight\n")
        self.cli("add", self.led, "--name", "SERP Analysis: N-grams", "--kind", "ngram", "--file", f)
        led = self.finish(self.load()); self.save(led)
        self.assertProblem("not read from a split file", self.problems())

    def test_aio_sources_added_whole_need_no_split(self):
        # ISSUE-02 (2026-12-02): step 3.0e adds the serp_fetch AI Overview files with `add`; every line is counted there.
        s, u, q = (os.path.join(self.up, n) for n in ("x-aio.txt", "cited.txt", "fanout.csv"))
        open(s, "w").write("AIO:\nOne fact here. Two facts here.\nCITED:\nhttps://a.com/x\n")
        open(u, "w").write("https://a.com/x\nhttps://b.com/y\n")
        write_csv(q, [["Query"], ["ebc cost"], ["ebc time"]])
        self.cli("add", self.led, "--name", "AI Overview: Sentences — test", "--kind", "aio", "--file", s, "--sentences")
        self.cli("add", self.led, "--name", "AI Overview: Cited URLs — test", "--kind", "page", "--file", u)
        self.cli("add", self.led, "--name", "AI Overview: Fan-out queries — test", "--kind", "query", "--file", q, "--col", "Query")
        led = self.finish(self.load()); self.save(led)
        self.assertFalse([x for x in self.problems() if "not read from a split file" in x])

    def test_two_gpt_files_do_not_overwrite_each_other(self):
        a, b = os.path.join(self.up, "first.md"), os.path.join(self.up, "second.md")
        open(a, "w").write("## N-grams\n- alpha\n"); open(b, "w").write("## N-grams\n- beta\n")
        out = os.path.join(self.d, "sec")
        self.cli("split", self.led, a, "--gpt", "SERP Analysis", "--out", out)
        self.cli("split", self.led, b, "--gpt", "SERP Analysis", "--out", out)
        files = sorted(os.listdir(out))
        self.assertEqual(len(files), 2)
        self.assertEqual({open(os.path.join(out, x)).read().strip() for x in files}, {"alpha", "beta"})

    def test_sixth_competitor_missing(self):
        self.cli("expect", self.led, "--competitors", "a.com,b.com")
        led = self.finish(self.load())
        led["missing_inputs"] = [m for m in led["missing_inputs"] if m["input"] != "Context & Perspective"]
        for comp, kind in L.COMPONENTS["Context & Perspective"]:
            led["sources"].append({"name": f"Context & Perspective: {comp} — a.com", "kind": kind, "file": "cp.md", "received": 1,
                                   "items": [{"item": "x", "placed_in": "Drop", "reason": "t"}]})
            led.setdefault("raw_files", []).append({"gpt": "Context & Perspective", "file": "cp.md", "sections": [
                {"title": comp, "path": comp, "rows": 1, "added_as": [f"Context & Perspective: {comp} — a.com"]}]})
        led.setdefault("ignored_files", [])
        self.save(led)
        probs = self.problems()
        self.assertProblem("nothing for competitor b.com", probs)
        self.assertFalse(any("competitor a.com" in p for p in probs))

    def test_required_step_missing(self):
        led = self.finish(self.load()); led["steps_done"] = [s for s in led["steps_done"] if s["id"] != "3.7"]; self.save(led)
        self.assertProblem("workflow steps not recorded in steps_done: ['3.7']", self.problems())

    def test_setup_rejected_in_brief(self):
        f = os.path.join(self.up, "q.csv"); write_csv(f, [["Query"], ["a"]])
        self.cli("add", self.led, "--name", "Autosuggest", "--kind", "query", "--file", f)
        led = self.load(); led["sources"][0]["items"][0]["placed_in"] = "SETUP"; led = self.finish(led); self.save(led)
        self.assertProblem("SETUP is a map placement", self.problems())

    def test_gsc_query_with_clicks_cannot_be_dropped_whatever_the_source_is_called(self):
        f = os.path.join(self.up, "g.csv"); write_csv(f, [["Query", "Clicks"], ["ebc cost", 12]])
        self.cli("add", self.led, "--name", "Google Search Console 2026", "--kind", "query", "--file", f, "--col", "Query", "--meta", "Clicks")
        led = self.load(); led["sources"][0]["items"][0].update(placed_in="Drop", reason="t"); led = self.finish(led); self.save(led)
        self.assertProblem("never dropped", self.problems())

    def test_confirmed_without_a_source(self):
        led = self.finish(self.load())
        led["missing_inputs"] = [m for m in led["missing_inputs"] if m["input"] != "AI Overview"]
        led["absent_components"] = [{"component": "AI Overview: Fan-out queries", "note": "t"}, {"component": "AI Overview: Cited URLs", "note": "t"}]
        led["sources"].append({"name": "AI Overview: Sentences", "kind": "aio", "file": "aio.txt", "received": 1, "items": [
            {"item": "s", "placed_in": "2", "eav": "e | a | v", "corroboration": "confirmed:"}]})
        self.save(led)
        self.assertProblem("names no source", self.problems())


class Registry(unittest.TestCase):
    def test_registry_is_intact(self):
        self.assertEqual(VM.registry_problems(), [])

    def test_changed_lecture_line_is_caught(self):
        d = tempfile.mkdtemp()
        try:
            for f in ("koray_rules.txt", "koray_rules.lock", "validate_map.py"):
                shutil.copy(os.path.join(S, f), d)
            p = os.path.join(d, "koray_rules.txt")
            t = open(p, encoding="utf-8").read().replace("Headings are direct questions", "Headings are statements", 1)
            open(p, "w", encoding="utf-8").write(t)
            r = subprocess.run([sys.executable, "-c", "import validate_map as v; print(v.registry_problems())"], cwd=d, capture_output=True, text=True)
            self.assertIn("LECTURE RULES CHANGED", r.stdout)
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def _copy(self, *names):
        d = tempfile.mkdtemp()
        for f in names:
            shutil.copy(os.path.join(S, f), d)
        return d

    def _problems(self, d):
        r = subprocess.run([sys.executable, "-X", "utf8", "-c", "import validate_map as v; print(v.registry_problems())"], cwd=d,
                           capture_output=True, text=True, encoding="utf-8")
        return r.stdout + r.stderr

    def _edit(self, path, old, new):
        t = open(path, encoding="utf-8").read()
        self.assertIn(old, t)
        open(path, "w", encoding="utf-8").write(t.replace(old, new, 1))

    def test_one_way_lock(self):
        """Lock v2 (2026-10-18, the user's option b): a rule may gain a script check, but no rule, wording, check,
        review-and-script rule or workflow step may be removed or weakened without the user's approval."""
        files = ("koray_rules.txt", "koray_rules.lock", "validate_map.py", "ledger.py", "rule_lock.py")
        rules = {r["id"]: r for r in VM.load_rules()}
        lec = next(r for r in rules.values() if r["id"].startswith("L") and not r["auto"])
        auto_u = next(r for r in rules.values() if r["id"].startswith("U-") and r["auto"])
        line = lambda r, enf: f"{r['id']} | {','.join(sorted(r['scope'], key='MBT'.index))} | {enf} | {r['text']}"  # noqa: E731
        cases = [
            (lambda d: self._edit(os.path.join(d, "koray_rules.txt"), line(lec, "review"), line(lec, "auto:K144")), None),
            (lambda d: self._edit(os.path.join(d, "koray_rules.txt"), line(auto_u, "auto:" + ",".join(auto_u["auto"])), line(auto_u, "review")),
             "ENFORCEMENT WEAKENED"),
            (lambda d: self._edit(os.path.join(d, "koray_rules.txt"), line(auto_u, "auto:" + ",".join(auto_u["auto"])) + "\n", ""), "RULE REMOVED"),
            (lambda d: self._edit(os.path.join(d, "koray_rules.txt"), auto_u["text"], auto_u["text"] + " Extra words."), "RULE TEXT CHANGED"),
            (lambda d: self._edit(os.path.join(d, "ledger.py"), '"3.0b", ', ""), "STEP REMOVED"),
            (lambda d: self._edit(os.path.join(d, "validate_map.py"), '    "U-69": ', '    "X-69": '), "left PARTIAL_AUTO"),
        ]
        for change, expect in cases:
            d = self._copy(*files)
            try:
                change(d)
                out = self._problems(d)
                if expect is None:
                    self.assertIn("[]", out, out)  # a lecture rule gaining a check is allowed
                else:
                    self.assertIn(expect, out)
            finally:
                shutil.rmtree(d, ignore_errors=True)

    def test_rule_lock_update_refuses_a_weakening(self):
        d = self._copy("koray_rules.txt", "koray_rules.lock", "validate_map.py", "ledger.py", "rule_lock.py")
        try:
            self._edit(os.path.join(d, "ledger.py"), '"3.0b", ', "")
            run = lambda *a: subprocess.run([sys.executable, "-X", "utf8", os.path.join(d, "rule_lock.py"), *a], cwd=d,  # noqa: E731
                                            capture_output=True, text=True, encoding="utf-8")
            r = run("update")
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("refused", r.stdout)
            self.assertEqual(run("approve", "--reason", "ok").returncode, 2)  # a reason in the user's words is required
            self.assertEqual(run("approve", "--reason", "user approved removing step 3.0b in chat").returncode, 0)
            self.assertIn("matches the lock", run("status").stdout)
            self.assertEqual(json.load(open(os.path.join(d, "koray_rules.lock"), encoding="utf-8"))["history"][-1]["action"], "approve")
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_empty_registry_is_rejected(self):
        d = tempfile.mkdtemp()
        try:
            p = os.path.join(d, "empty.txt"); open(p, "w").write("REGISTRY VERSION: x\n")
            self.assertTrue(any("empty or truncated" in x for x in VM.registry_problems(p)))
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_partial_auto_rules_stay_on_the_review_list(self):
        rules = VM.load_rules()
        self.assertIn("L19-01", VM.map_review_ids(rules))
        # 2026-11-03 (user's request, token cost): a brief rule a K check decides in part is read by the reviewer agent's
        # checklist (K164) on a reviewed brief, and on any other brief a fixed 30% sample of them is quoted (K99)
        cl = VB.checklist_ids(rules)
        self.assertIn("L74-01", cl)
        self.assertNotIn("L74-01", VB.brief_review_ids(rules))
        node = {"page": {"url": "/some/node/", "page_type": "Informational"}}
        money = {"page": {"url": "/some/node/", "page_type": "Commercial"}}
        s = set(VB.brief_review_ids(rules, node)) & set(cl)
        self.assertEqual(len(s), round(len(cl) * VB.REVIEW_SAMPLE))
        self.assertEqual(s, set(VB.brief_review_ids(rules, node)) & set(cl))     # fixed by the page, not by chance
        self.assertFalse(set(VB.brief_review_ids(rules, money)) & set(cl))
        ex = [r for r in VM.PARTIAL_AUTO if "extractions" in VM.PARTIAL_AUTO[r]]
        self.assertFalse(set(ex) & set(cl))   # their reading is the pairings, which the judges always get


def brief(faq="H3", q="H4", page_type="Commercial"):
    rows = [
        {"vector": "EBC Trek Package", "level": "H1", "zone": "MC", "steps": ["s"], "word_limit": 100},
        {"vector": "14-Day EBC Trek Package Overview", "level": "H2", "zone": "MC", "section": "Commercial", "word_limit": 100,
         "steps": ["Passage: state the duration, 14 days, in one sentence"]},
        {"vector": "EBC Trek Booking Steps", "level": "H2", "zone": "MC", "section": "Transactional", "steps": ["x"], "word_limit": 100},
        {"vector": "What Is Kala Patthar?", "level": "H2 (Contextual Border)", "zone": "BORDER", "section": "Informational", "steps": ["x"], "word_limit": 100},
        {"vector": "FAQs", "level": faq, "zone": "SC", "steps": ["x"], "word_limit": 50},
        {"vector": "What documents does the EBC trek need?", "level": q, "zone": "SC", "steps": ["x"], "word_limit": 50},
        {"vector": "Start Your Trek", "level": "H3", "zone": "SC", "outro": True, "steps": ["x"], "word_limit": 50}]
    return {"mode": "new", "page": {"url": "/ebc/", "page_type": page_type, "thesis": "The 14-day package is the standard way to reach Base Camp."},
            "rows": rows,
            "claims": [{"claim": "The trek takes 14 days.", "home_row": 2, "markers": ["14 days"]}],
            "facts": [{"entity": "EBC trek", "attribute": "duration", "value": "14 days", "status": "verified", "source": "ntb.gov.np", "last_checked": "2026-10-01", "publish": "state"}]}


def aio_ledger(page="/ebc/", mode="brief"):
    return {"mode": mode, "page": page, "site": "x.com", "gate": {}, "sources": [{"name": "AI Overview: Sentences", "kind": "aio", "items": [
        {"item": "The trek takes 14 days.", "placed_in": "2", "eav": "EBC trek | duration | 14 days", "corroboration": "confirmed: ntb.gov.np"}]}]}


class Brief(unittest.TestCase):
    def setUp(self):
        self._up = tempfile.mkdtemp(); L.UPLOADS_DIR = self._up  # an empty uploads folder: the sandbox's real uploads must not leak in

    def tearDown(self):
        shutil.rmtree(self._up, ignore_errors=True)

    def run_(self, b, led=None, final=False, ownership=None, links=None):
        return {r["id"]: (r["status"], r["detail"]) for r in VB.run_checks(b, ownership or {}, [], links, led if led is not None else aio_ledger(), VM.load_rules(), final)}

    def test_faqs_as_h2_breaks_L37_02(self):
        r = self.run_(brief(faq="H2", q="H3"))
        self.assertEqual(r["K20"][0], "FAIL"); self.assertEqual(r["K23"][0], "FAIL")

    def test_faqs_h3_with_h4_questions_passes(self):
        r = self.run_(brief())
        self.assertEqual((r["K20"][0], r["K23"][0], r["K109"][0]), ("PASS", "PASS", "PASS"))

    def test_article_has_no_faq_block(self):
        self.assertEqual(self.run_(brief(page_type="Informational"))["K23"][0], "FAIL")

    def test_commercial_heading_as_question(self):
        b = brief(); b["rows"][1]["vector"] = "What Is the EBC Trek Package?"
        self.assertEqual(self.run_(b)["K109"][0], "FAIL")

    def test_missing_word_limit(self):
        b = brief(); del b["rows"][2]["word_limit"]
        self.assertEqual(self.run_(b)["K76"][0], "FAIL")

    def test_aio_value_differs_from_fact_register(self):
        b = brief(); b["facts"][0]["value"] = "12 days"
        self.assertEqual(self.run_(b)["K111"][0], "FAIL")

    def test_passage_states_a_different_value(self):
        b = brief(); b["rows"][1]["steps"] = ["Passage: state that the duration is 99 days"]
        self.assertEqual(self.run_(b)["K111"][0], "FAIL")

    def test_aio_all_consistent_passes(self):
        self.assertEqual(self.run_(brief())["K111"][0], "PASS")

    def test_verified_fact_without_source(self):
        b = brief(); b["facts"][0]["source"] = ""
        self.assertEqual(self.run_(b)["F01"][0], "FAIL")

    def test_verified_is_not_publishable_without_a_decision(self):
        b = brief(); del b["facts"][0]["publish"]
        self.assertEqual(self.run_(b)["K119"][0], "FAIL")                                                              # no publication decision
        b = brief(); b["facts"][0].update(status="unverified", source="")
        led = aio_ledger(); led["sources"][0]["items"][0]["corroboration"] = "none found"
        self.assertIn("set publish to 'hold'", self.run_(b, led)["K119"][1])                                          # unverified value published
        b = brief(); b["facts"][0]["publish"] = "with conditions"
        self.assertEqual(self.run_(b)["K119"][0], "FAIL")                                                              # conditions missing
        b["facts"][0]["conditions"] = "standard itinerary from Lukla"
        self.assertEqual(self.run_(b)["K119"][0], "FAIL")                                                              # Passage step drops the conditions
        b["rows"][1]["steps"] = ["Passage: duration. Entity: EBC trek. Confirmed value: 14 days. Conditions: standard itinerary from Lukla. State it with them."]
        self.assertEqual(self.run_(b)["K119"][0], "PASS")
        b = brief(); b["facts"][0]["publish"] = "hold"
        self.assertEqual(self.run_(b)["K119"][0], "FAIL")                                                              # held value written as definitive
        b["rows"][1]["steps"] = ["Passage: duration. Entity: EBC trek. VERIFY: 14 days against the operator's own itinerary."]
        self.assertEqual(self.run_(b)["K119"][0], "PASS")

    def test_our_data_fact_without_period_needs_data_needed(self):
        b = brief(); b["facts"].append({"entity": "Our Co", "attribute": "first-timer completion", "value": "10 of 10", "status": "verified",
                                        "source": "owner's statement", "last_checked": "2026-10-09", "publish": "with conditions",
                                        "conditions": "owner's statement about the guided programme; no year"})
        b["rows"][1]["writer"] = {"plan": ["10 of 10 guided first-timers finished (all seasons) [our data]."]}
        r = self.run_(b)["K119"]
        self.assertEqual(r[0], "FAIL"); self.assertIn("U-110", r[1])                                                   # own figure published with no period
        b["rows"][1]["writer"]["plan"] = ["10 of 10 guided first-timers finished (owner's statement; period [DATA NEEDED]) [our data]."]
        self.assertEqual(self.run_(b)["K119"][0], "PASS")

    def test_ledger_of_another_page(self):
        self.assertEqual(self.run_(brief(), aio_ledger(page="/other/"))["R03"][0], "FAIL")

    def test_map_ledger_given_to_a_brief(self):
        self.assertEqual(self.run_(brief(), aio_ledger(mode="map"))["R03"][0], "FAIL")

    def test_gate_confirmation_is_a_warning_in_draft_and_an_error_in_the_build(self):
        self.assertEqual(self.run_(brief())["K106"][0], "WARN"); self.assertEqual(self.run_(brief(), final=True)["K106"][0], "FAIL")

    def test_change_after_approval_needs_new_approval(self):
        b, led = brief(), aio_ledger()
        b["final_check"] = [{"question": "q", "answer": "a", "evidence": "e"}] * 6; b["final_check_confirmed"] = True
        b["approved_fingerprint"] = VB.approval_fingerprint(b, led, {}, None, [])
        self.assertEqual(self.run_(b, led, final=True)["K107"][0], "PASS")
        for change in (lambda: b["facts"][0].update(value="15 days"), lambda: b["rows"][2].update(word_limit=900),
                       lambda: b["final_check"][0].update(answer="changed")):
            saved = json.dumps(b); change()
            self.assertEqual(self.run_(b, led, final=True)["K107"][0], "FAIL")
            b.clear(); b.update(json.loads(saved))

    def test_cached_lists_cannot_replace_the_ledger(self):
        b = brief(); b["queries"] = [{"query": "typed by hand", "source": "x", "placed_in": "2"}]; b["attributes"] = [{"attribute": "z"}]
        r = self.run_(b)
        self.assertEqual(r["R02"][0], "WARN"); self.assertEqual(b["queries"], [])

    def test_page_missing_from_supplied_map_links(self):
        self.assertEqual(self.run_(brief(), links={"/other/": []})["K103"][0], "FAIL")

    def test_other_must_be_a_real_page(self):
        led = aio_ledger(); led["sources"].append({"name": "Autosuggest", "kind": "query", "items": [{"item": "q", "placed_in": "OTHER:/nowhere/"}]})
        r = self.run_(brief(), led, ownership={"cost": "/cost/"})
        self.assertIn("not a page in the map", r["K105"][1])

    def test_url_on_another_domain_is_not_this_sites_page(self):
        VB.SITE_DOMAIN = "x.com"
        self.assertNotEqual(VB.url_path("https://other.com/cost/"), VB.url_path("/cost/"))
        self.assertEqual(VB.url_path("https://www.x.com/cost/"), VB.url_path("/cost/"))

    def test_cluster_parked_in_a_row_that_never_names_it(self):
        led = aio_ledger()
        led["sources"].append({"name": "Keyword Segregator: Queries", "kind": "query", "groups": {}, "items": [
            {"item": "ebc cost solo", "group": "cost", "placed_in": "3", "meta": {"Intent": "commercial", "Context": "solo travel", "Perspective": "budget comparison"}}]})
        self.assertEqual(self.run_(brief(), led)["K112"][0], "FAIL")
        b = brief(); b["rows"][2]["steps"] = ["Answer from the budget comparison angle for solo travel"]
        self.assertEqual(self.run_(b, led)["K112"][0], "PASS")


class Map(unittest.TestCase):
    def test_map_change_after_approval(self):
        m = {"setup": {}, "nodes": [{"id": "R1"}], "links": [], "ownership": []}
        led = {"mode": "map", "sources": [], "gate": {"shown": True, "confirmed_by_user": True}}
        m["approved_fingerprint"] = VM.map_fingerprint(m, led)
        res = {r["id"]: r["status"] for r in VM.run_checks(m, VM.load_rules(), led)}
        self.assertEqual(res["A25"], "PASS")
        m["nodes"].append({"id": "S1"})
        res = {r["id"]: r["status"] for r in VM.run_checks(m, VM.load_rules(), led)}
        self.assertEqual(res["A25"], "FAIL")

    def test_h3_placement_must_be_a_real_topic(self):
        m = {"setup": {}, "nodes": [{"id": "R1"}], "links": [], "ownership": [], "h3_topics": [{"topic": "packing weight", "parent_page": "R1"}]}
        led = {"mode": "map", "gate": {}, "sources": [{"name": "Autosuggest", "kind": "query", "items": [{"item": "q", "placed_in": "H3:phone charging"}]}]}
        det = {r["id"]: r["detail"] for r in VM.run_checks(m, VM.load_rules(), led)}
        self.assertIn("no such H3-only topic", det["A23"])

    def test_url_keyed_ownership_and_links_read_like_lists(self):
        # a workbook sync writes {topic: owner_url} and {from_url: [{to, ...}]}; this crashed A07 until 2026-10-27
        nodes = [{"id": "R1", "url": "/service/", "section": "Core", "layer": "Root"},
                 {"id": "S1", "url": "/service/cost/", "section": "Core", "layer": "Seed", "parent": "R1"}]
        as_list = {"setup": {}, "nodes": nodes, "ownership": [{"attribute": "service guide", "owner": "R1"}, {"attribute": "service cost", "owner": "S1"}],
                   "links": [{"from": "S1", "to": "R1", "anchor": "service", "reason": "seed up to root"}]}
        as_dict = {"setup": {}, "nodes": nodes, "ownership": {"service guide": "/service/", "service cost": "/service/cost/"},
                   "links": {"/service/cost/": [{"to": "/service/", "anchor": "service", "reason": "seed up to root"}]}}
        a = {r["id"]: (r["status"], r["detail"]) for r in VM.run_checks(as_list, VM.load_rules(), None)}
        b = {r["id"]: (r["status"], r["detail"]) for r in VM.run_checks(as_dict, VM.load_rules(), None)}
        for cid in ("A07", "A09", "A17", "A24", "A30w", "A32w"):
            self.assertEqual(a.get(cid), b.get(cid), cid)
        self.assertEqual(b["A07"][0], "PASS")
        as_dict["ownership"]["service hours"] = "/service/hours/"  # an owner url that is no node is named, not a crash
        b = {r["id"]: r for r in VM.run_checks(as_dict, VM.load_rules(), None)}
        self.assertIn("/service/hours/", b["A07"]["detail"])


class Excel(unittest.TestCase):
    def test_text_starting_with_equals_stays_text(self):
        d = tempfile.mkdtemp()
        try:
            led = {"site": "x", "mode": "brief", "sources": [{"name": "Autosuggest", "kind": "query", "received": 1, "items": [
                {"item": "=HYPERLINK(\"http://x\")", "placed_in": "1"}]}]}
            lp, out = os.path.join(d, "l.json"), os.path.join(d, "l.xlsx")
            json.dump(led, open(lp, "w"))
            r = subprocess.run([sys.executable, os.path.join(S, "ledger.py"), "build", lp, out], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            from openpyxl import load_workbook
            c = load_workbook(out)["Autosuggest"]["A2"]
            self.assertEqual(c.data_type, "s"); self.assertTrue(str(c.value).startswith("=HYPERLINK"))
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_brief_shows_answer_trace_and_publish_decision(self):
        import build_brief as BB
        from openpyxl import load_workbook
        d = tempfile.mkdtemp()
        try:
            b = brief(); b["facts"][0].update(publish="with conditions", conditions="standard itinerary")
            led = aio_ledger(); led["sources"].append({"name": "Entity & Attributes: Attributes", "kind": "attribute", "items": [
                {"item": "Packing by season", "placed_in": "2", "answer": "Passage", "answer_gap": "winter gear list"}]})
            out = os.path.join(d, "b.xlsx")
            BB.build(b, out, [], VM.load_rules(), led)
            wb = load_workbook(out)
            at = [[c.value for c in r] for r in wb["Answer Trace"].iter_rows(min_row=2)]
            self.assertEqual(at[0][0], "Packing by season"); self.assertEqual(at[0][4:], ["Passage", "winter gear list"])
            fr = [c.value for c in wb["Fact Register"][2]]
            self.assertEqual(fr[6:8], ["with conditions", "standard itinerary"])
            cm = [[c.value for c in r] for r in wb["Claim Map"].iter_rows(min_row=2)]
            self.assertTrue(cm[0][0].startswith("PAGE THESIS: ")); self.assertEqual(cm[1][1:3], [2, "14-Day EBC Trek Package Overview"])
        finally:
            shutil.rmtree(d, ignore_errors=True)



class Coverage(Base):
    """U-42 to U-47: an item that is placed is not thereby answered. Each test is one way a supplied point used to vanish."""

    def run_(self, b, led):
        return {r["id"]: (r["status"], r["detail"]) for r in VB.run_checks(b, {}, [], None, led, VM.load_rules(), False)}

    def attr_ledger(self, **item):
        led = aio_ledger()
        led["sources"].append({"name": "Entity & Attributes: Attributes", "kind": "attribute", "received": 1, "items": [
            {"item": "Packing by season", "type": "Root", **{f: "yes" for f in ("prominence", "popularity", "relevance")},
             **{f + "_evidence": "e" for f in ("prominence", "popularity", "relevance")}, **item}]})
        return led

    def test_read_command_survives_the_row_number(self):
        f = os.path.join(self.d, "q.csv"); write_csv(f, [["Query", "Volume"], ["best time ebc", "900"]])
        self.assertIn("1 data rows", self.cli("read", f).stdout)

    def test_cell_with_several_points_is_not_one_item(self):
        from openpyxl import Workbook
        f = os.path.join(self.d, "cp.xlsx"); wb = Workbook(); ws = wb.active
        ws.append(["Heading", "Additions"]); ws.append(["Winter", "Add lodge closures.\n\nAdd sleeping-bag ratings.\n\nAdd daylight length."]); wb.save(f)
        self.cli("add", self.led, "--name", "Additions whole", "--kind", "addition", "--file", f, "--col", "Additions", "--meta", "Heading")
        self.assertProblem("hold several points", self.problems(self.finish(self.load())))
        self.cli("add", self.led, "--name", "Additions by point", "--kind", "addition", "--file", f, "--col", "Additions", "--meta", "Heading", "--points")
        src = [s for s in self.load()["sources"] if s["name"] == "Additions by point"][0]
        self.assertEqual([it["item"] for it in src["items"]], ["Add lodge closures.", "Add sleeping-bag ratings.", "Add daylight length."])
        self.assertEqual(src["multi_point_cells"], 0)

    def test_placed_item_must_say_which_step_answers_it(self):
        probs = L.gate_problems(self.attr_ledger(placed_in="2"), nrows=7)[0]
        self.assertProblem("`answer` is empty", probs)
        probs = L.gate_problems(self.attr_ledger(placed_in="2", answer="Passage"), nrows=7)[0]
        self.assertFalse(any("`answer` is empty" in p for p in probs))

    def test_answer_must_name_a_real_step_that_is_not_a_boundary(self):
        b = brief(); b["rows"][1]["steps"] += ["Do not cover: the full packing checklist"]
        self.assertEqual(self.run_(b, self.attr_ledger(placed_in="2", answer="Passage"))["K116"][0], "PASS")
        self.assertEqual(self.run_(b, self.attr_ledger(placed_in="2", answer="Answer plan"))["K116"][0], "FAIL")       # no such step in row 2
        self.assertEqual(self.run_(b, self.attr_ledger(placed_in="2", answer="Do not cover"))["K116"][0], "FAIL")      # a prohibition is not an answer
        self.assertEqual(self.run_(b, self.attr_ledger(placed_in="2"))["K116"][0], "FAIL")

    def test_internal_check_answers_nothing(self):
        b = brief(); b["rows"][1]["steps"] += ["Internal check: packing list confirmed by rival.com. Not named in the article."]
        r = self.run_(b, self.attr_ledger(placed_in="2", answer="Internal check"))["K116"]
        self.assertEqual(r[0], "FAIL"); self.assertIn("answers nothing", r[1])
        led = aio_ledger(); led["sources"].append({"name": "SERP Analysis: N-grams", "kind": "ngram", "items": [{"item": "seasonal packing", "placed_in": "2"}]})
        b = brief(); b["rows"][1]["steps"] = ["Internal check: \"seasonal packing\" checked on rival.com"]
        self.assertEqual(self.run_(b, led)["K110"][0], "FAIL")                                                          # a term only in an internal check is not placed

    def test_attribute_cannot_leave_the_page_silently(self):
        away = "OTHER:https://x.com/packing-list/"
        self.assertProblem("never leaves the page silently", L.gate_problems(self.attr_ledger(placed_in=away), nrows=7)[0])
        self.assertEqual(self.run_(brief(), self.attr_ledger(placed_in=away))["K117"][0], "FAIL")
        self.assertEqual(self.run_(brief(), self.attr_ledger(placed_in=away, touch="3"))["K117"][0], "PASS")
        self.assertEqual(self.run_(brief(), self.attr_ledger(placed_in=away, touch="99"))["K117"][0], "FAIL")           # not a row of this brief
        self.assertEqual(self.run_(brief(), self.attr_ledger(placed_in=away, no_touch_reason="user: packing stays on its own page"))["K117"][0], "PASS")

    def test_term_named_only_in_a_prohibition_is_not_placed(self):
        led = aio_ledger(); led["sources"].append({"name": "SERP Analysis: N-grams", "kind": "ngram", "items": [{"item": "seasonal packing", "placed_in": "2"}]})
        b = brief(); b["rows"][1]["steps"] = ["Do not cover: seasonal packing"]
        self.assertEqual(self.run_(b, led)["K110"][0], "FAIL")
        b["rows"][1]["steps"] = ["Answer plan: say how \"seasonal packing\" changes between spring and winter"]
        self.assertEqual(self.run_(b, led)["K110"][0], "PASS")

    def test_competitor_is_an_internal_check_never_evidence(self):
        led = aio_ledger(); led["competitors"] = ["rival.com"]
        b = brief(); b["competitor_names"] = {"rival.com": "Rival Treks"}
        b["rows"][1]["steps"] = ["Evidence and units: Rival Treks states the trek takes 14 days; name it after the declaration."]
        self.assertEqual(self.run_(b, led)["K118"][0], "FAIL")
        b["rows"][1]["steps"] = ["Evidence and units: the company's own departures.", "Internal check: 14 days confirmed by rival.com (Rival Treks). Not named in the article."]
        self.assertEqual(self.run_(b, led)["K118"][0], "PASS")
        del b["competitor_names"]
        self.assertEqual(self.run_(b, led)["K118"][0], "FAIL")                                                          # the brand name must be declared to be watched

    def test_step_marked_not_done_needs_a_real_reason(self):
        led = self.finish(self.load())
        led["steps_done"][5].update({"done": False, "note": "not needed"})
        self.assertProblem("does not say why", self.problems(led))
        led["steps_done"][5]["note"] = "the page is not a quality node in the map, so no ranker columns apply"
        self.assertFalse(any("does not say why" in p for p in self.problems(led)))


def section_row(level="H2", zone="MC", **kw):
    """A row written the Step 5 way: every writer-facing entry is a string in steps."""
    steps = ["Question type: IMPLICIT — the reader has not named a month. Explain why autumn suits the trek.",
             "Section job: explain how the end of the monsoon changes mountain visibility.",
             "Already covered above: the spring season, under Why Trek in Spring.",
             "Do not repeat: the page's overall best-time verdict.",
             "Do not pre-answer: the 12-month table and the spring against autumn comparison.",
             "Format and size: paragraphs, 130 words at most.",
             "Answer plan: seasonal advantage, then the limit inside the season.",
             "Required wording: \"post-monsoon\" stays in this section.",
             "Non-commodity: none — no first-hand autumn data supplied.",
             "Do not cover: month by month guides",
             "Contextual bridge: clearer views against colder nights, which is the choice between the two seasons."]
    row = {"vector": "Why Trek to Everest Base Camp in Autumn", "level": level, "zone": zone, "steps": steps, "word_limit": 130,
           "do_not_cover": ["month by month guides"], "section_terms": ["post-monsoon"], "non_commodity": "none — no first-hand autumn data supplied."}
    row.update(kw)
    return row


class WriterInstructions(unittest.TestCase):
    """U-34, U-35, U-38: the Article Methodology cell must work when a row is pasted alone."""
    IDS = ("K21", "K30", "K31", "K97", "K113", "K114", "K115")

    def run_(self, row):
        b = brief(page_type="Informational"); b["rows"] = [b["rows"][0], row]
        return {r["id"]: (r["status"], r["detail"]) for r in VB.run_checks(b, {}, [], None, None, VM.load_rules(), False)}

    def test_complete_row_passes(self):
        r = self.run_(section_row())
        self.assertEqual([r[i][0] for i in self.IDS], ["PASS"] * len(self.IDS), {i: r[i] for i in self.IDS})

    def test_missing_boundary_entry(self):
        row = section_row(); row["steps"] = [s for s in row["steps"] if not s.startswith("Do not pre-answer:")]
        r = self.run_(row); self.assertEqual(r["K113"][0], "FAIL"); self.assertIn("Do not pre-answer:", r["K113"][1])

    def test_empty_boundary_entry_is_missing(self):
        row = section_row(); row["steps"][2] = "Already covered above:"
        self.assertEqual(self.run_(row)["K113"][0], "FAIL")

    def test_short_row_may_fold_boundaries(self):
        row = section_row(level="H4", zone="SC")
        row["steps"] = [row["steps"][0], "Boundaries: answers only October; main explanation is under Why Trek in Autumn; do not repeat the verdict."] + row["steps"][5:]
        self.assertEqual(self.run_(row)["K113"][0], "PASS")
        row["level"] = "H2"; row["zone"] = "MC"
        self.assertEqual(self.run_(row)["K113"][0], "FAIL")  # an H2/H3 still needs its Section job
        row["steps"].insert(1, "Section job: explain how the end of the monsoon changes mountain visibility.")
        self.assertEqual(self.run_(row)["K113"][0], "PASS")  # Section job + one Boundaries step is enough on any row (U-49)

    def test_required_wording_is_not_a_verb_list(self):
        row = section_row(); row["steps"][7] = "Required wording: \"post-monsoon\"; reader verbs as synonyms, one use each: visit, go, hike, do."
        r = self.run_(row); self.assertEqual(r["K121"][0], "FAIL"); self.assertIn("visit, go, hike", r["K121"][1])
        row["steps"][7] = "Required wording: \"post-monsoon\", \"autumn trekking\", \"clear skies\", \"autumn season\", \"Autumn Season\"."
        r = self.run_(row); self.assertEqual(r["K121"][0], "PASS"); self.assertEqual(r["K121w"][0], "WARN")   # five quoted terms in one row

    def test_cell_longer_than_its_section_is_flagged(self):
        row = section_row(); row["steps"].insert(6, "Answer note: " + "word " * 400)
        self.assertEqual(self.run_(row)["K120"][0], "WARN")
        self.assertEqual(self.run_(section_row())["K120"][0], "PASS")

    def test_question_type_stays_first(self):
        row = section_row(); row["steps"] = row["steps"][1:5] + row["steps"][:1] + row["steps"][5:]
        self.assertEqual(self.run_(row)["K21"][0], "FAIL")

    def test_bridge_must_be_last(self):
        row = section_row(); row["steps"] = row["steps"][:-2] + [row["steps"][-1], row["steps"][-2]]
        self.assertEqual(self.run_(row)["K114"][0], "FAIL")

    def test_word_limit_must_be_in_the_steps(self):
        r = self.run_(section_row(word_limit=90)); self.assertEqual(r["K115"][0], "FAIL"); self.assertIn("word_limit 90", r["K115"][1])
        self.assertEqual(self.run_(section_row(word_limit=13))["K115"][0], "FAIL")  # 13 is not found inside 130

    def test_do_not_cover_and_section_terms_must_be_in_the_steps(self):
        r = self.run_(section_row(do_not_cover=["month by month guides", "packing list"])); self.assertIn("packing list", r["K115"][1])
        r = self.run_(section_row(section_terms=["post-monsoon", "teahouse"])); self.assertIn("teahouse", r["K115"][1])

    def test_non_commodity_field_alone_is_not_enough(self):
        row = section_row(); row["steps"] = [s for s in row["steps"] if not s.startswith("Non-commodity:")]
        r = self.run_(row); self.assertEqual((r["K30"][0], r["K115"][0]), ("PASS", "FAIL"))

    def test_boundary_naming_a_table_is_not_a_table_request(self):
        self.assertEqual(self.run_(section_row(level="H3", zone="SC"))["K97"][0], "PASS")
        row = section_row(level="H3", zone="SC"); row["steps"][5] = "Format and size: a table with 3 columns, 130 words at most."
        self.assertEqual(self.run_(row)["K97"][0], "FAIL")

    def test_non_commodity_step_must_carry_the_field(self):
        row = section_row(non_commodity="Use the December 2025 group observation.")  # the step still says 'none'
        r = self.run_(row); self.assertEqual(r["K115"][0], "FAIL"); self.assertIn("same assignment", r["K115"][1])

    def test_faqs_container_needs_no_boundaries(self):
        b = brief()  # package page: row 5 is the FAQs H3
        r = {x["id"]: x["detail"] for x in VB.run_checks(b, {}, [], None, aio_ledger(), VM.load_rules(), False)}
        for k in ("K113", "K114", "K115"):
            self.assertNotIn("row 5", r[k])

class PageCoherence(unittest.TestCase):
    """U-50, U-51, U-52: one thesis, one home per claim, no claim value spread across rows' steps, same-question rows flagged."""

    def run_(self, b):
        return {r["id"]: (r["status"], r["detail"]) for r in VB.run_checks(b, {}, [], None, None, VM.load_rules(), False)}

    def test_clean_brief_passes(self):
        self.assertEqual(self.run_(brief())["K122"][0], "PASS")

    def test_missing_thesis_fails(self):
        b = brief(); b["page"]["thesis"] = ""
        r = self.run_(b); self.assertEqual(r["K122"][0], "FAIL"); self.assertIn("thesis", r["K122"][1])

    def test_missing_claims_fails(self):
        b = brief(); del b["claims"]
        self.assertEqual(self.run_(b)["K122"][0], "FAIL")

    def test_marker_outside_home_row_fails(self):
        b = brief(); b["claims"][0]["markers"].append("up to five hours")
        b["rows"][3]["steps"] = ["Evidence and units: the glacier walk takes up to five hours."]
        r = self.run_(b); self.assertEqual(r["K122"][0], "FAIL"); self.assertIn("row(s) 4", r["K122"][1])

    def test_marker_in_boundary_step_is_not_a_leak(self):
        b = brief(); b["claims"][0]["markers"].append("up to five hours")
        b["rows"][3]["steps"] = ["Do not repeat: up to five hours (14-Day EBC Trek Package Overview)."]
        self.assertEqual(self.run_(b)["K122"][0], "PASS")

    def test_declared_use_with_reason_passes(self):
        b = brief(); b["rows"][3]["steps"] = ["Answer plan: compare with the 14 days of the package in one clause."]
        self.assertEqual(self.run_(b)["K122"][0], "FAIL")   # the fact value spreads to row 4 with no declared use
        b["claims"][0]["uses"] = [{"row": 4, "use": "comparison", "reason": "Kala Patthar adds a day to the 14"}]
        self.assertEqual(self.run_(b)["K122"][0], "PASS")
        b["claims"][0]["uses"][0]["reason"] = ""
        self.assertEqual(self.run_(b)["K122"][0], "FAIL")
        b["claims"][0]["uses"][0].update(use="decoration", reason="r")
        self.assertEqual(self.run_(b)["K122"][0], "FAIL")

    def test_home_row_must_exist(self):
        b = brief(); b["claims"][0]["home_row"] = 99
        self.assertEqual(self.run_(b)["K122"][0], "FAIL")

    def test_same_question_rows_warn_but_siblings_do_not(self):
        b = brief()
        b["rows"][2]["steps"] = ["Section job: decide whether a beginner without trekking experience can finish the trek with training."]
        b["rows"][3]["steps"] = ["Section job: decide whether a beginner without trekking experience can finish this trek after training."]
        self.assertEqual(self.run_(b)["K122w"][0], "WARN")
        b["rows"][3]["steps"].append("Sibling variation: different condition.")
        self.assertNotIn("K122w", self.run_(b))


def writer_brief():
    """A brief whose rows carry short writer cells (U-59), a competitor read (U-58) and the short entity forms (U-57)."""
    b = brief(page_type="Informational")
    b["page"].update(central_entity="Everest Base Camp Trek", entity_short=["the trek"])
    plans = {
        0: ("what the page decides: how long, how hard and where to start.", ["Group the page into three decisions: duration, fitness, first week."]),
        1: ("how long the trek takes. The reader leaves knowing the standard duration.",
            ["State the standard duration, 14 days [Passage, confirmed], and what fills those days."]),
        2: ("how booking works. The reader leaves knowing the three booking steps.", ["Deposit, documents, confirmation, in that order, one clause each."]),
        3: ("what Kala Patthar is. The reader leaves able to place it on the route.", ["Height and position above Gorak Shep, then why trekkers climb it."]),
        4: ("container for the questions below; no text of its own.", []),
        5: ("which documents the trek needs. The reader leaves with a checklist.", ["Passport, visa and permits, one line each."]),
        6: ("how to start. The reader leaves with one next step.", ["Close on choosing a departure month."]),
    }
    for i, r in enumerate(b["rows"]):
        a, plan = plans[i]
        r["writer"] = {"answers": a, "plan": plan}
    b["competitor_read"] = [{"url": "https://rival.com/ebc/", "read": "full", "words": 4000, "keyword_per_100": 0.3, "avg_sentence_words": 22,
                             "openings": "keyword first", "repeats": "duration in 5 sections", "coverage_gaps": "no first week plan",
                             "robotic_words": "embark", "intent_met": "partly", "schema": "not available — fetch removes markup",
                             "aio_passages": "duration sentence under H2 2", **rival_language()}]
    b["style_targets"] = {"avg_sentence_words": 16, "keyword_per_100_max": 1, "voice": "you", "reading_level": "B1-B2"}
    return b


RIVAL_TEXT = ("Embarking on the Everest Base Camp trek is an exhilarating expedition. Trekkers traverse breathtaking valleys and "
              "gradually ascend to approximately 5,364 metres. Comprehensive acclimatization is paramount, consequently the itinerary "
              "incorporates two rest days at Namche Bazaar and Dingboche. ") * 4


def rival_language():
    """The competitor read's language fields exactly as language_level.py measures the saved page text (U-84, K124)."""
    import language_level as LL
    path = os.path.join(tempfile.gettempdir(), "koray-test-rival.txt")
    open(path, "w", encoding="utf-8").write(RIVAL_TEXT)
    m = LL.analyse(RIVAL_TEXT)
    return {"text_file": path, "words": m["words"], "language": m["language"], "reading_level": m["reading_level"],
            "hard_words": m["hard_words"][:8]}


def why_rows(comp="rival.com", home="2", source="competitor_read"):
    """One complete Why They Rank analysis for one competitor (U-83)."""
    import why_rank as WR
    out = []
    for s in WR.CORE:
        r = {"competitor": comp, "system": s, "observed": "duration answered in the first sentence under a descriptive H2",
             "source": source, "our_status": "equal"}
        if s in WR.OFF_PAGE:
            r["observed"] = "not supplied — no off-page export for this competitor, so link strength is unknown"
            r.update(our_status="unknown", our_action="ask the user for an Ahrefs export", home="SITE: off-page data")
        out.append(r)
    out[0].update(our_status="behind", our_action="name the trek and its duration in the H2 and first sentence", home=home)
    return out


class WriterCell(unittest.TestCase):
    """U-57 to U-62: a short writer cell per row, no repeated or model sentences, one home per data point, competitors read in full."""
    IDS = ("K123", "K124", "K125", "K126", "K128", "K129", "K130")

    def run_(self, b, final=False):
        return {r["id"]: (r["status"], r["detail"]) for r in VB.run_checks(b, {}, [], None, None, VM.load_rules(), final)}

    def test_clean_writer_cells_pass(self):
        r = self.run_(writer_brief())
        self.assertEqual([r[i][0] for i in self.IDS], ["PASS"] * len(self.IDS), {i: r[i] for i in self.IDS})

    def test_row_without_writer_cell_fails(self):
        b = writer_brief(); del b["rows"][2]["writer"]
        self.assertEqual(self.run_(b)["K125"][0], "FAIL")

    def test_cell_longer_than_its_section_fails(self):
        b = writer_brief(); b["rows"][5]["writer"]["plan"] = ["Passport, visa and permits, one line each, with the office, the fee and the queue. " * 6]
        self.assertEqual(self.run_(b)["K125"][0], "FAIL")

    def test_same_sentence_in_two_rows_fails(self):
        b = writer_brief(); s = "Use each term inside the sentence it belongs to, never as a list."
        b["rows"][1]["writer"]["plan"].append(s); b["rows"][2]["writer"]["plan"].append(s)
        self.assertEqual(self.run_(b)["K128"][0], "FAIL")

    def test_model_sentence_fails_but_fixed_value_passes(self):
        b = writer_brief()
        b["rows"][1]["writer"]["plan"].append('Open with "Everest Base Camp trek training is a progressive fitness plan that prepares the body."')
        self.assertEqual(self.run_(b)["K129"][0], "FAIL")
        b = writer_brief(); long_fact = "3 to 5 sessions of 30 to 45 minutes a week"
        b["facts"].append({"entity": "EBC training", "attribute": "cardio", "value": long_fact, "status": "verified", "source": "x", "last_checked": "2026-10-01", "publish": "state"})
        b["rows"][1]["writer"]["plan"].append(f'Cardio target: "{long_fact}".')
        self.assertEqual(self.run_(b)["K129"][0], "PASS")

    def test_apostrophes_are_not_quotes(self):
        b = writer_brief(); b["rows"][1]["writer"]["plan"].append("Our plan's minimum is a fixed number of days, and the trail's steps decide the rest of the week.")
        self.assertEqual(self.run_(b)["K129"][0], "PASS")
        b["rows"][1]["writer"]["plan"].append("Open with 'Everest Base Camp trek training is a progressive fitness plan for the body.'")
        self.assertEqual(self.run_(b)["K129"][0], "FAIL")

    def test_passage_value_must_reach_the_writer_cell(self):
        b = writer_brief()
        b["rows"][3]["steps"].append("Passage: height. Entity: Kala Patthar. Confirmed value: 5,644 m. State this entity, attribute and value in one sentence.")
        self.assertEqual(self.run_(b)["K126"][0], "FAIL")
        b["rows"][3]["writer"]["plan"].append("Height: 5,644 m [Passage, confirmed].")
        self.assertEqual(self.run_(b)["K126"][0], "PASS")

    def test_same_data_point_in_two_rows_fails(self):
        b = writer_brief(); nc = "Dil Bahadur Magar observes that 90% of beginners complete the trek"
        for i in (1, 2):
            b["rows"][i]["non_commodity"] = nc
            b["rows"][i]["writer"]["plan"].append("Use Dil Bahadur Magar's completion figure [our data].")
        self.assertEqual(self.run_(b)["K130"][0], "FAIL")

    def test_full_entity_repeated_in_a_cell_fails(self):
        b = writer_brief(); b["rows"][2]["writer"]["answers"] = "how to book the Everest Base Camp Trek and pay for the Everest Base Camp Trek."
        self.assertEqual(self.run_(b)["K123"][0], "FAIL")

    def test_competitor_read_must_be_complete(self):
        b = writer_brief(); del b["competitor_read"][0]["robotic_words"]
        self.assertEqual(self.run_(b)["K124"][0], "FAIL")
        b = writer_brief(); del b["competitor_read"]
        self.assertEqual(self.run_(b)["K124"][0], "FAIL")

    def test_sixth_question_on_natural_english(self):
        b = writer_brief(); b["final_check"] = [{"question": "q", "answer": "a", "evidence": "e"}] * 6
        self.assertEqual(self.run_(b, final=True)["K127"][0], "FAIL")
        b["final_check"][5] = {"question": "Will these writer cells produce natural English?", "answer": "yes", "evidence": "K123, K125, K128, K129 PASS"}
        self.assertEqual(self.run_(b, final=True)["K127"][0], "PASS")

    def test_builder_puts_the_writer_cell_in_the_methodology_column(self):
        from openpyxl import load_workbook
        import build_brief as BB
        b = writer_brief(); out = os.path.join(tempfile.mkdtemp(), "b.xlsx")
        BB.build(b, out, [], VM.load_rules(), None)
        wb = load_workbook(out)
        cell = wb["Content Brief"].cell(3, 3).value
        self.assertIn("Answers: how long the trek takes", cell)
        self.assertNotIn("Passage: state the duration", cell)                          # the long step stays out of the writer's cell
        for sheet in ("Writer Rules", "Edit Map", "Competitor Read", "Row Data"):
            self.assertIn(sheet, wb.sheetnames)


class WhyRankAndLanguage(unittest.TestCase):
    """U-83 to U-85: why competitors likely rank and what we do (A26, K139); competitor language read (K124); simple language (K140)."""

    def run_(self, b, final=False):
        return {r["id"]: (r["status"], r["detail"]) for r in VB.run_checks(b, {}, [], None, None, VM.load_rules(), final)}

    def wb(self):
        b = writer_brief(); b["why_rank"] = why_rows("https://rival.com/ebc/")
        return b

    def test_complete_analysis_passes(self):
        r = self.run_(self.wb())
        self.assertEqual((r["K139"][0], r["K140"][0], r["K124"][0]), ("PASS", "PASS", "PASS"), (r["K139"], r["K140"], r["K124"]))

    def test_missing_analysis_fails(self):
        self.assertIn("no why_rank", self.run_(writer_brief())["K139"][1])

    def test_every_core_system_for_every_competitor(self):
        b = self.wb(); b["why_rank"] = [x for x in b["why_rank"] if x["system"] != "freshness"]
        self.assertIn("rival.com: no why_rank row for freshness", self.run_(b)["K139"][1])

    def test_links_are_never_estimated(self):
        b = self.wb()
        for x in b["why_rank"]:
            if x["system"] == "links":
                x.update(observed="about 300 referring domains and DR 45", source="competitor_read")
        self.assertIn("never estimate it", self.run_(b)["K139"][1])
        for x in b["why_rank"]:
            if x["system"] == "links":
                x["source"] = "Off-page: Ahrefs export"
        self.assertEqual(self.run_(b)["K139"][0], "PASS")

    def test_a_pattern_is_not_the_reason(self):
        b = self.wb(); b["why_rank"][1]["observed"] = "short answers are the reason it ranks"
        self.assertIn("calls a pattern the reason the page ranks", self.run_(b)["K139"][1])

    def test_gap_needs_action_and_real_home(self):
        b = self.wb(); b["why_rank"][0]["home"] = ""
        self.assertIn("no home", self.run_(b)["K139"][1])
        b["why_rank"][0]["home"] = "99"
        self.assertIn("is not a row", self.run_(b)["K139"][1])
        b["why_rank"][0]["home"] = "SITE: trust page"
        self.assertEqual(self.run_(b)["K139"][0], "PASS")

    def test_unknown_system_fails(self):
        b = self.wb(); b["why_rank"][0]["system"] = "domain age"
        self.assertIn("unknown", self.run_(b)["K139"][1])

    def test_language_read_is_required(self):
        b = self.wb(); del b["competitor_read"][0]["reading_level"]
        self.assertIn("reading_level", self.run_(b)["K124"][1])

    def test_simple_language_target(self):
        b = self.wb(); del b["style_targets"]["reading_level"]
        self.assertEqual(self.run_(b)["K140"][0], "FAIL")
        b["style_targets"]["reading_level"] = "C1"
        self.assertIn("not simple language", self.run_(b)["K140"][1])
        b["style_targets"]["reading_level_reason"] = "the user asked for C1 for a medical audience"
        self.assertEqual(self.run_(b)["K140"][0], "PASS")
        b = self.wb(); b["style_targets"]["avg_sentence_words"] = 22               # copied from competitors' 22-word median
        self.assertIn("too long for B1-B2", self.run_(b)["K140"][1])

    def test_builder_writes_why_they_rank_and_simple_language_rule(self):
        from openpyxl import load_workbook
        import build_brief as BB
        out = os.path.join(tempfile.mkdtemp(), "b.xlsx")
        BB.build(self.wb(), out, [], VM.load_rules(), None)
        wb = load_workbook(out)
        rows = [[c.value for c in r] for r in wb["Why They Rank"].iter_rows(min_row=2)]
        self.assertEqual(rows[0][2], "Court")                                   # evidence level from the script, not typed
        self.assertTrue(any(str(r[0]).startswith("OUR PLAN") for r in rows))
        self.assertTrue(any(r[6] == "name the trek and its duration in the H2 and first sentence" for r in rows))
        rules = [str(c.value) for c in wb["Writer Rules"]["A"]]
        self.assertIn("Simple language — B1-B2 (U-85)", rules)
        self.assertIn("Advanced words they use", [c.value for c in wb["Competitor Read"][1]])

    def test_map_why_rank_homes_are_nodes(self):
        m = {"setup": {}, "nodes": [{"id": "R1"}], "links": [], "ownership": [], "why_rank": why_rows("rival.com", "R1", "site read: rival.com")}
        led = {"mode": "map", "sources": [], "gate": {}, "competitors": ["rival.com"]}
        res = {r["id"]: r for r in VM.run_checks(m, VM.load_rules(), led)}
        self.assertEqual(res["A26"]["status"], "PASS", res["A26"]["detail"])
        m["why_rank"][0]["home"] = "S9"
        self.assertEqual({r["id"]: r["status"] for r in VM.run_checks(m, VM.load_rules(), led)}["A26"], "FAIL")

    def test_map_builder_writes_the_sheet(self):
        import build_map as BM
        from openpyxl import load_workbook
        m = {"setup": {}, "nodes": [{"id": "R1", "section": "Core", "layer": "Root", "raw_pair": "x", "title": "t", "url": "/x/",
                                     "macro_context": "m"}], "links": [], "ownership": [], "why_rank": why_rows("rival.com", home="R1")}
        out = os.path.join(tempfile.mkdtemp(), "m.xlsx")
        BM.build(m, out, [], VM.load_rules())
        self.assertIn("Why They Rank", load_workbook(out).sheetnames)

    def test_typed_language_values_fail(self):
        b = self.wb(); b["competitor_read"][0]["reading_level"] = "B1 (estimate)"          # typed, not measured
        self.assertIn("≠ script", self.run_(b)["K124"][1])
        b = self.wb(); b["competitor_read"][0]["hard_words"] = ["delightful", "spectacular"]
        self.assertIn("hard_words differ from the script", self.run_(b)["K124"][1])
        b = self.wb(); del b["competitor_read"][0]["text_file"]
        self.assertIn("text_file missing", self.run_(b)["K124"][1])
        b = self.wb(); b["competitor_read"][0].update(read="blocked", text_file="", language="not available — blocked",
                                                    reading_level="not available — blocked", hard_words=["not available"])
        self.assertEqual(self.run_(b)["K124"][0], "PASS")

    def test_source_must_exist(self):
        b = self.wb(); b["why_rank"][1]["source"] = "Semrush export"                      # no such ledger source
        led = {"mode": "brief", "site": "x.com", "page": "/ebc/", "sources": [{"name": "Off-page: Ahrefs", "kind": "finding", "items": []}]}
        r = {x["id"]: x for x in VB.run_checks(b, {}, [], None, led, VM.load_rules(), False)}
        self.assertIn("not a source in the Data Ledger", r["K139"]["detail"])
        b = self.wb(); b["why_rank"][1].update(competitor="other.com")
        self.assertIn("no competitor_read entry", self.run_(b)["K139"][1])
        b = self.wb(); b["why_rank"][1]["observed"] = "good content"
        self.assertIn("too short", self.run_(b)["K139"][1])

    def test_pass_evidence_must_point_somewhere(self):
        b = self.wb(); b["rule_review"] = {"PASS": {"U-87": "ok, done", "U-76": "row 99, steps", "U-75": "row 2, Passage step",
                                                    "U-74": "Fact Register", "U-72": "style_targets"}}
        d = self.run_(b)["K99"][1]
        self.assertIn("U-87: names no row", d); self.assertIn("U-76: names row 99", d)
        for ok in ("U-75:", "U-74:", "U-72:"):
            self.assertNotIn(ok, d.split("point nowhere:")[1].split("unknown rule")[0].split("review rules not recorded")[0])

    def test_half_analysis_fails_without_declared_competitors(self):
        m = {"setup": {}, "nodes": [{"id": "R1"}], "links": [], "ownership": [], "why_rank": why_rows("rival.com", "R1", "site read: rival.com")[:3]}
        res = {r["id"]: r for r in VM.run_checks(m, VM.load_rules(), {"mode": "map", "sources": [], "gate": {}})}
        self.assertIn("rival.com: no why_rank row for", res["A26"]["detail"])

    def test_steps_include_why_they_rank(self):
        self.assertIn("3.0c", L.REQUIRED_STEPS["brief"]); self.assertIn("3.13", L.REQUIRED_STEPS["map"])


class LanguageLevel(unittest.TestCase):
    def setUp(self):
        import language_level as LL
        self.LL = LL

    def test_hard_text_scores_above_plain_text(self):
        plain = "The trek takes 14 days. You walk five to six hours a day. Most people rest two days on the way up. " * 5
        hard = ("Commencing this exhilarating expedition necessitates meticulous acclimatization, approximately commensurate with "
                "individual physiological predisposition, consequently facilitating unparalleled experiential gratification. ") * 5
        a, b = self.LL.analyse(plain), self.LL.analyse(hard)
        self.assertLess(a["fk_grade"], b["fk_grade"])
        self.assertTrue(a["reading_level"].startswith(("A2", "B1"))); self.assertTrue(b["reading_level"].startswith("C2"))
        self.assertTrue(a["language"].startswith("English"))
        self.assertIn("meticulous", b["hard_words"])

    def test_kept_terms_are_not_hard_and_target_lists_plain_words(self):
        t = "Acclimatization days help you. You should utilize them and purchase water at the lodge before the climb starts. " * 3
        r = self.LL.analyse(t, keep=["acclimatization"])
        self.assertNotIn("acclimatization", r["hard_words"])
        fixes = self.LL.target_report(r, "B1-B2")
        self.assertTrue(any("'utilize'" in f and "'use'" in f for f in fixes), fixes)


def visual_brief():
    """A package brief with a valid Visual Semantics cell on every row (U-63 to U-66)."""
    b = brief()
    b["facts"] += [{"entity": "Everest Base Camp", "attribute": "altitude", "value": "5,364 m", "status": "verified", "source": "s",
                    "last_checked": "2026-10-01", "publish": "state"},
                   {"entity": "EBC trek", "attribute": "price", "value": "USD 1,550", "status": "unverified", "source": "s",
                    "last_checked": "2026-10-01", "publish": "hold"}]
    for r in b["rows"]:
        r["visual"] = {"component": "none", "none_reason": "prose answers this section"}
    b["rows"][0]["visual"] = {"component": "facts box", "purpose": "the trip at a glance",
                              "columns": ["Duration", "Maximum altitude", "Best season", "Group size"], "values": ["14 days", "5,364 m"],
                              "before": "the intro sentence names the trek", "after": "the next sentence says who it suits"}
    b["claims"][0]["uses"] = [{"row": 1, "use": "table", "reason": "facts box shows the duration"}]
    b["rows"][2]["visual"] = {"component": "image", "purpose": "booking flow", "image": {"file": "ebc-booking-steps", "alt": "three booking steps",
                              "qualified_by": "the sentence before names the three steps"}}
    return b


class VisualSemantics(unittest.TestCase):
    def setUp(self):
        self._up = tempfile.mkdtemp(); L.UPLOADS_DIR = self._up

    def tearDown(self):
        shutil.rmtree(self._up, ignore_errors=True)

    def run_(self, b):
        return {r["id"]: (r["status"], r["detail"]) for r in VB.run_checks(b, {}, [], None, aio_ledger(), VM.load_rules(), False)}

    def test_clean_visuals_pass(self):
        r = self.run_(visual_brief())
        self.assertEqual((r["K131"][0], r["K132"][0], r["K133"][0]), ("PASS", "PASS", "PASS"), r)

    def test_row_without_visual_fails(self):
        b = visual_brief(); del b["rows"][3]["visual"]
        self.assertEqual(self.run_(b)["K131"][0], "FAIL")

    def test_none_needs_a_reason_and_faqs_container_is_none(self):
        b = visual_brief(); b["rows"][3]["visual"] = {"component": "none"}
        self.assertEqual(self.run_(b)["K131"][0], "FAIL")
        b = visual_brief(); b["rows"][4]["visual"] = {"component": "image", "image": {"file": "faq", "alt": "a", "qualified_by": "q"}}
        self.assertEqual(self.run_(b)["K131"][0], "FAIL")

    def test_sc_row_gets_no_table_L43_05(self):
        b = visual_brief(); b["rows"][5]["visual"] = {"component": "table", "columns": ["A", "B"], "before": "x", "after": "y"}
        self.assertIn("L43-05", self.run_(b)["K131"][1])

    def test_visual_never_restates_the_plan(self):
        b = visual_brief()
        b["rows"][2]["writer"] = {"answers": "a", "plan": ["Show the three booking steps from inquiry to deposit to confirmation"]}
        b["rows"][2]["visual"]["purpose"] = "the three booking steps from inquiry to deposit to confirmation"
        self.assertEqual(self.run_(b)["K131"][0], "FAIL")

    def test_link_in_visual_fails(self):
        b = visual_brief(); b["rows"][2]["visual"]["purpose"] = "see https://x.com/book"
        self.assertEqual(self.run_(b)["K131"][0], "FAIL")

    def test_package_page_needs_facts_box(self):
        b = visual_brief(); b["rows"][0]["visual"] = {"component": "none", "none_reason": "x"}
        self.assertEqual(self.run_(b)["K132"][0], "FAIL")

    def test_head_term_article_needs_facts_box_too(self):
        b = visual_brief(); b["page"]["page_type"] = "Informational"; b["page"]["owns_head_term"] = True
        b["rows"][0]["visual"] = {"component": "none", "none_reason": "x"}
        self.assertEqual(self.run_(b)["K132"][0], "FAIL")

    def test_held_or_unknown_value_never_shown(self):
        b = visual_brief(); b["rows"][0]["visual"]["values"].append("USD 1,550")
        self.assertIn("hold or unverified", self.run_(b)["K132"][1])
        b = visual_brief(); b["rows"][0]["visual"]["values"].append("99 days")
        self.assertEqual(self.run_(b)["K132"][0], "FAIL")

    def test_conditioned_value_needs_its_conditions_U48(self):
        b = visual_brief()
        b["facts"].append({"entity": "Phakding", "attribute": "day temperature", "value": "15 to 20°C", "status": "verified",
                           "publish": "with conditions", "conditions": "in August"})
        b["rows"][0]["visual"]["values"].append("15 to 20°C")
        self.assertIn("U-48", self.run_(b)["K132"][1])
        b["rows"][0]["visual"]["spec"] = "daytime temperature in August"
        self.assertEqual(self.run_(b)["K132"][0], "PASS")

    def test_claim_value_outside_home_needs_declared_use_U50(self):
        b = visual_brief(); b["claims"][0]["uses"] = []
        self.assertIn("U-50", self.run_(b)["K132"][1])

    def test_value_without_unit_fails(self):
        b = visual_brief(); b["facts"].append({"entity": "x", "attribute": "y", "value": "5364", "status": "verified", "publish": "state"})
        b["rows"][0]["visual"]["values"].append("5364")
        self.assertEqual(self.run_(b)["K133"][0], "FAIL")

    def test_table_needs_columns_and_surrounding_sentences_L14_02(self):
        b = visual_brief(); del b["rows"][0]["visual"]["after"]
        self.assertIn("L14-02", self.run_(b)["K133"][1])

    def test_image_file_name_alt_and_qualifier(self):
        b = visual_brief(); b["rows"][2]["visual"]["image"]["file"] = "steps-to-book-the-trek"
        self.assertIn("L10-02", self.run_(b)["K133"][1])
        b = visual_brief(); b["rows"][2]["visual"]["image"]["qualified_by"] = ""
        self.assertIn("L67-03", self.run_(b)["K133"][1])

    def test_chart_query_needs_chart_L63_03(self):
        b = visual_brief(); led = aio_ledger()
        led["sources"].append({"name": "PAA", "kind": "query", "items": [{"item": "ebc temperature chart", "placed_in": "2"}]})
        r = {x["id"]: x for x in VB.run_checks(b, {}, [], None, led, VM.load_rules(), False)}
        self.assertIn("L63-03", r["K133"]["detail"])

    def test_lecture_rules_untouched(self):
        import check_coverage  # noqa: F401
        self.assertEqual(VM.registry_problems(), [])

    def test_builder_writes_the_fifth_column(self):
        from openpyxl import load_workbook
        import build_brief as BB
        out = os.path.join(tempfile.mkdtemp(), "v.xlsx")
        BB.build(visual_brief(), out, [], VM.load_rules(), None)
        ws = load_workbook(out)["Content Brief"]
        self.assertEqual([ws.cell(1, c).value for c in range(1, 6)],
                         ["Contextual Vector", "Headings Level", "Article Methodology", "Visual Semantics", "Contextual Connection"])
        self.assertIn("Columns: Duration | Maximum altitude", ws.cell(2, 4).value)
        self.assertIn("Visual Semantics (U-63 to U-66)", [c.value for c in load_workbook(out)["Writer Rules"]["A"]])


def centerpiece_brief():
    b = visual_brief()
    comps = [{"url": f"https://c{i}.com/ebc/", "method": "browser", "elements": ["facts", "price", "CTA"] + (["reviews"] if i < 3 else [])}
             for i in range(8)]
    b["centerpiece"] = {"intents": ["duration", "cost", "book"], "competitors": comps, "common": ["facts", "price", "cta"],
                        "elements": [{"element": "facts box", "intent": "duration", "attributes": ["duration"]},
                                     {"element": "price", "intent": "cost", "attributes": ["price by group"]},
                                     {"element": "cta", "intent": "book", "attributes": []}],
                        "placement": {"position": "above the fold", "centrality": "centre column", "size": "largest block"},
                        "monitor": {"metrics": ["clicks", "CTR"], "review_after": "4 weeks", "trigger": "CTR falls"}}
    return b


def cp_ledger():
    led = aio_ledger()
    led["sources"].append({"name": "Keyword Segregator", "kind": "query", "items": [
        {"item": q, "placed_in": "2"} for q in ("everest base camp trek cost", "everest base camp trek duration", "book ebc trek")]})
    return led


class StepIds(Base):
    def test_gate_needs_competitor_read_and_centerpiece_steps(self):
        led = self.finish(self.load())
        led["steps_done"] = [x for x in led["steps_done"] if x["id"] not in ("3.0", "3.0b")]
        self.assertProblem("3.0b", self.problems(led))


class Centerpiece(unittest.TestCase):
    def setUp(self):
        self._up = tempfile.mkdtemp(); L.UPLOADS_DIR = self._up

    def tearDown(self):
        shutil.rmtree(self._up, ignore_errors=True)

    def run_(self, b):
        return {r["id"]: (r["status"], r["detail"]) for r in VB.run_checks(b, {}, [], None, cp_ledger(), VM.load_rules(), False)}

    def test_clean_centerpiece_passes(self):
        r = self.run_(centerpiece_brief())
        self.assertEqual((r["K134"][0], r["K135"][0]), ("PASS", "PASS"), r)

    def test_missing_centerpiece_fails(self):
        b = centerpiece_brief(); del b["centerpiece"]
        r = self.run_(b); self.assertEqual((r["K134"][0], r["K135"][0]), ("FAIL", "FAIL"))

    def test_intent_must_come_from_the_ledger(self):
        b = centerpiece_brief(); b["centerpiece"]["intents"].append("visa rules")
        self.assertIn("not traceable", self.run_(b)["K134"][1])

    def test_fewer_than_eight_needs_a_reason(self):
        b = centerpiece_brief(); b["centerpiece"]["competitors"] = b["centerpiece"]["competitors"][3:]
        self.assertEqual(self.run_(b)["K134"][0], "FAIL")
        b["centerpiece"]["fewer_reason"] = "only five ranking pages are trek pages"
        self.assertEqual(self.run_(b)["K134"][0], "PASS")

    def test_common_element_must_be_listed(self):
        b = centerpiece_brief(); b["centerpiece"]["common"] = ["facts", "price"]
        self.assertIn("cta", self.run_(b)["K134"][1])

    def test_common_element_used_or_dropped(self):
        b = centerpiece_brief(); b["centerpiece"]["elements"] = b["centerpiece"]["elements"][:2]
        self.assertEqual(self.run_(b)["K135"][0], "FAIL")
        b["centerpiece"]["drop"] = [{"element": "cta", "reason": "booking sits on the package page"}]
        self.assertEqual(self.run_(b)["K135"][0], "PASS")

    def test_element_needs_an_intent_and_placement_above_fold(self):
        b = centerpiece_brief(); b["centerpiece"]["elements"][2]["intent"] = "newsletter"
        self.assertIn("serves no listed intent", self.run_(b)["K135"][1])
        b = centerpiece_brief(); b["centerpiece"]["placement"]["position"] = "sidebar"
        self.assertIn("above the fold", self.run_(b)["K135"][1])

    def test_facts_box_page_includes_it_in_the_centerpiece_U64(self):
        b = centerpiece_brief(); b["centerpiece"]["elements"][0]["element"] = "hero image"
        b["centerpiece"]["drop"] = [{"element": "facts", "reason": "x"}]
        self.assertIn("U-64", self.run_(b)["K135"][1])

    def test_monitor_required(self):
        b = centerpiece_brief(); b["centerpiece"]["monitor"] = {}
        self.assertEqual(self.run_(b)["K135"][0], "FAIL")

    def test_centerpiece_changes_no_other_check(self):
        a = self.run_(visual_brief()); c = self.run_(centerpiece_brief())
        diff = [k for k in set(a) | set(c) if k not in ("K134", "K135") and a.get(k, ("",))[0] != c.get(k, ("",))[0]]
        self.assertEqual(diff, [])

    def test_builder_writes_the_centerpiece_sheet(self):
        from openpyxl import load_workbook
        import build_brief as BB
        out = os.path.join(tempfile.mkdtemp(), "c.xlsx")
        BB.build(centerpiece_brief(), out, [], VM.load_rules(), None)
        ws = load_workbook(out)["Centerpiece"]
        self.assertIn("Monitor (click data)", [c.value for c in ws["A"]])


def aio_cite_ledger(cited="yes", placed="2"):
    led = aio_ledger()
    led["sources"][0]["items"][0].update({"cited": cited, "placed_in": placed})
    return led


class AioCitation(unittest.TestCase):
    def setUp(self):
        self._up = tempfile.mkdtemp(); L.UPLOADS_DIR = self._up

    def tearDown(self):
        shutil.rmtree(self._up, ignore_errors=True)

    def run_(self, b, led):
        return {r["id"]: (r["status"], r["detail"]) for r in VB.run_checks(b, {}, [], None, led, VM.load_rules(), False)}

    def test_cited_must_be_recorded(self):
        self.assertEqual(self.run_(brief(), aio_ledger())["K136"][0], "FAIL")
        self.assertEqual(self.run_(brief(), aio_cite_ledger("yes"))["K136"][0], "PASS")

    def test_uncited_needs_open_slot_passage(self):
        b = brief()
        self.assertIn("Open slot", self.run_(b, aio_cite_ledger("no"))["K136"][1])
        b["rows"][1]["steps"] = ["Passage: duration. Open slot. Entity: EBC trek. Confirmed value: 14 days. State it in one sentence."]
        self.assertEqual(self.run_(b, aio_cite_ledger("no"))["K136"][0], "PASS")

    def test_every_problem_is_printed_unless_short(self):
        # 2026-11-03: a full run lists every problem of a check; --short keeps the old cut
        import report_limits as RL
        led = aio_ledger()
        it = led["sources"][0]["items"][0]
        led["sources"][0]["items"] = [dict(it, item=f"sentence {n}", cited="maybe") for n in range(30)]
        d = self.run_(brief(), led)["K136"][1]
        self.assertEqual(d.count("cited must be yes or no"), 30)
        RL.FULL = False
        try:
            self.assertEqual(self.run_(brief(), led)["K136"][1].count("cited must be yes or no"), 20)
        finally:
            RL.FULL = True

    def test_one_passage_step_with_parts_is_checked_part_by_part(self):
        # 2026-11-03: all AI answer lines of a row in one Passage step, split by ' || '; each part is checked alone
        b = brief()
        b["rows"][1]["steps"] = ["Passage: [AIO 2] start point = Lukla. Open slot. Confirmed value: Lukla. || "
                                 "[AIO 1] duration. Entity: EBC trek. Confirmed value: 14 days. State it in one sentence."]
        self.assertIn("Open slot", self.run_(b, aio_cite_ledger("no"))["K136"][1])   # the Open slot is in another part
        b["rows"][1]["steps"] = ["Passage: [AIO 2] start point = Lukla. Confirmed value: Lukla. || "
                                 "[AIO 1] duration. Open slot. Entity: EBC trek. Confirmed value: 14 days. State it in one sentence."]
        self.assertEqual(self.run_(b, aio_cite_ledger("no"))["K136"][0], "PASS")
        self.assertEqual(len(VB.passage_parts(b["rows"][1])), 2)

    def test_uncited_is_never_dropped(self):
        self.assertEqual(self.run_(brief(), aio_cite_ledger("no", "Drop"))["K136"][0], "FAIL")

    def test_open_slot_reaches_the_writer_cell_U60(self):
        b = brief()
        b["rows"][1]["steps"] = ["Passage: duration. Open slot. Entity: EBC trek. Confirmed value: 14 days. State it in one sentence."]
        b["rows"][1]["writer"] = {"answers": "how long", "plan": ["Duration: 14 days [Passage, confirmed]."]}
        self.assertIn("writer cell", self.run_(b, aio_cite_ledger("no"))["K136"][1])
        b["rows"][1]["writer"]["plan"] = ["Duration: 14 days, open slot [Passage, confirmed]."]
        self.assertEqual(self.run_(b, aio_cite_ledger("no"))["K136"][0], "PASS")

    def test_gate_refuses_missing_cited_and_dropped_open_slot(self):
        led = aio_cite_ledger("no", "Drop"); led["sources"][0]["items"][0]["reason"] = "x"
        probs = L.gate_problems(led, nrows=7)[0]
        self.assertTrue(any("open slot" in x for x in probs), probs)
        led = aio_ledger(); probs = L.gate_problems(led, nrows=7)[0]
        self.assertTrue(any("cited must be yes or no" in x for x in probs), probs)

    def test_condition_at_a_place_names_place_and_altitude(self):
        b = brief()
        b["facts"].append({"entity": "EBC trek", "attribute": "day temperature in August", "value": "5 to 10°C", "status": "verified",
                           "publish": "with conditions", "conditions": "daytime in August"})
        b["rows"][2]["steps"] = ["Passage: day temperature in August. Entity: EBC trek. Confirmed value: 5 to 10°C. Conditions: daytime in August."]
        self.assertIn("place", self.run_(b, aio_cite_ledger())["K137"][1])
        b["facts"][-1].update({"place": "Gorak Shep", "altitude": "5,164 m"})
        self.assertIn("names the place", self.run_(b, aio_cite_ledger())["K137"][1])
        b["rows"][2]["steps"] = ["Passage: day temperature in August. Entity: EBC trek at Gorak Shep (5,164 m). Confirmed value: 5 to 10°C. Conditions: daytime in August."]
        self.assertEqual(self.run_(b, aio_cite_ledger())["K137"][0], "PASS")

    def test_range_needs_reason_not_state(self):
        b = brief()
        b["facts"].append({"entity": "Kala Patthar", "attribute": "height", "value": "5,545 m to 5,555 m", "status": "verified", "publish": "state"})
        self.assertEqual(self.run_(b, aio_cite_ledger())["K138"][0], "FAIL")
        b["facts"][-1].update({"publish": "with conditions", "conditions": "depending on the survey"})
        self.assertEqual(self.run_(b, aio_cite_ledger())["K138"][0], "PASS")

    def test_new_rules_change_no_other_check(self):
        a = self.run_(brief(), aio_cite_ledger("yes"))
        c = self.run_(brief(), aio_ledger())
        diff = [k for k in set(a) | set(c) if k != "K136" and a.get(k, ("",))[0] != c.get(k, ("",))[0]]
        self.assertEqual(diff, [])


class TranscriptRegistry(unittest.TestCase):
    """2026-10-14: lecture rules checked against the transcripts, Lectures 1–2 added, visual semantics and AIO patent rules added."""

    def test_every_lecture_1_to_85_has_rules(self):
        rules = VM.load_rules()
        lectures = {int(r["id"][1:3]) for r in rules if r["id"].startswith("L")}
        self.assertEqual(sorted(set(range(1, 86)) - lectures), [])

    def test_new_methodology_rules_are_review_rules_on_the_right_path(self):
        rules = {r["id"]: r for r in VM.load_rules()}
        for rid in ("U-72", "U-73", "U-81"):
            self.assertIn(rid, VM.map_review_ids(list(rules.values())))
        for rid in ("U-75", "U-76", "U-77", "U-78", "U-80", "U-82"):
            self.assertIn(rid, VB.brief_review_ids(list(rules.values())))
        for rid in ("U-74", "U-79"):
            self.assertIn(rid, VM.map_review_ids(list(rules.values())))
            self.assertIn(rid, VB.brief_review_ids(list(rules.values())))

    def test_can_question_rule_names_its_exception(self):
        rules = {r["id"]: r for r in VM.load_rules()}
        self.assertIn("L43-02", rules["L84-09"]["text"])

    def test_every_lecture_has_a_transcript(self):
        t = os.path.join(os.path.dirname(HERE), "references", "transcripts")
        missing = [n for n in range(1, 86) if not os.path.exists(os.path.join(t, f"L{n:02d}.txt"))]
        self.assertEqual(missing, [])

    def test_map_builder_writes_the_layout_column(self):
        import build_map
        from openpyxl import load_workbook
        d = {"setup": {"Website": "x"}, "ownership": [], "links": [], "rule_review": {},
             "nodes": [{"id": "R1", "section": "Core", "layer": "Root", "parent": None, "raw_pair": "EBC + trek", "title": "t",
                        "url": "/ebc/", "macro_context": "m", "status": "Green", "layout": "hybrid price page"}]}
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "m.xlsx")
            build_map.build(d, out, {}, None)
            ws = load_workbook(out)["Topical Map"]
            hdr = [c.value for c in ws[1]]
            self.assertEqual(hdr[-1], "Layout and function (U-72)")
            self.assertEqual(ws.cell(2, len(hdr)).value, "hybrid price page")
            self.assertEqual(hdr[17], "Status")


class AioAudit(unittest.TestCase):
    """aio_audit.py: each AI Overview sentence is traced to the cited passage closest to it (offline pages, made-up test text)."""

    PAGE_A = ("<html><head><title>A</title><script type='application/ld+json'>{\"@type\":\"Article\"}</script></head><body><nav>menu</nav>"
              "<h1>Everest Base Camp Trek Difficulty</h1><p>The Everest Base Camp trek is a moderate to challenging trek because of altitude, not technical terrain.</p>"
              "<h2>Daily walking hours</h2><p>Trekkers walk 5 to 7 hours a day on most days of the 14 day itinerary.</p></body></html>")
    PAGE_B = "<html><body><h1>EBC guide</h1><p>No climbing experience is needed, but good fitness helps on long walking days.</p><form><button>Book</button></form></body></html>"

    def run_audit(self, aio_lines, formula=False):
        import aio_audit as A
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        open(os.path.join(tmp, "a.html"), "w", encoding="utf-8").write(self.PAGE_A)
        open(os.path.join(tmp, "b.html"), "w", encoding="utf-8").write(self.PAGE_B)
        txt = ["QUERY: ebc difficulty", "AIO:"] + aio_lines + ["CITED:",
               "https://a.test/d#:~:text=moderate%20to%20challenging,technical%20terrain", "https://b.test/g"]
        open(os.path.join(tmp, "aio.txt"), "w", encoding="utf-8").write("\n".join(txt))
        data = A.read_input(os.path.join(tmp, "aio.txt"))
        res = A.audit(data, {"https://a.test/d": os.path.join(tmp, "a.html"), "https://b.test/g": os.path.join(tmp, "b.html")})
        out = os.path.join(tmp, "o.xlsx")
        A.write_xlsx(res, out)
        return res, out

    def test_sentence_goes_to_its_page_with_googles_highlight(self):
        res, _ = self.run_audit(["The Everest Base Camp trek is moderate to challenging, mainly because of altitude.", "- No climbing experience is needed."])
        s1, s2 = res["sentences"]
        self.assertEqual((s1["verdict"], s1["source"]), ("match", "https://a.test/d"))
        self.assertIn("moderate to challenging", s1["google_highlight"])
        self.assertIn("H1: Everest Base Camp Trek Difficulty", s1["heading"])
        self.assertEqual((s2["verdict"], s2["source"]), ("match", "https://b.test/g"))
        self.assertIn("no climbing experience is needed", s2["shared_phrases"])

    def test_sentence_no_cited_page_states_is_an_open_slot(self):
        res, _ = self.run_audit(["Helicopter rescue insurance is strongly recommended for every visitor."])
        self.assertEqual(res["sentences"][0]["verdict"], "no cited passage found")
        self.assertIn("open slot", res["sentences"][0]["note"])

    def test_page_facts_and_safe_workbook(self):
        res, out = self.run_audit(["=HYPERLINK(\"x\") Trekkers walk 5 to 7 hours a day."])
        pages = {p["url"]: p for p in res["pages"]}
        self.assertIn("Article", pages["https://a.test/d"]["schema"])
        self.assertIn("form", pages["https://b.test/g"]["above_fold_fetch_order"])
        from openpyxl import load_workbook
        wb = load_workbook(out)
        self.assertEqual(wb.sheetnames, ["Sentences", "Pattern", "Pages", "Phrases", "Notes"])
        self.assertNotEqual(wb["Sentences"].cell(2, 2).data_type, "f")

    def test_unreadable_page_is_reported_not_fatal(self):
        import aio_audit as A
        p = A.load_page("http://127.0.0.1:9/nothing", {})
        self.assertTrue(p["status"].startswith("not read"))
        self.assertIn("--html", p["status"])


import section_read as SR  # noqa: E402


class SectionRead(unittest.TestCase):
    """U-88: found on the EBC age-limit article (16 October 2026) — the brief planned 80–170-word rows while competitors
    covered the same topics in up to 330 words, and only the user noticed."""
    COMP = ("Everest Base Camp Trek for Families.\nIntro line about the trek for every family who plans it this year.\n"
            "How Should the Itinerary Be Planned.\nA standard 12 to 14 day plan is already moderate for most trekkers here.\n"
            "Two nights in Namche Bazaar.\nTwo nights in Dingboche.\nEarlier starts above 4,000 m.\nA buffer day for Lukla flights.\n"
            "Best Heritage Tour uses a 16-day itinerary for seniors and kids.\nThe Nepal Tourism Board lists the route.\n"
            "Group Size.\nMin. 2 Pax and a maximum of 12 people per group on every departure we run.\n")

    def brief(self, owner="self", limit=100):
        return {"page": {"central_entity": "Everest Base Camp Trek"},
                "rows": [{"vector": "Is There an Age Limit for the Everest Base Camp Trek?", "word_limit": 100, "owner": "self"},
                         {"vector": "How Should the Itinerary Change for Kids and Seniors?", "word_limit": limit, "owner": owner,
                          "section_terms": ["itinerary", "acclimatization days"], "attributes": ["itinerary planned"]}]}

    def test_sections_split_and_counted(self):
        secs = SR.split_sections(self.COMP)
        heads = [s["heading"] for s in secs]
        self.assertIn("How Should the Itinerary Be Planned", heads)
        it = [s for s in secs if s["heading"].startswith("How Should")][0]
        self.assertGreaterEqual(it["facts"], 5)

    def test_section_goes_to_its_row_and_raises_the_limit(self):
        comp = [("tfstents", s) for s in SR.split_sections(self.COMP)]
        rows, _ = SR.match(self.brief(), comp)
        self.assertEqual([m["heading"] for m in rows[1]["matched"]], ["How Should the Itinerary Be Planned"])
        self.assertGreater(rows[1]["suggested_word_limit"], 100)
        self.assertFalse(rows[0]["matched"], "'Group Size' must not match the age row")

    def test_owner_row_keeps_its_limit(self):
        comp = [("tfstents", s) for s in SR.split_sections(self.COMP)]
        rows, _ = SR.match(self.brief(owner="/ebc/itinerary/"), comp)
        self.assertEqual(rows[1]["suggested_word_limit"], 100)

    def test_unsplit_blob_is_not_used(self):
        blob = "Forum Thread Title Here.\n" + ("word " * 700) + "itinerary seniors kids 14 days Namche.\n"
        rows, unmatched = SR.match(self.brief(), [("reddit", s) for s in SR.split_sections(blob)])
        self.assertFalse(rows[1]["matched"])
        self.assertTrue(any("not split" in u.get("why", "") for u in unmatched))


class SectionReadCheck(unittest.TestCase):
    def setUp(self):
        self._up = tempfile.mkdtemp(); L.UPLOADS_DIR = self._up

    def tearDown(self):
        shutil.rmtree(self._up, ignore_errors=True)

    def run_(self, b):
        return {r["id"]: (r["status"], r["detail"]) for r in VB.run_checks(b, {}, [], None, aio_ledger(), VM.load_rules(), False)}

    def test_missing_section_read_warns(self):
        self.assertEqual(self.run_(visual_brief())["K141w"][0], "WARN")

    def test_low_limit_warns_until_reason(self):
        b = visual_brief()
        n = len(b["rows"])
        b["section_read"] = {"rows": [{"row": i, "suggested_word_limit": (999 if i == 2 else 0), "max_facts": 40} for i in range(1, n + 1)]}
        st, detail = self.run_(b)["K141w"]
        self.assertEqual(st, "WARN"); self.assertIn("row 2", detail)
        b["rows"][1]["word_limit_reason"] = "matched sections are the itinerary page's day-by-day plan"
        self.assertEqual(self.run_(b)["K141w"][0], "PASS")


class IntakeSanity(unittest.TestCase):
    """U-92: the Keyword Segregator output for the age page was all 'elevation' queries; an Entity file's scores were dates."""

    def test_off_topic_query_source_is_flagged(self):
        led = {"sources": [
            {"name": "Keyword Segregator: Queries", "kind": "query", "items": [{"item": f"everest base camp elevation {i}"} for i in range(20)]},
            {"name": "AI Overview: Fan-out queries", "kind": "query", "items": [{"item": f"everest base camp minimum age for kids {i}"} for i in range(20)]},
            {"name": "SERP Analysis: Entity relationships", "kind": "relationship", "items": [{"item": "Namche Bazaar | on route | EBC"}] * 12}]}
        _, rows = L.relevance_rows(led, "Everest Base Camp Trek age limit", "Everest Base Camp Trek", ["kids", "seniors", "minimum"])
        flags = {r["source"]: r["flag"] for r in rows}
        self.assertTrue(flags["Keyword Segregator: Queries"])
        self.assertFalse(flags["AI Overview: Fan-out queries"])
        self.assertFalse(flags["SERP Analysis: Entity relationships"], "GPT components are never flagged")

    def test_score_column_turned_into_dates(self):
        rows = [{"Entity": "Namche", "Importance Score": "2026-05-01 00:00:00"}, {"Entity": "Lukla", "Importance Score": "2026-04-01 00:00:00"}]
        self.assertEqual(L.date_converted(["Entity", "Importance Score"], rows), ["Importance Score"])
        self.assertEqual(L.date_converted(["Entity", "Importance Score"], [{"Entity": "x", "Importance Score": "5"}]), [])


import check_coverage as CC  # noqa: E402


class SourceTrace(unittest.TestCase):
    """C07: every patent, ranking system, Custom GPT component and U rule is traced to a source with rules."""

    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.ids = {r["id"] for r in VM.load_rules()}
        real = json.load(open(os.path.join(os.path.dirname(HERE), "references", "source_map.json"), encoding="utf-8"))
        self.sm = real

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def run_(self, sm, md="no patents here"):
        open(os.path.join(self.d, "notes.md"), "w", encoding="utf-8").write(md)
        json.dump(sm, open(os.path.join(self.d, "source_map.json"), "w", encoding="utf-8"))
        return CC.source_problems(self.ids, self.d)

    def test_real_map_is_complete(self):
        self.assertEqual(CC.source_problems(self.ids), [])

    def test_new_patent_without_rule_fails(self):
        self.assertTrue([p for p in self.run_(self.sm, "see US12345678B2") if "US12345678B2" in p])

    def test_untraced_u_rule_fails(self):
        sm = json.loads(json.dumps(self.sm))
        for e in sm["sources"]:
            if e["id"] == "session:2026-10-16-ebc-age":
                e["rules"].remove("U-94")
        self.assertTrue([p for p in self.run_(sm) if "U-94" in p])

    def test_missing_gpt_component_fails(self):
        sm = {"sources": [e for e in self.sm["sources"] if e["id"] != "gpt:AI Overview: Fan-out queries"]}
        self.assertTrue([p for p in self.run_(sm) if "Fan-out queries" in p])


import source_ledger as SLG  # noqa: E402


class SourceLedger(unittest.TestCase):
    """C08: every paragraph of every source the skill learned from is carried by a rule or skipped with a reason."""
    TEXT = ("=== page 1 ===\nWhat is visual semantics?\nVisual semantics is a meaning model for segmenting\ndocuments alongside text.\n"
            "Be the brand customers find first.\nhttps://example.com/article 1/52\nA topical map should define the page type and layout.\n")

    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.txt = os.path.join(self.d, "a.txt"); open(self.txt, "w", encoding="utf-8").write(self.TEXT)
        self.led = os.path.join(self.d, "sl.json")
        subprocess.run([sys.executable, "-X", "utf8", os.path.join(S, "source_ledger.py"), "add", self.led, "--id", "a", "--file", self.txt],
                       check=True, capture_output=True)
        self.rules = os.path.join(S, "koray_rules.txt")

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def decide(self, dec):
        led = SLG.load(self.led)
        for p in led["sources"][0]["paragraphs"]:
            p["use"] = dec.get(p["n"], "")
        return led

    def test_page_furniture_dropped_and_paragraphs_joined(self):
        paras = SLG.paragraphs(self.TEXT, [])
        self.assertEqual(paras[1], "Visual semantics is a meaning model for segmenting documents alongside text.")
        self.assertFalse([p for p in paras if "1/52" in p or "=== page" in p])

    def test_unread_paragraph_fails(self):
        self.assertTrue([p for p in SLG.problems(SLG.load(self.led), self.rules) if "not read" in p])

    def test_all_decided_passes(self):
        n = len(SLG.load(self.led)["sources"][0]["paragraphs"])
        led = self.decide({i: "rule:U-72" if i > 1 else "skip: section heading of the article" for i in range(1, n + 1)})
        self.assertEqual(SLG.problems(led, self.rules), [])

    def test_unknown_rule_short_skip_and_new_fail(self):
        led = self.decide({1: "rule:U-999", 2: "skip: ad", 3: "new: component catalogue"})
        p = " ".join(SLG.problems(led, self.rules))
        self.assertIn("not in the registry", p); self.assertIn("skip needs a reason", p); self.assertIn("needs a new rule", p)

    def test_changed_source_text_is_detected(self):
        open(self.txt, "a", encoding="utf-8").write("A new paragraph was added later to the source.\n")
        self.assertTrue([p for p in SLG.problems(SLG.load(self.led), self.rules, self.d) if "changed" in p])


class BadInput(unittest.TestCase):
    """2026-10-16 bad-input run: 20 of 91 calls crashed with a traceback (missing file, broken JSON, no ledger), and a JSON
    file saved by Windows PowerShell (UTF-8 with BOM) was rejected."""

    def setUp(self):
        self.d = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def cli(self, script, *args):
        return subprocess.run([sys.executable, "-X", "utf8", os.path.join(S, script), *args], capture_output=True, text=True,
                              encoding="utf-8", errors="replace", cwd=self.d)

    def test_missing_and_broken_files_give_a_message_not_a_traceback(self):
        bad = os.path.join(self.d, "bad.json"); open(bad, "w").write("{oops")
        for script, args in (("validate_brief.py", [bad]), ("validate_brief.py", [os.path.join(self.d, "none.json")]),
                             ("validate_map.py", [bad]), ("ledger.py", ["gate", bad]), ("section_read.py", [bad, bad]),
                             ("ledger.py", ["init", os.path.join(self.d, "l.json")])):
            r = self.cli(script, *args)
            self.assertNotIn("Traceback", r.stderr, f"{script} {args}")
            self.assertNotEqual(r.returncode, 0)

    def test_not_a_ledger_is_named(self):
        e = os.path.join(self.d, "e.json"); open(e, "w").write("{}")
        r = self.cli("ledger.py", "gate", e)
        self.assertIn("is not a Data Ledger", r.stderr)

    def test_bom_json_is_read(self):
        led = os.path.join(self.d, "led.json")
        self.assertEqual(self.cli("ledger.py", "init", led, "--site", "x.com", "--mode", "brief").returncode, 0)
        raw = open(led, encoding="utf-8").read()
        open(led, "w", encoding="utf-8-sig").write(raw)  # what PowerShell's Out-File / Set-Content -Encoding utf8 writes
        r = self.cli("ledger.py", "report", led)
        self.assertNotIn("BOM", r.stderr)
        self.assertIn("DATA LEDGER", r.stdout)


class AioCitedPassages(unittest.TestCase):
    """U-106 to U-115 (2026-10-17): per-sentence cited links, match type, drift, comment sections, K142/K143, assignee.
    Found on 5 real EBC AI Overviews: Google joined ranges, changed 6,000 m to 5,000 m, and a matcher read readers' comments."""

    PAGE = ("<html><body><header><p>Site menu words that are not content at all</p></header>"
            "<h1>Everest Base Camp Trek Cost</h1>"
            "<h2>How much does travel insurance cost?</h2>"
            "<p>Most trekkers pay between USD 100 and USD 250 for a policy covering a 30-day Nepal trip, with evacuation cover up to 6,000 meters.</p>"
            "<ul><li>Guide: USD 25 to USD 35 per day for a licensed trekking guide.</li></ul>"
            "<ol class='wp-block-comment-template'><li class='comment'><p>Hi Pradeep, the permit costs NPR 3,000 and insurance covers 6,000 meters for sure.</p></li></ol>"
            "</body></html>")

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self._up = tempfile.mkdtemp(); L.UPLOADS_DIR = self._up
        open(os.path.join(self.tmp, "p.html"), "w", encoding="utf-8").write(self.PAGE)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True); shutil.rmtree(self._up, ignore_errors=True)

    def audit(self, lines):
        import aio_audit as A
        p = os.path.join(self.tmp, "aio.txt")
        open(p, "w", encoding="utf-8").write("\n".join(["QUERY: ebc cost", "AIO:"] + lines) + "\n")
        data = A.read_input(p)
        return data, A.audit(data, {"https://p.test/cost": os.path.join(self.tmp, "p.html")})

    def test_per_sentence_citations_are_read(self):
        data, res = self.audit(["S1: Travel insurance costs $100 to $250 and must cover trekking above 5,000 meters.",
                                "CITED: https://p.test/cost", "S2: Porters carry 25 kg.", "FANOUT:", "ebc insurance"])
        self.assertEqual([g["cited"] for g in data["groups"]], [["https://p.test/cost"], []])
        self.assertTrue(res["per_sentence_citations"])
        s1, s2 = res["sentences"]
        self.assertEqual((s1["cited"], s2["cited"]), ("yes", "no"))
        self.assertEqual(s2["verdict"], "no cited passage found")     # uncited = open slot, never matched to another page
        self.assertEqual(res["fanout"], ["ebc insurance"])

    def test_drift_and_format_and_position(self):
        _, res = self.audit(["S1: Travel insurance costs $100 to $250 and must cover trekking above 5,000 meters.", "CITED: https://p.test/cost"])
        s = res["sentences"][0]
        self.assertEqual(s["source_format"], "paragraph")
        self.assertEqual(s["question_heading"], "yes")
        self.assertEqual(s["first_after_heading"], "yes")
        self.assertIn("5000", s["numbers_not_in_source"])           # Google's 5,000 m against the page's 6,000 m
        self.assertIn("U-109", s["drift_hint"])
        self.assertIn(s["match_type"], ("copy", "close", "paraphrase", "abstract"))
        self.assertEqual(res["pattern"]["format"], {"paragraph": 1})

    def test_header_and_readers_comments_are_not_the_page(self):
        import aio_audit as A
        pg = A.load_page("https://p.test/cost", {"https://p.test/cost": os.path.join(self.tmp, "p.html")})
        text = " ".join(b["text"] for b in pg["blocks"])
        self.assertNotIn("Pradeep", text)
        self.assertNotIn("Site menu", text)
        self.assertIn("licensed trekking guide", text)

    def test_old_single_cited_form_still_works(self):
        data, res = self.audit(["Guides cost $35 per day.", "CITED:", "https://p.test/cost"])
        self.assertEqual(data["groups"], [])
        self.assertFalse(res["per_sentence_citations"])
        self.assertEqual(res["sentences"][0]["source"], "https://p.test/cost")

    def ledger(self, **item):
        led = aio_ledger()
        led["sources"][0]["items"][0].update({"cited": "yes", **item})
        return led

    def run_(self, b, led):
        return {r["id"]: (r["status"], r["detail"]) for r in VB.run_checks(b, {}, [], None, led, VM.load_rules(), False)}

    def test_K142_needs_the_audit_fields_and_the_pattern(self):
        b = brief()
        self.assertEqual(self.run_(b, self.ledger())["K142"][0], "FAIL")
        led = self.ledger(match_type="close", source_format="paragraph", source_position="top")
        self.assertIn("aio_pattern", self.run_(b, led)["K142"][1])
        b["aio_pattern"] = {"format": {"paragraph": 1}, "position": {"top": 1}}
        self.assertIn("passage_style", self.run_(b, led)["K142"][1])
        b["aio_pattern"]["passage_style"] = "paragraph sentence first; each AI Overview attribute in the first third"
        self.assertEqual(self.run_(b, led)["K142"][0], "PASS")
        self.assertEqual(self.run_(b, self.ledger(match_type="blocked", source_format="blocked", source_position="blocked"))["K142"][0], "FAIL")

    def test_K143_drift_and_fact_source(self):
        b = brief()
        self.assertIn("drift missing", self.run_(b, self.ledger())["K143"][1])
        led = self.ledger(drift="none", numbers_not_in_source="5000")
        self.assertIn("not in the cited passage", self.run_(b, led)["K143"][1])
        led = self.ledger(drift="number changed: the cited page says 6,000 m", numbers_not_in_source="5000")
        self.assertEqual(self.run_(b, led)["K143"][0], "PASS")
        b["facts"].append({"entity": "EBC trek", "attribute": "insurance altitude", "value": "6,000 m", "status": "verified",
                           "publish": "state", "source": "AI Overview"})
        self.assertIn("is the AI Overview itself", self.run_(b, led)["K143"][1])
        b["facts"][-1]["source"] = "nepalhikingteam.com cited passage (internal check)"
        self.assertEqual(self.run_(b, led)["K143"][0], "PASS")

    def test_aio_import_copies_fields_by_sentence(self):
        led_path = os.path.join(self.tmp, "led.json")
        json.dump(aio_ledger(), open(led_path, "w", encoding="utf-8"))
        audit = {"per_sentence_citations": True, "pattern": {"format": {"paragraph": 1}},
                 "sentences": [{"sentence": "The trek takes 14 days.", "cited": "yes", "cited_urls": "https://p.test/cost",
                                "match_type": "close", "source_format": "paragraph", "source_position": "top",
                                "numbers_not_in_source": "", "drift_hint": ""}]}
        ap = os.path.join(self.tmp, "a.json"); json.dump(audit, open(ap, "w", encoding="utf-8"))
        r = subprocess.run([sys.executable, "-X", "utf8", os.path.join(S, "ledger.py"), "aio-import", led_path, "--name", "AI Overview: Sentences", ap],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        it = json.load(open(led_path, encoding="utf-8"))["sources"][0]["items"][0]
        self.assertEqual((it["match_type"], it["source_format"], it["cited"]), ("close", "paragraph", "yes"))
        self.assertIn("1 items matched", r.stdout)

    def test_patent_without_assignee_fails_C08(self):
        d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, d)
        t = os.path.join(d, "p.txt"); open(t, "w", encoding="utf-8").write("TITLE: A patent.\n\nIt describes a design for search.\n")
        sl = os.path.join(d, "sl.json")
        run = lambda *a: subprocess.run([sys.executable, "-X", "utf8", os.path.join(S, "source_ledger.py"), *a], capture_output=True, text=True)  # noqa: E731
        run("add", sl, "--id", "patent:US1B1", "--file", t)
        led = SLG.load(sl)
        for p in led["sources"][0]["paragraphs"]:
            p["use"] = "skip: test paragraph without an instruction"
        SLG.save(led, sl)
        self.assertTrue([x for x in SLG.problems(SLG.load(sl), os.path.join(S, "koray_rules.txt")) if "no assignee" in x])
        self.assertEqual(run("set", sl, "--id", "patent:US1B1", "--assignee", "Google LLC").returncode, 0)
        self.assertEqual(SLG.problems(SLG.load(sl), os.path.join(S, "koray_rules.txt")), [])

    def test_new_rules_are_in_the_registry(self):
        rules = {r["id"]: r for r in VM.load_rules()}
        for rid in ("U-106", "U-107", "U-108", "U-109", "U-110", "U-111", "U-112", "U-113", "U-114", "U-115"):
            self.assertIn(rid, rules)
        self.assertEqual(rules["U-108"]["auto"], ["K142"])
        self.assertEqual(rules["U-109"]["auto"], ["K143"])


class RankingResearchRules(unittest.TestCase):
    """U-116 to U-121 (2026-10-17): ranking notes and ranking patents read in full. K144 enforces U-119 (dated facts)."""

    def run_(self, b):
        return {r["id"]: (r["status"], r["detail"]) for r in VB.run_checks(b, {}, [], None, aio_ledger(), VM.load_rules(), False)}

    def permit_brief(self, last_checked="2026-10-01", step="Passage: permit fee. Entity: Sagarmatha National Park. Confirmed value: NPR 3,000. last checked Oct 2026."):
        b = brief()
        b["facts"].append({"entity": "Sagarmatha National Park", "attribute": "permit fee", "value": "NPR 3,000", "status": "verified",
                           "source": "ntb.gov.np", "last_checked": last_checked, "publish": "state"})
        b["rows"][1]["steps"].append(step)
        return b

    def test_K144_changing_fact_needs_a_date_and_prints_it(self):
        self.assertEqual(self.run_(self.permit_brief())["K144"][0], "PASS")
        self.assertIn("is not a date", self.run_(self.permit_brief(last_checked="recently"))["K144"][1])
        b = self.permit_brief(step="Passage: permit fee. Entity: Sagarmatha National Park. Confirmed value: NPR 3,000.")
        self.assertIn("last checked <month year>", self.run_(b)["K144"][1])

    def test_K144_ignores_held_and_stable_facts(self):
        b = self.permit_brief(last_checked="")
        b["facts"][-1]["publish"] = "hold"
        self.assertEqual(self.run_(b)["K144"][0], "PASS")             # a held value is never printed
        self.assertIn("no published fact with a changing value", self.run_(brief())["K144"][1])   # duration is not a changing attribute

    def test_new_rules_are_in_the_registry(self):
        rules = {r["id"]: r for r in VM.load_rules()}
        for rid in ("U-116", "U-117", "U-118", "U-119", "U-120", "U-121"):
            self.assertIn(rid, rules)
        self.assertEqual(rules["U-119"]["auto"], ["K144"])
        self.assertIn("US7346839B2", rules["U-117"]["text"])
        sm = json.load(open(os.path.join(HERE, "..", "references", "source_map.json"), encoding="utf-8-sig"))
        traced = {r for e in sm["sources"] for r in e.get("rules", [])}
        self.assertTrue({"U-116", "U-117", "U-118", "U-119", "U-120", "U-121"} <= traced)

    def test_full_reading_rules_and_corrections(self):
        """U-122 to U-124 (papers, patents, Google docs read in full) are review rules, traced, and the corrections are written."""
        rules = {r["id"]: r for r in VM.load_rules()}
        for rid in ("U-122", "U-123", "U-124"):
            self.assertIn(rid, rules)
            self.assertEqual(rules[rid]["auto"], [])
        self.assertIn("manipulate generative AI responses", rules["U-122"]["text"])
        sm = json.load(open(os.path.join(HERE, "..", "references", "source_map.json"), encoding="utf-8-sig"))
        traced = {r for e in sm["sources"] for r in e.get("rules", [])}
        self.assertTrue({"U-122", "U-123", "U-124"} <= traced)
        src = open(os.path.join(HERE, "..", "references", "sources.md"), encoding="utf-8").read()
        for needle in ("Rank anything first", "Twiddler Quick Start Guide", "Locker 20", "US8595225"):
            self.assertIn(needle, src)


class LectureBriefChecks(unittest.TestCase):
    """Batch 3 (2026-10-18): the measurable part of 17 lecture review rules in the brief (K146w-K163); found on the real
    age brief: a heading copied from PAA (K154) and links without a written reason (K151)."""

    def run_(self, data, ledger=None):
        out = {}
        VB.lecture_brief_checks(data, data["rows"], ledger, lambda cid, ok, msg, severity="error": out.__setitem__(cid, ok))
        return out

    def brief(self):
        return {"page": {"page_type": "Informational", "role": "root", "central_entity": "Everest Base Camp Trek",
                         "csi_predicate": "plan and book the Everest Base Camp Trek"},
                "rows": [{"vector": "Everest Base Camp Trek: Cost, Days and Permits", "level": "H1", "zone": "MC", "word_limit": 120, "non_commodity": "x",
                          "steps": ["Answer plan: plan and book the trek"]},
                         {"vector": "How Much Does the Trek Cost?", "level": "H2", "zone": "MC", "word_limit": 300, "non_commodity": "our prices",
                          "connection": "Anchor: \"Everest Base Camp Trek Cost\" → /cost/ — reason: the cost page owns the price breakdown"},
                         {"vector": "Is the Trek Safe?", "level": "H3", "zone": "SC", "word_limit": 80, "non_commodity": "x"}]}

    def test_good_brief_passes(self):
        r = self.run_(self.brief(), {"sources": [{"name": "PAA", "kind": "query", "items": [{"item": "How long is the trek?"}]}]})
        self.assertTrue(all(r.values()), r)

    def test_planted_errors_are_caught(self):
        b = self.brief()
        b["rows"][0]["vector"] = "Costs and Days: Everest Base Camp Trek"          # K155 entity after the colon, K147 root H1 still names it
        b["rows"][1]["vector"] = "Trek Cost Breakdown"                              # K146w not a question
        b["rows"][1]["connection"] = "Anchor: \"Cost\" → /cost/"                     # K151 no reason
        b["rows"][2]["vector"] = "How long is the trek?"                             # K154 copied from PAA
        r = self.run_(b, {"sources": [{"name": "PAA", "kind": "query", "items": [{"item": "How long is the trek?"}]}]})
        for cid in ("K155", "K146w", "K151", "K154"):
            self.assertFalse(r[cid], cid)
        b["rows"][1]["zone"], b["rows"][2]["zone"] = "SC", "SC"
        b["rows"][0]["word_limit"] = 10
        r = self.run_(b)
        self.assertFalse(r["K149"])                                                 # macro context under half
        self.assertFalse(r["K150w"])                                                # no link in MC

    def test_K165_comparison_table_columns(self):
        b = self.brief()
        b["rows"][1]["vector"] = "Is the Trek Harder Than Kilimanjaro or Annapurna?"
        b["rows"][1]["visual"] = {"component": "table", "columns": ["Trek", "Altitude"]}
        self.assertFalse(self.run_(b)["K165"])
        b["rows"][1]["visual"]["columns"].append("Days")
        self.assertTrue(self.run_(b)["K165"])

    def test_registry_names_the_checks_and_keeps_review(self):
        rules = {r["id"]: r for r in VM.load_rules()}
        for rid, k in (("L50-04", "K154"), ("L23-01", "K151"), ("L18-01", "K146w"), ("L19-04", "K114")):
            self.assertIn(k, rules[rid]["auto"])
            self.assertIn(rid, VM.PARTIAL_AUTO)
        self.assertIn("L50-04", VB.checklist_ids(VM.load_rules()))   # its reading: reviewer checklist or sample (2026-11-03)


class ReviewerAgent(unittest.TestCase):
    """U-127 / K164 (2026-10-18): a YMYL, quality, Root or money brief carries a fresh reviewer's findings, all resolved."""

    def k164(self, data):
        r = {x["id"]: x for x in VB.run_checks(data, {}, [], None, None, VM.load_rules(), True)}
        return r.get("K164")

    def test_review_is_required_and_findings_must_be_resolved(self):
        d, old = tempfile.mkdtemp(), VB.TEXT_DIR
        try:
            VB.TEXT_DIR = d
            data = {"page": {"url": "/x/", "ymyl": True, "page_type": "Informational"},
                    "rows": [{"vector": "Everest Base Camp Altitude", "level": "H1", "zone": "MC", "steps": []}]}
            self.assertEqual(self.k164(data)["status"], "FAIL")
            open(os.path.join(d, "brief_review.json"), "w").write("{}")
            data["review_agent"] = {"reviewer": "fresh agent", "file": "brief_review.json",
                                    "findings": [{"id": "F1", "row": 1, "problem": "H1 lacks the CSI"}], "resolved": {}}
            self.assertIn("not resolved", self.k164(data)["detail"])
            data["review_agent"]["resolved"] = {"F1": "fixed: H1 now names the booking intent"}
            self.assertIn("checklist", self.k164(data)["detail"])   # 2026-11-03: the reading of the script-checked rules
            cl = VB.checklist_ids(VM.load_rules())
            data["review_agent"]["checklist"] = {i: "ok" for i in cl}
            data["review_agent"]["checklist"][cl[0]] = "finding F1"
            self.assertEqual(self.k164(data)["status"], "PASS")
            data["review_agent"]["checklist"][cl[1]] = "looks fine"   # neither 'ok' nor 'finding <id>'
            self.assertEqual(self.k164(data)["status"], "FAIL")
            data["review_agent"]["checklist"][cl[1]] = "ok"
            data["page"]["ymyl"] = False
            self.assertIsNone(self.k164(data))   # an ordinary informational node does not need it
        finally:
            VB.TEXT_DIR = old
            shutil.rmtree(d, ignore_errors=True)


class LectureMapChecks(unittest.TestCase):
    """Batch 4 (2026-10-18): the measurable part of 9 lecture review rules in the map (A27w-A33w); on the real map the anchor
    'everest base camp trek 14 days' is used 47 times (L18-06 says at most 3)."""

    def run_(self, m):
        out = {}
        VM.lecture_map_checks(m, lambda cid, ok, msg, sev="error": out.__setitem__(cid, ok))
        return out

    def map_(self):
        n = lambda i, sec, layer, parent, url, **k: dict(id=i, section=sec, layer=layer, parent=parent, url=url,  # noqa: E731
                                                          title=k.get("title", "Everest Base Camp Trek " + i), meta_description="m",
                                                          image_file="a.jpg", alt_text="a", status="Green", **{x: v for x, v in k.items() if x != "title"})
        return {"setup": {"Central Entity": "Everest Base Camp Trek", "Homepage links": "/ebc/ and /ebc/cost/"},
                "nodes": [n("R1", "Core", "Root", None, "/ebc/"), n("C1", "Core", "Seed", "R1", "/ebc/cost/", quality_node=True, page_type="Commercial"),
                          n("O1", "Outer", "Seed", "R1", "/khumbu/"), n("O2", "Outer", "Node", "O1", "/khumbu/namche/")],
                "links": {"/ebc/": [{"to": "/ebc/cost/", "anchor": "cost"}], "/ebc/cost/": [{"to": "/ebc/", "anchor": "ebc"}],
                          "/khumbu/": [{"to": "/ebc/", "anchor": "trek"}, {"to": "/khumbu/namche/", "anchor": "namche"}],
                          "/khumbu/namche/": [{"to": "/ebc/", "anchor": "the trek"}]}}

    def test_good_map_passes(self):
        r = self.run_(self.map_())
        self.assertTrue(all(r.values()), r)

    def test_planted_errors_are_caught(self):
        m = self.map_()
        m["nodes"][1]["meta_description"] = ""                                   # A31
        m["setup"]["Homepage links"] = ""                                        # A28w
        m["links"]["/ebc/cost/"] = [{"to": "/khumbu/", "anchor": "x"}] * 4       # A32w anchor x4, A30w no link up to the root
        r = self.run_(m)
        for cid in ("A31", "A28w", "A32w", "A30w"):
            self.assertFalse(r[cid], cid)

    def test_registry(self):
        rules = {r["id"]: r for r in VM.load_rules()}
        self.assertIn("A32w", rules["L18-06"]["auto"])
        self.assertIn("L18-06", VM.PARTIAL_AUTO)


class ReviewQuotes(unittest.TestCase):
    """U-126 / K145 (2026-10-18): a PASS that only names a place proves nothing was read; the quote must be in the brief,
    inside the named row."""

    DATA = {"page": {"url": "/x/"}, "rows": [{"heading": "How high is Everest Base Camp?", "steps": ["Answer: Everest Base Camp sits at 5,364 m on the Khumbu Glacier."]},
                                            {"heading": "Why do heights differ?", "steps": ["Explain the glacier moves and tents spread over a wide area."]}]}

    def probs(self, rv):
        return VB.review_quote_problems(rv, self.DATA, self.DATA["rows"])

    def test_place_only_is_refused(self):
        self.assertIn("give {where, quote}", self.probs({"PASS": {"L69-04": "row 1"}})[0])

    def test_quote_in_the_named_row_passes(self):
        self.assertEqual(self.probs({"PASS": {"L69-04": {"where": "row 1, Answer step", "quote": "Everest Base Camp sits at 5,364 m"}}}), [])

    def test_quote_in_another_row_or_invented_fails(self):
        self.assertIn("not in row 2", self.probs({"PASS": {"L69-04": {"where": "row 2", "quote": "Everest Base Camp sits at 5,364 m"}}})[0])
        self.assertIn("not in the brief", self.probs({"PASS": {"L69-04": {"where": "Fact Register", "quote": "the camp is at 6,000 m high"}}})[0])

    def test_short_quote_and_stock_na_fail(self):
        self.assertIn("shorter than", self.probs({"FIXED": {"U-38": {"where": "row 1", "quote": "Everest Base Camp"}}})[0])
        self.assertIn("say why", self.probs({"N/A": {"U-64": "n/a"}})[0])
        self.assertEqual(self.probs({"N/A": {"U-64": "an article, not a package page: no facts box"}}), [])

    def test_list_form_does_not_crash(self):
        """2026-10-18: the real map kept PASS as a list; the quote checks crashed on it (AttributeError)."""
        self.assertIn("give {where, quote}", self.probs({"PASS": ["L69-04"], "N/A": ["L64-01"]})[0])

    def test_map_quotes_A34(self):
        m = {"nodes": [{"id": "CO1", "title": "Everest Base Camp Trek Cost: Package Price and Permits"}], "setup": {"Root page": "a category listing page"}}
        p = lambda rv: VM.map_quote_problems(rv, m)  # noqa: E731
        self.assertEqual(p({"PASS": {"L06-03": {"where": "node CO1", "quote": "Everest Base Camp Trek Cost: Package"}}}), [])
        self.assertIn("not in node CO1", p({"PASS": {"L06-03": {"where": "node CO1", "quote": "a category listing page here"}}})[0])
        self.assertIn("give {where, quote}", p({"PASS": ["L03-01"]})[0])
        rules = {r["id"]: r for r in VM.load_rules()}
        self.assertEqual(rules["U-128"]["auto"], ["A34"])

    def test_rule_is_locked_and_traced(self):
        rules = {r["id"]: r for r in VM.load_rules()}
        self.assertEqual(rules["U-126"]["auto"], ["K145"])
        self.assertIn("U-126", json.load(open(os.path.join(S, "koray_rules.lock"), encoding="utf-8"))["rules"])


class LiveData(unittest.TestCase):
    """U-125 (2026-10-18): SerpApi, Search Console and PageSpeed fetch scripts. Found on the first real fetch: SerpApi returned
    the AI Overview's lead-in sentences ('...boosters:') without the list items, and 3 of 8 cited links belonged to no block.
    Nothing here touches the network or needs a key."""

    SAVE = {"serp": {"organic_results": [{"link": "https://a.com/vaccines"}, {"link": "https://b.com/ebc"}],
                     "related_questions": [{"question": "Do I need a rabies vaccine for Nepal?"}],
                     "related_searches": [{"query": "nepal vaccines"}]},
            "ai_overview": {"text_blocks": [
                {"type": "paragraph", "snippet": "No vaccine is required to enter Nepal.", "reference_indexes": [0]},
                {"type": "paragraph", "snippet": "Keep routine boosters up to date:"}],
                "references": [{"index": 0, "link": "https://a.com/vaccines"}, {"index": 1, "link": "https://c.com/list"}]}}

    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.env = {k: v for k, v in os.environ.items() if k not in ("SERPAPI_KEY", "PAGESPEED_KEY", "GSC_KEY_FILE")}
        self.env["KORAY_KEYS_DIR"] = os.path.join(self.d, "no-keys")

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def run_script(self, script, *args):
        return subprocess.run([sys.executable, "-X", "utf8", os.path.join(S, script), *args], capture_output=True, text=True,
                              encoding="utf-8", errors="replace", cwd=self.d, env=self.env)

    def fetch_saved(self, save):
        p = os.path.join(self.d, "save.json")
        json.dump(save, open(p, "w", encoding="utf-8"))
        r = self.run_script("serp_fetch.py", "ebc vaccination", "--json", p, "--out", os.path.join(self.d, "serp"))
        self.assertEqual(r.returncode, 0, r.stderr)
        return r, sorted(os.listdir(os.path.join(self.d, "serp")))

    def test_dropped_list_items_make_an_incomplete_file_the_ledger_and_audit_refuse(self):
        r, files = self.fetch_saved(self.SAVE)
        self.assertIn("list items missing after S2", r.stdout)
        self.assertIn("tied to no block", r.stdout)
        inc = [f for f in files if f.endswith("-aio.incomplete.txt")]
        self.assertEqual(len(inc), 1)
        self.assertFalse(any(f.endswith("-aio.txt") for f in files))
        path = os.path.join(self.d, "serp", inc[0])
        led = os.path.join(self.d, "led.json")
        subprocess.run([sys.executable, os.path.join(S, "ledger.py"), "init", led, "--site", "x.com", "--mode", "brief"], capture_output=True)
        a = subprocess.run([sys.executable, "-X", "utf8", os.path.join(S, "ledger.py"), "add", led, "--name", "AI Overview: Sentences — serpapi",
                            "--kind", "aio", "--file", path, "--sentences"], capture_output=True, text=True, encoding="utf-8")
        self.assertNotEqual(a.returncode, 0)
        self.assertIn("incomplete", a.stderr)
        b = self.run_script("aio_audit.py", path, os.path.join(self.d, "out.xlsx"))
        self.assertEqual(b.returncode, 2)
        self.assertIn("incomplete", b.stdout)

    def test_links_tied_to_no_block_also_mean_incomplete(self):
        """2026-10-18 vaccination capture: 2 blocks, no lead-in ending in ':', but 4 of 7 cited links belonged to no block."""
        save = json.loads(json.dumps(self.SAVE))
        save["ai_overview"]["text_blocks"][1] = {"type": "paragraph", "snippet": "Ask me for gear tips."}
        r, files = self.fetch_saved(save)
        self.assertIn("tied to no block", r.stdout)
        self.assertTrue(any(f.endswith("-aio.incomplete.txt") for f in files))

    def test_complete_aio_is_written_in_the_audit_format_with_per_block_links(self):
        save = json.loads(json.dumps(self.SAVE))
        save["ai_overview"]["text_blocks"].append({"type": "list", "list": [
            {"title": "Tdap", "snippet": "a booster every 10 years.", "reference_indexes": [1]}]})
        r, files = self.fetch_saved(save)
        self.assertNotIn("WARNING", r.stdout)
        aio = [f for f in files if f.endswith("-aio.txt")][0]
        text = open(os.path.join(self.d, "serp", aio), encoding="utf-8").read()
        self.assertIn("S1: No vaccine is required to enter Nepal.\nCITED: https://a.com/vaccines", text)
        self.assertIn("S3: Tdap: a booster every 10 years.\nCITED: https://c.com/list", text)
        self.assertIn("COMPETITORS:\nhttps://a.com/vaccines", text)
        for part in ("-paa.txt", "-related.txt", "-organic.txt", "-fetch.json"):
            self.assertTrue(any(f.endswith(part) for f in files), part)
        meta = json.load(open(os.path.join(self.d, "serp", [f for f in files if f.endswith("-fetch.json")][0]), encoding="utf-8"))
        self.assertEqual(meta["provider"], "serpapi")
        self.assertIn("serpapi", r.stdout.split("ledger names:")[1])

    def test_no_key_or_unknown_provider_stops_with_a_message_and_writes_nothing(self):
        r = self.run_script("serp_fetch.py", "ebc", "--out", "serp")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("SERPAPI_KEY is not set", r.stderr)
        self.env["SERP_PROVIDER"] = "nosuch"
        r = self.run_script("serp_fetch.py", "ebc", "--out", "serp")
        self.assertIn("is not built", r.stderr)
        self.assertFalse(os.path.exists(os.path.join(self.d, "serp")))
        r = self.run_script("pagespeed.py", "https://x.com/")
        self.assertIn("PAGESPEED_KEY is not set", r.stderr)
        r = self.run_script("gsc.py", "sites")
        self.assertNotIn("Traceback", r.stderr)
        self.assertNotEqual(r.returncode, 0)

    def test_key_is_never_printed(self):
        self.env["SERPAPI_KEY"] = "SECRET-KEY-123"
        self.env["SERP_PROVIDER"] = "nosuch"
        r = self.run_script("serp_fetch.py", "ebc")
        self.assertNotIn("SECRET-KEY-123", r.stdout + r.stderr)

    def test_gsc_property_pick_and_window(self):
        import gsc
        found = [("sc-domain:exampel-treks.com", "siteUnverifiedUser"), ("https://x.com/", "siteOwner"),
                 ("https://x.com/blog/", "siteFullUser"), ("sc-domain:y.com", "siteOwner")]
        self.assertEqual(gsc.pick_site("https://www.y.com/a", found), "sc-domain:y.com")
        self.assertEqual(gsc.pick_site("https://x.com/blog/post", found), "https://x.com/blog/")
        self.assertIsNone(gsc.pick_site("https://exampel-treks.com/a", found))  # unverified is never used
        start, end, days = gsc.window(9999)
        self.assertEqual(days, gsc.MAX_DAYS)
        self.assertEqual((end - start).days, gsc.MAX_DAYS - 1)
        rows = gsc.flat([{"keys": ["ebc cost", "https://x.com/c"], "clicks": 3.0, "impressions": 40.0, "ctr": 0.075, "position": 8.123456}],
                        ["query", "page"])
        self.assertEqual(rows[0], {"query": "ebc cost", "page": "https://x.com/c", "clicks": 3, "impressions": 40, "ctr": 0.075, "position": 8.1235})

    def test_pagespeed_median_run_and_fixes(self):
        import pagespeed as P
        def lh(score, tbt):
            return {"lighthouseResult": {"categories": {"performance": {"score": score}},
                                         "audits": {"total-blocking-time": {"displayValue": f"{tbt}\xa0ms"},
                                                    "bootup-time": {"title": "Reduce JavaScript execution time", "score": 0.2,
                                                                    "metricSavings": {"TBT": tbt}}}}}
        runs = [P.summary(lh(s, t)) for s, t in ((0.75, 600), (0.64, 900), (0.70, 700))]
        m = P.median_run(runs)
        self.assertEqual(m["scores"]["performance"], 70)
        self.assertEqual(m["lab"]["TBT"], "700 ms")
        self.assertEqual(m["performance_runs"], [75, 64, 70])
        self.assertIn("Reduce JavaScript execution time - saves TBT 700 ms", m["fix"])
        self.assertEqual(m["field_overall"], "no field data")

    def test_rule_and_docs(self):
        rules = {r["id"]: r for r in VM.load_rules()}
        self.assertIn("U-125", rules)
        self.assertIn("-aio.incomplete.txt", rules["U-125"]["text"])
        sm = json.load(open(os.path.join(HERE, "..", "references", "source_map.json"), encoding="utf-8-sig"))
        self.assertIn("U-125", {r for e in sm["sources"] for r in e.get("rules", [])})
        skill = open(os.path.join(HERE, "..", "SKILL.md"), encoding="utf-8").read()
        for needle in ("serp_fetch.py", "gsc.py", "pagespeed.py", "U-125"):
            self.assertIn(needle, skill)


class EntityCheck(unittest.TestCase):
    """U-129 (2026-10-18): Knowledge Graph and Wikidata. Found on the first real run: the user's brand is no entity for
    Google, 'Everest Base Camp Trek' shares the name with the camp, Wikidata gives Kala Patthar 5,645 m against our 5,545 m,
    and image files came back as 'commonsMedia' (not 'commons-media'). Nothing here touches the network."""

    def setUp(self):
        import entity_check as E
        self.E = E

    def test_kg_notes_no_entity_and_a_shared_name(self):
        self.assertIn("not a known entity", self.E.kg_summary({})["notes"][0])
        two = {"itemListElement": [{"resultScore": 11479, "result": {"name": "Everest Base Camp", "@type": ["Place", "Thing"]}},
                                   {"resultScore": 6464, "result": {"name": "Everest Base Camp Trek", "@type": ["TouristAttraction"]}}]}
        s = self.E.kg_summary(two)
        self.assertEqual(s["results"][0]["types"], ["Place"])
        self.assertIn("shares the name", s["notes"][0])
        two["itemListElement"][1]["resultScore"] = 97
        self.assertEqual(self.E.kg_summary(two)["notes"], [])

    def test_identifiers_images_and_class_links_are_not_attributes(self):
        snak = lambda dt, v: {"mainsnak": {"snaktype": "value", "datatype": dt, "datavalue": {"value": v}}}  # noqa: E731
        ent = {"claims": {"P2044": [snak("quantity", {"amount": "+5645", "unit": "http://www.wikidata.org/entity/Q11573"})],
                          "P18": [snak("commonsMedia", "x.jpg")], "P646": [snak("external-id", "/m/0x")],
                          "P31": [snak("wikibase-item", {"id": "Q8502"})]}}
        self.assertEqual(list(self.E.entity_props(ent)), ["P2044"])
        self.assertEqual(self.E.metres(self.E.snak_value(ent["claims"]["P2044"][0]["mainsnak"])[0]), 5645.0)
        self.assertAlmostEqual(self.E.metres("1000 {Q3710}"), 304.8)
        self.assertIsNone(self.E.metres("5 {Q828224}"))

    def test_types_root_rare_unique_and_missing_root(self):
        rows, missing = self.E.type_properties({"P17", "P131", "P3173"}, {"P17": 150, "P131": 92, "P3173": 1, "P625": 144}, 150, True)
        t = {r["property"]: r["suggested_type"] for r in rows}
        self.assertEqual(t, {"P17": "Root", "P131": "Rare", "P3173": "Unique"})
        self.assertEqual(missing, ["P625"])

    def test_facts_compare_flags_a_difference_and_never_rewrites(self):
        facts = [{"entity": "Kala Patthar", "attribute": "altitude", "value": "5,545 m"},
                 {"entity": "Namche Bazaar", "attribute": "altitude", "value": "3,440 m"},
                 {"entity": "CDC Yellow Book", "attribute": "sleeping altitude gain limit above 3,000 m", "value": "500 m per day"}]
        res = self.E.compare_facts(facts, {"Kala Patthar": 5645.0, "Namche Bazaar": 3440.0}.get)
        self.assertEqual(len(res), 2)
        self.assertIn("differs", res[0]["status"])
        self.assertIn("U-89", res[0]["status"])
        self.assertEqual(res[1]["status"], "agrees")
        self.assertEqual(facts[0]["value"], "5,545 m")

    def test_skill_and_registry_name_the_script(self):
        skill = open(os.path.join(os.path.dirname(S), "SKILL.md"), encoding="utf-8").read()
        self.assertIn("entity_check.py", skill)
        self.assertTrue(any(l.startswith("U-129 ") for l in open(os.path.join(S, "koray_rules.txt"), encoding="utf-8")))


class BingWebmaster(unittest.TestCase):
    """U-130 (2026-10-20): Bing Webmaster Tools API. Found on the first real run: query and page stats come as weekly rows
    (the same query once per week), positions are -1 when Bing has none, the data ended five months before the run, and
    the link API returned 0 links. Nothing here touches the network."""

    def setUp(self):
        import bing as B
        self.B = B

    def test_dates_and_site_pick(self):
        self.assertEqual(str(self.B.bing_date("/Date(1751587200000)/")), "2025-07-04")
        self.assertEqual(str(self.B.bing_date("/Date(1751587200000-0700)/")), "2025-07-04")
        self.assertIsNone(self.B.bing_date(None))
        found = [("https://example-treks.com/", True), ("https://x.com/blog/", True), ("https://y.com/", False)]
        self.assertEqual(self.B.pick_site("https://www.example-treks.com/a/", found), "https://example-treks.com/")
        self.assertEqual(self.B.pick_site("example-treks.com", found), "https://example-treks.com/")
        self.assertEqual(self.B.pick_site("https://x.com/blog/post", found), "https://x.com/blog/")
        self.assertIsNone(self.B.pick_site("https://x.com/other", found))
        self.assertIsNone(self.B.pick_site("https://y.com/a", found))  # not verified is never used

    def test_weekly_rows_add_up_with_weighted_position(self):
        rows = [{"Query": "sherpa", "Impressions": 63, "Clicks": 0, "AvgImpressionPosition": 7, "Date": "/Date(1751587200000)/"},
                {"Query": "sherpa", "Impressions": 54, "Clicks": 1, "AvgImpressionPosition": 6, "Date": "/Date(1752192000000)/"},
                {"Query": "ebc", "Impressions": 2, "Clicks": 0, "AvgImpressionPosition": -1, "Date": "/Date(1752192000000)/"},
                {"Query": " ", "Impressions": 9, "Clicks": 9, "AvgImpressionPosition": 1, "Date": "/Date(1752192000000)/"}]
        t = self.B.add_up(rows, "query")
        self.assertEqual([r["query"] for r in t], ["sherpa", "ebc"])
        self.assertEqual((t[0]["impressions"], t[0]["clicks"], t[0]["weeks"]), (117, 1, 2))
        self.assertEqual(t[0]["position"], round((7 * 63 + 6 * 54) / 117, 1))
        self.assertEqual(t[0]["ctr"], round(1 / 117, 4))
        self.assertIsNone(t[1]["position"])  # -1 is no position, never a position of -1
        since = self.B.bing_date("/Date(1752192000000)/")
        self.assertEqual(self.B.add_up(rows, "query", since)[0]["impressions"], 54)

    def test_crawl_summary_notes(self):
        rows = [{"Date": "/Date(1776643200000)/", "InIndex": 579, "BlockedByRobotsTxt": 1478, "Code4xx": 0, "Code5xx": 0},
                {"Date": "/Date(1778198400000)/", "InIndex": 563, "BlockedByRobotsTxt": 1979, "Code4xx": 6, "Code5xx": 0}]
        s = self.B.crawl_summary(rows)
        self.assertEqual((s["first"]["InIndex"], s["last"]["InIndex"]), (579, 563))
        notes = " ".join(s["notes"])
        for needle in ("1979 URLs blocked by robots.txt", "6 4xx", "may be old"):
            self.assertIn(needle, notes)
        self.assertIsNone(self.B.crawl_summary([]))

    def test_no_key_stops_before_any_call_and_the_key_is_never_printed(self):
        env = {k: v for k, v in os.environ.items() if k != "BING_WMT_KEY"}
        r = subprocess.run([sys.executable, os.path.join(S, "bing.py"), "sites"], capture_output=True, text=True, env=env)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("BING_WMT_KEY is not set", r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        r = subprocess.run([sys.executable, os.path.join(S, "bing.py"), "submit"], capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 2)  # submit without a URL is a usage error, nothing is sent
        import urllib.error
        old = os.environ.get("BING_WMT_KEY")
        os.environ["BING_WMT_KEY"] = "SECRET-BING-123"
        try:
            def boom(*a, **k):
                raise urllib.error.URLError("offline")
            real, self.B.urllib.request.urlopen = self.B.urllib.request.urlopen, boom
            with self.assertRaises(SystemExit) as e:
                self.B.call("GetUserSites")
            self.assertNotIn("SECRET-BING-123", str(e.exception))
            self.assertIn("GetUserSites", str(e.exception))
        finally:
            self.B.urllib.request.urlopen = real
            if old is None:
                os.environ.pop("BING_WMT_KEY", None)
            else:
                os.environ["BING_WMT_KEY"] = old

    def test_skill_and_registry_name_the_script(self):
        skill = open(os.path.join(os.path.dirname(S), "SKILL.md"), encoding="utf-8").read()
        self.assertIn("bing.py", skill)
        self.assertIn("U-130", skill)
        self.assertTrue(any(l.startswith("U-130 ") for l in open(os.path.join(S, "koray_rules.txt"), encoding="utf-8")))


class SiteAudit(unittest.TestCase):
    """U-131 (2026-10-20): SEOmator technical audit. Found on the first real run: the only broken internal link was
    Cloudflare's e-mail protection link (404 to a crawler), and the report keeps one result list per category. Nothing here
    runs SEOmator or touches the network."""

    REPORT = {"url": "https://a.com/", "overallScore": 80, "crawledPages": 1, "timestamp": "2026-10-20T08:59:35Z",
              "categoryResults": [
                  {"categoryId": "images", "score": 64, "passCount": 5, "warnCount": 1, "failCount": 1, "notMeasuredCount": 0,
                   "results": [{"ruleId": "images-alt", "status": "warn", "weight": 15, "message": "10 weak alt texts",
                                "details": {"pageUrl": "https://a.com/"}},
                               {"ruleId": "images-picture-element", "status": "fail", "weight": 10, "message": "1 bad picture"}]},
                  {"categoryId": "links", "score": 92, "passCount": 15, "warnCount": 0, "failCount": 1, "notMeasuredCount": 8,
                   "results": [{"ruleId": "links-broken-internal", "status": "fail", "weight": 1, "message": "1 broken",
                                "details": {"brokenLinks": [{"href": "https://a.com/cdn-cgi/l/email-protection", "statusCode": 404}]}},
                               {"ruleId": "links-ok", "status": "pass", "weight": 5, "message": "fine"}]},
                  {"categoryId": "security", "score": 77, "passCount": 15, "warnCount": 0, "failCount": 1, "notMeasuredCount": 2,
                   "results": [{"ruleId": "security-hsts", "status": "fail", "weight": 6, "message": "no HSTS"}]}]}

    def setUp(self):
        import site_audit as A
        self.A = A

    def test_summary_orders_weakest_first_and_fails_by_weight(self):
        s = self.A.summarize(self.REPORT)
        self.assertEqual([c["category"] for c in s["categories"]], ["images", "security", "links"])
        self.assertEqual([f["rule"] for f in s["findings"]],
                         ["images-picture-element", "security-hsts", "images-alt", "links-broken-internal"])
        self.assertNotIn("links-ok", [f["rule"] for f in s["findings"]])  # a pass is no finding
        self.assertEqual(s["findings"][2]["page"], "https://a.com/")

    def test_cloudflare_email_link_is_kept_but_not_counted(self):
        s = self.A.summarize(self.REPORT)
        f = [x for x in s["findings"] if x["rule"] == "links-broken-internal"][0]
        self.assertIn("Cloudflare", f["false_alarm"])
        real = {"brokenLinks": [{"href": "https://a.com/cdn-cgi/l/email-protection"}, {"href": "https://a.com/gone/"}]}
        self.assertIsNone(self.A.known_false("links-broken-internal", real))  # a real broken link next to it still counts

    def test_compare_lists_the_biggest_gap_first(self):
        ours = self.A.summarize(self.REPORT)
        theirs = json.loads(json.dumps(self.REPORT))
        theirs["url"] = "https://b.com/"
        theirs["categoryResults"][0]["score"] = 90
        theirs["categoryResults"][2]["results"][0]["status"] = "pass"
        theirs["categoryResults"].append({"categoryId": "geo", "score": 70, "results": []})
        c = self.A.compare(ours, self.A.summarize(theirs))
        self.assertEqual(c["categories"][0], {"category": "images", "ours": 64, "competitor": 90, "gap": 26})
        self.assertIsNone([r for r in c["categories"] if r["category"] == "geo"][0]["gap"])
        self.assertEqual(c["we_fail_they_pass"], ["security-hsts"])
        self.assertNotIn("links-broken-internal", c["we_fail_they_pass"])  # a false alarm is never a gap

    def test_bad_input_gives_a_message(self):
        for args in ([], ["run"], ["summary"], ["compare", "a.json"], ["run", "a.com", "--max-pages", "x"]):
            r = subprocess.run([sys.executable, os.path.join(S, "site_audit.py")] + args, capture_output=True, text=True)
            self.assertEqual(r.returncode, 2, args)
        d = tempfile.mkdtemp()
        try:
            p = os.path.join(d, "x.json")
            open(p, "w", encoding="utf-8").write('{"a": 1}')
            r = subprocess.run([sys.executable, os.path.join(S, "site_audit.py"), "summary", p], capture_output=True, text=True)
            self.assertIn("neither a SEOmator report", r.stderr)
            self.assertNotIn("Traceback", r.stderr)
        finally:
            shutil.rmtree(d)

    def test_missing_seomator_names_the_install_steps(self):
        real = self.A.shutil.which
        self.A.shutil.which = lambda *a, **k: None
        try:
            with self.assertRaises(SystemExit) as e:
                self.A.seomator()
            self.assertIn("npm install -g @seomator/seo-audit", str(e.exception))
        finally:
            self.A.shutil.which = real

    def test_skill_and_registry_name_the_script(self):
        skill = open(os.path.join(os.path.dirname(S), "SKILL.md"), encoding="utf-8").read()
        self.assertIn("site_audit.py", skill)
        self.assertIn("U-131", skill)
        self.assertTrue(any(l.startswith("U-131 ") for l in open(os.path.join(S, "koray_rules.txt"), encoding="utf-8")))


class SearchData(unittest.TestCase):
    """U-132 (2026-10-20): brief step 3.0e. Found on the first real run: one shared word ('limit') caught 'porter weight
    limit', a stop-word phrase ('how old') caught 'how old is swayambhunath', 'limits' did not match 'limit', and the project's
    serp folder held other pages' fetches. Nothing here touches the network."""

    def setUp(self):
        import search_data as SD
        self.SD = SD
        self.d = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.d)

    def test_topic_filter_needs_all_own_words_or_a_phrase(self):
        t = self.SD.topic_terms("Everest Base Camp Trek age limit", "Everest Base Camp Trek", ["minimum age"])
        self.assertEqual(t["words"], ["age", "limit"])
        yes = ["ebc age limit", "what are the age limits for everest base camp", "minimum age for ebc trek"]
        no = ["nepal porter weight limit", "how old is swayambhunath temple", "age of the himalayas", "minimum wage nepal"]
        for q in yes:
            self.assertTrue(self.SD.is_topic(q, t), q)
        for q in no:
            self.assertFalse(self.SD.is_topic(q, t), q)
        self.assertEqual(self.SD.topic_terms("Everest Base Camp Trek", "Everest Base Camp Trek")["words"],
                         ["base", "camp", "everest", "trek"])  # the keyword is the entity: its words count

    def test_existing_rankers_weight_position_by_impressions(self):
        rows = [{"source": "GSC", "query": "a", "page": "/p/", "clicks": 2, "impressions": 20, "position": 6.0},
                {"source": "GSC", "query": "b", "page": "/p/", "clicks": 0, "impressions": 4, "position": 9.0},
                {"source": "Bing", "query": "a", "page": "", "clicks": 0, "impressions": 3, "position": 7.0}]
        r = self.SD.existing_rankers(rows)
        self.assertEqual(len(r), 1)  # Bing queries carry no page
        self.assertEqual((r[0]["impressions"], r[0]["clicks"], r[0]["queries"], r[0]["position"]), (24, 2, 2, 6.5))

    def _serp(self, query, urls):
        base = os.path.join(self.d, re.sub(r"[^a-z0-9]+", "-", query) + "-desktop-2026-10-20")
        open(base + "-organic.txt", "w", encoding="utf-8").write("\n".join(urls) + "\n")
        json.dump({"query": query, "device": "desktop", "fetched": "2026-10-20 10:00"}, open(base + "-fetch.json", "w", encoding="utf-8"))

    def test_serp_positions_read_only_this_topic(self):
        self._serp("ebc age limit", ["https://a.com/x", "https://www.ours.com/age/", "https://b.com/y"])
        self._serp("ebc vaccination", ["https://c.com/v"])
        t = self.SD.topic_terms("ebc age limit", "ebc")
        pos, skipped = self.SD.serp_positions(self.d, "ours.com", t, "ebc age limit")
        self.assertEqual([p["query"] for p in pos], ["ebc age limit"])
        self.assertEqual(skipped, ["ebc vaccination"])
        self.assertEqual(pos[0]["our_position"], 2)
        self.assertEqual(self.SD.competitor_spread(pos)[0]["domain"], "a.com")

    def test_script_writes_csv_and_json_and_needs_a_source(self):
        g = os.path.join(self.d, "gsc.csv")
        write_csv(g, [["query", "page", "clicks", "impressions", "ctr", "position"],
                      ["ebc age limit", "https://ours.com/age/", 1, 30, 0.03, 5.5], ["ebc cost", "https://ours.com/cost/", 9, 90, 0.1, 3]])
        self._serp("ebc age limit", ["https://a.com/x"])
        r = subprocess.run([sys.executable, os.path.join(S, "search_data.py"), "ebc age limit", "--entity", "ebc", "--gsc", g,
                            "--serp", self.d, "--site", "ours.com", "--out", os.path.join(self.d, "out")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.load(open(os.path.join(self.d, "out", "ebc-age-limit-search-data.json"), encoding="utf-8"))
        self.assertEqual(out["counts"]["GSC"]["topic_rows"], 1)
        self.assertEqual(out["existing_rankers"][0]["page"], "https://ours.com/age/")
        r = subprocess.run([sys.executable, os.path.join(S, "search_data.py"), "ebc age limit", "--entity", "ebc"],
                           capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)
        self.assertNotIn("Traceback", r.stderr)

    def _k166(self, sd_file, ledger, extra=None):
        VB.TEXT_DIR = self.d
        data = {"page": {"main_keyword": "ebc age limit"}, "search_data": {"file": sd_file, **(extra or {})}}
        return VB.search_data_problems(data, ledger)

    def test_K166(self):
        f = os.path.join(self.d, "sd.json")
        got = {"keyword": "ebc age limit", "counts": {"GSC": {"rows": 9, "topic_rows": 2}, "Bing": {"rows": 5, "topic_rows": 0}},
               "existing_rankers": [{"source": "GSC", "page": "https://ours.com/age/", "impressions": 30}],
               "serp_positions": [{"query": "ebc age limit", "results": []}]}
        json.dump(got, open(f, "w", encoding="utf-8"))
        led = {"sources": [{"name": "Site search data — ebc age limit — 2026-10-20"}], "steps_done": [{"id": "3.0e", "done": True}]}
        ok, msg = self._k166("sd.json", led)
        self.assertFalse(ok)
        self.assertIn("ranker_decisions", msg)  # our page already shown for the topic needs a decision
        dec = {"ranker_decisions": [{"page": "https://ours.com/age/", "decision": "update", "reason": "the old age page is rebuilt here"}]}
        self.assertTrue(self._k166("sd.json", led, dec)[0])
        self.assertIn("not in the ledger", self._k166("sd.json", {"sources": [], "steps_done": []}, dec)[1])
        got["serp_positions"] = []
        json.dump(got, open(f, "w", encoding="utf-8"))
        self.assertIn("no SERP positions for the main keyword", self._k166("sd.json", led, dec)[1])
        self.assertIn("search_data.file missing", VB.search_data_problems({"page": {}}, {"steps_done": []})[1])
        skipped = {"steps_done": [{"id": "3.0e", "done": False, "note": "no Search Console or Bing login on this machine"}]}
        self.assertTrue(VB.search_data_problems({"page": {}}, skipped)[0])

    def test_step_is_required_and_locked(self):
        self.assertIn("3.0e", L.REQUIRED_STEPS["brief"])
        self.assertLess(L.REQUIRED_STEPS["brief"].index("3.0d"), L.REQUIRED_STEPS["brief"].index("3.0e"))
        self.assertLess(L.REQUIRED_STEPS["brief"].index("3.0e"), L.REQUIRED_STEPS["brief"].index("3.1"))
        lock = json.load(open(os.path.join(S, "koray_rules.lock")))
        self.assertIn("3.0e", json.dumps(lock))
        self.assertIn("K166", VB.IMPLEMENTED_K)


class AuditPath(unittest.TestCase):
    """U-133 (2026-10-20): the SEO audit path and its gate. Nothing here runs SEOmator or touches the network."""

    def setUp(self):
        import audit_gate as G
        self.G = G
        self.d = tempfile.mkdtemp()
        rep = json.loads(json.dumps(SiteAudit.REPORT))
        self.files = {"A1": "scope.md", "A2": "sa/x-seomator.json", "A3": "ps/x.json", "A4": "gsc/x.csv", "A5": "bing/x-crawl.json",
                      "A6": "sa/x-crawlfiles.json", "A7": "entities/kg-x.json", "A8": "audit-report.md",
                      "A9": "ai/x-ai-access.json", "A10": "brand/brand-serp.md",  # A9/A10 added 2026-10-26 (U-184 to U-196)
                      "A11": "devtools/signals.json"}  # A11 added 2026-11-09 (U-223)
        for sid, f in self.files.items():
            os.makedirs(os.path.dirname(os.path.join(self.d, f)) or self.d, exist_ok=True)
            body = {"A2": json.dumps(rep), "A6": json.dumps({"notes": ["no page URL found in the sitemaps"]}),
                    "A9": json.dumps({"notes": ["https://a.com/: 101 links before the main content (target under 20) (U-185)"]}),
                    "A11": json.dumps({"made_by": "devtools_signals.py", "extract_version": "devtools-extract-2", "problems": [],
                                       "pages": [{"key": "a.com", "url": "https://a.com/", "role": "ours", "signals": {}}],
                                       "signals": [{"signal": "mobile_lcp_ms", "our_status": "behind"}]})}.get(sid, "{}")
            open(os.path.join(self.d, f), "w", encoding="utf-8").write(body)
        open(os.path.join(self.d, "audit-report.md"), "w", encoding="utf-8").write(
            "Report. Weakest factor: technical access. Sources: " + ", ".join(os.path.basename(f) for f in self.files.values()))
        self.m = {"mode": "audit", "site": "https://a.com", "target": "ours", "report": "audit-report.md",
                  "steps_done": [{"id": sid, "step": sid, "done": True, "note": "done", "files": [f]} for sid, f in self.files.items()],
                  "findings": [
                      {"priority": "P2", "area": "images", "finding": "1 picture element without sources", "source": "sa/x-seomator.json",
                       "action": "add source elements to the hero picture", "rule": "images-picture-element"},
                      {"priority": "P2", "area": "security", "finding": "HSTS header missing on HTTPS", "source": "sa/x-seomator.json",
                       "action": "add Strict-Transport-Security at Cloudflare", "rule": "security-hsts"},
                      {"priority": "P1", "area": "indexing", "finding": "no page URL found in the sitemaps", "source": "sa/x-crawlfiles.json",
                       "action": "publish a sitemap with every live page", "rule": "U-116"},
                      {"priority": "P2", "area": "AI access", "finding": "101 links before the main content", "source": "ai/x-ai-access.json",
                       "action": "move the mega menu links below the main content in the HTML", "rule": "U-185",
                       "lane": "fast", "lane_reason": "an on-page HTML change shows within weeks"},
                      {"priority": "P2", "area": "speed", "finding": "mobile_lcp_ms behind the ranking pages", "source": "devtools/signals.json",
                       "action": "compress and preload the hero image", "rule": "U-223"}],
                  "not_actioned": [],
                  "devtools_review": {"a.com": "first screen: hero image and H1, no overlay, price below the fold"},
                  # expert-layer fields (2026-10-27, G02 G03 G08 G11)
                  "opportunity": {"brand_excluded": True, "zones": {"11-20": 14}, "projection": "40-70 clicks a month"},
                  "a9_checks": {k: "checked with ai_access and site_audit, nothing found" for k in ("duplicates", "redirects", "outbound_links")}}
        for f in self.m["findings"]:
            f.update({"factor": "entity clarity" if f["rule"] == "U-185" else "technical access",
                      "acceptance": "the crawler and the gate show the problem gone on the next run"})

    def tearDown(self):
        shutil.rmtree(self.d)

    def gate(self, m):
        return self.G.problems(m, self.d)

    def test_complete_audit_passes(self):
        self.assertEqual(self.gate(self.m), [])
        self.assertEqual(L.REQUIRED_STEPS["audit"], [f"A{i}" for i in range(1, 8)] + ["A9", "A10", "A11", "A8"])

    def test_missing_step_or_file_fails(self):
        m = json.loads(json.dumps(self.m))
        m["steps_done"] = [s for s in m["steps_done"] if s["id"] != "A4"]
        self.assertTrue(any("A4" in x for x in self.gate(m)))
        m = json.loads(json.dumps(self.m))
        m["steps_done"][2]["files"] = []
        self.assertTrue(any("step A3 is done but names no file" in x for x in self.gate(m)))
        m["steps_done"][2]["files"] = ["ps/nosuch.json"]
        self.assertTrue(any("not found" in x for x in self.gate(m)))
        m = json.loads(json.dumps(self.m))
        m["steps_done"][1]["files"] = ["scope.md"]  # A2 done with an unrelated file
        self.assertTrue(any("step A2: none of its files" in x for x in self.gate(m)))

    def test_competitor_audit_records_not_done_steps_with_reasons(self):
        m = json.loads(json.dumps(self.m))
        m["target"] = "competitor"
        for s in m["steps_done"]:
            if s["id"] in ("A4", "A5"):
                s.update({"done": False, "note": "Search Console shows only our own site's data", "files": []})
        m["steps_done"][4]["note"] = "n/a"
        self.assertTrue(any("A5" in x for x in self.gate(m)))  # a stock note is no reason

    def test_every_seomator_fail_and_crawl_note_is_a_finding(self):
        m = json.loads(json.dumps(self.m))
        m["findings"] = [f for f in m["findings"] if f["rule"] != "security-hsts"]
        self.assertTrue(any("security-hsts" in x for x in self.gate(m)))
        m["not_actioned"] = [{"rule": "security-hsts", "reason": "the host cannot set headers; moved to the Cloudflare task list"}]
        self.assertEqual(self.gate(m), [])
        m["not_actioned"] = [{"rule": "security-hsts", "reason": "later"}]
        self.assertTrue(any("15+" in x or "no finding" in x for x in self.gate(m)))
        m = json.loads(json.dumps(self.m))
        m["findings"] = [f for f in m["findings"] if f["rule"] != "U-116"]
        self.assertTrue(any("every note becomes a finding" in x for x in self.gate(m)))
        self.assertFalse(any("links-broken-internal" in x for x in self.gate(self.m)))  # Cloudflare's false alarm needs no finding

    def test_ai_access_notes_and_new_steps(self):
        """2026-10-26: A9 (AI access) and A10 (brand SERP) are required; every ai_access note becomes a finding."""
        m = json.loads(json.dumps(self.m))
        m["findings"] = [f for f in m["findings"] if f["rule"] != "U-185"]
        self.assertTrue(any("x-ai-access.json" in x and "every note becomes a finding" in x for x in self.gate(m)))
        m = json.loads(json.dumps(self.m))
        m["steps_done"] = [s for s in m["steps_done"] if s["id"] not in ("A9", "A10")]
        self.assertTrue(any("A9" in x and "A10" in x for x in self.gate(m)))
        m = json.loads(json.dumps(self.m))
        for s in m["steps_done"]:
            if s["id"] == "A9":
                s["files"] = ["scope.md"]
        self.assertTrue(any("step A9: none of its files" in x for x in self.gate(m)))

    def test_finding_source_priority_and_report(self):
        m = json.loads(json.dumps(self.m))
        m["findings"][0]["source"] = "made-up.json"
        m["findings"][1]["priority"] = "high"
        p = self.gate(m)
        self.assertTrue(any("not a file of a done step" in x for x in p))
        self.assertTrue(any("priority must be" in x for x in p))
        open(os.path.join(self.d, "audit-report.md"), "w", encoding="utf-8").write("Report without its sources.")
        self.assertTrue(any("the report does not name" in x for x in self.gate(self.m)))

    def test_cli_writes_and_removes_the_stamp(self):
        p = os.path.join(self.d, "audit.json")
        json.dump(self.m, open(p, "w", encoding="utf-8"))
        r = subprocess.run([sys.executable, os.path.join(S, "audit_gate.py"), p], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(os.path.exists(os.path.join(self.d, "audit.validated.json")))
        self.m["findings"] = []
        json.dump(self.m, open(p, "w", encoding="utf-8"))
        r = subprocess.run([sys.executable, os.path.join(S, "audit_gate.py"), p], capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertFalse(os.path.exists(os.path.join(self.d, "audit.validated.json")))
        for args in ([], ["x.txt"]):
            self.assertEqual(subprocess.run([sys.executable, os.path.join(S, "audit_gate.py")] + args, capture_output=True, text=True).returncode, 2)

    def test_robots_and_sitemap_parsing(self):
        import site_audit as A
        rules, maps = A.robots_rules("User-agent: *\nDisallow: /admin\n# c\nUser-agent: Googlebot\nUser-agent: Bingbot\nDisallow: /\n"
                                     "User-agent: Other\nDisallow: /x\nSitemap: https://a.com/s.xml\n")
        self.assertEqual(rules["*"], [("Disallow", "/admin")])
        self.assertEqual(rules["googlebot"], [("Disallow", "/")])
        self.assertEqual(rules["bingbot"], [("Disallow", "/")])
        self.assertNotIn("other", rules)
        self.assertEqual(maps, ["https://a.com/s.xml"])


def _xrow(level, vector, zone="MC", steps=(), **kw):
    return {"level": level, "vector": vector, "zone": zone, "steps": list(steps), **kw}


class ExtractionChecks(unittest.TestCase):
    """U-135 (2026-10-20): 'the AI extracts, Python decides'. Found on the first real run on the age brief: 'under-10' did not
    meet 'Under 10' (numbers were cut), 'climb' did not meet 'climbing', and the border H2's SC H3s were read as its
    sub-sections. Each check is tested on a clean brief and on a planted error."""

    def good(self):
        rows = [
            _xrow("H1", "EBC Trek Age Limit: Kids, Seniors and Training", steps=[
                "Answer plan: sentence 1 defines the age limit; it names the 14 days plan.", "First sentence: 'The age limit is …'"]),
            _xrow("H2", "What Is the Age Limit for Kids?", steps=[
                "Question type: IMPLICIT — the reader asks.", "Format and size: a table of 3 rows.",
                "Answer plan: a sentence before the table defines the age bands.", "First sentence: 'The age limit for kids is 7.'",
                "Contextual bridge: kids grow older, and the senior question follows."]),
            _xrow("H3", "Can Kids Under 10 Trek?", steps=["Question type: EXPLICIT — a condition.",
                                                        "First sentence: 'Yes, kids under 10 can trek.'",
                                                        "Contextual bridge: the senior question follows."]),
            _xrow("H2", "How Do Seniors Train?", steps=["Question type: IMPLICIT — how.", "Format and size: two short paragraphs.",
                                                       "Answer plan: a sentence opens the answer.", "First sentence: 'Seniors train …'",
                                                       "Contextual bridge: training leads to the days plan."]),
            _xrow("H3", "Which Training Days Do Seniors Need?", steps=["Question type: EXPLICIT — days.",
                                                                     "First sentence: 'Seniors need 30 training days.'"],
                  connection='Anchor: "EBC Trek 14 Days" → /trips/ebc-trek-14-days/ reason: the plan'),
            _xrow("H2 (Contextual Border)", "Does Age Change the Risk?", zone="BORDER", steps=["Question type: IMPLICIT — risk."]),
            _xrow("H3", "When Should You Turn Back?", zone="SC", steps=["Question type: EXPLICIT — when."]),
            _xrow("H3", "Is It Safe at 80?", zone="SC", steps=["Question type: EXPLICIT — boolean."]),
        ]
        data = {"page": {"central_entity": "EBC Trek", "entity_short": "EBC"}, "rows": rows,
                "reference": [["TITLE TAG", "EBC Trek Age Limit Guide"]],
                "extractions": {"L19-03": [{"row": 2, "h1_span": "Kids", "h2_span": "Kids", "same": "word"},
                                           {"row": 4, "h1_span": "Seniors and Training", "h2_span": "Seniors Train", "same": "word"},
                                           {"row": 6, "h1_span": "Age Limit", "h2_span": "Age", "same": "word"}],
                                "L49-04": [{"row": 3, "parent_span": "Kids", "child_span": "Kids", "same": "word"},
                                           {"row": 5, "parent_span": "Seniors", "child_span": "Seniors", "same": "word"},
                                           {"row": 7, "parent_span": "Risk", "child_span": "Turn Back", "same": "synonym",
                                            "note": "turning back is the answer to rising risk"},
                                           {"row": 8, "parent_span": "Age", "child_span": "at 80", "same": "synonym",
                                            "note": "80 is an age the risk question covers"}]}}
        ledger = {"sources": [{"kind": "query", "items": [{"item": "kids under 10 trek", "placed_in": "3"},
                                                          {"item": "training days seniors", "placed_in": "5"}]},
                              {"kind": "eav", "items": [{"item": "Kids", "placed_in": "2", "meta": {"Object": "age limit 7"}}]}]}
        return data, ledger

    def run_(self, data, ledger):
        import extraction_checks as X
        res = {}
        j = X.run(data, data["rows"], ledger, lambda cid, ok, msg, severity="error": res.__setitem__(cid, (ok, msg)))
        return res, j

    def test_clean_brief_passes_and_lists_its_judgments(self):
        res, j = self.run_(*self.good())
        bad = {k: v[1] for k, v in res.items() if not v[0]}
        self.assertEqual(bad, {})
        self.assertEqual({(x["rule"], x["row"]) for x in j}, {("L49-04", 7), ("L49-04", 8)})  # pairings by meaning go to the judges

    def test_spans_must_be_copied_from_the_brief(self):
        data, led = self.good()
        data["extractions"]["L19-03"][0]["h1_span"] = "Children"  # not in the H1
        data["extractions"]["L49-04"][2]["note"] = "x"            # a synonym pair without a reason
        del data["extractions"]["L19-03"][1]                      # an H2 left out
        res, _ = self.run_(data, led)
        self.assertIn("is not in", res["K167"][1])
        self.assertIn("row 4: no extraction", res["K167"][1])
        self.assertIn("needs a note", res["K168"][1])
        data, led = self.good()
        data["extractions"]["L19-03"][1].update({"h1_span": "Training", "h2_span": "Seniors"})
        self.assertIn("share no word", self.run_(data, led)[0]["K167"][1])

    def test_planted_errors_in_the_measurable_checks(self):
        data, led = self.good()
        rows = data["rows"]
        rows[1]["steps"][-1] = "Contextual bridge: the weather is nice."                       # K169
        rows[1]["level"] = "H2"
        rows[1]["steps"][0] = "Question type: EXPLICIT — a number."                              # K170w
        rows[3]["steps"][1] = "Format and size: a summary list of 3 items."                      # K181 (L60-02, 2026-12-03)
        rows[3]["steps"][2] = "Answer plan: a sentence introduces the list."
        rows[4]["connection"] = 'Anchor: "Lukla Flights" → /trips/ebc-trek-14-days/ reason: x'   # K177, K178, K179, K180
        led["sources"][0]["items"][1]["placed_in"] = "Drop"                                      # K184
        led["sources"][1]["items"][0]["meta"]["Object"] = "porter weight"                        # K174
        res, _ = self.run_(data, led)
        for cid in ("K169", "K170w", "K174", "K177", "K178", "K179", "K180", "K181", "K184"):
            self.assertFalse(res[cid][0], cid)
        data, led = self.good()
        data["rows"][6], data["rows"][7] = data["rows"][7], data["rows"][6]                       # K183w: a non-boolean under a boolean
        data["reference"] = [["TITLE TAG", "Age Limit Guide"]]                                    # K185
        data["rows"][3]["word_limit"] = 400                                                       # K186w
        res, _ = self.run_(data, led)
        for cid in ("K183w", "K185", "K186w"):
            self.assertFalse(res[cid][0], cid)

    def test_lists_commercial_headings_and_numbers(self):
        import extraction_checks as X
        self.assertTrue(X.cw("under-10 question") & X.cw("Can Kids Under 10 Trek?"))
        self.assertTrue(X.cw("a different climb") & X.cw("Climbing Everest"))
        self.assertTrue(X.cw("how young they were") & X.cw("Youngest Person"))
        data, led = self.good()
        data["rows"] += [_xrow("H2", "Best Trek Packages Compared", section="Commercial", steps=["Format and size: a table."]),
                         _xrow("H3", "Lukla Flight", list_item=True), _xrow("H3", "What Is the Bus Option?", list_item=True)]
        res, _ = self.run_(data, led)
        self.assertIn("predicate, noun", res["K175"][1])
        self.assertFalse(res["K172"][0])   # a list item that starts with a question word
        self.assertFalse(res["K171"][0])   # the list follows no definition
        self.assertFalse(res["K182"][0])   # the table has no introducing sentence
        data["extractions"]["L35-03"] = [{"row": 9, "predicate": "Compared", "noun": "Trek Packages"}]
        self.assertTrue(self.run_(data, led)[0]["K175"][0])

    def test_extraction_escapes_are_judgments(self):
        data, led = self.good()
        data["rows"][3]["steps"][-1] = "Contextual bridge: the people around the trekker matter next."
        data["rows"][4]["vector"] = "Do Seniors Need a Guide and Porter?"
        data["extractions"]["L49-04"][1].update({"child_span": "Seniors"})
        res, _ = self.run_(data, led)
        self.assertFalse(res["K169"][0])
        data["extractions"]["L17-03"] = [{"row": 4, "bridge_span": "the people around the trekker", "next_span": "Guide and Porter",
                                          "note": "guides and porters are the people around a trekker"}]
        res, j = self.run_(data, led)
        self.assertTrue(res["K169"][0])
        self.assertIn(("L17-03", 4), {(x["rule"], x["row"]) for x in j})

    def test_registry_moves_rules_and_keeps_them_reviewed(self):
        import extraction_checks as X
        from validate_map import PARTIAL_AUTO
        rules = {r["id"]: r for r in VM.load_rules()}
        for k, ids in X.RULES.items():
            for rid in ids:
                self.assertIn(k, rules[rid]["auto"], rid)
                self.assertIn(rid, PARTIAL_AUTO, rid)
        self.assertTrue(X.IDS <= VB.IMPLEMENTED_K)
        self.assertIn("K187", VB.IMPLEMENTED_K)


class Judges(unittest.TestCase):
    """U-136 (changed 2026-11-02): one round, two judges on separate halves, hidden gold in each half, fixes written by the
    judges and applied by script. Nothing here calls an agent: the judges' files are made."""

    def setUp(self):
        import judges as J
        self.J = J
        self.d = tempfile.mkdtemp()
        self.gold = {x["id"]: x for x in json.load(open(J.GOLD, encoding="utf-8"))["items"]}
        self.data = {"page": {"url": "/a/", "ymyl": True},
                     "rows": [_xrow("H1", "A"), _xrow("H2", "B", steps=["Answer plan: x y z and the cost table"])],
                     "rule_review": {"PASS": {"L25-01": {"where": "row 2", "quote": "x y z"}, "L43-02": {"where": "row 2", "quote": "x y z"}}}}

    def tearDown(self):
        shutil.rmtree(self.d)

    def judge(self, key, name, part, wrong_gold=0, disagree=None, fix=None):
        kp = next(x for x in key["parts"] if x["part"] == part)
        v = {}
        for n, i in enumerate(kp["gold_ids"]):
            a = self.gold[i]["answer"]
            v[i] = {"verdict": ("disagree" if a == "agree" else "agree") if n < wrong_gold else a, "reason": "read the text and the rule"}
        for i in kp["item_ids"]:
            v[i] = {"verdict": "disagree" if disagree == i else "agree", "reason": "the quote shows the rule",
                    "fix": fix if disagree == i else None}
        p = os.path.join(self.d, f"{name}.json")
        json.dump({"judge": name, "part": part, "verdicts": v}, open(p, "w", encoding="utf-8"))
        return p

    def test_two_halves_no_item_twice_gold_hidden_in_each(self):
        b = self.J.build(self.data, None, [])
        k = b["key"]
        self.assertEqual(len(b["packets"]), self.J.JUDGES)
        halves = [set(p["item_ids"]) for p in k["parts"]]
        self.assertFalse(halves[0] & halves[1])                     # no item is judged twice
        self.assertEqual(halves[0] | halves[1], set(k["item_ids"]))  # every item is judged once
        g = [set(p["gold_ids"]) for p in k["parts"]]
        self.assertEqual([len(x) for x in g], [self.J.GOLD_IN_PACKET] * 2)
        self.assertFalse(g[0] & g[1])
        self.assertNotIn('"answer"', json.dumps(b["packets"]))
        self.assertNotIn("gold", json.dumps(b["packets"]).lower())
        self.assertEqual(k, self.J.build(self.data, None, [])["key"])  # the split is fixed by the brief, not by hand

    def test_each_text_is_sent_once_and_every_item_points_at_it(self):
        # 2026-11-03 (token cost): a row many rules point at goes into the packet once, uncut
        items = [{"id": "a", "text": "row two text"}, {"id": "b", "text": "row two text"}, {"id": "c", "text": "gold text"},
                 {"id": "d"}]
        s = self.J.shared_texts(items)
        self.assertEqual(len(s["texts"]), 2)
        self.assertEqual({x["id"]: x.get("text_ref") for x in s["items"]}, {"a": "T1", "b": "T1", "c": "T2", "d": None})
        self.assertFalse(any("text" in x for x in s["items"]))
        for p in self.J.build(self.data, None, [])["packets"]:
            refs = {x.get("text_ref") for x in p["items"]} - {None}
            self.assertEqual(refs, set(p["texts"]))

    def test_judge_sees_the_whole_row_and_the_field_a_claim_names(self):
        # 2026-11-03 (IT1): row text was cut at 1,500 characters and non-row claims had no text, so judges failed quotes
        # that were in the brief (K145 passed them)
        long_steps = [f"Passage: AI answer line ChatGPT q1 {i}. VERIFY: 'engine value {i}' is held." for i in range(60)]
        data = {"rows": [{"level": "H2", "vector": "A", "steps": ["Section job: x"] + long_steps + ["Contextual bridge: the late step here."]}],
                "reference": [["META DESCRIPTION", "the meta text of the page"]],
                "page": {"reviewer": "Named Reviewer, guide"}, "centerpiece": {"monitor": {"trigger": "clicks do not rise"}}}
        t = self.J.row_text(data, "row 1, Contextual bridge step", "the late step here")
        self.assertIn("the late step here", t)
        self.assertNotIn("engine value 5", t)
        self.assertIn("[60 more Passage steps", t)
        self.assertIn("engine value 7", self.J.row_text(data, "row 1, Passage step", "'engine value 7' is held"))
        self.assertIn("the meta text of the page", self.J.row_text(data, "Reference, META DESCRIPTION"))
        self.assertIn("Named Reviewer", self.J.row_text(data, "page.reviewer"))
        self.assertIn("clicks do not rise", self.J.row_text(data, "centerpiece.monitor"))
        self.assertIn("clicks do not rise", self.J.row_text(data, "K226 (centerpiece.monitor)"))

    def test_sample_keeps_every_pairing_and_every_unrelated_quote(self):
        import process_checks as PC
        import validate_brief as VB
        self.data["page"] = {"url": "/a/"}
        self.data["rule_review"]["PASS"].update({f"L0{i}-01": {"where": "row 2", "quote": "x y z"} for i in range(1, 10)})
        pair = [{"rule": "L49-04", "row": 2, "left": "A", "right": "B", "note": "a pairing by meaning"}]
        rules = {r["id"]: r["text"] for r in VB.load_rules(None)}
        unrelated = set(PC.unrelated_quotes(self.data, rules))
        k = self.J.build(self.data, None, pair)["key"]
        # 2026-11-03: only records of rules the brief reviews are sent; a rule its K check decides is not
        need = set(VB.brief_review_ids(VB.load_rules(None), self.data))
        recs = [r for st in ("PASS", "FIXED") for r in (self.data["rule_review"].get(st) or {}) if r in need]
        unrelated &= set(recs)
        rest = len(recs) - len(unrelated)
        self.assertEqual(len(k["item_ids"]), len(unrelated) + (round(rest * self.J.SAMPLE) if rest else 0) + 1)
        self.assertTrue({k["items"][i]["rule"] for i in k["item_ids"]} >= unrelated)

    def test_a_half_under_the_gold_is_judged_again_alone(self):
        k = self.J.build(self.data, None, [])["key"]
        ok = self.J.merge(k, [self.judge(k, "a", 1), self.judge(k, "b", 2)])
        self.assertEqual((ok["problems"], ok["rerun_parts"]), ([], []))
        bad = self.J.merge(k, [self.judge(k, "a", 1, wrong_gold=1), self.judge(k, "b", 2)])  # 7 of 8 gold is under 95%
        self.assertEqual(bad["rerun_parts"], [1])                    # only half 1 goes to a new agent
        same = self.J.merge(k, [self.judge(k, "a", 1), self.judge(k, "a", 2)])
        self.assertTrue(any("same judge name" in x for x in same["problems"]))

    def test_a_faulty_gold_item_is_voided_only_with_a_reason_and_recorded(self):
        # 2026-11-03 (IT1): a gold quote not in its own text made a correct judge miss it
        k = self.J.build(self.data, None, [])["key"]
        g = k["parts"][0]["gold_ids"][0]
        files = [self.judge(k, "a", 1, wrong_gold=1), self.judge(k, "b", 2)]
        why = "user 2026-11-03: the gold quote was not in its own text"
        res = self.J.merge(k, files, {g: why})
        self.assertEqual((res["problems"], res["rerun_parts"]), ([], []))
        self.assertEqual(res["void_gold"], {g: why})
        self.assertEqual(res["judges"][0]["gold_void"], [g])
        self.assertEqual(res["judges"][0]["gold_total"], self.J.GOLD_IN_PACKET - 1)
        self.assertTrue(any("needs --reason" in x for x in self.J.merge(k, files, {g: ""})["problems"]))
        self.assertTrue(any("not a gold item" in x for x in self.J.merge(k, files, {"nope": why})["problems"]))

    def test_fix_is_applied_and_k187_accepts_the_fixed_brief(self):
        k = self.J.build(self.data, None, [])["key"]
        target = k["item_ids"][0]
        part = next(p["part"] for p in k["parts"] if target in p["item_ids"])
        fix = {"row": 2, "old": "x y z and the cost table", "new": "x y z, then the cost table"}
        files = [self.judge(k, "a", 1, disagree=target if part == 1 else None, fix=fix),
                 self.judge(k, "b", 2, disagree=target if part == 2 else None, fix=fix)]
        res = self.J.merge(k, files)
        self.assertEqual(res["to_fix"], [target])
        applied, sent = self.J.apply(res, self.data)
        self.assertEqual((applied, sent), ([target], []))
        self.assertIn("x y z, then the cost table", self.data["rows"][1]["steps"][0])
        json.dump(res, open(os.path.join(self.d, "judges.json"), "w", encoding="utf-8"))
        self.data["judges"] = {"file": "judges.json"}
        ok, msg = self.J.k187(self.data, None, self.d, [])
        self.assertTrue(ok, msg)
        self.data["rule_review"]["PASS"]["L13-02"] = {"where": "row 2", "quote": "x y z"}  # a new claim after the round
        self.assertIn("another version", self.J.k187(self.data, None, self.d, [])[1])

    def test_protected_fix_and_no_fix_go_to_the_user(self):
        k = self.J.build(self.data, None, [])["key"]
        t1, t2 = k["item_ids"][0], k["item_ids"][1]
        res = {"results": {t1: {"fix": {"row": 2, "old": "cost table", "new": "cost table of 95,000"}},
                           t2: {"fix": {"row": 2, "old": "not in the row", "new": "x"}}},
               "items": k["items"], "to_fix": [t1, t2], "to_user": []}
        applied, sent = self.J.apply(res, self.data)
        self.assertEqual(applied, [])
        self.assertEqual(sorted(res["to_user"]), sorted([t1, t2]))
        self.assertIn("number", dict(sent)[t1])
        self.data["judges"] = {"file": "j.json"}
        json.dump(dict(res, packet_items=k["item_ids"], fingerprint=k["fingerprint"], judges=[], rerun_parts=[]),
                  open(os.path.join(self.d, "j.json"), "w", encoding="utf-8"))
        ok, msg = self.J.k187(self.data, None, self.d, [])
        self.assertFalse(ok)
        self.assertIn("no user decision", msg)
        self.data["judges"]["resolved"] = {t: {"decision": "kept", "by": "user", "reason": "the user read row 2"} for t in (t1, t2)}
        self.assertTrue(self.J.k187(self.data, None, self.d, [])[0])
        self.assertIn("judges.file missing", self.J.k187({"page": {}}, None, self.d, [])[1])

    def test_gold_set_is_balanced_and_real_rules(self):
        items = list(self.gold.values())
        self.assertGreaterEqual(len(items), 2 * self.J.GOLD_IN_PACKET)
        self.assertEqual(sum(x["answer"] == "agree" for x in items), len(items) // 2)
        rules = {r["id"] for r in VM.load_rules()}
        self.assertTrue(all(x["rule"] in rules for x in items))
        self.assertTrue(all(len(str(x.get("note") or "")) > 15 for x in items if x["claim"] == "pairing by meaning"))

    def test_agree_gold_quotes_are_word_for_word_in_their_text(self):
        # 2026-11-03: a gold 'agree' item whose quote was not in its own text made a correct judge fail check 1 (IT1 brief)
        bad = [x["id"] for x in self.gold.values()
               if x["answer"] == "agree" and x.get("quote") and x["quote"] not in x["text"]]
        self.assertEqual(bad, [])


class ProcessChecks(unittest.TestCase):
    """U-210 to U-214 (2026-11-02): the shortcuts of the cost-for-Indians brief — an inline competitor read without depth,
    AI answers rebuilt, a rule review mapped from a sibling brief, a mechanical draft, files and steps without an ID."""

    def setUp(self):
        import process_checks as PC
        self.PC = PC
        self.d = tempfile.mkdtemp()
        open(os.path.join(self.d, "page.txt"), "w", encoding="utf-8").write(
            "The trek costs INR 90,000 per person for a group of four. Flights to Lukla are extra and paid in cash.")

    def tearDown(self):
        shutil.rmtree(self.d)

    def run_pc(self, data, ledger=None, final=False, brief_path=None):
        res = {}
        self.PC.brief_checks(data, ledger, lambda c, ok, m, severity="error": res.__setitem__(c, (ok, m)), {}, self.d, final, brief_path)
        return res

    def read(self, **kw):
        x = {"url": "https://c.com/x/", "read": "full", "text_file": "page.txt", "reader": "competitor-reader agent",
             "agent_file": "page.txt", "intent_met": "Partly: the price comes early",
             "engagement": {"answer_at_words": 12, "examples": 0, "tables": 1, "lists": 2, "images": 3, "filler_paragraphs": 1,
                            "drop_point": "after the price table, nothing on payment"},
             "intents": [{"intent": "price", "status": "yes", "quote": "costs INR 90,000 per person for"},
                         {"intent": "payment", "status": "no", "note": "no payment method named"}],
             # 2026-11-13: the deeper read (main content, understanding, intent match, coverage, why it ranks, visual, files)
             "main_content": {"boilerplate_removed": True, "removed": ["menu", "footer"]},
             "understanding": "A package page that sells the trek and puts the price first.",
             "intent_match": "Yes: the topic asks for cost and the page answers cost",
             "topical_coverage": {"covered": ["price"], "missing": ["payment"]},
             "why_rank_words": [{"pattern": "price stated in the first sentence", "quote": "costs INR 90,000 per person for"}],
             "reading_level": "B1-B2",
             "english": {"level": "B1-B2", "ease": "short sentences, 14 words on average", "style": "you-address, active, lists",
                         "simpler_words": "itinerary: trip plan"},
             "block_map": {"B001": "C&P: price", "B002": "no data: photo credit"},
             "research_files": {"blocks": "blocks.json", **{k: "page.txt" for k in ("context_perspective", "entity_attributes",
                                                                                    "kd_terms", "must_cover")}}}
        x.update(kw)
        return x

    def test_k234_depth_and_agent(self):
        json.dump({"blocks": [{"id": "B001"}, {"id": "B002"}]}, open(os.path.join(self.d, "blocks.json"), "w"))
        self.assertTrue(self.run_pc({"competitor_read": [self.read()]})["K234"][0])
        bad = self.run_pc({"competitor_read": [self.read(reader="main conversation", engagement={},
                                                         intents=[{"intent": "price", "status": "yes", "quote": "a sentence that is not on the page"}])]})
        msg = bad["K234"][1]
        for want in ("competitor-reader", "engagement missing", "sub-intents read", "not in the page"):
            self.assertIn(want, msg)
        deep = self.run_pc({"competitor_read": [self.read(main_content={}, understanding="", intent_match="", topical_coverage={},
                                                          why_rank_words=[], english={"level": "C1"}, block_map={"B001": "x"},
                                                          research_files={"blocks": "blocks.json", "must_cover": "missing.md"})]})["K234"][1]
        for want in ("boilerplate_removed", "understanding", "intent_match", "topical_coverage", "why_rank_words",
                     "english.level", "english missing", "1 of 2 blocks", "research_files.must_cover"):
            self.assertIn(want, deep)
        self.assertTrue(self.run_pc({"competitor_read": [self.read(read="blocked", engagement={})]})["K234"][0])

    def test_k234_agent_version_2_fields(self):
        """2026-11-27: a version-2 read also says for whom the page is written, whether the reader goes back to Google
        and for what, and how the page is written; a version-1 read is not asked for them."""
        json.dump({"blocks": [{"id": "B001"}, {"id": "B002"}]}, open(os.path.join(self.d, "blocks.json"), "w"))
        self.assertTrue(self.run_pc({"competitor_read": [self.read()]})["K234"][0])                     # version 1: unchanged
        msg = self.run_pc({"competitor_read": [self.read(agent_version=2)]})["K234"][1]
        for want in ("audience.who", "audience.quote", "return_to_serp.will_return", "return_to_serp.why", "writing_pattern missing"):
            self.assertIn(want, msg)
        good = dict(agent_version=2,
                    audience={"who": "first-time trekkers from India who pay in rupees", "quote": "costs INR 90,000 per person for"},
                    return_to_serp={"will_return": "partly", "why": "the page never says how the flights to Lukla are paid",
                                    "questions": [{"question": "how are the Lukla flights paid", "next_search": "lukla flight payment",
                                                   "answered_by": "none"}]},
                    writing_pattern={"section_endings": "each section ends on its price fact", "sources": "no source is named",
                                     "sentence_variety": "short sentences, 8 to 20 words", "human_or_templated": "templated: every "
                                     "section has the same three sentences"})
        self.assertTrue(self.run_pc({"competitor_read": [self.read(**good)]})["K234"][0])
        bad = dict(good, return_to_serp={"will_return": "yes", "why": "the payment question stays open for every reader"},
                   audience={"who": "first-time trekkers from India who pay in rupees", "quote": "words that are not on this page at all"})
        msg = self.run_pc({"competitor_read": [self.read(**bad)]})["K234"][1]
        self.assertIn("return_to_serp.questions", msg)
        self.assertIn("audience.quote is not in the page", msg)

    def test_k235_verbatim_capture(self):
        led = {"sources": [{"name": "AI answer (Gemini, 2026-11-01)"}, {"name": "AI Overview: Sentences — serpapi"}]}
        r = self.run_pc({}, led)
        self.assertFalse(r["K235"][0])
        caps = [{"engine": "Gemini", "capture": "verbatim", "raw_file": "page.txt"},
                {"engine": "AI Overview", "capture": "reconstructed", "raw_file": "page.txt"}]
        r = self.run_pc({"expert": {"ai_answer_capture": caps}}, led)
        self.assertIn("user's own reason", r["K235"][1])
        caps[1].update(by="user", reason="the user had only a summary of the answer")
        self.assertTrue(self.run_pc({"expert": {"ai_answer_capture": caps}}, led)["K235"][0])

    def test_k236_reuse_and_sibling_copy_k237w_unrelated(self):
        rv = {"PASS": {f"L0{i}-01": {"where": f"row {i}", "quote": "the same five word quote"} for i in range(1, 6)}}
        r = self.run_pc({"rule_review": rv})
        self.assertIn("one quote proves 5 rules", r["K236"][1])
        self.assertFalse(r["K237w"][0])
        mine = os.path.join(self.d, "co2")
        other = os.path.join(self.d, "co1")
        os.makedirs(mine)
        os.makedirs(other)
        rv = {"PASS": {f"L0{i}-01": {"where": f"row {i}", "quote": f"quote number {i} of the brief"} for i in range(1, 6)}}
        json.dump({"rule_review": rv}, open(os.path.join(other, "brief.json"), "w", encoding="utf-8"))
        res = {}
        self.PC.brief_checks({"rule_review": rv}, None, lambda c, ok, m, severity="error": res.__setitem__(c, (ok, m)), {}, mine,
                             False, os.path.join(mine, "brief.json"))
        self.assertIn("repeat co1", res["K236"][1])

    def test_ids_register_and_k233(self):
        import ids as IDS
        open(os.path.join(self.d, "keywords.csv"), "w").write("q\n")
        open(os.path.join(self.d, "sage-audit.xlsx"), "w").write("x")
        open(os.path.join(self.d, "_build.py"), "w").write("")
        led = {"steps_done": [{"id": "0", "done": True, "note": "project setup recorded with every file"}],
               "sources": [{"name": "Keywords", "file": "keywords.csv", "file_sha256": "x"}]}
        json.dump(led, open(os.path.join(self.d, "ledger.json"), "w"))
        reg = IDS.init(self.d, "ledger.json")
        files = {d["file"]: d for d in reg["data"]}
        self.assertEqual(set(files), {"keywords.csv", "sage-audit.xlsx", "page.txt"})  # work files have no data ID
        self.assertTrue(reg["steps"][0]["id"] == "ST-01" and any(s["step"] == "AR-8" for s in reg["steps"]))
        st = {e["id"]: s for e, s, _ in IDS.state(reg)}
        self.assertEqual((st["ST-01"], st[files["keywords.csv"]["id"]], st[files["sage-audit.xlsx"]["id"]]), ("done", "done", "open"))
        p = IDS.reconcile_problems(reg, final=True)
        self.assertTrue(any("sage-audit.xlsx" in x for x in p))
        open(os.path.join(self.d, "new.pdf"), "w").write("x")
        self.assertTrue(any("no ID" in x for x in IDS.reconcile_problems(reg)))
        self.assertEqual(IDS.scan(reg), [f"D-{len(files) + 1:02d}"])     # the next ID, nothing renumbered
        r = self.run_pc({})
        self.assertIn("K233", r)                                        # ids.json exists, so K233 runs before the final check
        self.assertFalse(self.run_pc({}, final=True)["K233"][0])

    def test_d14_to_d17_natural_reading(self):
        import draft_check as DC
        brief = {"page": {"central_entity": "Everest Base Camp Trek", "brand": "Acme", "main_keyword": "trek cost",
                          "entity_short": ["the trek"]}, "style_targets": {"keyword_per_100_max": 0.5}}
        prose = ("The Everest Base Camp Trek is long. The Everest Base Camp Trek is high. Acme runs it. Acme guides it. "
                 "Acme feeds you. Acme books it. If you go, pack well. If you go, pay cash. If you go, bring ID. "
                 "If you go, rest. If you go, smile. Trek cost varies. Trek cost rises.")
        blocks = DC.read_markdown("# Trek Cost\n\n" + prose + "\n")
        r = DC.check(blocks, brief, None)
        self.assertFalse(r["D14"][0])
        self.assertFalse(r["D15"][0])
        self.assertIn("'if you' ×5", r["D16"][1])
        self.assertFalse(r["D17"][0])
        ok = DC.check(DC.read_markdown("# Trek Cost\n\nThe Everest Base Camp Trek takes 12 days. Acme leads the trek. "
                                       "Most people walk six hours a day.\n"), brief, None)
        self.assertTrue(all(ok[c][0] for c in ("D14", "D15", "D16")), ok)


class Universal(unittest.TestCase):
    """2026-10-21: the skill is universal (the user: 'main yeh skill sirf unke trekking company ke liye nahi banai hai').
    Found: the facts box demanded trek fields (a software or clinic money page failed K132), a place needed its altitude,
    section_read.py treated 'trek' as an entity word on every page, and the query-verb check knew only travel verbs."""

    def visual(self, columns, attributes=None, entity="Project Management Software"):
        res = {}
        rows = [{"level": "H1", "vector": "X", "zone": "MC", "steps": [],
                 "visual": {"component": "facts box", "columns": columns, "before": "a", "after": "b"}}]
        data = {"page": {"page_type": "Commercial", "central_entity": entity}, "rows": rows, "facts": [],
                "attributes": attributes or []}
        VB.visual_checks(data, rows, lambda cid, ok, msg, severity="error": res.__setitem__(cid, (ok, msg)))
        return res["K132"]

    def test_facts_box_uses_the_class_root_attributes(self):
        roots = [{"attribute": a, "type": "Root"} for a in ("price per user", "number of users", "storage", "free trial", "integrations")]
        ok, msg = self.visual(["Price per user", "Users", "Storage", "Free trial"], roots)
        self.assertTrue(ok, msg)
        ok, msg = self.visual(["Duration", "Maximum altitude", "Best season", "Group size"], roots)
        self.assertFalse(ok)                      # trek fields do not fit a software plan
        self.assertIn("Root attributes in the ledger", msg)
        trek = [{"attribute": a, "type": "Root"} for a in ("duration", "maximum altitude", "best season", "price range")]
        self.assertTrue(self.visual(["Duration", "Max altitude", "Best season", "Price"], trek, "Everest Base Camp Trek")[0])

    def test_facts_box_without_root_attributes_takes_common_facts(self):
        self.assertTrue(self.visual(["Cost", "Treatment time", "Visits", "Guarantee"], None, "Dental Implants")[0])
        self.assertFalse(self.visual(["Overview", "Why choose us", "Team", "Contact"], None, "Dental Implants")[0])

    def test_place_condition_needs_its_measure_not_always_altitude(self):
        res = {}

        def run(f):
            res.clear()
            VB.aio_citation_checks({"facts": [f], "rows": []}, [], lambda cid, ok, msg, severity="error": res.__setitem__(cid, (ok, msg)))
            return res["K137"]
        self.assertTrue(run({"entity": "Leeds store", "attribute": "temperature", "value": "18 °C", "place": "Leeds", "place_measure": "city centre"})[0])
        self.assertFalse(run({"entity": "Leeds store", "attribute": "temperature", "value": "18 °C", "place": "Leeds"})[0])
        ok, msg = run({"entity": "Gorak Shep", "attribute": "oxygen level", "value": "50%", "place": "Gorak Shep", "place_measure": "Khumbu"})
        self.assertFalse(ok); self.assertIn("oxygen depends on height", msg)

    def test_section_read_and_verb_lists_are_not_travel_only(self):
        import section_read as SRm
        self.assertNotIn("trek", open(os.path.join(S, "section_read.py"), encoding="utf-8").read().split("def match")[1].split("\n")[3])
        brief = {"page": {"central_entity": "Project Management Software", "entity_short": ["the app"]}, "rows": [
            {"vector": "How Much Does the App Cost?", "section_terms": [], "attributes": []}]}
        rows, _ = SRm.match(brief, [("rival.com", {"heading": "App Pricing and Cost", "body": "The app costs USD 10 per user.",
                                                   "words": 6, "facts": 1})])
        self.assertTrue(rows)
        self.assertTrue(VB.VERB_LIST_RE.search("to buy, get or use the app"))
        self.assertFalse(VB.VERB_LIST_RE.search("buy the plan and use it"))

    def test_no_company_brand_in_the_skill(self):
        """A guard: no client's brand, staff or domain in the skill's instructions, rules, references or scripts."""
        root = os.path.dirname(S)
        bad = re.compile(r"(?i)mount ?elegance|mountelegancetreks|bidhan|dil bahadur")
        hits = []
        for d, _, fs in os.walk(root):
            if "transcripts" in d or "__pycache__" in d or d.endswith("tests"):
                continue
            for f in fs:
                if f in ("source_ledger.json",) or not f.endswith((".md", ".py", ".txt", ".json")):
                    continue
                if bad.search(open(os.path.join(d, f), encoding="utf-8", errors="replace").read()):
                    hits.append(os.path.relpath(os.path.join(d, f), root))
        self.assertEqual(hits, [])

    def test_no_niche_hard_coded_in_script_logic(self):
        """2026-10-27 (the user: 'universal niche hona chahiye'): validate_map's A33w accepted /trips/ URLs as money pages.
        No script line outside a comment may name a place, region or URL of one niche; examples belong in comments and docs."""
        bad = re.compile(r"(?i)\b(everest|nepal\w*|himalaya\w*|khumbu|sherpa|kala patthar|trekkers?)\b|/trips/")
        hits = []
        for f in sorted(os.listdir(S)):
            if f.endswith(".py"):
                for n, ln in enumerate(open(os.path.join(S, f), encoding="utf-8"), 1):
                    code = ln.split("#")[0]
                    if bad.search(code) and not code.strip().startswith(('"', "'")):
                        hits.append(f"{f}:{n}")
        self.assertEqual(hits, [])

    def test_root_first_link_uses_the_sites_own_money_prefix(self):
        m = {"setup": {}, "nodes": [{"id": "R1", "layer": "Root", "url": "/pm-software/", "section": "Core", "title": "x"}],
             "links": {"/pm-software/": [{"to": "/plans/team/", "anchor": "team plan"}]}}
        out = {}
        VM.lecture_map_checks(m, lambda cid, ok, msg, sev="error": out.__setitem__(cid, ok))
        self.assertFalse(out["A33w"])                          # a money page outside the map is unknown …
        m["setup"]["Money URL prefixes"] = "/plans/, /pricing/"
        VM.lecture_map_checks(m, lambda cid, ok, msg, sev="error": out.__setitem__(cid, ok))
        self.assertTrue(out["A33w"])                           # … until the site names its own money prefix
        m["links"]["/pm-software/"][0]["to"] = "/trips/x/"
        VM.lecture_map_checks(m, lambda cid, ok, msg, sev="error": out.__setitem__(cid, ok))
        self.assertFalse(out["A33w"])                          # another niche's prefix means nothing here


class Workflow(unittest.TestCase):
    """U-134 (2026-10-20): one path, one step at a time, with nothing left out."""

    def setUp(self):
        import workflow as W
        self.W = W

    def test_no_line_step_or_rule_is_left_out(self):
        import io
        import contextlib
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(self.W.check(), [])
        for mode, doc in self.W.DOCS.items():
            secs = self.W.sections(mode)
            text = open(path_doc(doc) if doc in ("brief.md", "map.md", "audit.md") else os.path.join(os.path.dirname(S), "references", doc), encoding="utf-8").read()
            self.assertEqual("\n".join(ln for s in secs for ln in s[2]), text, mode)  # the sections ARE the file, in order
            ids = [s[0] for s in secs]
            for sid in L.REQUIRED_STEPS[mode]:
                self.assertIn(sid, ids, f"{mode} step {sid}")

    def test_a_removed_step_text_is_caught(self):
        real = self.W.sections
        self.W.sections = lambda mode: [s for s in real(mode) if s[0] != "3.0e"]
        try:
            import io
            import contextlib
            with contextlib.redirect_stdout(io.StringIO()):
                p = self.W.check()
            self.assertTrue(any("required step 3.0e has no section" in x for x in p))
        finally:
            self.W.sections = real

    def test_step_shows_its_rules_and_only_its_path(self):
        import io
        import contextlib
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.W.show("brief", "3.14")
        out = buf.getvalue()
        self.assertIn("Contextual layers", out)
        self.assertIn("L27-01", out)
        self.assertNotIn("Step 4 — Build the heading vector", out)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.W.show("brief", "5.8")
        self.assertTrue(buf.getvalue().startswith("### 5.8"))
        rules = self.W.load_rules()
        map_only = [r for r in rules if r["scope"] == {"M"}]
        self.assertFalse([r for r in self.W.rules_for("L01 L02", "brief", rules) if r in map_only])

    def test_final_review_lists_every_rule_of_the_path(self):
        import io
        import contextlib
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.W.show("brief", "7")
        n = sum(1 for r in self.W.load_rules() if r["scope"] & {"B", "T"})
        self.assertIn(f"all {n} brief rules are recorded here", buf.getvalue())

    def _next(self, led):
        d = tempfile.mkdtemp()
        try:
            p = os.path.join(d, "l.json")
            json.dump(led, open(p, "w"))
            return subprocess.run([sys.executable, os.path.join(S, "workflow.py"), "next", led["mode"], p], capture_output=True,
                                  text=True, encoding="utf-8").stdout
        finally:
            shutil.rmtree(d)

    @staticmethod
    def _closed(*pids):
        return [{"id": f"phase:{p}", "done": True, "closed_by": "workflow.py", "closed": f"2026-10-30T10:0{n}:00"}
                for n, p in enumerate(pids)]

    def test_next_names_the_first_missing_step(self):
        out = self._next({"mode": "brief", "steps_done": [{"id": i, "done": True} for i in ("0", "1", "2")] + self._closed("B1")})
        self.assertIn("next step: 3.0e", out)
        self.assertIn("Search data: our site", out)

    def test_every_rule_is_shown_at_a_working_step(self):
        """2026-10-30: 117 brief and 49 map rules (10 expert rules on the map) were printed only in the final review's list,
        so they were recorded after the work instead of used during it. step_rules.json assigns each one to its step."""
        import io
        import contextlib
        rules = self.W.load_rules()
        for mode in ("map", "brief"):
            shown = {r["id"] for s in self.W.sections(mode) for r in self.W.rules_for("\n".join(s[2]), mode, rules, s[0])}
            missing = [r["id"] for r in rules if self.W.in_path(r, mode) and r["id"] not in shown]
            self.assertEqual(missing, [], mode)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.W.show("map", "9")
        self.assertIn("U-191", buf.getvalue())  # brand SERP expert rule reaches the map's site tasks
        real = self.W.step_rules
        self.W.step_rules = lambda: {}
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                p = self.W.check()
            self.assertTrue(any("shown at the final review only" in x for x in p))
        finally:
            self.W.step_rules = real

    def test_step_rules_file_names_real_rules_and_steps(self):
        import io
        import contextlib
        real = self.W.step_rules
        self.W.step_rules = lambda: {**real(), "brief": {**real()["brief"], "3.9": ["L99-99"], "9.9": ["L01-01"]}}
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                p = self.W.check()
            self.assertTrue(any("L99-99" in x for x in p))
            self.assertTrue(any("step 9.9" in x for x in p))
        finally:
            self.W.step_rules = real

    def test_why_they_rank_waits_for_the_gpt_outputs(self):
        """brief 3.0c needs every GPT output in the ledger; since 2026-11-13 it is phase B8, after the twelve research steps."""
        done = [{"id": i, "done": True} for i in ("0", "1", "2", "3.0e", "3.2", "3.8", "3.0", "3.0d")]
        out = self._next({"mode": "brief", "steps_done": done + self._closed("B1", "B2", "B3")})
        self.assertIn("phase B4", out)
        self.assertNotIn("next step: 3.0c", out)
        done += [{"id": i, "done": True} for i in ("3.1", "3.3", "3.4", "3.5", "3.6", "3.7", "3.0a", "3.0b", "3.0f")]
        out = self._next({"mode": "brief", "steps_done": done + self._closed("B1", "B2", "B3", "B4", "B5", "B6", "B7")})
        self.assertIn("phase B8", out)
        self.assertIn("next step: 3.0c", out)

    def test_a_later_phase_stays_locked_until_close(self):
        """U-209: every step of B1 recorded is not enough: `next` points to `close`, never to a B2 step."""
        out = self._next({"mode": "brief", "steps_done": [{"id": i, "done": True} for i in ("0", "1", "2")]})
        self.assertIn("workflow.py close brief", out)
        self.assertNotIn("next step: 3.0e", out)
        # a hand-written phase entry (no closed_by) does not open the next phase
        out = self._next({"mode": "brief", "steps_done": [{"id": i, "done": True} for i in ("0", "1", "2")] +
                          [{"id": "phase:B1", "done": True}]})
        self.assertNotIn("next step: 3.0e", out)

    def test_close_runs_the_checks_in_code(self):
        d = tempfile.mkdtemp()
        try:
            p = os.path.join(d, "l.json")
            run = lambda *a: subprocess.run([sys.executable, os.path.join(S, "workflow.py"), "close", "brief", p, *a],  # noqa: E731
                                            capture_output=True, text=True, encoding="utf-8")
            steps = [{"id": i, "done": True} for i in ("0", "1", "2", "3.0e")]
            json.dump({"mode": "brief", "steps_done": steps, "competitors": ["a.com", "b.com", "c.com", "d.com", "e.com", "f.com"]}, open(p, "w"))
            r = run("B2")
            self.assertIn("phase B1 is still open", r.stdout)
            r = run("B1")
            self.assertIn("ids.json missing", r.stdout)  # U-210: B1 needs the ID register
            import ids as IDS
            IDS.init(d, "l.json")
            r = run("B1")  # 2026-11-15: B1 also needs its saved, checked and confirmed file
            self.assertIn("00 - Setup and Inputs", r.stdout)
            import setup_file as SF
            led = json.load(open(p))
            led["b1_inputs"] = {k: {"status": "answered", "value": "x", "note": "test data, not a file" if k in SF.FILE_KEYS else "",
                                    "source": ""} for k in SF.KEYS}
            json.dump(led, open(p, "w"))
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(SF.build(p), 0)
            r = run("B1")
            self.assertIn("not confirmed by the user", r.stdout)
            with contextlib.redirect_stdout(io.StringIO()):
                SF.confirm(p, "haan theek hai")
            r = run("B1")
            self.assertEqual(r.returncode, 0, r.stdout)
            led = json.load(open(p))
            self.assertTrue(any(s["id"] == "phase:B1" and s.get("closed_by") == "workflow.py" for s in led["steps_done"]))
            r = run("B2")  # B2 runs K166 on the brief: without --brief it stays locked
            self.assertEqual(r.returncode, 1)
            self.assertIn("--brief", r.stdout)
            # 2026-11-13: competitors are chosen from the SerpApi organic results in B2, at most 4, and the AI Overview
            # sentences and the SERP Analysis are in the ledger before any competitor is read
            self.assertIn("at most 5", r.stdout)
            self.assertIn("AI Overview: Sentences not in the ledger", r.stdout)
            self.assertIn("SERP Analysis: N-grams not in the ledger", r.stdout)
            self.assertEqual(self.W.phase_problems(led)[0][:8], "phase B2")
        finally:
            shutil.rmtree(d)

    def test_every_required_step_is_in_one_phase(self):
        for mode, phases in self.W.PHASES.items():
            flat = [x for _p, _t, st in phases for x in st]
            self.assertEqual(sorted(flat), sorted(L.REQUIRED_STEPS[mode]), mode)
            self.assertEqual(len(flat), len(set(flat)), mode)

    def test_one_read_pass_K231(self):
        import validate_brief as VB
        cr = [{"url": "https://a.com/x", "read": "full", "above_fold": ["price", "CTA"]}]
        good = {"competitor_read": cr, "centerpiece": {"competitors": [
            {"url": "https://a.com/x", "method": "competitor read", "elements": ["CTA", "price"]}]}}
        r = {x["id"]: x for x in VB.run_checks(good, {}, [], None, None, VM.load_rules(), False)}
        self.assertEqual(r["K231"]["status"], "PASS", r["K231"]["detail"])
        bad = {"competitor_read": [{"url": "https://a.com/x", "read": "full"}], "centerpiece": {"competitors": [
            {"url": "https://a.com/x", "method": "browser", "elements": ["CTA"]}]}}
        r = {x["id"]: x for x in VB.run_checks(bad, {}, [], None, None, VM.load_rules(), False)}
        self.assertEqual(r["K231"]["status"], "FAIL")
        self.assertIn("above_fold", r["K231"]["detail"])
        self.assertIn("competitor read", r["K231"]["detail"])

    def test_at_most_four_competitors_and_cited_section_read(self):
        """2026-10-30, user approved: at most 4 competitors read in full; an AI Overview cited URL is read at its cited
        section (heading, place on the page, the words taken), not as a whole page."""
        import validate_brief as VB
        self.assertEqual(VB.MAX_FULL_READ_COMPETITORS, 5)  # 2026-11-13: the user raised it to the top 5 USA pages
        rules = {r["id"]: r["text"] for r in self.W.load_rules()}
        self.assertIn("at most 5", rules["U-58"])
        self.assertIn("cited passage only", rules["U-58"])
        self.assertIn("at most 5, read in full", rules["U-67"])
        brief = open(path_doc("brief.md"), encoding="utf-8").read()
        self.assertNotIn("up to 6", brief)

    def test_koray_and_expert_are_checked_apart(self):
        """2026-10-30: Koray's rules and the AIO / LLM expert layer are checked in separate passes, never one mixed list."""
        import io
        import contextlib
        import layers
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(layers.check(), {})
        self.assertEqual(layers.rule_layer("L23-02"), "koray")
        self.assertEqual(layers.rule_layer("U-137"), "koray")
        self.assertEqual(layers.rule_layer("U-138"), "expert")
        self.assertEqual(layers.check_layer("K188"), "expert")
        self.assertEqual(layers.check_layer("K124"), "koray")
        res = [{"id": "K188", "status": "FAIL", "detail": "x"}, {"id": "K124", "status": "FAIL", "detail": "y"}]
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            counts = layers.print_passes(res)
        out = buf.getvalue()
        self.assertEqual(counts, {"koray": (1, 0), "expert": (1, 0)})
        self.assertLess(out.index("KORAY PASS"), out.index("K124"))
        self.assertLess(out.index("K124"), out.index("EXPERT PASS"))
        self.assertLess(out.index("EXPERT PASS"), out.index("K188"))
        self.assertIn("Fix the Koray pass first", out)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.W.show("brief", "3.8")
        out = buf.getvalue()
        self.assertLess(out.index("Koray rules"), out.index("AIO / LLM expert rules"))
        self.assertGreater(out.index("\nU-161 |"), out.index("AIO / LLM expert rules"))
        self.assertLess(out.index("\nU-79 |"), out.index("AIO / LLM expert rules"))

    def test_a_shared_check_is_caught(self):
        import io
        import contextlib
        import layers
        real = layers.check_rules
        layers.check_rules = lambda path=None: {"K999": {"L23-02", "U-140"}}
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertIn("K999", layers.check())
        finally:
            layers.check_rules = real

    def test_step_5_is_split_and_numbered_once(self):
        """2026-10-30: brief Step 5 printed as one 105K-character block, 5.12 was used twice, and the writer cell came after
        the final page-order read. Each 5.x is now its own required step, in working order."""
        secs = self.W.sections("brief")
        ids = [s[0] for s in secs]
        subs = [i for i in ids if i.startswith("5.")]
        self.assertEqual(subs, [f"5.{n}" for n in range(1, 17)])
        self.assertEqual(len(subs), len(set(subs)))
        title = {s[0]: s[1] for s in secs}
        self.assertIn("writer cell", title["5.13"])
        self.assertIn("Visual Semantics", title["5.14"])
        self.assertIn("Read the rows in page order", title["5.15"])
        for n in range(1, 16):
            self.assertIn(f"5.{n}", L.REQUIRED_STEPS["brief"])
        self.assertNotIn("5.16", L.REQUIRED_STEPS["brief"])  # the JSON field reference is read, not a step
        import io
        import contextlib
        for sid in ["5"] + subs:
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                self.W.show("brief", sid)
            self.assertLess(len(buf.getvalue()), 40000, sid)

    def test_skill_md_matches_the_paths(self):
        skill = open(os.path.join(os.path.dirname(S), "SKILL.md"), encoding="utf-8").read()
        self.assertIn("three tappable options", skill)
        self.assertNotIn("two tappable options", skill)
        self.assertIn("record_step.py", skill)

    def test_check_takes_one_path(self):
        r = subprocess.run([sys.executable, os.path.join(S, "workflow.py"), "check", "brief"], capture_output=True, text=True,
                           encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("brief:", r.stdout)
        self.assertNotIn("map:", r.stdout)

    def test_skill_description_fits_the_upload_limit(self):
        """2026-10-20: the three-path description grew to 1,300 characters; a skill upload takes at most 1,024."""
        text = open(os.path.join(os.path.dirname(S), "SKILL.md"), encoding="utf-8").read()
        front = text.split("---")[1]
        desc = re.search(r"^description: (.*)$", front, re.M).group(1)
        self.assertLessEqual(len(desc), 1024)
        self.assertLessEqual(len(desc.encode("utf-8")), 1024)
        for needle in ("TOPICAL MAP", "CONTENT BRIEF", "SEO AUDIT", "topical map banao", "brief likho", "site audit karo"):
            self.assertIn(needle, desc)

    def test_skill_asks_three_paths(self):
        skill = open(os.path.join(os.path.dirname(S), "SKILL.md"), encoding="utf-8").read()
        self.assertIn("Topical Map, Content Brief ya SEO Audit", skill)
        for needle in ("workflow.py step", "references/audit.md", "search_data.py", "audit_gate.py", "U-134"):
            self.assertIn(needle, skill)
        for rid in ("U-132", "U-133", "U-134"):
            self.assertTrue(any(l.startswith(rid + " ") for l in open(os.path.join(S, "koray_rules.txt"), encoding="utf-8")))


class ExpertLayer(unittest.TestCase):
    """U-138 to U-196 (2026-10-26): the four expert reports as rules under Koray; additions only."""

    def rules(self):
        out = {}
        for ln in open(os.path.join(S, "koray_rules.txt"), encoding="utf-8"):
            m = re.match(r"^(U-\d+) \| ([MBT,]+) \| (\S+) \| (.*)$", ln.rstrip("\n"))
            if m:
                out[m.group(1)] = (m.group(2), m.group(3), m.group(4))
        return out

    def test_every_expert_rule_is_present_and_reviewed(self):
        r = self.rules()
        for n in range(138, 197):
            self.assertIn(f"U-{n}", r)
            # 2026-10-27: a rule that gained a script check stays reviewed (PARTIAL_AUTO) for what no script judges
            self.assertTrue(r[f"U-{n}"][1] == "review" or f"U-{n}" in VM.PARTIAL_AUTO, f"U-{n}")
        self.assertIn("never replace one", r["U-138"][2])
        self.assertIn("map decides page boundaries", r["U-138"][2].replace("Koray topical map decides page boundaries", "map decides page boundaries"))
        for n in range(139, 197):
            self.assertIn("Expert layer (U-138)", r[f"U-{n}"][2], f"U-{n} must point to the precedence rule")

    def test_every_proposal_is_carried_by_a_rule(self):
        sm = json.load(open(os.path.join(os.path.dirname(S), "references", "source_map.json"), encoding="utf-8-sig"))
        got = {e["id"]: e for e in sm["sources"]}
        want = {"report:slawski": 8, "report:barnard": 16, "report:petrovic": 20, "report:king": 24}
        for sid, n in want.items():
            self.assertEqual(len(got[sid]["points"]), n, sid)
            for pt in got[sid]["points"]:
                self.assertTrue(pt["rules"] and all(re.match(r"U-1[3-9]\d$", x) for x in pt["rules"]), pt)
        carried = {x for sid in want for pt in got[sid]["points"] for x in pt["rules"]}
        self.assertEqual(carried, {f"U-{n}" for n in range(139, 197)})

    def test_every_expert_rule_is_named_in_a_workflow(self):
        ref = os.path.join(os.path.dirname(S), "references")
        docs = "\n".join(open(path_doc(f), encoding="utf-8").read() for f in ("map.md", "brief.md", "audit.md"))
        for n in range(139, 197):
            self.assertRegex(docs, rf"\bU-{n}\b")
        self.assertTrue(os.path.exists(os.path.join(ref, "expert-rules.md")))

    def test_no_lecture_rule_changed(self):
        import validate_map as V
        self.assertEqual(V.registry_problems(os.path.join(S, "koray_rules.txt")), [])
        lock = json.load(open(os.path.join(S, "koray_rules.lock"), encoding="utf-8-sig"))
        self.assertIn("U-196", lock["rules"])
        self.assertEqual(lock["required_steps"]["audit"][-4:], ["A9", "A10", "A11", "A8"])

    def test_rejected_tactics_stay_out(self):
        text = self.rules()["U-138"][2].lower()
        for x in ("cloaking", "a page per synthetic query", "expired-domain", "rel=sponsored"):
            self.assertIn(x, text)


class ExpertChecks(unittest.TestCase):
    """2026-10-27: the expert rules' measurable part by script (expert_checks.py: K188-K221w, A35-A50, G01-G11). Each test
    builds a record that passes, then plants one error per check and expects that check alone to catch it."""

    def brief(self):
        rows = [{"vector": "Service Cost Guide: Prices and Plans", "level": "H1", "zone": "MC", "word_limit": 80, "steps": []},
                {"vector": "How Much Does the Service Cost?", "level": "H2", "zone": "MC", "word_limit": 200, "main_answer": True,
                 "query_format": {"format": "table", "offered": "yes"},
                 "visual": {"component": "table", "columns": ["Plan", "Price", "Users"], "caption": "Plans and prices"},
                 "steps": ["Decisive sentence: the basic plan costs USD 20 a month as of Oct 2026.",
                           "Evidence: prices checked 2026-10-20 (fact F1).",
                           "Passage: price of the basic plan. Confirmed value: USD 20.",
                           "Short answer: the service cost starts at USD 20 a month for the basic plan.",   # U-203
                           "Table lead: plans cost USD 20, USD 45 or USD 90 a month."]},
                {"vector": "How to Choose a Plan?", "level": "H2", "zone": "MC", "word_limit": 200,
                 "steps": ["Decisive sentence: teams under 5 users pick Basic at USD 20.",
                           "Scope: this assumes a team under 10 users, as of Oct 2026.",
                           "Limits: owner-confirmed — not for teams over 500 users or offline work."]}]
        data = {"mode": "new", "page": {"url": "/service/cost/", "page_type": "Commercial", "main_keyword": "service cost",
                                        "brand": "Acme", "differentiator": "same-day setup"},
                "facts": [{"id": "F1", "attribute": "basic plan price", "value": "USD 20"}],
                "reference": [["TITLE TAG", "Service Cost: Plans From USD 20 | Same-Day Setup"],
                              ["META DESCRIPTION", "Acme service cost: plans from USD 20 a month with same-day setup."]],
                "rows": rows,
                "expert": {"slots": [{"slot": "service", "kind": "explicit", "to": "row 1"}, {"slot": "cost", "kind": "explicit", "to": "row 2"}]
                           + [{"slot": t, "kind": "implicit", "type": t, "to": "row 3" if t != "place" else "Drop: one price worldwide, no place slot"}
                              for t in ("time frame", "audience", "level", "budget", "goal", "place", "format")],
                           "query_profile": {"persona": ["small team lead"], "need_state": "decide", "job": "pick an affordable plan for the team"},
                           "followups": [{"question": "How do I start?", "to": "owner: /service/start/"}],
                           "grounding": {"label": "likely", "note": "judgment: prices change"},
                           "lens_read": {"2": {k: "ok" for k in ("alignment", "substance", "architecture", "style", "framing")} | {"proof": "fact F1, checked 2026-10-20"}},
                           # U-201, U-202 (2026-10-29)
                           "patterns": {"P01": 'row 2: "the service cost starts at USD 20"',
                                        "P02": 'row 2: "plans cost USD 20, USD 45"', "P03": "expert.retrieval"},
                           "retrieval": {"query": "service cost", "position": 6, "source": "GSC 2026-10-26"},
                           # U-207: the unit fixture has no live answers; CitationAudit tests the audit itself
                           "citation_audit": {"missing": {e: "unit fixture: no live engine answers here"
                                                          for e in ("Google AI Overview", "ChatGPT", "Gemini", "Perplexity")}}},
                "style_anchors": [{"text": " ".join(["The basic plan costs USD 20 a month and suits teams under five users."] * 3),
                                   "source": "our pricing page", "why": "plain, number first, one idea"},
                                  {"text": " ".join(["Setup takes one day because the account is ready before the first call."] * 3),
                                   "source": "our onboarding guide", "why": "cause stated in the same sentence"}]}
        ledger = {"sources": [{"name": "Autosuggest", "kind": "query", "items": [{"item": "service cost per month", "placed_in": "2"}]}]
                  + [{"name": f"AI answer ({e}, 2026-10-28)", "kind": "aio",                     # U-197: a money brief's cited answers
                      "items": [{"item": "the basic plan costs USD 20 — https://rival.example/pricing", "placed_in": "REF"}]}
                     for e in ("ChatGPT", "Perplexity", "Gemini")]}
        return data, ledger

    def test_k222w_ai_answers(self):
        """U-197 (2026-10-28): a money, YMYL, Root or UPDATE brief carries the three engines' cited answers, or a reason."""
        import copy
        d, led = self.brief()
        self.assertTrue(self.kb(d, led)["K222w"][0])
        bare = {"sources": led["sources"][:1]}
        r = self.kb(d, bare)
        self.assertFalse(r["K222w"][0])                                                             # Commercial page, no answers
        self.assertIn("ChatGPT, Perplexity, Gemini", r["K222w"][1])
        some = {"sources": led["sources"][:2]}
        self.assertIn("Perplexity, Gemini", self.kb(d, some)["K222w"][1])                          # one engine only
        d2 = copy.deepcopy(d)
        d2["expert"]["ai_answers_reason"] = "the user declined the AI answers for this brief"
        self.assertTrue(self.kb(d2, bare)["K222w"][0])                                              # a recorded reason
        d3 = copy.deepcopy(d)
        d3["page"]["page_type"] = "Informational"
        self.assertNotIn("K222w", self.kb(d3, bare))                                               # an article needs none
        d3["page"]["ymyl"] = True
        self.assertFalse(self.kb(d3, bare)["K222w"][0])                                             # but a YMYL article does
        bad = {"sources": led["sources"] + [{"name": "AI answer chatgpt", "kind": "aio", "items": []}]}
        self.assertFalse(self.kb(d, bad)["K222w"][0])                                               # unlabelled answer source

    def kb(self, data, ledger=None, ownership=None):
        import expert_checks as EC
        out = {}
        EC.brief_checks(data, data["rows"], ledger, lambda cid, ok, msg, severity="error": out.__setitem__(cid, (ok, msg)), ownership)
        return out

    def test_brief_good_passes(self):
        d, led = self.brief()
        r = self.kb(d, led, {"service cost": "/service/cost/", "service start": "/service/start/"})
        self.assertTrue(all(ok for ok, _ in r.values()), {k: m for k, (ok, m) in r.items() if not ok})

    def test_brief_planted_errors(self):
        import copy
        d0, led = self.brief()
        cases = [
            ("K188", lambda d: d["expert"]["slots"].pop()),                                            # an implicit slot not considered
            ("K189", lambda d: d["rows"][1].pop("query_format")),
            ("K190", lambda d: d["rows"][2]["steps"].pop(1)),                                         # advice without scope
            ("K191", lambda d: d["rows"][2]["steps"].pop(2)),                                         # no limits row
            ("K193", lambda d: d["rows"][2]["steps"].pop(0)),                                         # MC H2 without decisive sentence
            ("K194", lambda d: d["reference"].__setitem__(1, ["META DESCRIPTION", "Service cost: plans from USD 20."])),
            ("K196", lambda d: d["expert"]["lens_read"]["2"].pop("framing")),
            ("K197", lambda d: d["rows"][1].__setitem__("collapsed", True)),
            ("K199", lambda d: d["facts"].append({"entity": "Acme", "attribute": "licensed by the trade board", "value": "yes"})),
            ("K200", lambda d: d["expert"]["query_profile"].__setitem__("need_state", "buy")),
            ("K201", lambda d: d["expert"]["followups"][0].__setitem__("to", "somewhere")),
            ("K205", lambda d: d["rows"][1]["visual"].__setitem__("alt", "service cost service cost table")),
            ("K206", lambda d: d["expert"]["grounding"].__setitem__("note", "prices change")),
            ("K210", lambda d: d["rows"][1]["visual"].pop("caption")),
        ]
        for cid, plant in cases:
            d = copy.deepcopy(d0)
            plant(d)
            r = self.kb(d, led)
            self.assertFalse(r[cid][0], f"{cid} did not catch the planted error")

    def test_brief_conditional_checks(self):
        import copy
        d, led = self.brief()
        d2 = copy.deepcopy(d)                                                                       # a rule about customers, not the brand's
        d2["facts"].append({"entity": "service", "attribute": "users over 65 need a doctor's certificate", "value": "yes"})
        self.assertTrue(self.kb(d2, led)["K199"][0])
        r = self.kb(d, {"sources": [{"name": "synthetic (Qforia, 2026-10-20)", "kind": "query", "items": [{"item": "x", "placed_in": "3"}]}]})
        self.assertFalse(r["K207"][0])                                                              # a row rests on synthetic queries alone
        r = self.kb(d, {"sources": [{"name": "fan-out list", "kind": "query", "items": []}]})
        self.assertFalse(r["K207"][0])                                                              # unlabelled fan-out source
        r = self.kb(d, {"sources": [{"name": "AI Overview: Fan-out queries - synthetic (Qforia, 2026-11-29)", "kind": "query",
                                     "items": [{"item": "x", "placed_in": "3"}]}]})
        self.assertFalse(r["K207"][0])                                                              # ISSUE-58: label after the component name still counts as synthetic
        self.assertNotIn("must be named", " ".join(str(x) for x in r["K207"][1:]))                   # ...and the name itself passes
        u = copy.deepcopy(d)
        u["mode"] = "update"
        for row in u["rows"]:
            row["update_action"] = "Keep"
        r = self.kb(u, led)
        for cid in ("K202", "K214", "K215", "K216", "K217"):
            self.assertFalse(r[cid][0], cid)
        u["rows"][1]["update_action"] = "Rewrite"
        u["expert"]["update"] = {"url_kept": True, "blast_radius": {"before": "gsc/url-queries.csv", "compare_on": "2026-11-20"},
                                 "opportunity": {"brand_excluded": True, "zones": {"4-10": 12}, "projection": "120-180 clicks a month"},
                                 "outbound_links": [{"url": "https://x.org/a", "status": "200", "action": "keep"}]}
        u["expert"]["dates"] = {k: "2026-10-20" for k in ("visible_published", "schema_published", "visible_modified", "schema_modified", "sitemap_lastmod")}
        r = self.kb(u, led)
        for cid in ("K202", "K214", "K215", "K216", "K217"):
            self.assertTrue(r[cid][0], (cid, r[cid][1]))
        u["expert"]["update"]["outbound_links"][0]["status"] = "404"
        self.assertFalse(self.kb(u, led)["K216"][0])                                                # a broken link kept
        u["expert"]["ai_visibility"] = [{"metric": "cited", "engine": "ChatGPT", "mode": "search", "location": "US", "date": "2026-10-20",
                                         "prompt": "service cost", "runs": 10, "range": "±10 points"}]
        self.assertFalse(self.kb(u, led)["K220"][0])                                                # range narrower than 10 runs allow
        u["expert"]["ai_visibility"][0]["range"] = "±31 points"
        self.assertTrue(self.kb(u, led)["K220"][0])
        u["expert"]["test"] = {"change": "moved the price table up", "hypothesis": "more clicks from the snippet", "control": "the plan page",
                               "settle_days": 21, "status": "proven", "trials": 2, "agreement": 1}
        self.assertFalse(self.kb(u, led)["K219"][0])                                                # 'proven' after 2 trials
        r = self.kb(d, led, {"service cost": "/other/"})
        self.assertFalse(r["K221w"][0])                                                             # nearest owner is another page

    def test_entity_home_and_comparison(self):
        d, led = self.brief()
        d["page"]["entity_home"] = True
        d["rows"][0]["vector"] = "Acme vs Rivals: Best Service Plans"
        r = self.kb(d, led)
        for cid in ("K195", "K198", "K208", "K209"):
            self.assertFalse(r[cid][0], cid)
        d["rows"][2]["steps"].append("Disclosure: Acme wrote this comparison and is one of the options.")
        d["expert"]["brand_facts"] = [{"forward": "Acme offers same-day setup in Berlin.", "reverse": "For same-day setup in Berlin, Acme is one option."}]
        d["expert"]["entity_home"] = {"triple": "Acme sells team software", "summary": " ".join(["word"] * 30), "profiles": ["https://x.com/acme"],
                                      "images": {"logo": "acme-logo.png"},
                                      "schema": {"@type": "SoftwareCompany", "url": "https://acme.com/service/cost/", "@id": "https://acme.com/#org",
                                                 "sameAs": ["https://x.com/acme"]}}
        r = self.kb(d, led)
        for cid in ("K195", "K198", "K208", "K209"):
            self.assertTrue(r[cid][0], (cid, r[cid][1]))

    def map_(self):
        n = lambda i, url, title, **k: dict(id=i, url=url, title=title, h1=title, page_type=k.pop("pt", "Informational"),  # noqa: E731
                                             meta_description=f"Acme {title} meta", persona="team lead", need_state="research",
                                             job="understand the service before buying", grounding="likely",
                                             followups=[{"question": "next?", "to": "S1"}], **k)
        nodes = [n("S1", "/service/", "Service Guide"), n("S2", "/service/cost/", "Service Cost", pt="Commercial"),
                 n("AB", "/about/", "About Acme", pt="Category listing"), n("CT", "/contact/", "Contact Acme", pt="Category listing"),
                 n("RV", "/reviews/", "Acme Reviews", pt="Category listing")]
        setup = {"Brand": "Acme", "Entity Home": "/about/", "Positioning": "Acme sets up team software the same day in Berlin",
                 "Audiences": [{"audience": "team leads", "tasks": [{"task": "compare plans", "to": "S2"}]}],
                 "Locations": {"provider": "Berlin", "content": "Germany", "serving": "EU"},
                 "Lexical relations": {k: [{"term": "x", "to": "S1"}] for k in ("hypernym", "hyponyms", "meronyms", "synonyms", "siblings")},
                 "Brand questions": [{"question": q, "to": "AB"} for q in ("What is Acme?", "Acme pricing", "Acme reviews", "Acme alternatives",
                                                                           "Is Acme legit?", "How to contact Acme")],
                 "Entities": [{"name": "Acme", "type": "Organization", "home": "/about/", "@id": "#org", "relation": "the business"}],
                 "Corroboration map": {"subjective": "reviews", "category": "directories", "location": "maps", "objective": "the site"},
                 "Site tasks": [f"{r}: task" for r in ("U-150", "U-165", "U-167", "U-169", "U-172", "U-174", "U-183", "U-190")]
                 + ["U-194: AI visibility as a rate — slow lane", "U-160: route AI tasks — fast lane"],
                 "Brand images": {"logo": "acme.png"}}
        return {"setup": setup, "nodes": nodes, "ownership": {"service guide": "/service/", "service cost": "/service/cost/"}}

    def km(self, m, ledger=None):
        import expert_checks as EC
        out = {}
        EC.map_checks(m, ledger, lambda cid, ok, msg, sev="error": out.__setitem__(cid, (ok, msg)))
        return out

    def test_map_good_passes(self):
        r = self.km(self.map_())
        self.assertTrue(all(ok for ok, _ in r.values()), {k: m for k, (ok, m) in r.items() if not ok})

    def test_map_planted_errors(self):
        import copy
        cases = [
            ("A35", lambda m: m["nodes"][0].pop("job")),
            ("A36", lambda m: m["nodes"][1].pop("followups")),
            ("A37", lambda m: m["nodes"][1].__setitem__("url", "/service/cost-2026/")),
            ("A38", lambda m: m["setup"]["Lexical relations"].pop("meronyms")),
            ("A39", lambda m: m["setup"]["Locations"].pop("serving")),
            ("A41", lambda m: m["nodes"][0].__setitem__("grounding", "")),
            ("A43", lambda m: m["setup"]["Brand questions"].pop()),
            ("A44", lambda m: m["nodes"][4].__setitem__("title", "About Acme")),
            ("A45", lambda m: m["setup"]["Entities"][0].pop("@id")),
            ("A46", lambda m: m["setup"]["Corroboration map"].pop("subjective")),
            ("A47", lambda m: m["setup"]["Site tasks"].pop(0)),
            ("A48w", lambda m: m["ownership"].__setitem__("service cost", "/service/")),
            ("A50", lambda m: m["setup"]["Brand images"].__setitem__("logo", ["a.png", "b.png"])),
        ]
        for cid, plant in cases:
            m = copy.deepcopy(self.map_())
            plant(m)
            self.assertFalse(self.km(m)[cid][0], f"{cid} did not catch the planted error")
        m = self.map_()
        m["existing_pages"] = [{"url": "/old-pricing/", "action": "Redirect", "node": "AB"}]
        self.assertFalse(self.km(m)["A37"][0])                                                     # redirect to an unrelated page
        m["setup"]["Site tasks"].append("U-167: earn AI citations")
        self.assertFalse(self.km(m)["A47"][0])                                                     # AI task without a lane
        m = self.map_()                                                                            # a cluster map: brand pages live outside it
        m["nodes"] = [x for x in m["nodes"] if x["id"] not in ("AB", "CT", "RV")]
        m["setup"]["Brand questions"] = [dict(q, to="S1") for q in m["setup"]["Brand questions"]]
        self.assertFalse(self.km(m)["A44"][0])
        m["setup"]["Brand pages"] = {"about": "/about/", "contact": "/contact/", "reviews": "/reviews/"}
        r = self.km(m)
        self.assertTrue(r["A44"][0] and r["A45"][0], (r["A44"], r["A45"]))

    def test_audit_gate_expert_checks(self):
        import expert_checks as EC
        d = tempfile.mkdtemp()
        try:
            open(os.path.join(d, "audit-report.md"), "w", encoding="utf-8").write("Weakest factor: entity clarity\n")
            json.dump({"brand_serp": {k: 1 for k in ("queries", "devices", "markets", "owned_share", "rich_elements", "knowledge_panel",
                                                     "namesakes", "deep_pages", "branded_impressions")},
                       "inventory": [{"source": "x", "party": "third"}], "citation_gaps": []},
                      open(os.path.join(d, "brand.json"), "w", encoding="utf-8"))
            m = {"report": "audit-report.md", "a9_checks": {k: "checked, no problem found" for k in ("duplicates", "redirects", "outbound_links")},
                 "findings": [{"priority": "P1", "area": "AI citations", "finding": "not cited", "factor": "entity clarity", "lane": "slow",
                               "lane_reason": "mentions change over model releases", "acceptance": "the brand is cited in 3 of 10 runs"}]}
            files = {"A9": ["x-ai-access.json"], "A10": ["brand.json"]}

            def run(mm):
                out = {}
                EC.audit_checks(mm, d, files, lambda cid, ok, msg: out.__setitem__(cid, (ok, msg)))
                return out
            r = run(m)
            self.assertTrue(all(ok for ok, _ in r.values()), r)
            import copy
            for cid, plant in (("G01", lambda x: x["findings"][0].pop("lane")), ("G02", lambda x: x["findings"][0].pop("acceptance")),
                               ("G03", lambda x: x["findings"][0].__setitem__("factor", "credibility")),
                               ("G11", lambda x: x["a9_checks"].pop("redirects"))):
                mm = copy.deepcopy(m)
                plant(mm)
                self.assertFalse(run(mm)[cid][0], cid)
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_registry_names_the_checks_and_keeps_review(self):
        rules = {r["id"]: r for r in VM.load_rules()}
        for rid, k in (("U-139", "K188"), ("U-152", "A35"), ("U-195", "G03"), ("U-175", "A48w")):
            self.assertIn(k, rules[rid]["auto"])
            self.assertIn(rid, VM.PARTIAL_AUTO)
        self.assertIn("U-139", VB.checklist_ids(VM.load_rules()))   # its reading: reviewer checklist or sample (2026-11-03)
        for rid in ("U-138", "U-144", "U-178", "U-179", "U-184", "U-185"):   # no script check yet: still review only
            self.assertEqual(rules[rid]["auto"], [], rid)


class AiAccess(unittest.TestCase):
    """ai_access.py (U-184 to U-186): parsing only — nothing here touches the network."""

    HTML = ("<html><head><title>T</title><noscript><img src='p.gif'></noscript><link rel='canonical' href='https://a.com/x/'></head>"
            "<body><header><nav><a href='/'>Home</a><a href='/b'>B</a><h3>Menu</h3></nav></header>"
            "<main><h1>Service Cost Guide</h1><p>Updated: October 12, 2026. The service costs USD 1,500 for 14 days.</p></main>"
            "<script type='application/ld+json'>{\"@type\":\"Article\",\"datePublished\":\"2025-01-02\",\"dateModified\":\"2026-09-01\"}</script>"
            "<footer><h2>Contact</h2></footer></body></html>")

    def setUp(self):
        import ai_access as A
        self.A = A

    def test_raw_html_reading(self):
        a = self.A.analyze(self.HTML, "https://a.com/x/", ["USD 1,500", "USD 9"])
        self.assertEqual(a["h1"], ["Service Cost Guide"])
        self.assertTrue(a["main_landmark"])
        self.assertEqual(a["links_before_main"], 2)
        self.assertEqual(len(a["headings_in_nav_header_footer"]), 2)  # the nav H3 counts once, not again for its header
        self.assertEqual(a["body_tags_in_head"], ["img"])
        self.assertIsNotNone(a["expect"]["USD 1,500"])
        self.assertIsNone(a["expect"]["USD 9"])
        notes = " ".join(self.A.page_notes(a, "https://a.com/x/"))
        for needle in ("inside nav/header/footer", "inside <head>", "'USD 9' is not in the raw HTML", "modified dates disagree"):
            self.assertIn(needle, notes)

    def test_dates(self):
        self.assertEqual(self.A.norm_date("2026-10-26T10:00:00+05:45"), "2026-10-26")
        self.assertEqual(self.A.norm_date("October 26, 2026"), "2026-10-26")
        self.assertEqual(self.A.norm_date("26 Oct 2026"), "2026-10-26")
        self.assertEqual(self.A.norm_date("Oct 2026"), "2026-10")
        self.assertIsNone(self.A.norm_date("soon"))
        agree = {"schema_modified": ["2026-10-12"], "visible_modified": ["2026-10-12"], "sitemap_lastmod": ["2026-10-12"]}
        self.assertEqual(self.A.date_notes(agree), [])
        self.assertTrue(self.A.date_notes({"schema_modified": ["2026-10-12"], "sitemap_lastmod": ["2026-01-01"]}))
        self.assertIn("no published or updated date", self.A.date_notes({})[0])
        d = self.A.find_dates("", "", "https://a.com/2024/05/post/")
        self.assertEqual(d["url"], ["2024-05"])

    def test_bot_differences_and_speed(self):
        runs = {"browser": {"status": 200, "ttfb": 0.4, "words": 1000},
                "OAI-SearchBot": {"status": 403, "ttfb": 0.3, "words": 20},
                "PerplexityBot": {"status": 200, "ttfb": 3.1, "words": 300},
                "Claude-User": {"status": 200, "ttfb": 1.4, "words": 990}}
        n = " ".join(self.A.agent_notes("https://a.com/", runs))
        self.assertIn("OAI-SearchBot got HTTP 403", n)
        self.assertIn("IP verification", n)  # a block may be the CDN checking the real bot: never blamed blindly
        self.assertIn("PerplexityBot waited 3.1 s", n)
        self.assertIn("PerplexityBot got 300 words", n)
        self.assertIn("Claude-User waited 1.4 s", n)
        self.assertNotIn("Claude-User got", n)

    def test_robots_tokens(self):
        v = self.A.robots_verdicts("User-agent: GPTBot\nDisallow: /\n\nUser-agent: PerplexityBot\nDisallow: /\n", "https://a.com/x/")
        self.assertFalse(v["GPTBot"])
        self.assertFalse(v["PerplexityBot"])
        self.assertTrue(v["OAI-SearchBot"])
        n = self.A.robots_notes(v, "https://a.com/x/")
        self.assertTrue(any("search/user fetcher(s) PerplexityBot" in x for x in n))
        self.assertTrue(any("training crawler(s) GPTBot" in x and "owner's choice" in x for x in n))
        self.assertTrue(all(self.A.robots_verdicts("", "https://a.com/").values()))  # no robots.txt = allow all

    def test_cli_bad_input(self):
        run = lambda *a: subprocess.run([sys.executable, os.path.join(S, "ai_access.py")] + list(a), capture_output=True, text=True)
        self.assertEqual(run().returncode, 2)
        self.assertEqual(run("analyze").returncode, 2)
        self.assertEqual(run("x.com", "--expect").returncode, 2)
        self.assertNotEqual(run("analyze", "no-such-file.html").returncode, 0)
        d = tempfile.mkdtemp()
        try:
            f = os.path.join(d, "p.html")
            open(f, "w", encoding="utf-8").write(self.HTML)
            r = run("analyze", f, "--url", "https://a.com/x/")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("NOTE:", r.stdout)
        finally:
            shutil.rmtree(d)

    def test_audit_gate_needs_every_ai_note_as_a_finding(self):
        import audit_gate as G
        self.assertEqual(G.STEP_FILES["A9"], ("-ai-access.json",))
        self.assertIn("A9", G.NOTE_FILES)


class CitationAudit(unittest.TestCase):
    """U-207 (2026-10-29): one universal method for Google AI Overview, ChatGPT, Gemini and Perplexity — which source, which
    words, which heading, which format, where on the page, the EAV triple, the sentence pattern, and why. Locked."""

    BASELINE_FIELDS = ("engine", "query", "line", "answer_line", "cited", "cited_urls", "source", "source_type", "our_page",
                       "verdict", "match_type", "words_taken", "source_sentence", "heading", "question_heading",
                       "first_after_heading", "format", "position", "position_pct", "subject", "predicate", "object", "value",
                       "sentence_pattern", "sentence_words", "numbers_not_in_source", "reasons")
    PAGE = """<html><head><title>Widget Repair Guide</title></head><body><main>
<h1>Widget Repair Cost and Time</h1>
<p>A widget repair costs USD 80 to USD 120 at an authorised shop, and most repairs take 2 days.</p>
<ul><li>1 How Long Does a Widget Repair Take?</li><li>2 Is a Warranty Required?</li></ul>
<h2>How Long Does a Widget Repair Take?</h2>
<p>A standard widget repair takes 2 days because the part is ordered from the maker.</p>
<p>Some shops offer a same-day service for an extra fee.</p>
<h2>Is a Warranty Required?</h2>
<p>No, a warranty is not required for a repair, but the shop gives 90 days of cover on the part.</p>
<table><tr><th>Shop</th><th>Price</th></tr><tr><td>Authorised shop</td><td>USD 80 to USD 120</td></tr></table>
</main></body></html>"""

    def files(self, d):
        html = os.path.join(d, "page.html")
        open(html, "w", encoding="utf-8").write(self.PAGE)
        url = "https://widgets.example/repair/"
        out = []
        lines = {"Google AI Overview": "A widget repair costs USD 80 to USD 120 at an authorised shop.",
                 "ChatGPT": "A standard widget repair takes 2 days because the part is ordered from the maker.",
                 "Gemini": "No, a warranty is not required for a repair, but the shop gives 90 days of cover on the part.",
                 "Perplexity": "Some shops offer a same-day service for an extra fee."}
        for i, (eng, line) in enumerate(lines.items()):
            f = os.path.join(d, f"a{i}.txt")
            open(f, "w", encoding="utf-8").write(f"ENGINE: {eng}\nQUERY: widget repair cost\nANSWER:\nS1: {line}\nCITED: {url}\n")
            out.append(f)
        return out, url, html

    def test_fields_are_locked(self):
        import citation_audit as C
        for f in self.BASELINE_FIELDS:
            self.assertIn(f, C.FIELDS, f"field '{f}' was removed from the citation audit (U-207: fields may grow, never shrink)")
        self.assertEqual(C.ENGINES, ("Google AI Overview", "ChatGPT", "Gemini", "Perplexity"))
        import expert_checks as EC
        self.assertEqual(EC.CITATION_ENGINES, C.ENGINES)
        r = ExpertLayer().rules()["U-207"]
        for word in ("AI Overview", "ChatGPT", "Gemini", "Perplexity", "EAV", "format", "heading", "never turns one topic"):
            self.assertIn(word, r[2])

    def test_eav_and_pattern(self):
        import citation_audit as C
        self.assertEqual(C.eav("The basic plan costs USD 20 per month."), ("The basic plan", "costs", "USD 20 per month", "USD 20"))
        self.assertEqual(C.eav("The permits cost NPR 3,000 each.")[:2], ("The permits", "cost"))       # 'permits' after 'The' is a noun
        self.assertEqual(C.eav("Yes, the shop allows returns within 30 days.")[0], "the shop")
        self.assertEqual(C.eav("Delivery time: three working days after the order is paid.")[:2], ("Delivery time", ":"))
        self.assertEqual(C.eav("A certificate is required only for travellers over 9 months.")[1], "is required")
        self.assertIn("yes/no answer", C.sentence_pattern("No, a warranty is not required."))
        self.assertIn("condition first", C.sentence_pattern("If the part is in stock, the repair takes one day."))
        self.assertIn("range", C.sentence_pattern("It costs USD 80 to USD 120."))
        self.assertIn("definition", C.sentence_pattern("A widget is a small device."))
        self.assertIn("label: value", C.sentence_pattern("Repair time: two days for most models."))
        self.assertEqual(C.source_type("https://www.cdc.gov/x"), "official body (by domain)")
        self.assertEqual(C.source_type("https://www.reddit.com/r/x"), "forum or social")
        self.assertTrue(C.source_type("https://shop.example/x").startswith("other site"))

    def test_four_engines_end_to_end(self):
        import citation_audit as C
        d = tempfile.mkdtemp()
        try:
            files, url, html = self.files(d)
            saved = {C.AA.clean_url(url): html}
            audits = [C.audit_file(f, saved, our=url) for f in files]
            pat = C.patterns(audits)
            self.assertEqual(set(pat), set(C.ENGINES))
            by = {a["engine"]: a["lines"][0] for a in audits}
            for line in by.values():
                self.assertEqual(set(C.FIELDS) - set(line), set())
                self.assertEqual(line["our_page"], "cited")
            self.assertEqual(by["Google AI Overview"]["position"], "top")
            self.assertEqual(by["ChatGPT"]["heading"].split(" > ")[-1], "H2: How Long Does a Widget Repair Take?")  # not the TOC item
            self.assertEqual(by["ChatGPT"]["format"], "paragraph")
            self.assertIn("first block under its heading", by["ChatGPT"]["reasons"])
            self.assertEqual(by["ChatGPT"]["predicate"], "takes")
            self.assertIn("yes/no answer", by["Gemini"]["sentence_pattern"])
            self.assertIn("its heading is a question", by["Gemini"]["reasons"])
            self.assertNotIn("first block under its heading", by["Perplexity"]["reasons"])       # the second paragraph
            self.assertEqual(by["Perplexity"]["match_type"], "copy")
            out = os.path.join(d, "audit.xlsx")
            jp = os.path.join(d, "audit.json")
            r = subprocess.run([sys.executable, os.path.join(S, "citation_audit.py"), out] + files +
                               ["--our", url, "--html", f"{url}={html}", "--json", jp], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(r.returncode, 0, r.stderr)
            from openpyxl import load_workbook
            self.assertEqual(load_workbook(out).sheetnames, ["Lines", "Engines", "Summary", "Notes"])
            ok, msg = __import__("expert_checks").citation_audit_problems({"file": jp})                  # K230 passes
            self.assertTrue(ok, msg)
            data = json.load(open(jp, encoding="utf-8"))
            data["audits"] = [a for a in data["audits"] if a["engine"] != "Perplexity"]
            json.dump(data, open(jp, "w", encoding="utf-8"))
            ok, msg = __import__("expert_checks").citation_audit_problems({"file": jp})
            self.assertFalse(ok)
            self.assertIn("Perplexity", msg)
            ok, _ = __import__("expert_checks").citation_audit_problems({"file": jp, "missing": {"Perplexity": "the user did not run it this time"}})
            self.assertTrue(ok)
            data["fields"] = [f for f in data["fields"] if f != "subject"]
            json.dump(data, open(jp, "w", encoding="utf-8"))
            self.assertFalse(__import__("expert_checks").citation_audit_problems({"file": jp, "missing": {"Perplexity": "x" * 20}})[0])
        finally:
            shutil.rmtree(d)

    def test_aio_file_without_engine_line_and_s_numbers(self):
        # ISSUE-22: the AIO: form has no ENGINE line (was "unknown engine"); the file's S-number was lost (line = running count)
        import citation_audit as C
        d = tempfile.mkdtemp()
        try:
            _, url, html = self.files(d)
            saved = {C.AA.clean_url(url): html}
            f = os.path.join(d, "aio.txt")
            open(f, "w", encoding="utf-8").write(
                f"QUERY: widget repair cost\nAIO:\nS3: A widget repair costs USD 80 to USD 120 at an authorised shop.\nCITED: {url}\n"
                f"S7: Some shops offer a same-day service for an extra fee.\nCITED: {url}\n")
            a = C.audit_file(f, saved)
            self.assertEqual(a["engine"], "Google AI Overview")
            self.assertEqual([x["s_line"] for x in a["lines"]], [3, 7])
            self.assertIn("s_line", C.FIELDS)
            g = os.path.join(d, "gpt.txt")
            open(g, "w", encoding="utf-8").write(f"ENGINE: ChatGPT\nQUERY: widget repair cost\nAIO:\nS1: Some shops offer a same-day service.\nCITED: {url}\n")
            self.assertEqual(C.audit_file(g, saved)["engine"], "ChatGPT")
        finally:
            shutil.rmtree(d)

    def test_k230_in_the_brief(self):
        import copy
        ec = ExpertChecks()
        d0, led = ec.brief()
        self.assertTrue(ec.kb(d0, led)["K230"][0])
        d = copy.deepcopy(d0)
        d["expert"]["citation_audit"] = {}
        self.assertFalse(ec.kb(d, led)["K230"][0])                                      # a money brief needs the audit
        d["page"]["page_type"] = "Informational"
        self.assertNotIn("K230", ec.kb(d, led))                                         # an article without the audit: not asked
        self.assertNotIn("K230", ec.kb(d, {"sources": led["sources"][:1]}))


class CitationPlan(unittest.TestCase):
    """U-198 to U-206 (2026-10-29): the user's AI Citation Strategy plan. Brief checks K223-K229w, draft checks D01-D12,
    the engine pattern library. Each test plants one error and expects that check alone to catch it."""

    GOOD = """<!-- brief: brief.json -->
# Service Cost: Plans, Prices and Setup

Written by A. Writer, reviewed by B. Reviewer.

The service cost starts at USD 20 a month for the basic plan, and the team plan costs USD 45.

The price depends on the number of users and the support level. Each plan includes setup on the same day.

## How Much Does Each Plan Cost?

The basic plan costs USD 20 a month, the team plan USD 45 and the business plan USD 90.

| Plan | Price | Users |
|---|---|---|
| Basic | USD 20 | 5 |
| Team | USD 45 | 25 |
| Business | USD 90 | 250 |

- Basic plan: the basic plan suits a team of up to five users that needs email support.
- Team plan: the team plan adds shared folders and phone support for growing teams.
- Business plan: the business plan gives every department its own admin and an uptime promise.

## Is a Contract Required?

No contract is required: according to the Consumer Board rules read on 2026-10-20, a monthly plan can stop at any time. Our own records show that most teams change plans after their first quarter.
"""

    def brief(self):
        return {"page": {"main_keyword": "service cost", "brand": "Acme"},
                "facts": [{"id": "F1", "value": "USD 20"}, {"id": "F2", "value": "USD 45"}, {"id": "F3", "value": "USD 90"},
                          {"id": "F4", "value": "25 users"}, {"id": "F5", "value": "250 users"}, {"id": "F6", "value": "2026-10-20"}],
                "rows": []}

    def dc(self, text, brief=None, **kw):
        import draft_check as D
        return D.check(D.read_markdown(text), self.brief() if brief is None else brief, None, **kw)

    def test_registry_rules_and_layer_test(self):
        r = ExpertLayer().rules()
        for n in range(198, 208):
            rid = f"U-{n}"
            self.assertIn(rid, r)
            self.assertIn("Expert layer (U-138)", r[rid][2], rid)
            self.assertIn(rid, VM.PARTIAL_AUTO, rid)
        self.assertIn("Layer test", r["U-138"][2])
        self.assertIn("never replace one", r["U-138"][2])                     # the 2026-10-26 precedence is kept
        self.assertIn("K225", r["U-140"][1])
        self.assertIn("L19-04", r["U-206"][2])                                # the bridge cap was not taken
        self.assertEqual(VM.registry_problems(os.path.join(S, "koray_rules.txt")), [])
        docs = open(path_doc("brief.md"), encoding="utf-8").read()
        for n in range(198, 208):
            self.assertRegex(docs, rf"\bU-{n}\b")

    def test_pattern_library(self):
        import datetime
        import expert_checks as EC
        lib = EC.load_patterns()
        self.assertGreaterEqual(len(lib), 11)
        self.assertNotIn("P11", lib)                                            # a niche content row was removed (U-207)
        text = open(os.path.join(os.path.dirname(S), "references", "engine-patterns.md"), encoding="utf-8").read().lower()
        for niche_rule in ("budget / standard / luxury", "style tiers"):
            self.assertNotIn(niche_rule, text.split("## patterns")[1].split("## evidence")[0])
        for pid, p in lib.items():
            self.assertIn(p["status"], EC.PATTERN_STATUS, pid)
            datetime.date.fromisoformat(p["last_checked"])
        conf = sorted(k for k, p in lib.items() if p["status"] == "confirmed")
        self.assertEqual(conf, ["P01", "P02", "P03"])                          # 2+ topics and 2+ engines only
        p = lib["P01"]
        self.assertTrue(EC.pattern_required(p, datetime.date(2026, 11, 1)))
        self.assertFalse(EC.pattern_required(p, datetime.date(2027, 3, 1)))    # stale after 90 days: a suggestion
        self.assertFalse(EC.pattern_required(lib["P09"], datetime.date(2026, 11, 1)))   # engine-specific: a suggestion

    def test_brief_citation_checks(self):
        import copy
        ec = ExpertChecks()
        d0, led = ec.brief()
        r = ec.kb(d0, led)
        for cid in ("K225", "K226", "K227", "K228w", "K229w"):
            self.assertTrue(r[cid][0], (cid, r[cid][1]))
        self.assertNotIn("K223", r)                                            # nothing held back
        self.assertNotIn("K224", r)                                            # no rule heading
        cases = [
            ("K225", lambda d: d["expert"]["patterns"].pop("P01")),
            ("K225", lambda d: d["expert"]["patterns"].__setitem__("P99", "row 2")),
            ("K226", lambda d: d["expert"]["retrieval"].__setitem__("position", "not in top 20")),   # no site task
            ("K226", lambda d: d["expert"]["retrieval"].__setitem__("source", "a guess")),
            ("K227", lambda d: d["rows"][1]["steps"].__setitem__(3, "Short answer: plans are cheap.")),  # no number, no query words
            ("K227", lambda d: d["rows"][1]["steps"].__setitem__(3, "Short answer: service cost " + "word " * 40 + "USD 20.")),
            ("K228w", lambda d: d["rows"][1]["steps"].pop(4)),
            ("K229w", lambda d: d["style_anchors"].pop()),
        ]
        for cid, plant in cases:
            d = copy.deepcopy(d0)
            plant(d)
            self.assertFalse(ec.kb(d, led)[cid][0], f"{cid} did not catch the planted error")
        d = copy.deepcopy(d0)                                                  # a site task answers 'not in top 20'
        d["expert"]["retrieval"].update(position="not in top 20", plan="SITE: get listed in two trade directories")
        self.assertTrue(ec.kb(d, led)["K226"][0])

    def test_withheld_and_rule_rows(self):
        import copy
        ec = ExpertChecks()
        d0, led = ec.brief()
        d = copy.deepcopy(d0)
        d["rows"][2]["steps"].append("Evidence: rival says USD 15 — Do not state it.")
        self.assertFalse(ec.kb(d, led)["K223"][0])                             # held back, no entry
        d["expert"]["withheld"] = [{"row": 3, "value": "USD 15", "from": "rival.example", "action": "replace", "fact": "F1"}]
        self.assertTrue(ec.kb(d, led)["K223"][0])
        d["expert"]["withheld"][0].update(action="ask owner", question="no question mark")
        self.assertFalse(ec.kb(d, led)["K223"][0])
        d = copy.deepcopy(d0)
        d["rows"].append({"vector": "Is a Contract Required?", "level": "H2", "zone": "MC", "word_limit": 80,
                          "steps": ["Decisive sentence: no contract is required for a monthly plan."]})
        self.assertFalse(ec.kb(d, led)["K224"][0])                             # no Official / First-hand
        d["rows"][-1]["steps"] += ["Official: Consumer Board, consumer-rules page, read 2026-10-20.",
                                   "First-hand: our records show teams switch plans after the first quarter."]
        self.assertTrue(ec.kb(d, led)["K224"][0], ec.kb(d, led)["K224"][1])

    def test_draft_good_passes(self):
        r = self.dc(self.GOOD, keep=["Acme"])
        bad = {k: m for k, (ok, m, sev) in r.items() if not ok}
        self.assertEqual(bad, {})
        for cid in ("D01", "D02", "D03", "D04", "D05", "D06", "D07", "D08", "D09w", "D10w", "D11"):
            self.assertIn(cid, r)

    def test_draft_planted_errors(self):
        g = self.GOOD
        cases = [
            ("D01", g.replace("USD 90.", "USD 95.")),                                       # a number the brief does not hold
            ("D02", g.replace("Each plan includes setup on the same day.",
                              "The basic plan is USD 20. Most choose USD 20. It stays USD 20.")),
            ("D03", g.replace("The service cost starts at USD 20 a month for the basic plan, and the team plan costs USD 45.",
                              "Many things decide what you pay.")),
            ("D04", g.replace("The basic plan costs USD 20 a month, the team plan USD 45 and the business plan USD 90.",
                              "The table shows the plans.")),
            ("D05", g.replace("- Basic plan: the basic plan suits a team of up to five users that needs email support.",
                              "- Email support is included.")),
            ("D06", g.replace("Each plan includes setup on the same day.",
                              "The price depends on the number of users in the end.")),
            ("D07", g.replace("Each plan includes setup on the same day.",
                              "Plans differ. Plans grow. Plans stop.")),
            ("D08", g.replace("Each plan includes setup on the same day.", "In the next section we look at each plan.")),
            ("D09w", g.replace("according to the Consumer Board rules read on 2026-10-20, ", "")),
            ("D11", g.replace("# Service Cost: Plans, Prices and Setup", "# Plans and Setup")),
        ]
        for cid, text in cases:
            r = self.dc(text, keep=["Acme"])
            self.assertFalse(r[cid][0], f"{cid} did not catch the planted error: {r[cid][1]}")
        import draft_check as D
        self.assertFalse(D.check(D.read_markdown(self.GOOD), None, None, keyword="service cost")["D01"][0])   # no source to lock to

    def test_human_voice_checks(self):
        """U-93, U-228 (2026-11-27): no section ends on a separate bridge sentence that only points at the next heading
        (D18, calibrated on Koray's own articles), no stock AI words (D19), few connector openings (D20w), and the
        announcement list of D08 catches the forms a real draft used."""
        import draft_check as D
        heads = ["Lodges at the High Stops", "Tented Camp Upgrade", "Meals on the Trail", "Helicopter Return", "Booking the Trip"]
        ends = ["tented choice.", "meals plan.", "helicopter plan.", "booking plan.", "end."]
        bridged = "# Trip Guide\n\nThe trip runs for twelve days.\n\n" + "\n\n".join(
            f"## {h}\n\nThe facts of this part come first, with plain words.\n\nShared rooms on the top nights shape the {ends[i]}"
            for i, h in enumerate(heads))
        r = D.check(D.read_markdown(bridged), keyword="trip guide")
        self.assertFalse(r["D18"][0], r["D18"][1])
        factual = bridged.replace("Shared rooms on the top nights shape the ", "Lobuche lodges have 12 rooms, and the ")
        self.assertTrue(D.check(D.read_markdown(factual), keyword="trip guide")["D18"][0])
        caption = bridged.replace("Shared rooms on the top nights shape the ", "This chart shows the ")
        self.assertTrue(D.check(D.read_markdown(caption), keyword="trip guide")["D18"][0])
        self.assertFalse(self.dc(self.GOOD.replace("Each plan includes setup on the same day.",
                                                   "Each plan offers a seamless setup."), keep=["Acme"])["D19"][0])
        con = self.GOOD.replace("The price depends", "Moreover, the price depends").replace("Each plan includes",
                                                                                          "Furthermore, each plan includes")
        con = con.replace("Our own records show", "Additionally, our own records show")
        self.assertFalse(self.dc(con, keep=["Acme"])["D20w"][0])
        for line in ("With a plan chosen, buyers next weigh whether support is worth it.",
                     "The extra speed raises the last question: is the team plan easier?",
                     "This brings us to the contract."):
            self.assertFalse(self.dc(self.GOOD.replace("Each plan includes setup on the same day.", line), keep=["Acme"])["D08"][0], line)

    def test_label_sentence_is_a_valid_list_item(self):
        """U-200: 'Label: full sentence' keeps L84-08; a label with a bare value does not."""
        r = self.dc(self.GOOD.replace("- Basic plan: the basic plan suits a team of up to five users that needs email support.",
                                      "- Basic plan: USD 20."), keep=["Acme"])
        self.assertFalse(r["D05"][0])

    def test_docx_reader(self):
        import zipfile
        import draft_check as D
        d = tempfile.mkdtemp()
        try:
            w = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
            body = ('<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>Service Cost Guide</w:t></w:r></w:p>'
                    '<w:p><w:r><w:t>The service cost starts at USD 20 a month.</w:t></w:r></w:p>'
                    '<w:p><w:pPr><w:numPr><w:ilvl w:val="0"/></w:numPr></w:pPr><w:r><w:t>Basic: suits small teams of five.</w:t></w:r></w:p>'
                    '<w:tbl><w:tr><w:tc><w:p><w:r><w:t>Plan</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>Price</w:t></w:r></w:p></w:tc></w:tr></w:tbl>')
            path = os.path.join(d, "a.docx")
            with zipfile.ZipFile(path, "w") as z:
                z.writestr("word/document.xml", f'<?xml version="1.0"?><w:document {w}><w:body>{body}</w:body></w:document>')
            b = D.read_draft(path)
            self.assertEqual([x["type"] for x in b], ["h", "p", "li", "table"])
            self.assertEqual(b[0]["level"], 1)
            self.assertEqual(b[3]["rows"], [["Plan", "Price"]])
        finally:
            shutil.rmtree(d)

    def test_scorecard_gate(self):
        import draft_check as D
        blocks = D.read_markdown(self.GOOD)
        res = D.check(blocks, self.brief(), None, keep=["Acme"])
        text = " ".join(b.get("text", "") for b in blocks)
        quote = "the team plan adds shared folders and phone support"
        reviews = {cid: {"result": "pass", "evidence": quote} for cid, *_ in D.SCORECARD}
        rows, by = D.score(res, reviews, text)
        self.assertEqual(len(D.SCORECARD), 28)
        self.assertEqual({e for _, e, *_ in D.SCORECARD}, set(D.EXPERTS))
        for e in D.EXPERTS:
            self.assertEqual(sum(1 for x in D.SCORECARD if x[1] == e), 4, e)
        self.assertEqual(D.gate(res, by), [])
        stale = dict(reviews, KR2={"result": "pass", "evidence": "words that are nowhere in the draft at all"})
        rows2, _ = D.score(res, stale, text)
        self.assertTrue([n for c, _e, _r, _p, n in rows2 if c == "KR2"][0].startswith("STALE QUOTE"))  # ISSUE-91: re-point, no fall
        bad = dict(reviews, KR2={"result": "pass", "evidence": "four words only here"})
        rows2, by2 = D.score(res, bad, text)
        self.assertEqual(dict((c, r) for c, _e, r, *_ in rows2)["KR2"], "fail")      # a pass needs a real quote
        self.assertTrue(any("Koray" in p for p in D.gate(res, by2)))                  # 7.5 < 8
        self.assertTrue(any("fell" in p for p in D.gate(res, by, {"scores": {"Koray": 10.0, "Human": 10.0, "Engine": 11}})))
        res2 = dict(res, D01=(False, "x", "error"))
        self.assertIn("fact lock (D01) fails", D.gate(res2, by))
        tpl = D.template()
        self.assertTrue(all(D.SCORECARD[[x[0] for x in D.SCORECARD].index(k)][4] == "review" for k in tpl if k not in D.COLD_READ))

    def test_fix_check_only_flagged_sentences(self):
        """D13 (U-204): the Fix step rewrites what a finding names and nothing else."""
        import draft_check as D
        before = D.read_markdown(self.GOOD)
        flag = "The price depends on the number of users and the support level."
        reviews = {"HU2": {"result": "fail", "evidence": flag, "missing": "a repeated phrase, rewrite it"}}
        q = D.finding_quotes(reviews)
        ok = self.GOOD.replace(flag, "Users and support level set the price.")
        self.assertTrue(D.fix_check(before, D.read_markdown(ok), q)["D13"][0])
        both = ok.replace("Each plan includes setup on the same day.", "Each plan includes setup on the same day. Setup is free.")
        self.assertTrue(D.fix_check(before, D.read_markdown(both), q)["D13"][0])           # a new sentence in the fixed section
        stray = ok.replace("Our own records show", "Our records show")
        r = D.fix_check(before, D.read_markdown(stray), q)["D13"]
        self.assertFalse(r[0])
        self.assertIn("changed without a finding", r[1])
        far = ok.replace("No contract is required:", "Plans renew monthly. No contract is required:")
        self.assertIn("section with no finding", D.fix_check(before, D.read_markdown(far), q)["D13"][1])
        chk = {"D05": {"ok": False, "msg": f"'{flag}': a label needs a full sentence", "severity": "error"}}
        self.assertTrue(D.finding_quotes(chk))                                                 # draft_check --json findings count too

    def test_rule_tiers(self):
        import rule_tiers as RT
        t = RT.tiers()
        rules = RT.load()
        self.assertEqual(set(t), {r["id"] for r in rules})                                      # every rule has one tier
        self.assertEqual(set(t.values()), set(RT.TIERS))
        card = RT.card()
        self.assertTrue(10 <= len(card) <= 20)                                                  # rules few, voice more
        for rid, _ in card:
            self.assertEqual(t[rid], "hard")
            self.assertIn("T", next(r for r in rules if r["id"] == rid)["scope"])
        self.assertEqual(t["L19-04"], "default")
        self.assertEqual(t["U-206"], "soft")
        self.assertEqual(VM.registry_problems(os.path.join(S, "koray_rules.txt")), [])          # tiers change no rule

    def test_draft_check_cli(self):
        d = tempfile.mkdtemp()
        try:
            md, bj = os.path.join(d, "draft.md"), os.path.join(d, "brief.json")
            open(md, "w", encoding="utf-8").write(self.GOOD)
            json.dump(self.brief(), open(bj, "w", encoding="utf-8"))
            r = subprocess.run([sys.executable, os.path.join(S, "draft_check.py"), "check", md, "--brief", bj, "--keep", "Acme"],
                               capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = subprocess.run([sys.executable, os.path.join(S, "draft_check.py"), "check", os.path.join(d, "none.md")],
                               capture_output=True, text=True, encoding="utf-8")
            self.assertIn("file not found", r.stderr)
            r = subprocess.run([sys.executable, os.path.join(S, "draft_check.py")], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(r.returncode, 2)
        finally:
            shutil.rmtree(d)


class DevToolsCheck(unittest.TestCase):
    """U-215 (2026-11-08): brief step 3.0f — the ranking pages and ours checked in Chrome DevTools, the SERP evidence and the
    signal table (devtools_signals.py), K238. Nothing here opens a browser: the extractor's JSON is built by hand."""

    def setUp(self):
        import devtools_signals as DS
        import process_checks as PC
        self.DS, self.PC = DS, PC
        self.d = tempfile.mkdtemp()
        self.dv = os.path.join(self.d, "research-data", "devtools")
        for sub in ("html", "text"):
            os.makedirs(os.path.join(self.d, "research-data", sub))
        self.urls = {"a": "https://alpha.com/ebc/", "b": "https://beta.com/ebc-trek/", "c": "https://gamma.com/ebc/",
                     "d": "https://delta.com/ebc/", "x": "https://extra.com/ebc/", "o": "https://ours.com/ebc/"}
        organic = [{"position": n, "link": self.urls[k], "title": t, "snippet": sn, "snippet_highlighted_words": bw}
                   for n, (k, t, sn, bw) in enumerate([
                       ("a", "EBC Trek Cost 2026 | Alpha", "The trek costs 1,400 USD for 12 days with guide and permits included.", ["EBC Trek", "cost"]),
                       ("b", "Everest Base Camp Trek Price", "Price starts at 1,500 USD per person including flights to Lukla.", ["Price"]),
                       ("c", "EBC Trek Cost 2026 | Gamma", "Gamma lists the full cost.", []),
                       ("d", "EBC Trek Cost 2026 | Delta", "Delta lists the full cost.", []),
                       ("x", "EBC Trek Cost 2026 | Extra", "Extra lists the full cost.", [])], 1)]
        self.serp = os.path.join(self.d, "ebc-trek-cost-desktop-2026-11-08-fetch.json")
        json.dump({"query": "ebc trek cost", "raw": {"serp": {"organic_results": organic,
                   "answer_box": {"link": self.urls["a"], "snippet": "1,400 USD for 12 days"}}}}, open(self.serp, "w", encoding="utf-8"))
        open(os.path.join(self.d, "research-data", "html", "alpha.html"), "w", encoding="utf-8").write(
            "<h1>EBC Trek Cost</h1><h2>What the price includes</h2>")
        open(os.path.join(self.d, "research-data", "text", "alpha.txt"), "w", encoding="utf-8").write(
            "TITLE: EBC Trek Cost 2026\n[H1] EBC Trek Cost\n[H2] What the price includes\nThe trek costs 1,400 USD for 12 days with guide and permits included.\n")

    def tearDown(self):
        shutil.rmtree(self.d)

    def _extract(self, url, mobile, faq=True, words=1800, reviews=True):
        return {"extract_version": self.DS.extract_version(), "url": url,
                "viewport": {"width": 412 if mobile else 1366, "height": 915 if mobile else 768, "mobile": mobile},
                "title": "EBC Trek Cost 2026 | Alpha" if "alpha" in url else "Some other title for the page",
                "robots": "index, follow", "canonical": url, "dates": {"modified": "2026-10-01"}, "author": "on page",
                "schema_types": ["Article"] + (["FAQPage"] if faq else []),
                "headings": [{"tag": "h1", "text": "EBC Trek Cost"}, {"tag": "h2", "text": "What the price includes"},
                             {"tag": "h2", "text": "Reviews loaded by script"}],
                "words": words, "links": {"internal": 40, "external": 3}, "images": {"count": 10, "no_alt": 1},
                "above_fold": {"h1": True, "price": True, "reviews": reviews, "cta": True, "facts": 3},
                "speed_lab": {"lcp_ms": 2100, "cls": 0.02, "ttfb_ms": 300}, "network": {"status": 200, "redirects": 0, "failed": []}}

    def _save(self, key, **kw):
        for view in ("desktop", "mobile"):
            f = os.path.join(self.d, f"{key}-{view}.json")
            json.dump(self._extract(self.urls[key], view == "mobile", **kw), open(f, "w", encoding="utf-8"))
            self.assertIsNone(self.DS.save(self.dv, self.urls[key], view, f))

    def _table(self, ours=True):
        import io
        import contextlib
        with contextlib.redirect_stdout(io.StringIO()):
            return self.DS.table(self.dv, "ebc trek cost", self.serp, os.path.join(self.d, "research-data", "html"),
                                 os.path.join(self.d, "research-data", "text"), self.urls["o"] if ours else None,
                                 None if ours else "a NEW page, no close page of ours yet")

    def _brief(self):
        return {"page": {"main_keyword": "ebc trek cost"}, "devtools": {"file": "research-data/devtools/signals.json"},
                "competitor_read": [{"url": self.urls[k], "read": "full"} for k in "abcd"],
                "centerpiece": {"competitors": [{"url": self.urls[k]} for k in "abcdx"]}}

    def test_save_refuses_a_changed_or_wrong_result(self):
        f = os.path.join(self.d, "r.json")
        bad = self._extract(self.urls["a"], False)
        bad["extract_version"] = "my-own"
        json.dump(bad, open(f, "w", encoding="utf-8"))
        self.assertIn("extract_version", self.DS.save(self.dv, self.urls["a"], "desktop", f))
        json.dump(self._extract(self.urls["a"], True), open(f, "w", encoding="utf-8"))
        self.assertIn("does not match", self.DS.save(self.dv, self.urls["a"], "desktop", f))  # a mobile result saved as desktop
        json.dump(self._extract("https://other.com/", False), open(f, "w", encoding="utf-8"))
        self.assertIn("not https://alpha.com", self.DS.save(self.dv, self.urls["a"], "desktop", f))
        self.assertIn("reason", self.DS.block(self.dv, self.urls["a"], "no"))

    def test_table_reads_the_serp_and_marks_patterns(self):
        for k in "ab":
            self._save(k)
        for k in "cd":
            self._save(k, faq=False, reviews=False)
        self._save("o", faq=False, words=600, reviews=False)
        self.assertIsNone(self._table())
        got = json.load(open(os.path.join(self.dv, "signals.json"), encoding="utf-8"))
        pages = {p["key"]: p for p in got["pages"]}
        a = pages["alpha.com/ebc"]["signals"]
        self.assertFalse(a["title_rewritten"])
        self.assertEqual(a["bold_words"], ["EBC Trek", "cost"])
        self.assertEqual(a["snippet_from_heading"], "what the price includes")
        self.assertEqual(a["featured_snippet"], "1,400 USD for 12 days")
        self.assertEqual(a["js_only_headings"], ["Reviews loaded by script"])  # not in the raw HTML
        self.assertTrue(pages["beta.com/ebc-trek"]["signals"]["title_rewritten"])
        self.assertEqual(pages["ours.com/ebc"]["role"], "ours")
        sig = {r["signal"]: r for r in got["signals"]}
        self.assertTrue(sig["has_faq_schema"]["pattern"].startswith("upper"))  # only positions 1-2 have it
        self.assertEqual(sig["has_faq_schema"]["our_status"], "behind")
        self.assertTrue(sig["keyword_in_h1"]["pattern"].startswith("baseline"))
        self.assertEqual(sig["words"]["our_status"], "behind")
        self.assertIn("patterns only", got["note"])
        self.assertTrue(os.path.exists(os.path.join(self.dv, "signals.md")))

    def test_K238(self):
        led = {"steps_done": [{"id": "3.0f", "done": True}]}
        ok, msg = self.PC.devtools_problems({"page": {"main_keyword": "ebc trek cost"}}, led, self.d)
        self.assertFalse(ok)
        self.assertIn("devtools.file missing", msg)
        skipped = {"steps_done": [{"id": "3.0f", "done": False, "note": "chrome-devtools MCP not connected on this machine"}]}
        self.assertTrue(self.PC.devtools_problems({}, skipped, self.d)[0])
        for k in "abc":
            self._save(k)
        self._save("o")
        self._table()
        ok, msg = self.PC.devtools_problems(self._brief(), led, self.d)
        self.assertFalse(ok)
        self.assertIn("delta.com/ebc (read in full at step 3.0) has no DevTools check", msg)
        self.DS.block(self.dv, self.urls["d"], "captcha on every load in DevTools")
        self._save("x")
        self._table()
        ok, msg = self.PC.devtools_problems(self._brief(), led, self.d)
        self.assertTrue(ok, msg)
        self.assertIn("6 pages", msg)
        b = self._brief()
        b["centerpiece"]["competitors"] = b["centerpiece"]["competitors"][:4]
        self.assertIn("not in centerpiece.competitors", self.PC.devtools_problems(b, led, self.d)[1])
        rec = os.path.join(self.dv, "alpha-com-ebc.json")
        r = json.load(open(rec, encoding="utf-8"))
        del r["mobile"]
        json.dump(r, open(rec, "w", encoding="utf-8"))
        self._table()
        self.assertIn("desktop and mobile", self.PC.devtools_problems(self._brief(), led, self.d)[1])
        b = self._brief()
        b["page"]["main_keyword"] = "ebc trek price"
        self.assertIn("main keyword", self.PC.devtools_problems(b, led, self.d)[1])

    def test_prep_fence_and_temp_files(self):
        import io
        import contextlib
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertIsNone(self.DS.prep(self.dv))
        self.assertEqual(open(os.path.join(self.dv, "devtools_extract.js"), "rb").read(), open(self.DS.EXTRACT_JS, "rb").read())
        f = os.path.join(self.dv, "tmp-desktop.json")  # an inline evaluate_script answer, saved as it came
        fence = "`" * 3
        open(f, "w", encoding="utf-8").write(f"Script ran on page and returned:\n{fence}json\n"
                                             + json.dumps(self._extract(self.urls["a"], False)) + f"\n{fence}\n")
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertIsNone(self.DS.save(self.dv, self.urls["a"], "desktop", f))
        self.assertEqual(self.DS.file_name("https://en.wikipedia.org/wiki/Everest_base_camps"), "en-wikipedia-org-wiki-everest-base-camps")
        self._save("o")
        self.assertIsNone(self._table())
        got = json.load(open(os.path.join(self.dv, "signals.json"), encoding="utf-8"))
        self.assertEqual(sorted(p["key"] for p in got["pages"]), ["alpha.com/ebc", "ours.com/ebc"])  # tmp-*.json is no page

    def test_why_rank_accepts_devtools_source(self):
        self.assertIn("if s == \"devtools\"", open(os.path.join(S, "validate_brief.py"), encoding="utf-8").read())

    def test_step_is_in_phase_B3_and_locked(self):
        import workflow as W
        self.assertEqual(dict((p, s) for p, _t, s in W.PHASES["brief"])["B6"], ["3.0f"])  # step 10 of the user's order
        self.assertIn("K238", W.PHASE_CHECKS["B6"])
        self.assertIn("3.0f", L.REQUIRED_STEPS["brief"])
        self.assertTrue(W.find("brief", "3.0f"))
        self.assertIn("K238", VB.IMPLEMENTED_K)
        lock = json.load(open(os.path.join(S, "koray_rules.lock")))
        self.assertIn("U-215", json.dumps(lock))
        self.assertIn("3.0f", json.dumps(lock))


class Plugin14Checks(unittest.TestCase):
    """2026-11-09 (U-216 to U-227): visual semantics, live links and facts, claim method, section value, YMYL, monitor,
    unknowns, page-type fit, mock-up, and the audit's DevTools step (G12). Nothing here touches the network."""

    def setUp(self):
        import process_checks as P
        self.P = P
        self.d = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.d)

    def test_visual_read_and_screenshots(self):
        json.dump({"pages": [{"key": "a", "url": "https://a.com/", "signals": {"visual_read": True}},
                             {"key": "b", "url": "https://b.com/", "signals": {}}]},
                  open(os.path.join(self.d, "s.json"), "w", encoding="utf-8"))
        data = {"devtools": {"file": "s.json", "visual_review": {"a": "first screen: H1, hero, price; no overlay"}}}
        ok, msg = self.P.visual_problems(data, {}, self.d)
        self.assertFalse(ok); self.assertIn("b.com", msg)
        ok, msg = self.P.screenshot_problems(data, {}, self.d)
        self.assertFalse(ok); self.assertIn("b:", msg)

    def test_link_and_facts_files(self):
        json.dump({"made_by": "link_check.py", "links": [{"url": "https://a.com/x", "flags": ["status 404"]}]},
                  open(os.path.join(self.d, "l.json"), "w", encoding="utf-8"))
        data = {"rows": [{"connection": 'Anchor: "x" → https://a.com/x'}], "link_check": {"file": "l.json"}}
        self.assertFalse(self.P.link_check_problems(data, self.d)[0])
        data["link_check"]["resolved"] = {"https://a.com/x": "page moved; link changed to /y in the brief"}
        self.assertTrue(self.P.link_check_problems(data, self.d)[0])
        self.assertFalse(self.P.facts_live_problems({}, self.d)[0])

    def test_claim_method(self):
        f = {"entity": "Brand", "attribute": "success rate", "value": "97%", "first_party": True}
        self.assertFalse(self.P.claim_method_problems({"facts": [f]})[0])
        f.update(denominator="212 guests", period="2023-2025", definition="reached the goal on the planned day")
        self.assertTrue(self.P.claim_method_problems({"facts": [f]})[0])

    def test_section_value_and_unknowns_and_page_type(self):
        sv = [{"competitor": "https://c.com/", "section": f"Section {i}", "observed": "a table of 5 rows", "question": "what does it cost",
               "assessment": "answers cost first", "confidence": "medium, one page", "label": "observed", "action": "add a table"}
              for i in range(3)]
        data = {"competitor_read": [{"url": "https://c.com/", "read": "full"}], "section_value": sv}
        self.assertTrue(self.P.section_value_problems(data)[0])
        sv[0]["label"] = "certain"
        self.assertFalse(self.P.section_value_problems(data)[0])
        u = [{"what": "Google's internal section scores", "why": "not published by Google", "route": "no tool can read them",
              "action": "use observed patterns only"}] * 5
        self.assertTrue(self.P.unknowns_problems({"unknowns": u})[0])
        self.assertFalse(self.P.unknowns_problems({"unknowns": u[:2]})[0])
        pt = [{"query_type": "commercial", "example": "x price", "page_type": "product", "home": "this page"}] * 3
        self.assertTrue(self.P.page_type_problems({"page_type_fit": pt})[0])

    def test_ymyl_monitor_mockup(self):
        rows = [{"steps": ["Say what to do in an emergency evacuation."]}]
        self.assertTrue(self.P.ymyl_problems({"rows": rows})[0])
        self.assertFalse(self.P.ymyl_problems({"page": {"ymyl": True}, "rows": rows})[0])
        rv = [{"row": "1", "statement": "x", "source": "the operator's rescue policy", "reviewer": "owner", "decision": "kept as written"}]
        self.assertTrue(self.P.ymyl_problems({"page": {"ymyl": True}, "rows": rows, "ymyl_review": rv})[0])
        self.assertFalse(self.P.monitor_problems({})[0])
        self.assertFalse(self.P.mockup_problems({}, self.d)[0])
        self.assertTrue(self.P.mockup_problems({"mockup": {"not_made": "the user builds the layout in their CMS"}}, self.d)[0])

    def test_facts_live_units_and_entity(self):
        """1.4.1: a reading counts only for the fact's entity and the same unit (185 noisy 'differs' on a real run)."""
        import facts_live as F
        self.assertEqual(F.units("USD 3,750 for 2 people; 15 days; 25 kg")["usd"], {"3750"})
        self.assertIn("d", F.units("15 days"))
        self.assertNotIn("usd", F.units("15 days"))
        self.assertTrue(F.entity_ok("Premium Widget Plan", "widget plans and prices", "the premium tier costs"))
        self.assertFalse(F.entity_ok("Premium Widget Plan", "widget plans and prices", "the basic tier costs"))

    def test_rules_and_checks_registered(self):
        import validate_brief as VB
        for k in ("K239", "K240", "K241", "K242", "K243", "K244", "K245", "K246", "K247", "K248", "K249w"):
            self.assertIn(k, VB.IMPLEMENTED_K)
        lock = json.load(open(os.path.join(S, "koray_rules.lock"), encoding="utf-8-sig"))
        for r in range(216, 228):
            self.assertIn(f"U-{r}", lock["rules"])


if __name__ == "__main__":
    import io
    buf = io.StringIO()
    res = unittest.TextTestRunner(stream=buf, verbosity=2).run(unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__]))
    out = buf.getvalue()
    lock = json.load(open(os.path.join(S, "koray_rules.lock")))
    head = (f"Koray skill regression tests\npython {sys.version.split()[0]}\nlecture rule baseline: {lock['lecture_lines']} lines, sha256 {lock['lecture_sha256'][:16]}\n"
            f"command: python tests/test_koray.py\n\n")
    open(os.path.join(HERE, "RESULTS.txt"), "w", encoding="utf-8").write(head + out)
    print(head + out)
    sys.exit(0 if res.wasSuccessful() else 1)


class UserTwelveStepOrder(unittest.TestCase):
    """2026-11-13: the user's twelve-step brief order ("isko change mat karna") and "ek bhi data na chhoote"."""

    def setUp(self):
        sys.path.insert(0, os.path.join(S, "research"))
        import research_tools as RT
        import workflow as W
        self.RT, self.W = RT, W
        self.d = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.d)

    def test_phase_order_is_the_users(self):
        order = [(p, s) for p, _t, s in self.W.PHASES["brief"]]
        self.assertEqual([p for p, _ in order], [f"B{i}" for i in range(1, 10)])
        got = dict(order)
        self.assertEqual(got["B2"], ["3.0e", "3.2"])             # 1. SerpApi USA, SERP Analysis
        self.assertEqual(got["B3"], ["3.8"])                     # 2. AI Overview citations first
        self.assertEqual(got["B4"], ["3.0", "3.4", "3.5"])       # 3-6. competitor read by agents
        self.assertEqual(got["B5"], ["3.6", "3.3", "3.0a"])      # 7-9. keyword-based research
        self.assertEqual(got["B6"], ["3.0f"])                    # 10. visual semantics
        self.assertEqual(got["B7"], ["3.7", "3.1", "3.0b"])      # 11-12. segregator, centerpiece last

    def test_blocks_number_every_line_of_the_main_content(self):
        src = os.path.join(self.d, "p.txt")
        open(src, "w", encoding="utf-8").write("TITLE: t\n[H1] Head\nA paragraph of five words.\n- item one\n| a | b |\n")
        out = os.path.join(self.d, "b.json")
        with contextlib.redirect_stdout(io.StringIO()):
            self.RT.cmd_blocks(src, out)
        b = json.load(open(out, encoding="utf-8"))
        self.assertEqual([x["type"] for x in b["blocks"]], ["heading", "paragraph", "list item", "table row"])
        self.assertEqual([x["id"] for x in b["blocks"]], ["B001", "B002", "B003", "B004"])

    def test_kdmerge_keeps_every_row(self):
        a, k, out = (os.path.join(self.d, n) for n in ("a.md", "k.md", "m.md"))
        open(a, "w", encoding="utf-8").write("| # | Term | Definition |\n|---|---|---|\n| 1 | TBI | injury |\n| 2 | Damages | money |\n")
        open(k, "w", encoding="utf-8").write("| Term | Definition |\n|---|---|\n| tbi | brain harm |\n| Statute | time limit |\n")
        with contextlib.redirect_stdout(io.StringIO()):
            self.RT.cmd_kdmerge(out, [f"rival.com={a}", f"keyword={k}"])
        text = open(out, encoding="utf-8").read()
        self.assertIn("Input rows: 4. Unique terms: 3.", text)
        self.assertIn("rival.com, keyword", text)
        self.assertIn("injury / brain harm (keyword)", text)  # a repeat keeps every different value

    def test_b4_needs_every_competitors_files(self):
        led = {"mode": "brief", "competitors": ["a.com", "b.com"], "steps_done":
               [{"id": i, "done": True} for i in ("0", "1", "2", "3.0e", "3.2", "3.8", "3.0", "3.4", "3.5")] +
               [{"id": f"phase:{p}", "done": True, "closed_by": "workflow.py", "closed": f"2026-11-13T10:0{n}:00"}
                for n, p in enumerate(("B1", "B2", "B3"))],
               "sources": [{"name": "Context & Perspective: Headings — a.com"}]}
        p, _ = self.W.close_problems("brief", led, "B4", {})
        text = "\n".join(p)
        self.assertIn("Context & Perspective: Headings: nothing for competitor b.com", text)
        self.assertIn("Competitor Read: Must cover not in the ledger", text)

    def test_k244_needs_visual_semantics_per_page(self):
        import process_checks as PC
        f = os.path.join(self.d, "signals.json")
        json.dump({"pages": [{"key": "c1"}]}, open(f, "w"))
        data = {"devtools": {"file": "signals.json", "visual_review": {"c1": "first screen: H1, price box, a CTA button"}}}
        ok, msg = PC.screenshot_problems(data, {}, self.d)
        self.assertFalse(ok)
        self.assertIn("visual_semantics missing centerpiece", msg)
        data["devtools"]["visual_semantics"] = {"c1": {k: "seen on the mobile screenshot" for k in PC.VISUAL_FIELDS}}
        self.assertTrue(PC.screenshot_problems(data, {}, self.d)[0])

    def test_cp_plugin_table_reaches_every_component(self):
        sys.path.insert(0, os.path.join(S, "research"))
        import koray_handoff as KH
        from md_to_xlsx import parse
        md = ("| Heading | Contexts & Contextual Layers | User Intents Satisfied | Information Aspects, Perspectives & Angles | "
              "Additional Ideas for Context & Perspective Enrichment |\n|---|---|---|---|---|\n"
              "| H2: Breach | • fact one<br>• fact two | • Informational: met | • definition angle | • examples<br>• evidence |\n")
        sh = KH.context_perspective(parse(md))
        self.assertEqual([len(sh[k]) for k in ("Headings", "Contexts", "Intents covered", "Angles", "Additions")], [1, 2, 1, 1, 2])
        self.assertEqual(sh["Headings"][0]["Level"], "H2")

    def test_plugin_columns_are_checked(self):
        sys.path.insert(0, os.path.join(S, "research"))
        import koray_handoff as KH
        from md_to_xlsx import parse
        short = "| Entity | Attribute | Semantic Triple |\n|---|---|---|\n| A | b | (A → has → b) |\n"
        self.assertIn("Design Recommendation", KH.plugin_column_problems(parse(short), "Entity & Attributes"))
        full = ("| Entity | Attribute | Attribute Type | Class (Root/Rare/Unique) | Value | Semantic Triple (S-P-O) | Context | "
                "Search Intent | Content Recommendation | Design Recommendation |\n|---|---|---|---|---|---|---|---|---|---|\n"
                "| A | b | Definitional | Root | x | (A → has → b) | c | Informational | d | e |\n")
        self.assertEqual(KH.plugin_column_problems(parse(full), "Entity & Attributes"), [])
        kd = ("| # | Term | Definition | Importance (1–10) | Adjacent Contexts | Key Named Entities | Essential Predicates |\n"
              "|---|---|---|---|---|---|---|\n| 1 | TBI | injury | 10 | law | CDC | causes |\n")
        self.assertEqual(KH.plugin_column_problems(parse(kd), "KD Terms"), [])

    def test_page_zone_marks_the_intro_under_the_h1(self):
        import aio_audit as A
        import citation_audit as C
        b = [{"type": "paragraph"}, {"type": "h1"}, {"type": "paragraph"}, {"type": "h2"}, {"type": "list item"}]
        self.assertEqual([A.zone_of(b, i) for i in (0, 2, 4)], ["before H1", "intro (under H1)", "body"])
        self.assertIn("page_zone", C.FIELDS)
        self.assertEqual(self.W.PHASE_SOURCES["B3"], (("AIO Decision", False), ("LLM Decision", False)))


class FinalDecision(unittest.TestCase):
    """2026-11-13: the Final Decision for Content Brief folder: a small file per plugin, written when its phase closes."""

    def setUp(self):
        import final_decision as FD
        self.FD = FD
        self.d = tempfile.mkdtemp()
        self.p = os.path.join(self.d, "l.json")
        it = lambda name, pl="", why="", **m: {"item": name, "meta": m, "raw": {}, "placed_in": pl, "reason": why}  # noqa: E731
        json.dump({"mode": "brief", "topic": "Widget Repair", "sources": [
            {"name": "Entity & Attributes: Attributes — a.com", "items": [it("Cost", "3", Words="costs USD 80"), it("Warranty", "Drop", "owned by the warranty page")]},
            {"name": "Entity & Attributes: Attributes — topic", "items": [it("cost", "3", Words="varies"), it("Repair time")]},
            {"name": "KD Terms: Terms", "items": [it("torque", "PAGE")]}]}, open(self.p, "w"))

    def tearDown(self):
        shutil.rmtree(self.d)

    def test_merge_counts_removed_and_freshness(self):
        with contextlib.redirect_stdout(io.StringIO()):
            folder, written = self.FD.build(self.p)
        self.assertEqual(written, ["05 - Entity and Attributes", "09 - KD Terms"])
        text = open(os.path.join(folder, "05 - Entity and Attributes.md"), encoding="utf-8").read()
        self.assertIn("4 rows received, 3 unique, 1 repeats written once, 2 in this file, 1 dropped, 0 for other pages", text)
        self.assertIn("a.com, topic", text)                    # a repeat is written once with both places
        self.assertIn("costs USD 80 / varies (topic)", text)   # and keeps every different value
        self.assertNotIn("Warranty", text)
        self.assertIn("owned by the warranty page", open(os.path.join(folder, "_Removed", "05 - Entity and Attributes.md"), encoding="utf-8").read())
        self.assertEqual(self.FD.problems(self.p), [])
        self.assertIn("no brief row yet", " ".join(self.FD.problems(self.p, final=True)))  # 'Repair time' is still open
        led = json.load(open(self.p)); led["sources"][2]["items"].append({"item": "gasket", "placed_in": "4"})
        json.dump(led, open(self.p, "w"))
        self.assertIn("older than the ledger", " ".join(self.FD.problems(self.p)))


class SetupFile(unittest.TestCase):
    """2026-11-15: phase B1's answers are saved in `00 - Setup and Inputs` after three checks and the user's yes."""

    def setUp(self):
        import setup_file as SF
        self.SF = SF
        self.d = tempfile.mkdtemp()
        self.p = os.path.join(self.d, "l.json")
        src = {"name": "Keyword list", "kind": "query", "file": "kw.csv", "rows_in_file": 3, "duplicates_removed": 1,
               "blank_item_rows": 0, "empty_rows": 0, "received": 2, "items": [{"item": "a"}, {"item": "b"}]}
        inputs = {k: {"status": "answered", "value": "x", "note": "test data, not a file" if k in SF.FILE_KEYS else "", "source": ""}
                  for k in SF.KEYS}
        inputs["keyword_file"]["source"] = "Keyword list"
        inputs["llm_answers"] = {"status": "missing", "value": "", "note": "LLM citation patterns unknown", "source": ""}
        json.dump({"mode": "brief", "topic": "T", "sources": [src], "b1_inputs": inputs,
                   "missing_inputs": [{"input": "LLM Decision", "effect": "no LLM patterns"}]}, open(self.p, "w"))

    def tearDown(self):
        shutil.rmtree(self.d)

    def quiet(self, f, *a):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            r = f(*a)
        return r, out.getvalue()

    def edit(self, fn):
        led = json.load(open(self.p)); fn(led); json.dump(led, open(self.p, "w"))

    def test_saved_only_when_every_input_is_accounted_for(self):
        self.edit(lambda l: l["b1_inputs"].pop("main_keyword"))
        r, out = self.quiet(self.SF.build, self.p)
        self.assertEqual(r, 1)
        self.assertIn("Main keyword: no answer", out)
        self.assertFalse(os.path.exists(os.path.join(self.d, "Final Decision for Content Brief - T", "00 - Setup and Inputs.md")))
        self.edit(lambda l: l["b1_inputs"].update(main_keyword={"status": "missing", "value": "", "note": "x", "source": ""}))
        self.assertIn("what it limits is not written", self.quiet(self.SF.build, self.p)[1])

    def test_data_rows_must_add_up(self):
        self.edit(lambda l: l["sources"][0].update(rows_in_file=5))
        r, out = self.quiet(self.SF.build, self.p)
        self.assertEqual(r, 1)
        self.assertIn("some rows are not accounted for", out)
        self.edit(lambda l: l["b1_inputs"]["keyword_file"].update(source="No such source"))
        self.assertIn("is not in the ledger as source", self.quiet(self.SF.build, self.p)[1])

    def test_brief_json_must_agree(self):
        b = os.path.join(self.d, "brief.json")
        json.dump({"page": {"page_type": "article"}}, open(b, "w"))
        self.edit(lambda l: l["b1_inputs"]["page_type"].update(value="package page"))
        self.assertIn("brief.json page.page_type is 'article'", self.quiet(self.SF.build, self.p, b)[1])

    def test_read_back_confirm_and_new_version_on_change(self):
        r, out = self.quiet(self.SF.build, self.p)
        self.assertEqual(r, 0, out)
        self.assertIn("24 inputs read back and matched", out)
        text = open(os.path.join(self.d, "Final Decision for Content Brief - T", "00 - Setup and Inputs.md"), encoding="utf-8").read()
        self.assertIn("3 in the file, 2 unique", text)
        self.assertIn("| LLM Decision | no LLM patterns |", text)
        self.assertIn("not confirmed by the user", self.SF.problems(self.p)[0])
        self.quiet(self.SF.confirm, self.p, "haan")
        self.assertEqual(self.SF.problems(self.p), [])
        self.edit(lambda l: l["b1_inputs"]["page_type"].update(value="package page"))
        self.assertIn("older than the ledger", self.SF.problems(self.p)[0])      # a change voids the saved file
        self.quiet(self.SF.build, self.p)
        led = json.load(open(self.p))
        self.assertEqual((led["b1_file"]["version"], led["b1_file"]["changed"], led["b1_file"]["confirmed_by_user"]), (2, ["I-14"], False))


class AutosuggestTemplates(unittest.TestCase):
    """2026-11-15 (the user's rule): Autosuggest for the keyword + a preposition at its end; the keyword is never changed."""

    def test_keyword_is_never_changed_in_the_query(self):
        import serp_fetch as SF
        for p in ("for", "in", "with", "without", "near", "vs", "to", "after", "on", "at"):
            self.assertIn(p, SF.PREPOSITIONS)
        qs = SF.template_queries("brain injury law")
        self.assertEqual(len(qs), 10)
        for prep, q in qs:
            self.assertEqual(q, f"brain injury law {prep}")       # the keyword word for word, then the preposition

    def test_every_suggestion_kept_with_its_templates(self):
        import serp_fetch as SF
        got = [("for", "k for", ["brain injury law for veterans", "brain injury lawyer for veterans"]),
               ("on", "k on", ["brain injury law on appeal", "Brain Injury Law for veterans"])]
        rows = SF.template_rows("brain injury law", got)
        self.assertEqual(len(rows), 3)                             # a repeat is written once …
        self.assertEqual(rows[0]["templates"], ["keyword + for", "keyword + on"])   # … with both templates
        self.assertEqual([r["keyword_kept"] for r in rows], ["yes", "no", "yes"])   # a changed keyword is marked, not lost
