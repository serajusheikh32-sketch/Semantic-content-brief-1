"""LLM answers for the citation-analyst (Layer 3). Every answer, from any source, is written in the one answer-file
form citation_audit.py and aio_audit.py read (ENGINE, QUERY, ANSWER, S1 / CITED blocks), with MODEL, SURFACE and
FETCHED lines before ANSWER (the reader skips them). SURFACE says where the answer came from: `app` (copied from the
real app, or read in the user's own browser) or `api` (an API answer: a cross-check, not what a user sees).
The answer text is kept exactly as given: one S-line per sentence or list item, nothing reworded.
"""
import base64
import datetime
import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass, field

from server.engines import registry

ENGINE_NAMES = {"chatgpt": "ChatGPT", "openai": "ChatGPT", "gemini": "Gemini", "perplexity": "Perplexity",
                "dataforseo": "ChatGPT"}
OPENAI_MODEL = "gpt-4.1-mini"
GEMINI_MODEL = "gemini-3.8-flash"
PPLX_MODEL = "sonar"
MARK_RE = re.compile(r"\[(\d+)\]")


class EngineError(Exception):
    pass


@dataclass
class AnswerLine:
    text: str
    cited: list = field(default_factory=list)


@dataclass
class Answer:
    engine: str
    query: str
    model: str
    surface: str
    lines: list
    fetched: str = ""


def now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def spans(text):
    """(start, end, text) of every sentence or list item, in order; list items stay whole."""
    out, pos = [], 0
    for line in text.split("\n"):
        start_line = pos
        pos += len(line) + 1
        s = line.strip()
        if not s:
            continue
        off = start_line + (len(line) - len(line.lstrip()))
        if re.match(r"^(?:[-*•]|\d+[.)])\s", s):
            out.append((off, off + len(s), s))
            continue
        last = 0
        for m in re.finditer(r"(?<=[.!?])\s+(?=[A-Z0-9\"“(])", s):
            out.append((off + last, off + m.start(), s[last:m.start()]))
            last = m.end()
        out.append((off + last, off + len(s), s[last:]))
    return out


def _overlap(a0, a1, b0, b1):
    return min(a1, b1) > max(a0, b0)


def _lines_from_ranges(text, ranges):
    """ranges: [(start, end, [urls])] → one AnswerLine per sentence with the urls of every overlapping range."""
    lines = []
    for s0, s1, s in spans(text):
        urls = []
        for r0, r1, us in ranges:
            if _overlap(s0, s1, r0, r1):
                urls += [u for u in us if u not in urls]
        lines.append(AnswerLine(s, urls))
    return lines


def _lines_from_markers(text, links):
    lines = []
    for _, _, s in spans(text):
        urls = []
        for n in MARK_RE.findall(s):
            i = int(n) - 1
            if 0 <= i < len(links) and links[i] not in urls:
                urls.append(links[i])
        lines.append(AnswerLine(s, urls))
    return lines


def parse_pasted(engine, query, text, links=None, surface="app"):
    return Answer(ENGINE_NAMES.get(engine.lower(), engine), query, "", surface,
                  _lines_from_markers(text, links or []), now())


def from_gemini(resp, query):
    cand = (resp.get("candidates") or [{}])[0]
    text = "".join(p.get("text", "") for p in (cand.get("content") or {}).get("parts", []))
    gm = cand.get("groundingMetadata") or {}
    chunks = [(c.get("web") or {}).get("uri", "") for c in gm.get("groundingChunks", [])]
    ranges = [((s.get("segment") or {}).get("startIndex", 0), (s.get("segment") or {}).get("endIndex", 0),
               [chunks[i] for i in s.get("groundingChunkIndices", []) if i < len(chunks)])
              for s in gm.get("groundingSupports", [])]
    return Answer("Gemini", query, resp.get("modelVersion", GEMINI_MODEL), "api", _lines_from_ranges(text, ranges), now())


def from_perplexity(resp, query):
    text = ((resp.get("choices") or [{}])[0].get("message") or {}).get("content", "")
    links = resp.get("citations") or [r.get("url", "") for r in resp.get("search_results") or []]
    return Answer("Perplexity", query, resp.get("model", PPLX_MODEL), "api", _lines_from_markers(text, links), now())


