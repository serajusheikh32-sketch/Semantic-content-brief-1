#!/usr/bin/env python3
"""AI access audit (audit step A9; U-184, U-185, U-186): can AI search fetchers reach, read and date a page?

Most AI crawlers (OAI-SearchBot, ChatGPT-User, PerplexityBot, ClaudeBot / Claude-User) read the raw HTML and run no
JavaScript; real-time fetchers give up on slow pages. This script fetches each page as a browser and as those user agents
and records, from the raw HTML only:
  - status, time to headers (≈ time to first byte), size and CDN cache headers per user agent; a bot that gets another
    status or much less text is noted (a firewall rule, a hack or cloaking — or IP verification of the real bot, so confirm
    in the server or CDN logs before blaming the site)
  - whether the H1, the main content and the facts you name (--expect) are in the raw HTML, and where the main content
    starts in the page text (the answer should start within ~5,700 characters, U-185)
  - links before the main content, H1-H3 tags inside nav/header/footer, body elements inside <head>, main/article
    landmarks, X-Robots-Tag and Link headers
  - every date it finds (visible text, JSON-LD, meta tags, <time>, the URL, the sitemap's lastmod) and whether they agree
  - the robots.txt verdict for every AI token
Every note it prints becomes an audit finding (audit_gate.py checks that).

Run:  python ai_access.py <url> [<url> …] [--expect "<fact text>"]… [--sitemap <sitemap url>] [--no-bots] [--out ai-access]
      python ai_access.py analyze <saved.html> [--url <page url>] [--expect "<fact text>"]…   (offline, no fetch)
Thresholds (1.0 s and 2.5 s to headers, 5,700 characters, 20 links, 20% less text) are skill thresholds.
"""
import datetime
import hashlib
import html as htmlmod
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.robotparser

UA = {
    "browser": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36",
    "Googlebot": "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)",
    "OAI-SearchBot": "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; OAI-SearchBot/1.0; +https://openai.com/searchbot",
    "ChatGPT-User": "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; ChatGPT-User/1.0; +https://openai.com/bot",
    "PerplexityBot": "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; PerplexityBot/1.0; +https://perplexity.ai/perplexitybot)",
    "Claude-User": "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; Claude-User/1.0; +Claude-User@anthropic.com)",
}
# robots.txt tokens: search and user fetchers first (allow unless the owner decides otherwise), then training crawlers
SEARCH_TOKENS = ["Googlebot", "Bingbot", "OAI-SearchBot", "ChatGPT-User", "PerplexityBot", "Perplexity-User",
                 "Claude-SearchBot", "Claude-User"]
TRAINING_TOKENS = ["GPTBot", "ClaudeBot", "Google-Extended", "Applebot-Extended", "CCBot"]
TTFB_WARN, TTFB_BAD = 1.0, 2.5
EARLY_CHARS, LINKS_BEFORE_MAIN, TEXT_DROP = 5700, 20, 0.2
BODY_TAGS = r"div|p|img|span|a|h[1-6]|table|ul|ol|li|section|article|iframe|form|button|input|nav|header|footer|main"
MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


def slug(x):
    return re.sub(r"[^a-z0-9]+", "-", re.sub(r"^https?://", "", x.lower())).strip("-")[:80]


def fetch(url, ua, timeout=30):
    """(status, seconds to headers, seconds total, headers {lower: value}, body text) — status None on a network error."""
    import urllib.request
    import urllib.error
    req = urllib.request.Request(url, headers={"User-Agent": ua, "Accept": "text/html,application/xhtml+xml"})
    t0 = time.monotonic()
    try:
        r = urllib.request.urlopen(req, timeout=timeout)
    except urllib.error.HTTPError as e:
        t1 = time.monotonic()
        return e.code, round(t1 - t0, 3), round(t1 - t0, 3), {k.lower(): v for k, v in e.headers.items()}, ""
    except (urllib.error.URLError, OSError) as e:
        return None, None, None, {}, str(getattr(e, "reason", e))
    t1 = time.monotonic()
    with r:
        body = r.read().decode(r.headers.get_content_charset() or "utf-8", errors="replace")
        return r.status, round(t1 - t0, 3), round(time.monotonic() - t0, 3), {k.lower(): v for k, v in r.headers.items()}, body


