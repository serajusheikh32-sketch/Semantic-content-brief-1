#!/usr/bin/env python3
"""Bing Webmaster Tools data (U-130): Bing's queries and pages for a site, its crawl state, the links Bing reports, and URL
submission. Bing's index also feeds Copilot and other AI search tools, so a page Bing does not show is worth knowing about.
Read-only except `submit`, which asks Bing to crawl the given URLs (say so to the user first).

Login: BING_WMT_KEY (Bing Webmaster > Settings > API Access > API Key), read on every run, never printed. The site must be
verified in that Bing account; the site is picked from the URL.
Bing sends its search data in weekly rows (about ten months on the first run, 2026-10-20); queries and pages add the weeks up (position is weighted by
impressions). Bing's numbers are Bing's: never mix them into Search Console's columns.

Run:  python bing.py sites
      python bing.py queries <site or a URL of it> [--days N] [--out bing]   (query, clicks, impressions, CTR, position)
      python bing.py pages <site or a URL of it> [--days N] [--out bing]
      python bing.py crawl <site or a URL of it>        (in index, crawled, blocked by robots.txt, errors: last day and trend)
      python bing.py links <url> [--site <site>]        (the inbound links Bing reports for this URL)
      python bing.py submit <url> [<url> ...] [--site <site>]   (asks Bing to crawl them; prints the quota left first)
Writes JSON and a CSV per run (ledger.py add --kind query --file <csv> --col query --meta clicks,impressions,ctr,position).
"""
import csv
import datetime
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

BASE = "https://ssl.bing.com/webmaster/api.svc/json/"
LINK_PAGES = 20  # GetUrlLinks pages to read at most


def key():
    k = os.environ.get("BING_WMT_KEY", "").strip().strip('"')
    if not k:
        raise SystemExit('BING_WMT_KEY is not set: setx BING_WMT_KEY "<key>" in your own PowerShell window, then open a new one')
    return k


def call(method, params=None, body=None):
    """GET (or POST with a JSON body) one API method; the key goes in the URL, so an error names the method, never the URL."""
    url = BASE + method + "?" + urllib.parse.urlencode({**(params or {}), "apikey": key()})
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json; charset=utf-8"} if data else {})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.load(r).get("d")
    except urllib.error.HTTPError as e:
        try:
            msg = json.load(e).get("Message", "")
        except ValueError:
            msg = ""
        raise SystemExit(f"Bing Webmaster API {method}: HTTP {e.code} {msg}".rstrip())
    except urllib.error.URLError as e:
        raise SystemExit(f"Bing Webmaster API {method}: no connection ({e.reason})")


def bing_date(x):
    """'/Date(1751587200000)/' or '/Date(1751587200000-0700)/' -> a date (UTC)."""
    m = re.search(r"\((-?\d+)", str(x or ""))
    return datetime.datetime.fromtimestamp(int(m.group(1)) / 1000, datetime.timezone.utc).date() if m else None


def host(url):
    h = urllib.parse.urlparse(url if "//" in url else "https://" + url).netloc.lower()
    return h[4:] if h.startswith("www.") else h


def pick_site(target, available):
    """The verified Bing site that holds this URL: same host (www or not), longest path prefix first."""
    t = target if "//" in target else "https://" + target
    path = urllib.parse.urlparse(t).path or "/"
    ok = [s for s, verified in available if verified and host(s) == host(t)]
    ok = [s for s in ok if path.startswith(urllib.parse.urlparse(s).path or "/")]
    return max(ok, key=len) if ok else None


def add_up(rows, field, since=None):
    """Weekly rows -> one row per query or page: clicks and impressions summed, CTR from the sums, position weighted by
    impressions (Bing sends -1 when it has none)."""
    out = {}
    for r in rows:
        d = bing_date(r.get("Date"))
        if since and d and d < since:
            continue
        name = (r.get("Query") or "").strip()
        if not name:
            continue
        o = out.setdefault(name, {field: name, "clicks": 0, "impressions": 0, "_w": 0.0, "_n": 0, "weeks": 0})
        imp, pos = int(r.get("Impressions") or 0), r.get("AvgImpressionPosition")
        o["clicks"] += int(r.get("Clicks") or 0)
        o["impressions"] += imp
        o["weeks"] += 1
        if pos is not None and pos >= 0 and imp:
            o["_w"] += pos * imp
            o["_n"] += imp
    table = []
    for o in out.values():
        o["ctr"] = round(o["clicks"] / o["impressions"], 4) if o["impressions"] else 0
        o["position"] = round(o.pop("_w") / o["_n"], 1) if o["_n"] else None
        o.pop("_n")
        table.append(o)
    table.sort(key=lambda r: (-r["impressions"], -r["clicks"], r[field]))
    return table


