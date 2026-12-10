#!/usr/bin/env python3
"""PageSpeed Insights for one public URL, mobile and desktop checked separately (U-123, U-125): the lab scores, the Core
Web Vitals, the audits that would save the most time, and the field data of real Chrome users (CrUX) when Google has
enough of it. A site audit tool, not a brief input: content decides the brief, speed is a tie-breaker (map Step 9).

The lab score moves between runs (the same page gave 75 then 64 on mobile), so --runs 3 reports the median run.
The key is read from PAGESPEED_KEY on every run and never printed or written to a file.

Run:  python pagespeed.py <url> [--runs 3] [--out pagespeed]
"""
import datetime
import json
import os
import re
import statistics
import sys
import urllib.error
import urllib.parse
import urllib.request

API = "https://www.googleapis.com/pagespeedonline/v5/runPagespeed"
LAB = [("largest-contentful-paint", "LCP"), ("cumulative-layout-shift", "CLS"), ("total-blocking-time", "TBT"),
       ("first-contentful-paint", "FCP"), ("speed-index", "Speed Index")]
FIELD = [("LARGEST_CONTENTFUL_PAINT_MS", "LCP ms"), ("INTERACTION_TO_NEXT_PAINT", "INP ms"),
         ("CUMULATIVE_LAYOUT_SHIFT_SCORE", "CLS x100"), ("EXPERIMENTAL_TIME_TO_FIRST_BYTE", "TTFB ms")]


def run(url, strategy, key):
    q = urllib.parse.urlencode([("url", url), ("strategy", strategy), ("category", "performance"),
                                ("category", "seo"), ("category", "accessibility"), ("key", key)])
    try:
        with urllib.request.urlopen(API + "?" + q, timeout=180) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        try:
            msg = json.load(e).get("error", {}).get("message", "")
        except ValueError:
            msg = ""
        raise SystemExit(f"PageSpeed API HTTP {e.code}: {msg}")
    except urllib.error.URLError as e:
        raise SystemExit(f"PageSpeed API not reachable ({e.reason})")


def summary(d):
    lh = d.get("lighthouseResult", {})
    cats = {k: round((v.get("score") or 0) * 100) for k, v in lh.get("categories", {}).items()}
    aud = lh.get("audits", {})
    lab = {name: aud[k].get("displayValue", "").replace("\xa0", " ") for k, name in LAB if k in aud}
    fix = []
    for k, a in aud.items():
        sav = {m: v for m, v in (a.get("metricSavings") or {}).items() if v}
        if sav and a.get("score") is not None and a["score"] < 0.9:
            parts = [f"{m} {round(v, 3)}" if m == "CLS" else f"{m} {int(v)} ms" for m, v in sav.items()]
            fix.append((max(v * (1000 if m == "CLS" else 1) for m, v in sav.items()), f"{a.get('title', k)} - saves {', '.join(parts)}"))
    exp = d.get("loadingExperience", {})
    field = {name: f"{m['percentile']} ({m.get('category', '').lower()})"
             for k, name in FIELD for m in [exp.get("metrics", {}).get(k)] if m}
    scope = "whole site (this URL has too little traffic)" if exp.get("origin_fallback") else ("this URL" if field else "")
    return {"scores": cats, "lab": lab, "fix": [t for _, t in sorted(fix, reverse=True)[:6]], "field": field,
            "field_overall": exp.get("overall_category", "no field data"), "field_scope": scope}


def median_run(runs):
    """The run whose performance score is the median (lab values belong together, so one whole run is kept)."""
    perf = [r["scores"].get("performance", 0) for r in runs]
    m = statistics.median_low(perf)
    keep = dict(runs[perf.index(m)])
    keep["performance_runs"] = perf
    return keep


def main(argv):
    args = argv[1:]
    opt = {"--runs": "1", "--out": "pagespeed"}
    for k in list(opt):
        if k in args:
            i = args.index(k)
            if i + 1 >= len(args):
                print(__doc__); return 2
            opt[k] = args[i + 1]; del args[i:i + 2]
    key = os.environ.get("PAGESPEED_KEY", "").strip()
    if len(args) != 1 or not opt["--runs"].isdigit() or not 1 <= int(opt["--runs"]) <= 5:
        print(__doc__); return 2
    if not key:
        raise SystemExit("PAGESPEED_KEY is not set: setx PAGESPEED_KEY \"<key>\" in your own PowerShell window, then open a new one")
    url = args[0]
    res = {"url": url, "checked": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"), "runs": int(opt["--runs"])}
    for st in ("mobile", "desktop"):
        r = median_run([summary(run(url, st, key)) for _ in range(int(opt["--runs"]))])
        res[st] = r
        print(f"{st:8} scores {r['scores']}" + (f"  (performance runs {r['performance_runs']}, median kept)" if res["runs"] > 1 else ""))
        print(f"{'':8} lab    {r['lab']}")
        for t in r["fix"]:
            print(f"{'':8} fix    {t}")
        print(f"{'':8} field  {r['field_overall']} {('- ' + r['field_scope']) if r['field_scope'] else ''} {r['field']}")
    os.makedirs(opt["--out"], exist_ok=True)
    slug = re.sub(r"[^a-z0-9]+", "-", re.sub(r"^https?://", "", url.lower())).strip("-")[:80]
    path = os.path.join(os.path.abspath(opt["--out"]), f"{slug}-{datetime.date.today().isoformat()}.json")
    json.dump(res, open(path, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print("wrote", path)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