def strip_tags(fragment):
    t = re.sub(r"(?is)<(script|style|noscript|template|svg)\b.*?</\1\s*>", " ", fragment)
    t = re.sub(r"(?s)<!--.*?-->", " ", t)
    t = re.sub(r"(?i)<br\s*/?>|</(p|div|li|h[1-6]|tr|section|article)>", "\n", t)
    t = re.sub(r"(?s)<[^>]+>", " ", t)
    return re.sub(r"[ \t\r\f\v]+", " ", htmlmod.unescape(t)).strip()


def block(html, tag):
    m = re.search(rf"(?is)<{tag}\b[^>]*>(.*?)</{tag}\s*>", html)
    return m.group(1) if m else None


def head_part(html):
    m = re.search(r"(?is)<head\b[^>]*>(.*?)(</head\s*>|<body\b)", html)
    return m.group(1) if m else ""


def norm_date(s):
    """'2026-10-26', '2026-10-26T10:00+05:45', 'October 26, 2026', '26 Oct 2026', 'Oct 2026' -> 'YYYY-MM-DD' / 'YYYY-MM'."""
    s = str(s or "").strip()
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", s)
    if m:
        return "-".join(m.groups())
    m = re.match(r"(?i)([a-z]{3})[a-z]*\.? (\d{1,2}),? (\d{4})", s)
    if m and m.group(1).lower() in MONTHS:
        return f"{m.group(3)}-{MONTHS[m.group(1).lower()]:02d}-{int(m.group(2)):02d}"
    m = re.match(r"(?i)(\d{1,2}) ([a-z]{3})[a-z]*\.?,? (\d{4})", s)
    if m and m.group(2).lower() in MONTHS:
        return f"{m.group(3)}-{MONTHS[m.group(2).lower()]:02d}-{int(m.group(1)):02d}"
    m = re.match(r"(?i)([a-z]{3})[a-z]*\.? (\d{4})", s)
    if m and m.group(1).lower() in MONTHS:
        return f"{m.group(2)}-{MONTHS[m.group(1).lower()]:02d}"
    return None


DATE_WORDS = r"(?:\d{4}-\d{2}-\d{2}|[A-Z][a-z]{2,8}\.? \d{1,2},? \d{4}|\d{1,2} [A-Z][a-z]{2,8}\.?,? \d{4}|[A-Z][a-z]{2,8} \d{4})"


def find_dates(html, text, url, lastmod=None):
    """{kind: [YYYY-MM-DD…]} for published and modified dates from every place a crawler reads them."""
    d = {}

    def add(kind, raw):
        v = norm_date(raw)
        if v and v not in d.setdefault(kind, []):
            d[kind].append(v)
    for blob in re.findall(r'(?is)<script[^>]+application/ld\+json[^>]*>(.*?)</script>', html):
        for k, v in re.findall(r'"(datePublished|dateModified)"\s*:\s*"([^"]+)"', blob):
            add("schema_" + ("published" if k == "datePublished" else "modified"), v)
    for prop, v in re.findall(r'(?is)<meta[^>]+(?:property|name)=["\'](article:published_time|article:modified_time|og:updated_time)["\'][^>]*content=["\']([^"\']+)', html):
        add("meta_" + ("published" if "published" in prop else "modified"), v)
    for v in re.findall(r'(?is)<time[^>]+datetime=["\']([^"\']+)', html):
        add("time_tag", v)
    for word, v in re.findall(r"(?i)\b(updated|last updated|modified|last checked|reviewed|published|posted)\b\s*(?:on|:)?\s*(" + DATE_WORDS + ")", text):
        add("visible_" + ("published" if word.lower() in ("published", "posted") else "modified"), v)
    m = re.search(r"/(20\d{2})/(\d{1,2})/(?:(\d{1,2})/)?", urllib.parse.urlparse(url or "").path)
    if m:
        d["url"] = [f"{m.group(1)}-{int(m.group(2)):02d}" + (f"-{int(m.group(3)):02d}" if m.group(3) else "")]
    if lastmod:
        add("sitemap_lastmod", lastmod)
    return d


