#!/usr/bin/env python3
"""Search Console data, read-only (U-125): the baseline before a page changes and the result after it (U-78, U-121), and
the query + page export an UPDATE brief or a map reads (brief Step 0 item 8, map item 16). Works for every property the
logged-in Google account can see; the property is picked from the URL.

Login, in this order:
  1. an OAuth client file client_secret*.json in the keys folder (KORAY_KEYS_DIR, default ~/keys): one browser 'Allow'
     the first time, then the saved token (gsc_token.json) is reused. A 'Web application' client needs
     http://localhost:8765/ in its Authorized redirect URIs; a 'Desktop app' client needs nothing.
  2. a service-account key file named by GSC_KEY_FILE; its email must be a user of the property in Search Console.
No login available (for example in a sandbox): the script says so, and the user's own Search Console export is used.
Search Console data lags about 2-3 days, so every window ends 3 days ago.

Several Google accounts: add --account you@gmail.com (or set KORAY_GSC_ACCOUNT). The login page then asks for that
account (login_hint + account chooser) and the token is kept per account (gsc_token.<account>.json). Without --account the
old gsc_token.json is used. The login waits 120 s; a taken port 8765 is reported (end the old login first).
No access to the site with this account: the script prints 'NO ACCESS ...' and exits with code 3 (build the brief without
Search Console data and say so).

Run:  python gsc.py sites
      python gsc.py page <url> [--days 28] [--site <property>] [--out gsc]
      python gsc.py export <property or a URL of the site> [--days 486] [--out gsc]   (query + page, every row)
      python gsc.py inspect <url> [--site <property>]   (indexed or not, last crawl, Google's canonical)
Writes JSON and a CSV per run (ledger.py add --kind query --file <csv> --col query --meta clicks,impressions,ctr,position,page).
"""
import csv
import datetime
import json
import os
import re
import socket
import sys
import urllib.parse

SCOPE = ["https://www.googleapis.com/auth/webmasters.readonly"]
BASE = "https://searchconsole.googleapis.com/webmasters/v3"
WEB_PORT = 8765
LOGIN_SECONDS = 120
NO_ACCESS = 3
MAX_DAYS = 486  # Search Console keeps 16 months


def keys_dir():
    return os.environ.get("KORAY_KEYS_DIR") or os.path.join(os.path.expanduser("~"), "keys")


def oauth_client():
    """(path, port) of an OAuth client file in the keys folder: a Desktop client takes any free port, a Web client
    WEB_PORT. None when there is none."""
    d = keys_dir()
    for name in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        if name.startswith("client_secret") and name.endswith(".json"):
            p = os.path.join(d, name)
            try:
                data = json.load(open(p, encoding="utf-8-sig"))
            except (OSError, ValueError):
                continue
            if "installed" in data:
                return p, 0
            if "web" in data:
                return p, WEB_PORT
    return None


def token_path(account=""):
    stem = re.sub(r"[^a-z0-9]+", "-", account.lower()).strip("-")
    return os.path.join(keys_dir(), f"gsc_token.{stem}.json" if stem else "gsc_token.json")


def check_port(port):
    if not port:
        return
    with socket.socket() as sk:
        try:
            sk.bind(("localhost", port))
        except OSError:
            raise SystemExit(f"port {port} is taken: an older Search Console login is still waiting. End that login "
                             "(the python process using the port) and run again.")