def from_openai(resp, query):
    text, ranges = "", []
    for item in resp.get("output") or []:
        if item.get("type") != "message":
            continue
        for c in item.get("content") or []:
            if c.get("type") == "output_text":
                base = len(text)
                text += c.get("text", "")
                ranges += [(base + a.get("start_index", 0), base + a.get("end_index", 0), [a.get("url", "")])
                           for a in c.get("annotations") or [] if a.get("type") == "url_citation"]
    return Answer("ChatGPT", query, resp.get("model", OPENAI_MODEL), "api", _lines_from_ranges(text, ranges), now())


def from_dataforseo(resp, query, engine="ChatGPT"):
    """LLM Scraper result: the answer text and its annotations (each with the text it supports). The exact response
    form is checked on the first real call; a line no annotation covers stays uncited."""
    res = (((resp.get("tasks") or [{}])[0].get("result")) or [{}])[0]
    text, notes = "", []
    for it in res.get("items") or []:
        t = it.get("markdown") or it.get("text") or ""
        if t:
            text += ("\n" if text else "") + t
        notes += it.get("annotations") or []
    lines = []
    for _, _, s in spans(text):
        urls = [a.get("url") for a in notes if a.get("url") and a.get("text") and a["text"].strip() in s]
        lines.append(AnswerLine(s, list(dict.fromkeys(urls))))
    return Answer(engine, query, res.get("model", ""), "app", lines, now())


def write_answer_file(a, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    slug = re.sub(r"[^a-z0-9]+", "-", a.query.lower()).strip("-")[:60] or "answer"
    path = os.path.join(out_dir, f"{a.engine.lower()}-{slug}.txt")
    out = [f"ENGINE: {a.engine}", f"QUERY: {a.query}", f"MODEL: {a.model or 'not shown'}", f"SURFACE: {a.surface}",
           f"FETCHED: {a.fetched or now()}", "ANSWER:"]
    for i, ln in enumerate(a.lines, 1):
        out.append(f"S{i}: {ln.text}")
        if ln.cited:
            out.append("CITED: " + " ".join(ln.cited))
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")
    return path


def http_post(url, body, headers=None):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:  # the server says why (a retired model, no quota); its words reach the user
        try:
            msg = json.load(e)["error"]["message"]
        except (ValueError, KeyError, TypeError):
            msg = e.reason
        raise RuntimeError(f"HTTP {e.code}: {msg}") from None


def engine_row(engine):
    name = {"chatgpt": "openai"}.get(engine.lower(), engine.lower())
    row = next((e for e in registry.status() if e["name"] == name), None)
    if row is None or name not in ("gemini", "perplexity", "openai", "dataforseo"):
        raise EngineError("engine is gemini, perplexity, openai or dataforseo")
    return row


def fetch(engine, query, confirm_cost=False):
    """Answer from an API. Returns an Answer, or raises EngineError (off, or a paid call not yet confirmed)."""
    row = engine_row(engine)
    if row["state"] == "off":
        raise EngineError(f"off: set {' and '.join(row['env'])} ({row['text']})")
    if row["paid"] and not confirm_cost:
        raise EngineError(f"{row['name']} is paid: {row['cost']}. Call again with confirm_cost=True to spend it")
    env = os.environ
    if row["name"] == "gemini":
        url = (f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent"
               f"?key={env['GEMINI_API_KEY']}")
        return from_gemini(http_post(url, {"contents": [{"parts": [{"text": query}]}],
                                           "tools": [{"google_search": {}}]}), query)
    if row["name"] == "perplexity":
        return from_perplexity(http_post("https://api.perplexity.ai/chat/completions",
                                         {"model": PPLX_MODEL, "messages": [{"role": "user", "content": query}]},
                                         {"Authorization": f"Bearer {env['PERPLEXITY_API_KEY']}"}), query)
    if row["name"] == "openai":
        return from_openai(http_post("https://api.openai.com/v1/responses",
                                     {"model": OPENAI_MODEL, "tools": [{"type": "web_search"}], "input": query},
                                     {"Authorization": f"Bearer {env['OPENAI_API_KEY']}"}), query)
    auth = base64.b64encode(f"{env['DATAFORSEO_LOGIN']}:{env['DATAFORSEO_PASSWORD']}".encode()).decode()
    return from_dataforseo(http_post("https://api.dataforseo.com/v3/ai_optimization/chat_gpt/llm_scraper/live/advanced",
                                     [{"keyword": query, "location_code": 2840, "language_code": "en"}],
                                     {"Authorization": f"Basic {auth}"}), query)
