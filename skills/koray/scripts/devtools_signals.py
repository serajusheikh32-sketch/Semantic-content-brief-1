#!/usr/bin/env python3
"""DevTools check of the ranking pages (brief step 3.0f, U-215, K238) — the user's request of 2026-11-08: "devtool check karna
hai kyu ki hamein dekhna hai google ne kyu rank kiya".

The main conversation opens each page in Chrome DevTools MCP and runs devtools_extract.js with `evaluate_script`
(`sourcePath` = the copy `prep` made, `filePath` = a result file, so neither the script nor the result enters the
conversation): desktop, then `emulate` viewport 412x915x2.625,mobile,touch with a mobile user agent and a reload. This script saves those results and builds the signal table: every signal of the full-read
competitors (at most 5), at most 2 further centerpiece pages and our page, in ranking order, with what Google showed for
each page in the SERP (title rewrite, bold words, the section the snippet came from, the featured snippet).

  python devtools_signals.py prep  <devtools folder>                     copy devtools_extract.js there (MCP sourcePath)
  python devtools_signals.py save  <devtools folder> <url> desktop|mobile <result.json | ->
  python devtools_signals.py block <devtools folder> <url> "<reason>"
  python devtools_signals.py table <devtools folder> --keyword "<main keyword>" --serp <main -fetch.json>
                                   [--html <research-data/html>] [--text <research-data/text>] [--ours <url> | --no-ours "<reason>"]
                                   [--control <url>]   one lower-ranked or differently built page (U-224), kept out of the patterns

`table` writes <devtools folder>/signals.json (read by K238 and by Why They Rank as source `devtools`) and signals.md.

Four to seven pages give no weights. The table shows patterns only (U-58): `baseline` = every competitor has it,
`upper` = only the higher-ranked half has it, then where our page stands. It never says why a page ranks.
Skill thresholds (not Koray's): MAX_EXTRA, TITLE_SAME, NUM_BAND.
"""
import difflib
import glob
import hashlib
import html as H
import json
import os
import re
import statistics
import sys
from urllib.parse import urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
EXTRACT_JS = os.path.join(HERE, "devtools_extract.js")
MAX_COMPETITORS = 5   # U-58: at most 5 competitors read in full (2026-11-13)
MAX_EXTRA = 2         # U-215: at most 2 further ranking pages from the centerpiece list
TITLE_SAME = 0.8      # SERP title vs <title>: below this similarity Google rewrote it
NUM_BAND = 0.2        # a number within 20% of the competitors' median counts as equal
VIEWS = ("desktop", "mobile")


def extract_version():
    m = re.search(r'VERSION = "([^"]+)"', open(EXTRACT_JS, encoding="utf-8").read())
    return m.group(1) if m else None


# Reads saved with the extractor as it stood before the ISSUE-40 scroll guard (2026-12-08): same version and fields; whether
# the page sat at the top is shown by its screenshot review (U-221, K244). New saves always carry scroll_y = 0.
# 8a2d624307a3 (ISSUE-160): the ISSUE-40 extractor with scrollTo(0, 0); its saves carry scroll_y = 0 like the current one.
# shortcut: 4df829f42818 saves have no scroll proof; drop it once no open project holds such a save (ISSUE-160).
PRIOR_HASHES = {"4df829f42818", "8a2d624307a3"}


def extract_hash():
    return hashlib.sha256(open(EXTRACT_JS, "rb").read()).hexdigest()[:12]


def page_key(url):
    u = urlparse(str(url or "").strip())
    host = (u.hostname or "").lower().removeprefix("www.")
    return host + (u.path.rstrip("/") or "/")


def file_name(url):
    k = page_key(url).lower()
    return re.sub(r"[^a-z0-9]+", "-", k).strip("-")[:90] or "page"


def shot_name(url):
    """The mobile screenshot file a page should have for the screenshot review (U-221)."""
    return f"{file_name(url)}-mobile.png"


def norm(s):
    return re.sub(r"\s+", " ", H.unescape(str(s or ""))).strip().lower()