def date_notes(dates):
    """Modified dates must agree across schema, meta, visible text and the sitemap; published dates likewise."""
    notes = []
    for side in ("modified", "published"):
        vals = {k: v for k, v in dates.items() if k.endswith(side) or (side == "modified" and k == "sitemap_lastmod")}
        days = {x[:10] for v in vals.values() for x in v if len(x) == 10}
        if len(days) > 1:
            notes.append(f"{side} dates disagree: " + "; ".join(f"{k} {', '.join(v)}" for k, v in sorted(vals.items()))
                         + " — make schema, the visible date and the sitemap's lastmod agree (U-186)")
    if not any(k.endswith("modified") or k.endswith("published") for k in dates):
        notes.append("no published or updated date found in the HTML (schema, meta or visible text) — state one where the "
                     "content changes over time (U-119, U-186)")
    return notes


def analyze(html, url="", expect=()):
    """Everything this script reads from one raw HTML document (no JavaScript)."""
    head = head_part(html)
    body = block(html, "body") or html
    text = strip_tags(body)
    main = block(body, "main") or block(body, "article")
    main_text = strip_tags(main) if main else ""
    h1s = [strip_tags(x) for x in re.findall(r"(?is)<h1\b[^>]*>(.*?)</h1\s*>", body)]
    # where the main content starts in the page text: the main/article text if present, else the first H1
    anchor = (main_text[:60] if main_text else (h1s[0] if h1s else "")).strip()
    start = text.find(anchor) if anchor else -1
    m_pos = re.search(r"(?is)<main\b|<article\b|<h1\b", body)
    links_before = len(re.findall(r"(?is)<a\b[^>]*href", body[:m_pos.start()])) if m_pos else None
    spans = [(m.start(), m.end(), tag) for tag in ("nav", "header", "footer")
             for m in re.finditer(rf"(?is)<{tag}\b[^>]*>.*?</{tag}\s*>", body)]
    chrome_headings = []
    for m in re.finditer(r"(?is)<(h[1-3])\b[^>]*>(.*?)</\1\s*>", body):
        inside = [tag for s, e, tag in spans if s <= m.start() < e]
        if inside:  # a heading counts once, named by its innermost container
            chrome_headings.append(f"{inside[-1] if len(inside) == 1 else 'nav' if 'nav' in inside else inside[0]}: "
                                   f"<{m.group(1).lower()}> {strip_tags(m.group(2))[:50]}")
    head_body = sorted({t.lower() for t in re.findall(rf"(?is)<({BODY_TAGS})\b", re.sub(r"(?is)<(script|style)\b.*?</\1\s*>", "", head))})
    found = {e: (text.find(e) if e in text else None) for e in expect}
    return {"h1": h1s, "words": len(text.split()), "main_landmark": bool(main), "main_starts_at_char": start if start >= 0 else None,
            "links_before_main": links_before, "headings_in_nav_header_footer": chrome_headings,
            "body_tags_in_head": head_body, "expect": found, "text_sha1": hashlib.sha1(text.encode()).hexdigest()[:12],
            "dates": find_dates(html, text, url)}


def page_notes(a, url):
    n = []
    if not a["h1"]:
        n.append(f"{url}: no H1 in the raw HTML — AI fetchers that run no JavaScript see no main heading (U-184)")
    elif len(a["h1"]) > 1:
        n.append(f"{url}: {len(a['h1'])} H1 tags in the raw HTML")
    if not a["main_landmark"]:
        n.append(f"{url}: no <main> or <article> landmark around the main content (U-185)")
    if a["main_starts_at_char"] is not None and a["main_starts_at_char"] > EARLY_CHARS:
        n.append(f"{url}: the main content starts at character {a['main_starts_at_char']} of the page text (target: within "
                 f"{EARLY_CHARS}) — move boilerplate below it (U-185)")
    if a["links_before_main"] is not None and a["links_before_main"] > LINKS_BEFORE_MAIN:
        n.append(f"{url}: {a['links_before_main']} links before the main content (target under {LINKS_BEFORE_MAIN}) (U-185)")
    if a["headings_in_nav_header_footer"]:
        n.append(f"{url}: {len(a['headings_in_nav_header_footer'])} H1-H3 tags inside nav/header/footer, e.g. "
                 f"{a['headings_in_nav_header_footer'][0]} — use plain text or a lower tag there (U-185)")
    if a["body_tags_in_head"]:
        n.append(f"{url}: body elements inside <head> ({', '.join(a['body_tags_in_head'])}) end the head early in parsers, so "
                 f"canonical, robots or hreflang after them may be missed — move them into <body> (U-185)")
    for e, pos in a["expect"].items():
        if pos is None:
            n.append(f"{url}: the fact '{e}' is not in the raw HTML — AI fetchers without JavaScript cannot read it (U-184)")
    n += [f"{url}: {x}" for x in date_notes(a["dates"])]
    return n