def session(account=""):
    try:
        from google.auth.transport.requests import AuthorizedSession, Request
    except ImportError:
        raise SystemExit("the google-auth library is missing: pip install google-auth google-auth-oauthlib")
    found = oauth_client()
    if found:
        from google.oauth2.credentials import Credentials
        client, port = found
        tok = token_path(account)
        cred = Credentials.from_authorized_user_file(tok, SCOPE) if os.path.exists(tok) else None
        if cred and cred.expired and cred.refresh_token:
            try:
                cred.refresh(Request())
            except Exception:
                cred = None  # the refresh token expired (7 days while the app is in Testing): log in again
        if not cred or not cred.valid:
            try:
                from google_auth_oauthlib.flow import InstalledAppFlow
            except ImportError:
                raise SystemExit("the google-auth-oauthlib library is missing: pip install google-auth-oauthlib")
            check_port(port)
            extra = {"login_hint": account} if account else {}
            try:
                cred = InstalledAppFlow.from_client_secrets_file(client, SCOPE).run_local_server(
                    port=port, open_browser=True, timeout_seconds=LOGIN_SECONDS, prompt="select_account", **extra)
            except Exception as e:  # timeout, closed browser, wrong account: no token is written
                raise SystemExit(f"Search Console login failed or timed out after {LOGIN_SECONDS} s ({type(e).__name__}); nothing saved.")
        open(tok, "w", encoding="utf-8").write(cred.to_json())
        return AuthorizedSession(cred)
    path = os.environ.get("GSC_KEY_FILE", "").strip().strip('"')
    if not path or not os.path.exists(path):
        raise SystemExit(f"no Search Console login: no OAuth client file in {keys_dir()} and GSC_KEY_FILE is not set. "
                         "Ask the user for their Search Console export instead (Performance > Export).")
    from google.oauth2 import service_account
    return AuthorizedSession(service_account.Credentials.from_service_account_file(path, scopes=SCOPE))


def call(s, method, url, **kw):
    r = s.request(method, url, timeout=120, **kw)
    if r.status_code != 200:
        try:
            msg = r.json().get("error", {}).get("message", "")
        except ValueError:
            msg = r.text[:200]
        raise SystemExit(f"Search Console API HTTP {r.status_code}: {msg}")
    return r.json()


def sites(s):
    return [(e["siteUrl"], e.get("permissionLevel", "")) for e in call(s, "GET", BASE + "/sites").get("siteEntry", [])]


def pick_site(url, available):
    """The property that holds this URL: the domain property first, else the longest URL-prefix property."""
    host = urllib.parse.urlparse(url).netloc.lower()
    host = host[4:] if host.startswith("www.") else host
    usable = [x for x, perm in available if perm != "siteUnverifiedUser"]
    if f"sc-domain:{host}" in usable:
        return f"sc-domain:{host}"
    pref = sorted((x for x in usable if x.startswith("http") and url.startswith(x)), key=len, reverse=True)
    return pref[0] if pref else None


def window(days):
    days = max(1, min(int(days), MAX_DAYS))
    end = datetime.date.today() - datetime.timedelta(days=3)
    return end - datetime.timedelta(days=days - 1), end, days


def query_all(s, site, body, limit=25000):
    q = f"{BASE}/sites/{urllib.parse.quote(site, safe='')}/searchAnalytics/query"
    rows, start = [], 0
    while True:
        got = call(s, "POST", q, json={**body, "rowLimit": limit, "startRow": start}).get("rows", [])
        rows += got
        if len(got) < limit:
            return rows
        start += limit


def flat(rows, dims):
    return [{**{d: r["keys"][i] for i, d in enumerate(dims)},
             **{k: (round(r[k], 4) if k in ("ctr", "position") else int(r[k])) for k in ("clicks", "impressions", "ctr", "position")}}
            for r in rows]