def crawl_summary(rows):
    days = sorted(((bing_date(r.get("Date")), r) for r in rows or []), key=lambda x: x[0] or datetime.date.min)
    if not days:
        return None
    first, last = days[0][1], days[-1][1]
    keys = ("InIndex", "CrawledPages", "Code2xx", "Code301", "Code4xx", "Code5xx", "BlockedByRobotsTxt", "CrawlErrors",
            "DnsFailures", "ConnectionTimeout", "ContainsMalware", "InLinks")
    s = {"from": str(days[0][0]), "to": str(days[-1][0]), "days": len(days),
         "last": {k: last.get(k) for k in keys}, "first": {k: first.get(k) for k in keys}, "notes": []}
    if (last.get("BlockedByRobotsTxt") or 0) > 0:
        s["notes"].append(f"{last['BlockedByRobotsTxt']} URLs blocked by robots.txt: check that no page meant to rank is among them")
    if (last.get("Code4xx") or 0) + (last.get("Code5xx") or 0) > 0:
        s["notes"].append(f"{last.get('Code4xx') or 0} 4xx and {last.get('Code5xx') or 0} 5xx responses on the last day")
    if (last.get("ContainsMalware") or 0) > 0:
        s["notes"].append("Bing reports malware on the site")
    stale = (datetime.date.today() - days[-1][0]).days if days[-1][0] else 0
    if stale > 14:
        s["notes"].append(f"Bing's crawl stats end {days[-1][0]} ({stale} days ago): the numbers may be old")
    return s