def agent_notes(url, runs):
    """Compare each bot fetch with the browser fetch; time to headers per agent."""
    n, base = [], runs.get("browser") or {}
    for name, r in runs.items():
        if r["status"] is None:
            n.append(f"{url}: {name} fetch failed ({r.get('error', '')[:80]})")
            continue
        if r["ttfb"] is not None and r["ttfb"] > TTFB_BAD:
            n.append(f"{url}: {name} waited {r['ttfb']} s for headers (over {TTFB_BAD} s) — real-time AI fetchers give up on "
                     f"slow pages (499); cache the HTML at the CDN and fix the backend (U-184)")
        elif r["ttfb"] is not None and r["ttfb"] > TTFB_WARN and name != "browser":
            n.append(f"{url}: {name} waited {r['ttfb']} s for headers (over {TTFB_WARN} s) (U-184)")
        if name == "browser" or not base:
            continue
        if r["status"] != base.get("status"):
            n.append(f"{url}: {name} got HTTP {r['status']} while a browser got {base.get('status')} — a firewall/CDN rule or "
                     f"IP verification of the real bot; check the CDN's bot settings and logs (U-184)")
        elif base.get("words") and r.get("words") is not None and r["words"] < base["words"] * (1 - TEXT_DROP):
            n.append(f"{url}: {name} got {r['words']} words, a browser {base['words']} — different content for a bot "
                     f"(a block page, a hack or cloaking); compare the two responses (U-184, U-188)")
    return n


def robots_verdicts(robots_text, url):
    rp = urllib.robotparser.RobotFileParser()
    rp.parse((robots_text or "").splitlines())
    return {t: rp.can_fetch(t, url) for t in SEARCH_TOKENS + TRAINING_TOKENS}


def robots_notes(verdicts, url):
    blocked = [t for t in SEARCH_TOKENS if not verdicts.get(t, True)]
    n = [f"{url}: robots.txt blocks search/user fetcher(s) {', '.join(blocked)} — the page cannot be cited by that engine "
         f"unless the owner wants it blocked (U-184)"] if blocked else []
    tb = [t for t in TRAINING_TOKENS if not verdicts.get(t, True)]
    if tb:
        n.append(f"{url}: robots.txt blocks training crawler(s) {', '.join(tb)} — the owner's choice; record it as decided (U-184)")
    return n


def sitemap_lastmods(start, limit=50):
    """{url: lastmod} from a sitemap or sitemap index (up to `limit` files)."""
    out, todo, seen = {}, [start], set()
    while todo and len(seen) < limit:
        u = todo.pop(0)
        if u in seen:
            continue
        seen.add(u)
        st, _, _, _, body = fetch(u, UA["browser"])
        if st != 200:
            continue
        if re.search(r"<sitemapindex", body, re.I):
            todo += re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", body, re.I)
            continue
        for blk in re.findall(r"(?is)<url>(.*?)</url>", body):
            loc = re.search(r"<loc>\s*([^<\s]+)", blk)
            lm = re.search(r"<lastmod>\s*([^<\s]+)", blk)
            if loc:
                out[loc.group(1).rstrip("/")] = lm.group(1) if lm else None
    return out