# ---------------------------------------------------------------------------------------------------------------- save
def save(folder, url, view, src):
    if view not in VIEWS:
        return f"view must be desktop or mobile, not '{view}'"
    raw = sys.stdin.read() if src == "-" else open(src, encoding="utf-8-sig").read()
    fence = re.search(r"```(?:json)?\s*(\{.*\})\s*```", raw, re.S)  # evaluate_script's inline answer wraps the JSON
    if fence:
        raw = fence.group(1)
    try:
        got = json.loads(raw)
    except ValueError as e:
        return f"not JSON ({e}) — save the evaluate_script result exactly as returned"
    if isinstance(got, dict) and "result" in got and "extract_version" not in got:
        got = got["result"]
    if got.get("extract_version") != extract_version():
        return f"extract_version '{got.get('extract_version')}' is not '{extract_version()}' — run devtools_extract.js as it is"
    if got.get("error") or (got.get("scroll_y") not in (None, 0)):  # ISSUE-40: a first screen read below the top is not saved
        return f"not saved: {got.get('error') or 'the page was read at scrollY ' + str(got.get('scroll_y'))} — reload at the top and run again"
    if page_key(got.get("url")).split("/")[0] != page_key(url).split("/")[0]:
        return f"the result is for {got.get('url')}, not {url} (a redirect to another site is recorded with `block`)"
    mobile = bool((got.get("viewport") or {}).get("mobile"))
    if mobile != (view == "mobile"):
        return f"viewport width {(got.get('viewport') or {}).get('width')} does not match '{view}' (mobile = under 600 px; resize_page 412 915)"
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f"{file_name(url)}.json")
    rec = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {"url": url}
    rec.pop("blocked", None)
    rec[view] = got
    rec["extract_hash"] = extract_hash()
    json.dump(rec, open(path, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print(f"saved {view} for {url} -> {path}")
    return None


def prep(folder):
    """Copy the extractor into the project folder: Chrome DevTools MCP reads `sourcePath` and writes `filePath` only inside
    the session's project folder, and the plugin folder is outside it. The copy is checked by hash when a result is saved."""
    import shutil
    os.makedirs(folder, exist_ok=True)
    dst = os.path.join(folder, "devtools_extract.js")
    shutil.copyfile(EXTRACT_JS, dst)
    print(f"extractor copied to {os.path.abspath(dst)} (hash {extract_hash()}) — use this path as evaluate_script sourcePath")
    return None


def block(folder, url, reason):
    if len(reason.strip()) < 15:
        return "the reason says what stopped the check (blocked by the site, captcha, MCP not connected …)"
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f"{file_name(url)}.json")
    json.dump({"url": url, "blocked": reason.strip()}, open(path, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print(f"blocked: {url} -> {path}")
    return None


# --------------------------------------------------------------------------------------------------------------- table
def raw_headings(html_text):
    out = []
    for m in re.finditer(r"<h([1-3])\b[^>]*>(.*?)</h\1>", html_text or "", re.I | re.S):
        t = norm(re.sub(r"<[^>]+>", " ", m.group(2)))
        if t:
            out.append(t[:120])
    return out


def find_saved(folder, url, ext):
    """The research fetch's saved copy (research_tools.py names files by site name, plus the path when a site has several)."""
    if not folder or not os.path.isdir(folder):
        return None
    host = (urlparse(url).hostname or "").removeprefix("www.")
    base = re.sub(r"[^a-zA-Z0-9-]", "-", re.sub(r"\.[a-z]+$", "", host))
    slug = re.sub(r"[^a-zA-Z0-9-]+", "-", urlparse(url).path.strip("/"))[:60].strip("-")
    for name in ([f"{base}-{slug}"] if slug else []) + [base]:
        p = os.path.join(folder, name + ext)
        if os.path.exists(p):
            return p
    return None


def snippet_heading(text, snippet):
    """The heading of the saved text that the SERP snippet was taken from: the last heading line before the snippet's
    longest run of 6 words found in the text."""
    parts, heads, pos = [], [], 0  # research_tools.py writes headings as '[H2] text' lines
    for ln in (text or "").split("\n"):
        n = norm(ln)
        if not n:
            continue
        m = re.match(r"^\[h[1-6]\]\s*(.+)$", n)
        if m:
            heads.append((pos, m.group(1)[:120]))
        parts.append(n)
        pos += len(n) + 1
    low = " ".join(parts)
    ws = re.findall(r"[a-z0-9][a-z0-9'%.,-]*", norm(re.sub(r"\.\.\.|…", " ", snippet or "")))
    for size in (8, 6):
        for i in range(0, max(0, len(ws) - size + 1)):
            at = low.find(" ".join(ws[i:i + size]))
            if at >= 0:
                before = [h for p, h in heads if p <= at]
                return before[-1] if before else "(before the first heading)"
    return None


def serp_rows(serp_file):
    d = json.load(open(serp_file, encoding="utf-8-sig"))
    raw = (d.get("raw") or {}).get("serp") or {}
    rows = {}
    for r in raw.get("organic_results") or []:
        k = page_key(r.get("link"))
        if k and k not in rows:
            rows[k] = {"position": r.get("position"), "title": r.get("title"), "snippet": r.get("snippet"),
                       "bold": r.get("snippet_highlighted_words") or [], "date": r.get("date")}
    ab = raw.get("answer_box") or {}
    if ab.get("link"):
        rows.setdefault(page_key(ab["link"]), {})["featured_snippet"] = (ab.get("snippet") or ab.get("answer") or
                                                                         " | ".join(ab.get("list") or []))[:400]
    return d.get("query"), rows


def kw_in(kw, s):
    return all(w in norm(s) for w in re.findall(r"[a-z0-9]+", norm(kw)))


def page_signals(rec, kw, serp, html_dir, text_dir):
    d, m = rec.get("desktop") or {}, rec.get("mobile") or {}
    url = rec["url"]
    s = serp.get(page_key(url), {})
    sig = {"position": s.get("position")}
    sig["serp_title"] = s.get("title")
    if s.get("title") and d.get("title"):
        ratio = difflib.SequenceMatcher(None, norm(s["title"]), norm(d["title"])).ratio()
        heads = [norm(h["text"]) for h in d.get("headings") or []]
        sig["title_rewritten"] = ratio < TITLE_SAME
        sig["serp_title_from"] = ("title tag" if ratio >= TITLE_SAME else
                                  next((f"heading: {h}" for h in heads if difflib.SequenceMatcher(None, norm(s['title']).split(' | ')[0], h).ratio() > 0.7), "other text"))
    sig["bold_words"] = s.get("bold")
    txt_path = find_saved(text_dir, url, ".txt")
    sig["snippet_from_heading"] = snippet_heading(open(txt_path, encoding="utf-8", errors="replace").read(), s.get("snippet")) \
        if txt_path and s.get("snippet") else None
    sig["featured_snippet"] = s.get("featured_snippet")
    sig["keyword_in_title"] = kw_in(kw, d.get("title"))
    h1 = [h["text"] for h in d.get("headings") or [] if h.get("tag") == "h1"]
    sig["keyword_in_h1"] = any(kw_in(kw, h) for h in h1)
    sig["h1_count"] = len(h1)
    sig["h2_h3_count"] = sum(1 for h in d.get("headings") or [] if h.get("tag") in ("h2", "h3"))
    sig["words"] = d.get("words")
    sig["schema_types"] = sorted(d.get("schema_types") or [])
    sig["has_faq_schema"] = any("faq" in t.lower() for t in sig["schema_types"])
    sig["has_review_schema"] = any(re.search(r"review|rating", t, re.I) for t in sig["schema_types"])
    sig["has_breadcrumb_schema"] = any("breadcrumb" in t.lower() for t in sig["schema_types"])
    sig["internal_links"] = (d.get("links") or {}).get("internal")
    sig["external_links"] = (d.get("links") or {}).get("external")
    can = d.get("canonical")
    sig["canonical_self"] = bool(can) and page_key(can) == page_key(d.get("url") or url)
    sig["noindex"] = "noindex" in norm(d.get("robots"))
    sig["date_modified_shown"] = bool((d.get("dates") or {}).get("modified") or (d.get("dates") or {}).get("dateModified"))
    sig["author_shown"] = bool(d.get("author"))
    sig["images_no_alt"] = (d.get("images") or {}).get("no_alt")
    html_path = find_saved(html_dir, url, ".html")
    if html_path:
        raw_h = set(raw_headings(open(html_path, encoding="utf-8", errors="replace").read()))
        js = [h["text"] for h in d.get("headings") or [] if norm(h["text"])[:120] not in raw_h]
        sig["js_only_headings"] = js[:20]
        sig["js_only_heading_count"] = len(js)
    else:
        sig["js_only_headings"], sig["js_only_heading_count"] = None, None
    if m:
        sig["mobile_words_vs_desktop"] = round(m.get("words", 0) / d["words"], 2) if d.get("words") else None
        sig["mobile_headings_vs_desktop"] = round(len(m.get("headings") or []) / len(d.get("headings") or [1]), 2)
        fold = m.get("above_fold") or {}
        for k in ("h1", "price", "reviews", "cta", "form", "table", "list", "image", "video"):
            sig[f"mobile_fold_{k}"] = bool(fold.get(k))
        sig["mobile_fold_facts"] = fold.get("facts")
        sp = m.get("speed_lab") or {}
        sig["mobile_lcp_ms"], sig["mobile_cls"] = sp.get("lcp_ms"), sp.get("cls")
    sp = d.get("speed_lab") or {}
    sig["desktop_lcp_ms"], sig["ttfb_ms"] = sp.get("lcp_ms"), sp.get("ttfb_ms")
    # visual semantics (U-216, extract v2): desktop for hierarchy and text, mobile for the first screen and access
    dv, mv = d.get("visual") or {}, m.get("visual") or {}
    sig["visual_read"] = bool(dv) and bool(mv)
    if dv:
        sig["heading_hierarchy_ok"] = dv.get("heading_hierarchy_ok")
        sig["text_contrast_min"] = dv.get("text_contrast_min")
        sig["line_height_ratio"] = dv.get("line_height_ratio")
        sig["bold_share"] = (dv.get("bold") or {}).get("share_of_words")
        sig["visuals_with_sentence_share"] = dv.get("visuals_with_sentence_share")
        n_img = dv.get("images_in_text") or 0
        sig["images_captioned_share"] = round((dv.get("images_captioned") or 0) / n_img, 2) if n_img else None
        sig["block_sequence"] = " > ".join((dv.get("blocks") or {}).get("sequence") or [])[:300]
        c = dv.get("controls") or {}
        sig["controls_responded_share"] = round(c["responded"] / c["tested"], 2) if c.get("tested") else None
    if mv:
        pos = mv.get("positions") or {}
        sig["answer_start_y_mobile"] = pos.get("answer_start_y")
        sig["first_cta_y_mobile"] = pos.get("first_cta_y")
        sig["first_price_y_mobile"] = pos.get("first_price_y")
        ov = mv.get("overlays") or []
        sig["overlay_max_pct_mobile"] = max([o.get("pct", 0) for o in ov] or [0])
        sig["consent_overlay_mobile"] = any(o.get("consent") for o in ov)
        sig["no_overflow_mobile"] = not mv.get("overflow_x")
        sig["wide_tables_mobile"] = mv.get("wide_tables")
        sig["hidden_words_mobile"] = (mv.get("hidden_on_load") or {}).get("words")
        mp = mv.get("main_purpose") or {}
        sig["main_purpose_mobile"] = f"{mp.get('type')} ({mp.get('pct')}%)" if mp else None
        sig["fold_order_mobile"] = " > ".join(dict.fromkeys(c["type"] for c in mv.get("fold_components") or []))
    net = d.get("network") or {}
    sig["http_status"], sig["redirects"], sig["failed_resources"] = net.get("status"), net.get("redirects"), len(net.get("failed") or [])
    return sig


LOWER_BETTER = {"mobile_lcp_ms", "desktop_lcp_ms", "ttfb_ms", "mobile_cls", "redirects", "failed_resources", "images_no_alt",
                "js_only_heading_count", "answer_start_y_mobile", "first_cta_y_mobile", "first_price_y_mobile",
                "overlay_max_pct_mobile", "wide_tables_mobile"}
NUMERIC = {"words", "h2_h3_count", "internal_links", "external_links", "mobile_fold_facts", "mobile_words_vs_desktop",
           "mobile_headings_vs_desktop", "text_contrast_min", "visuals_with_sentence_share", "images_captioned_share",
           "controls_responded_share"} | LOWER_BETTER
# shown for each page, never marked ahead or behind: no direction is better for every niche (U-216)
INFO = {"bold_share", "line_height_ratio", "hidden_words_mobile", "consent_overlay_mobile", "main_purpose_mobile",
        "fold_order_mobile", "block_sequence"}
BOOLEAN = {"keyword_in_title", "keyword_in_h1", "has_faq_schema", "has_review_schema", "has_breadcrumb_schema", "canonical_self",
           "date_modified_shown", "author_shown", "title_rewritten", "heading_hierarchy_ok", "no_overflow_mobile"} | {f"mobile_fold_{k}" for k in
                                                                       ("h1", "price", "reviews", "cta", "form", "table", "list", "image", "video")}


def patterns(pages):
    comps = [p for p in pages if p["role"] not in ("ours", "control") and not p.get("blocked")]
    comps.sort(key=lambda p: (p["signals"].get("position") is None, p["signals"].get("position") or 99))
    ours = next((p for p in pages if p["role"] == "ours" and not p.get("blocked")), None)
    half = max(1, len(comps) // 2)
    upper, lower = comps[:half], comps[half:]
    out = []
    ctrl = [p for p in pages if p["role"] == "control" and not p.get("blocked")]
    for name in sorted(INFO):
        vals = {p["key"]: p["signals"].get(name) for p in comps + ctrl}
        if any(v is not None for v in vals.values()):
            out.append({"signal": name, "values": vals, "ours": ours["signals"].get(name) if ours else None, "pattern": "info",
                        "our_status": "info"})
    for name in sorted(BOOLEAN | NUMERIC):
        vals = {p["key"]: p["signals"].get(name) for p in comps}
        have = [v for v in vals.values() if v is not None]
        if not have:
            continue
        row = {"signal": name, "values": vals, "ours": ours["signals"].get(name) if ours else None}
        if ctrl:  # U-224: a lower-ranked or differently built page shows whether a pattern is shared by everyone
            row["control"] = {p["key"]: p["signals"].get(name) for p in ctrl}
        if name in BOOLEAN:
            up = [p["signals"].get(name) for p in upper]
            lo = [p["signals"].get(name) for p in lower]
            if all(v is True for v in have) and len(have) == len(comps):
                row["pattern"] = "baseline: every competitor has it"
            elif up and all(v is True for v in up) and lo and not any(v is True for v in lo):
                row["pattern"] = "upper: only the higher-ranked half has it"
            elif all(v is False for v in have):
                row["pattern"] = "none of the competitors has it"
            else:  # ISSUE-41: say how many have it, so "6 of 7" is not hidden behind one word
                n_ = sum(v is True for v in have)
                o_ = ours["signals"].get(name) if ours else None
                row["pattern"] = f"mixed: {n_} of {len(have)} competitors have it" + (
                    ", ours does not" if ours and o_ is not True and n_ * 2 > len(have) else "")
            if ours and name != "title_rewritten":
                o = ours["signals"].get(name)
                row["our_status"] = ("unknown" if o is None else
                                     "behind" if row["pattern"].startswith(("baseline", "upper")) and o is not True else
                                     "ahead" if row["pattern"].startswith("none") and o is True else "equal")
        else:
            nums = [v for v in have if isinstance(v, (int, float)) and not isinstance(v, bool)]
            if not nums:
                continue
            med = statistics.median(nums)
            row["competitor_median"], row["competitor_range"] = med, [min(nums), max(nums)]
            up = [p["signals"].get(name) for p in upper if isinstance(p["signals"].get(name), (int, float))]
            lo = [p["signals"].get(name) for p in lower if isinstance(p["signals"].get(name), (int, float))]
            if up and lo:
                better = (statistics.median(up) < statistics.median(lo)) if name in LOWER_BETTER else (statistics.median(up) > statistics.median(lo))
                row["pattern"] = ("upper half " + ("lower" if name in LOWER_BETTER else "higher") + " than lower half"
                                  if better and statistics.median(up) != statistics.median(lo) else "no clear order")
            else:
                row["pattern"] = "too few pages"
            o = ours["signals"].get(name) if ours else None
            if ours:
                if not isinstance(o, (int, float)) or isinstance(o, bool):
                    row["our_status"] = "unknown"
                elif med == 0:
                    row["our_status"] = "equal" if o == 0 else ("behind" if name in LOWER_BETTER else "ahead")
                else:
                    diff = (o - med) / abs(med)
                    if abs(diff) <= NUM_BAND:
                        row["our_status"] = "equal"
                    else:
                        row["our_status"] = "ahead" if (diff < 0) == (name in LOWER_BETTER) else "behind"
        out.append(row)
    return out


def table(folder, kw, serp_file, html_dir, text_dir, ours_url, no_ours, control_url=None):
    q, serp = serp_rows(serp_file)
    recs = []
    for f in sorted(glob.glob(os.path.join(folder, "*.json"))):  # page records only: not signals.json, not tmp-*.json results
        if os.path.basename(f) == "signals.json" or os.path.basename(f).startswith("tmp-"):
            continue
        try:
            r = json.load(open(f, encoding="utf-8"))
        except ValueError:
            continue
        if isinstance(r, dict) and r.get("url") and any(k in r for k in VIEWS + ("blocked",)):
            recs.append(r)
    if not recs:
        return "no saved pages — run `save` for each page first"
    ours_k = page_key(ours_url) if ours_url else None
    pages, problems = [], []
    for r in recs:
        k = page_key(r["url"])
        role = ("ours" if k == ours_k else "control" if control_url and k == page_key(control_url) else
                "competitor" if k in serp else "extra")
        p = {"url": r["url"], "key": k, "role": role}
        if r.get("blocked"):
            p["blocked"] = r["blocked"]
        else:
            miss = [v for v in VIEWS if v not in r]
            if miss:
                problems.append(f"{r['url']}: {', '.join(miss)} view not saved")
            p["views"] = [v for v in VIEWS if v in r]
            p["extract_hash"] = r.get("extract_hash")
            p["signals"] = page_signals(r, kw, serp, html_dir, text_dir)
        pages.append(p)
    if ours_url and not any(p["role"] == "ours" for p in pages):
        problems.append(f"our page {ours_url} was not saved")
    out = {"made_by": "devtools_signals.py", "keyword": kw, "serp_query": q, "serp_file": os.path.abspath(serp_file),
           "extract_version": extract_version(), "extract_hash": extract_hash(), "ours": ours_url,
           "no_ours_reason": no_ours, "control": control_url, "pages": pages, "signals": patterns(pages), "problems": problems,
           "note": "patterns only (U-58, U-215): what the ranking pages share, never the reason a page ranks"}
    jp = os.path.join(folder, "signals.json")
    json.dump(out, open(jp, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    md = [f"# DevTools signals — {kw}", "", f"SERP: {q} · {len(pages)} pages · extract {extract_version()}", ""]
    md.append("| page | role | position | title rewritten | SERP title from | snippet from heading | bold words |")
    md.append("|---|---|---|---|---|---|---|")
    for p in pages:
        s = p.get("signals") or {}
        md.append(f"| {p['key']} | {p['role']} | {s.get('position', '—') if not p.get('blocked') else 'blocked'} | "
                  f"{s.get('title_rewritten', '—')} | {s.get('serp_title_from', '—')} | {s.get('snippet_from_heading') or '—'} | "
                  f"{', '.join(s.get('bold_words') or []) or '—'} |")
    md += ["", "| signal | pattern | competitor median / values | ours | our status |", "|---|---|---|---|---|"]
    for r in out["signals"]:
        v = r.get("competitor_median", " · ".join(f"{k.split('/')[0]}={x}" for k, x in r["values"].items()))
        md.append(f"| {r['signal']} | {r['pattern']} | {v} | {r.get('ours', '—')} | {r.get('our_status', '—')} |")
    md += ["", "## Visual semantics (U-216): first mobile screen and reading order", "",
           "| page | role | main purpose (mobile) | first screen, top to bottom | block sequence (desktop) |", "|---|---|---|---|---|"]
    for p in pages:
        s = p.get("signals") or {}
        if not p.get("blocked"):
            md.append(f"| {p['key']} | {p['role']} | {s.get('main_purpose_mobile') or '—'} | {s.get('fold_order_mobile') or '—'} | "
                      f"{(s.get('block_sequence') or '—')[:120]} |")
    md += ["", "Screenshots to review (U-221), in the devtools folder: " +
           ", ".join(shot_name(p["url"]) for p in pages if not p.get("blocked"))]
    if problems:
        md += ["", "Problems:"] + [f"- {x}" for x in problems]
    open(os.path.join(folder, "signals.md"), "w", encoding="utf-8").write("\n".join(md) + "\n")
    print(f"wrote {jp} and signals.md: {len(pages)} pages, {len(out['signals'])} signals"
          + (f"; {len(problems)} problems: " + "; ".join(problems) if problems else ""))
    behind = [r["signal"] for r in out["signals"] if r.get("our_status") == "behind"]
    if behind:
        print("our page is behind on: " + ", ".join(behind))
    return None


def main(a):
    if len(a) >= 5 and a[0] == "save":
        return save(a[1], a[2], a[3], a[4])
    if len(a) == 2 and a[0] == "prep":
        return prep(a[1])
    if len(a) == 4 and a[0] == "block":
        return block(a[1], a[2], a[3])
    if len(a) >= 2 and a[0] == "table":
        opt = lambda k: a[a.index(k) + 1] if k in a else None  # noqa: E731
        if not opt("--keyword") or not opt("--serp"):
            return "table needs --keyword and --serp"
        if not opt("--ours") and not opt("--no-ours"):
            return "give --ours <our page url>, or --no-ours \"<reason>\" (a NEW page with no close page of ours)"
        return table(a[1], opt("--keyword"), opt("--serp"), opt("--html"), opt("--text"), opt("--ours"), opt("--no-ours"),
                     opt("--control"))
    return __doc__


if __name__ == "__main__":
    msg = main(sys.argv[1:])
    if msg:
        sys.exit(msg)