def write(out, stem, meta, table, cols):
    os.makedirs(out, exist_ok=True)
    base = os.path.join(os.path.abspath(out), stem)
    json.dump({**meta, "rows": table}, open(base + ".json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    with open(base + ".csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(table)
    return base


def slug(x):
    return re.sub(r"[^a-z0-9]+", "-", re.sub(r"^(https?://|sc-domain:)", "", x.lower())).strip("-")[:80]


def main(argv):
    args = argv[1:]
    opt = {"--days": "", "--site": "", "--out": "gsc", "--account": os.environ.get("KORAY_GSC_ACCOUNT", "").strip()}
    for k in list(opt):
        if k in args:
            i = args.index(k)
            if i + 1 >= len(args):
                print(__doc__); return 2
            opt[k] = args[i + 1]; del args[i:i + 2]
    if not args or args[0] not in ("sites", "page", "export", "inspect") or (args[0] != "sites" and len(args) != 2):
        print(__doc__); return 2
    s = session(opt["--account"])
    found = sites(s)
    if args[0] == "sites":
        for site, perm in found:
            print(site, perm)
        print(f"{len(found)} properties" if found else "no property is shared with this login yet")
        return 0
    target = args[1]
    site = opt["--site"] or (target if target.startswith("sc-domain:") else pick_site(target, found))
    if not site or site not in [x for x, perm in found if perm != "siteUnverifiedUser"]:
        print(f"NO ACCESS to {target} with {opt['--account'] or 'this login'}; properties: {[x for x, _ in found]}. "
              "Build the brief without Search Console data and say so.")
        return NO_ACCESS
    if args[0] == "inspect":  # a page with 0 impressions: is it indexed at all?
        r = call(s, "POST", "https://searchconsole.googleapis.com/v1/urlInspection/index:inspect",
                 json={"inspectionUrl": target, "siteUrl": site}).get("inspectionResult", {}).get("indexStatusResult", {})
        for k in ("verdict", "coverageState", "indexingState", "lastCrawlTime", "crawledAs", "pageFetchState", "robotsTxtState",
                  "userCanonical", "googleCanonical"):
            print(f"{k:16} {r.get(k)}")
        if r.get("googleCanonical") and r.get("userCanonical") and r["googleCanonical"] != r["userCanonical"]:
            print("WARNING: Google chose another canonical than the page declares")
        return 0
    start, end, days = window(opt["--days"] or (28 if args[0] == "page" else MAX_DAYS))
    body = {"startDate": start.isoformat(), "endDate": end.isoformat(), "type": "web", "dataState": "final"}
    meta = {"site": site, "start": start.isoformat(), "end": end.isoformat(), "fetched": datetime.datetime.now().strftime("%Y-%m-%d %H:%M")}

    if args[0] == "page":
        url = target
        body["dimensionFilterGroups"] = [{"filters": [{"dimension": "page", "operator": "equals", "expression": url}]}]
        total = query_all(s, site, body)
        t = flat(total, [])[0] if total else {"clicks": 0, "impressions": 0, "ctr": 0, "position": 0}
        qs = flat(query_all(s, site, {**body, "dimensions": ["query"]}), ["query"])
        daily = flat(query_all(s, site, {**body, "dimensions": ["date"]}), ["date"])
        qs.sort(key=lambda r: -r["impressions"])
        hidden = t["impressions"] - sum(r["impressions"] for r in qs)
        print(f"{site} | {url}\n{start} to {end}: clicks {t['clicks']}, impressions {t['impressions']}, CTR {t['ctr'] * 100:.1f}%, "
              f"avg position {t['position']:.1f}; {len(qs)} queries"
              + (f"; {hidden} impressions on queries Search Console hides for privacy" if hidden > 0 else ""))
        first = next((r["date"] for r in daily if r["impressions"]), None)
        if first:
            print(f"first day with impressions: {first}")
        for r in qs[:25]:
            print(f"  {r['impressions']:>6} impr {r['clicks']:>4} clicks  pos {r['position']:>5.1f}  {r['query']}")
        near = [r for r in qs if 8 <= r["position"] <= 20 and r["impressions"] >= 10]
        if near:
            print(f"position 8-20 with 10+ impressions (closest wins): {len(near)}")
        base = write(opt["--out"], f"{slug(url)}-{end.isoformat()}-{days}d",
                     {**meta, "url": url, "total": t, "daily": daily, "hidden_impressions": max(hidden, 0)},
                     [dict(r, page=url) for r in qs], ["query", "page", "clicks", "impressions", "ctr", "position"])
    else:
        rows = flat(query_all(s, site, {**body, "dimensions": ["query", "page"]}), ["query", "page"])
        rows.sort(key=lambda r: -r["impressions"])
        print(f"{site} {start} to {end}: {len(rows)} query + page rows, {len({r['query'] for r in rows})} queries, "
              f"{len({r['page'] for r in rows})} pages")
        base = write(opt["--out"], f"{slug(site)}-query-page-{end.isoformat()}-{days}d", meta, rows,
                     ["query", "page", "clicks", "impressions", "ctr", "position"])
    print("wrote", base + ".csv", "and .json")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
