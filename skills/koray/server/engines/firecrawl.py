"""Firecrawl page fetch (Layer 3). The page's raw HTML is saved where the research fetch saves it
(<out_dir>/html/<site>.html), then the existing research_tools.py html2text makes the heading-tagged text, so the
text format and the block proof (research_tools.py blocks) stay the same. The page text never passes through the
conversation. Without a key, or when Firecrawl fails, the existing urllib fetch runs and the Evidence note says why.
"""
import json
import os
import re
import sys
import threading
import urllib.error
import urllib.request
from urllib.parse import urlparse

from server import runner

sys.path.insert(0, runner.SCRIPTS)
sys.path.insert(0, os.path.join(runner.SCRIPTS, "research"))
import research_tools  # noqa: E402

API = "https://api.firecrawl.dev/v2/scrape"
MIN_CHARS = 200


class EngineError(Exception):
    def __init__(self, code, message):
        super().__init__(f"{code} {message}")
        self.code = code


def http_post(url, body, headers):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", **headers})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)


def fetch_html(url, key):
    try:
        resp = http_post(API, {"url": url, "formats": ["rawHtml"], "onlyMainContent": False},
                         {"Authorization": f"Bearer {key}"})
    except urllib.error.HTTPError as e:
        raise EngineError(e.code, {402: "credits used up", 401: "key rejected", 429: "rate limit"}.get(e.code, e.reason))
    except urllib.error.URLError as e:
        raise EngineError("unreachable", str(e.reason))
    html = ((resp or {}).get("data") or {}).get("rawHtml") or ""
    if not resp.get("success", True):
        raise EngineError("error", str(resp.get("error", ""))[:200])
    if len(html) < MIN_CHARS:
        raise EngineError("empty", f"page under {MIN_CHARS} characters")
    return html


def page_sources(html_dir):
    """{file name: URL} of the pages saved in this folder (sources.json)."""
    try:
        with open(os.path.join(html_dir, "sources.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


_REGISTER_LOCK = threading.Lock()  # shortcut: one server process; upgrade to a file lock if two servers share a folder


def register_page(html_dir, name, url):
    """ISSUE-13/21: read the register first, then write it whole; parallel ingest calls cannot drop each other's entry."""
    import safe_json
    with _REGISTER_LOCK:
        safe_json.write(os.path.join(html_dir, "sources.json"), {**page_sources(html_dir), name: url})


def page_name(url, urls, html_dir=None):
    """The file name research_tools.py fetch gives the page (several pages of one site get the path added)."""
    name = research_tools.site_name(url)
    if [research_tools.site_name(u) for u in urls].count(name) > 1:
        slug = re.sub(r"[^a-zA-Z0-9-]+", "-", urlparse(url).path.strip("/"))[:60].strip("-")
        name = f"{name}-{slug}" if slug else name
    if html_dir:  # another page of this site is saved under the name: this one gets its path, the first is kept
        known = page_sources(html_dir)
        mine = next((n for n, u in known.items() if u == url), None)
        if mine:
            return mine
        if known.get(name):
            slug = re.sub(r"[^a-zA-Z0-9-]+", "-", urlparse(url).path.strip("/"))[:60].strip("-") or "home"
            base, n = f"{research_tools.site_name(url)}-{slug}", 2
            name = base
            while name in known:
                name, n = f"{base}-{n}", n + 1
    return name


def fallback_fetch(out_dir, url):
    r = runner.run("brief", "research/research_tools.py", ["fetch", out_dir, url], os.path.dirname(out_dir) or ".")
    return r.exit_code, r.stdout + r.stderr


def html2text(out_dir, cwd, names=None):
    """names=None converts the whole html/ folder; else only those .html files (ISSUE-20: an old page must not overwrite its text)."""
    if names is None:
        return runner.run("brief", "research/research_tools.py",
                          ["html2text", os.path.join(out_dir, "html"), os.path.join(out_dir, "text")], cwd)
    import shutil
    tmp = os.path.join(out_dir, ".h2t-tmp")
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(os.path.join(tmp, "in"))
    for n in names:
        shutil.copyfile(os.path.join(out_dir, "html", n), os.path.join(tmp, "in", n))
    r = runner.run("brief", "research/research_tools.py", ["html2text", os.path.join(tmp, "in"), os.path.join(tmp, "out")], cwd)
    os.makedirs(os.path.join(out_dir, "text"), exist_ok=True)
    if os.path.isdir(os.path.join(tmp, "out")):
        for f in os.listdir(os.path.join(tmp, "out")):
            shutil.copyfile(os.path.join(tmp, "out", f), os.path.join(out_dir, "text", f))
    shutil.rmtree(tmp, ignore_errors=True)
    return r