def audit(urls, expect=(), sitemap=None, bots=True):
    lastmods = sitemap_lastmods(sitemap) if sitemap else {}
    robots_cache, pages, notes = {}, [], []
    for url in urls:
        runs = {}
        for name, ua in UA.items():
            if not bots and name != "browser":
                continue
            st, ttfb, total, hdr, body = fetch(url, ua)
            r = {"status": st, "ttfb": ttfb, "total": total, "bytes": len(body.encode()) if st else 0,
                 "cache": {k: hdr[k] for k in ("cf-cache-status", "age", "x-cache", "cache-control") if k in hdr},
                 "x_robots_tag": hdr.get("x-robots-tag"), "link_header": hdr.get("link")}
            if st is None:
                r["error"] = body
            elif body:
                r["words"] = len(strip_tags(block(body, "body") or body).split())
            if name == "browser":
                raw = body
            runs[name] = r
        a = analyze(raw if runs["browser"]["status"] == 200 else "", url, expect)
        lm = lastmods.get(url.rstrip("/"))
        if lm:
            a["dates"] = find_dates(raw, strip_tags(block(raw, "body") or raw), url, lm)
        origin = "{0.scheme}://{0.netloc}".format(urllib.parse.urlparse(url))
        if origin not in robots_cache:
            st, _, _, _, rb = fetch(origin + "/robots.txt", UA["browser"])
            robots_cache[origin] = rb if st == 200 else ""
        verdicts = robots_verdicts(robots_cache[origin], url)
        n = []
        if runs["browser"]["status"] != 200:
            n.append(f"{url}: a browser got HTTP {runs['browser']['status']} — the page itself is not reachable")
        else:
            n += page_notes(a, url)
        n += agent_notes(url, runs) + robots_notes(verdicts, url)
        if runs["browser"].get("x_robots_tag"):
            n.append(f"{url}: X-Robots-Tag header '{runs['browser']['x_robots_tag']}' — confirm it is intended (U-116)")
        if "cf-cache-status" in runs["browser"]["cache"] and runs["browser"]["cache"]["cf-cache-status"].upper() in ("DYNAMIC", "BYPASS"):
            n.append(f"{url}: Cloudflare does not cache the HTML (cf-cache-status {runs['browser']['cache']['cf-cache-status']}) — "
                     f"an edge-cached HTML answers AI fetchers faster (U-184)")
        pages.append({"url": url, "agents": runs, "page": a, "robots": verdicts, "notes": n})
        notes += n
    return {"made": datetime.date.today().isoformat(), "pages": pages, "notes": notes,
            "thresholds": {"ttfb_warn_s": TTFB_WARN, "ttfb_bad_s": TTFB_BAD, "early_chars": EARLY_CHARS,
                           "links_before_main": LINKS_BEFORE_MAIN, "text_drop": TEXT_DROP, "kind": "skill thresholds"}}


def main(argv):
    args = argv[1:]
    expect, opt = [], {"--sitemap": None, "--out": "ai-access", "--url": ""}
    bots = "--no-bots" not in args
    args = [a for a in args if a != "--no-bots"]
    while "--expect" in args:
        i = args.index("--expect")
        if i + 1 >= len(args):
            print(__doc__); return 2
        expect.append(args[i + 1]); del args[i:i + 2]
    for k in list(opt):
        if k in args:
            i = args.index(k)
            if i + 1 >= len(args):
                print(__doc__); return 2
            opt[k] = args[i + 1]; del args[i:i + 2]
    if not args:
        print(__doc__); return 2
    if args[0] == "analyze":
        if len(args) != 2:
            print(__doc__); return 2
        try:
            html = open(args[1], encoding="utf-8", errors="replace").read()
        except OSError:
            raise SystemExit(f"cannot read {args[1]}")
        a = analyze(html, opt["--url"], expect)
        print(json.dumps(a, indent=1, ensure_ascii=False))
        for x in page_notes(a, opt["--url"] or args[1]):
            print("NOTE:", x)
        return 0
    urls = [u if "//" in u else "https://" + u for u in args]
    bad = [u for u in urls if not urllib.parse.urlparse(u).netloc]
    if bad:
        raise SystemExit(f"not a URL: {bad[0]}")
    r = audit(urls, expect, opt["--sitemap"], bots)
    for p in r["pages"]:
        b = p["agents"]["browser"]
        print(f"{p['url']}: browser HTTP {b['status']}, {b['ttfb']} s to headers, {p['page']['words']} words in raw HTML, "
              f"H1 {p['page']['h1'][:1]}")
        for name, x in p["agents"].items():
            if name != "browser":
                print(f"  {name:13} HTTP {x['status']}  {x['ttfb']} s  {x.get('words', '-')} words")
    for n in r["notes"]:
        print("NOTE:", n)
    os.makedirs(opt["--out"], exist_ok=True)
    path = os.path.join(os.path.abspath(opt["--out"]), f"{slug(urls[0])}-{r['made']}-ai-access.json")
    json.dump(r, open(path, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print("wrote", path)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv))
    except KeyboardInterrupt:
        sys.exit(1)