def write(out, stem, meta, table, cols):
    os.makedirs(out, exist_ok=True)
    base = os.path.join(os.path.abspath(out), stem)
    json.dump({**meta, "rows": table}, open(base + ".json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    with open(base + ".csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(table)
    return base


def slug(x):
    return re.sub(r"[^a-z0-9]+", "-", re.sub(r"^https?://", "", x.lower())).strip("-")[:80]


def user_sites():
    return [(s.get("Url", ""), bool(s.get("IsVerified"))) for s in call("GetUserSites") or []]


def main(argv):
    args = argv[1:]
    opt = {"--days": "", "--site": "", "--out": "bing"}
    for k in list(opt):
        if k in args:
            i = args.index(k)
            if i + 1 >= len(args):
                print(__doc__); return 2
            opt[k] = args[i + 1]; del args[i:i + 2]
    cmds = ("sites", "queries", "pages", "crawl", "links", "submit")
    if not args or args[0] not in cmds or (args[0] == "sites") != (len(args) == 1) or (args[0] not in ("sites", "submit") and len(args) != 2):
        print(__doc__); return 2
    if opt["--days"] and not opt["--days"].isdigit():
        print(__doc__); return 2
    key()  # stop before any call when the key is missing
    found = user_sites()
    if args[0] == "sites":
        for s, v in found:
            print(s, "verified" if v else "NOT verified")
        print(f"{len(found)} sites" if found else "no site in this Bing account yet")
        return 0
    targets = args[1:]
    site = opt["--site"] or pick_site(targets[0], found)
    if not site:
        raise SystemExit(f"no verified Bing site for {targets[0]} in this account; sites: {[s for s, _ in found]}")
    today = datetime.date.today()
    meta = {"site": site, "source": "bing", "fetched": datetime.datetime.now().strftime("%Y-%m-%d %H:%M")}

    if args[0] in ("queries", "pages"):
        field = "query" if args[0] == "queries" else "page"
        rows = call("GetQueryStats" if field == "query" else "GetPageStats", {"siteUrl": site}) or []
        all_dates = [d for d in (bing_date(r.get("Date")) for r in rows) if d]
        since = today - datetime.timedelta(days=int(opt["--days"])) if opt["--days"] else None
        table = add_up(rows, field, since)
        dates = [d for d in all_dates if not since or d >= since]
        meta.update({"start": str(min(dates)) if dates else None, "end": str(max(dates)) if dates else None,
                     "data_ends": str(max(all_dates)) if all_dates else None, "weekly_rows": len(rows)})
        span = f"{meta['start']} to {meta['end']}" if dates else f"no data in the last {opt['--days']} days"
        print(f"{site} Bing {args[0]} {span}: {len(table)} {args[0]}, "
              f"{sum(r['clicks'] for r in table)} clicks, {sum(r['impressions'] for r in table)} impressions")
        stale = (today - max(all_dates)).days if all_dates else None
        if stale is None:
            print("NOTE: Bing returned no search data for this site")
        elif stale > 21:
            print(f"NOTE: Bing's search data ends {max(all_dates)} ({stale} days ago); a site verified again today gets new "
                  "data in the days after, so re-run then before reading these numbers as current")
        for r in table[:25]:
            pos = f"{r['position']:>5.1f}" if r["position"] is not None else "    -"
            print(f"  {r['impressions']:>6} impr {r['clicks']:>4} clicks  pos {pos}  {r[field]}")
        none = [r for r in table if r["impressions"] >= 10 and r["clicks"] == 0]
        if none:
            print(f"{len(none)} {args[0]} with 10+ impressions and no click (title and description first)")
        base = write(opt["--out"], f"{slug(site)}-bing-{args[0]}-{meta['end'] or today}", meta, table,
                     [field, "clicks", "impressions", "ctr", "position", "weeks"])
        if table:
            print(f"ledger name: Bing {args[0]} — bing {today} {meta['start']} to {meta['end']}")
    elif args[0] == "crawl":
        s = crawl_summary(call("GetCrawlStats", {"siteUrl": site}))
        if not s:
            print("Bing returned no crawl stats for", site)
            return 0
        print(f"{site} Bing crawl stats {s['from']} to {s['to']} ({s['days']} days)")
        for k, v in s["last"].items():
            print(f"  {k:20} {v}  (first day {s['first'][k]})")
        for n in s["notes"]:
            print("NOTE:", n)
        base = write(opt["--out"], f"{slug(site)}-bing-crawl-{s['to']}", {**meta, **s}, [], ["date"])
    elif args[0] == "links":
        url, links, total = targets[0], [], None
        for page in range(LINK_PAGES):
            d = call("GetUrlLinks", {"siteUrl": site, "link": url, "page": page}) or {}
            total = d.get("TotalPages", 0)
            links += [{"source": x.get("Url", ""), "anchor": x.get("AnchorText", "")} for x in d.get("Details") or []]
            if page + 1 >= (total or 0):
                break
        print(f"{url}: Bing reports {len(links)} inbound links" + (f" (first {LINK_PAGES} of {total} pages)" if (total or 0) > LINK_PAGES else ""))
        if not links:
            print("NOTE: 0 here means Bing's API returned none, not that the page has none; compare the Backlinks screen")
        for x in links[:25]:
            print(f"  {x['source']}  [{x['anchor']}]")
        base = write(opt["--out"], f"{slug(url)}-bing-links-{today}", {**meta, "url": url}, links, ["source", "anchor"])
    else:  # submit
        wrong = [u for u in targets if pick_site(u, [(site, True)]) != site]
        if wrong:
            raise SystemExit(f"not on {site}: {wrong}")
        q = call("GetUrlSubmissionQuota", {"siteUrl": site}) or {}
        print(f"quota before: {q.get('DailyQuota')} today, {q.get('MonthlyQuota')} this month")
        if (q.get("DailyQuota") or 0) < len(targets):
            raise SystemExit(f"daily quota {q.get('DailyQuota')} is less than the {len(targets)} URLs")
        call("SubmitUrlBatch", body={"siteUrl": site, "urlList": targets})
        for u in targets:
            print("submitted", u)
        base = write(opt["--out"], f"{slug(site)}-bing-submit-{today}", {**meta, "quota_before": q},
                     [{"url": u} for u in targets], ["url"])
    print("wrote", base + ".csv", "and .json")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
