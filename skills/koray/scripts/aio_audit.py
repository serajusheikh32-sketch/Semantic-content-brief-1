#!/usr/bin/env python3
"""AI Overview audit: which cited page, which passage and which phrases each AI Overview sentence comes from.

Usage:
  python aio_audit.py aio.txt out.xlsx [--html URL=saved_page.html ...] [--json out.json]

aio.txt is written by the user from their own Google search (nothing here queries Google). Preferred form (U-108):
every AI Overview sentence (or block) with the links Google showed for it:

  QUERY: <main keyword>
  AIO:
  S1: <first sentence or block, copied as it appears>
  CITED: <link> <link>            (links may also follow on their own lines)
  S2: <next sentence or block>
  CITED: <link>
  S3: <a sentence Google showed without a link>   (no CITED line = uncited: an open slot, U-69)
  FANOUT:
  <optional: the fan-out queries, one per line>
  COMPETITORS:
  <optional: other ranking URLs to compare, one per line>

The older form still works: AIO: with the whole text, then one CITED: list for all sentences (each sentence is then matched
against every cited page). Copy each link as the AI Overview opens it, including any #:~:text= part.

Pages are fetched once each. A page that blocks the fetch can be saved from the browser (Ctrl+S, "Webpage, HTML only") and
passed with --html URL=file.html. The output workbook has five sheets: Sentences, Pattern, Pages, Phrases, Notes.
The JSON (--json) holds the same, including `pattern` — the counts that go to the brief's `aio_pattern` (U-108) — and the
per-sentence fields `ledger.py aio-import` copies onto the AI Overview items: cited_urls, match_type, source_format,
source_position, numbers_not_in_source, drift_hint.

How a sentence is matched (method of Google's generative-summary patent US11769017B1, done with words instead of embeddings):
every page is cut into passages (paragraphs, list items, table rows, each with its heading path); each AIO sentence is scored
against every passage by TF-IDF cosine similarity plus shared numbers; the best passage on each cited page is kept. A link with
a #:~:text= fragment is Google's own highlight of the cited passage and is reported as such. Scores are an estimate of which
passage the sentence came from, not proof: Google does not publish which words it took.
"""
import html
import json
import math
import os
import re
import sys
import urllib.parse
import urllib.request
from html.parser import HTMLParser

MATCH, WEAK = 0.35, 0.25  # cosine thresholds: skill thresholds, tuned by eye, not from Google
# match_type (U-108), skill thresholds from the 2026-10-17 study of 5 AI Overviews: longest run of identical words with the
# passage, or the share of the sentence's content words found in the passage and the two blocks after it.
COPY_RUN, COPY_COV, CLOSE_RUN, CLOSE_COV, PARA_COV = 8, 0.85, 5, 0.6, 0.4
TOP, MIDDLE = 0.34, 0.67   # position thirds of the main content (skill thresholds)
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Safari/537.36"
STOP = set("""a an the of and or in on for to with at by from is are was were be been being it its this that these those as
into than then so such can could may might will would should do does did has have had not no yes but if about over under
up down out per each any all most more less very also only just your you we our their they them he she his her i my me""".split())
BLOCK_TAGS = {"p", "li", "td", "th", "dd", "dt", "blockquote", "figcaption", "summary"}
HEAD_TAGS = {"h1", "h2", "h3", "h4", "h5", "h6"}
SKIP_TAGS = {"script", "style", "noscript", "svg", "nav", "footer", "header", "form", "aside", "template", "iframe"}
FOLD_WORDS = 250  # "above the fold" proxy in fetch order: the first 250 words of main text (skill threshold)
# readers' comment sections (WordPress #comments, .comment-list, Disqus …) are not the page's own text
COMMENT_TOKENS = {"comment", "comments", "comment-list", "commentlist", "comments-area", "comment-respond", "comment-body",
                  "disqus_thread", "respond", "wpdiscuz", "wpd-thread-list", "wp-block-comments", "wp-block-comment-template"}
# a footer written as a div/section (class or id), not the <footer> tag: its words must not count in the page's positions
FOOTER_TOKENS = {"footer", "site-footer", "page-footer"}
VOID_TAGS ={"br", "img", "hr", "meta", "link", "input", "source", "wbr", "area", "col", "embed", "param", "track"}


# ---------- input ----------

URL_RE = re.compile(r"https?://\S+")
S_RE = re.compile(r"^S(\d+)\s*[:.)-]\s*(.*)$", re.I)
TRAILER_LABELS = ("SOURCES LISTED", "ALL SOURCES")  # shortcut: only the labels seen so far; add new ones here


def read_input(path):
    """Read aio.txt. `groups` holds each S-block with its own cited links (empty list = uncited); without S-blocks,
    `groups` is empty and the whole AIO text is matched against the one CITED list (older form)."""
    sec, data = None, {"query": "", "engine": "", "aio": [], "cited": [], "competitors": [], "fanout": [], "groups": []}
    cur = None  # the S-block being read
    for raw in open(path, encoding="utf-8-sig"):
        line = raw.rstrip("\n")
        s = line.strip()
        up = s.upper()
        if up.startswith("QUERY:"):
            data["query"] = s.split(":", 1)[1].strip(); sec = None; continue
        if up.startswith("ENGINE:"):  # citation_audit.py (U-207): the same file form for every answer engine
            data["engine"] = s.split(":", 1)[1].strip(); sec = None; continue
        if up in ("AIO:", "ANSWER:", "COMPETITORS:", "FANOUT:", "FAN-OUT:"):
            if up in ("AIO:", "ANSWER:"):
                data["form"] = up  # ISSUE-22: citation_audit.py names an AIO: file without ENGINE: as Google AI Overview
            sec ="aio" if up == "ANSWER:" else up[:-1].lower().replace("-", ""); cur = None; continue
        if up.startswith(TRAILER_LABELS):  # ISSUE-01: source lists after the answer belong to no sentence
            sec = None; cur = None; continue
        if up.startswith("CITED:"):
            # "CITED: none [chip -> url]": the chip is a note, not a citation
            links = [] if s.split(":", 1)[1].strip().lower().startswith("none") else URL_RE.findall(s)
            if sec in ("aio", "aio-cited") and cur is not None:
                cur["cited"] += links; sec = "aio-cited"
            else:
                data["cited"] += links; sec = "cited"
            continue
        m = S_RE.match(s) if sec in ("aio", "aio-cited") else None
        if m:
            cur = {"n": int(m.group(1)), "text": m.group(2).strip(), "cited": []}
            data["groups"].append(cur); sec = "aio"; continue
        if sec == "aio-cited":
            links = URL_RE.findall(s)
            if links and cur is not None:
                cur["cited"] += links; continue
            if s:
                sec = "aio"  # text after the links belongs to the same block (a list item continued)
        if sec == "aio":
            if cur is not None:
                if s:
                    cur["text"] = (cur["text"] + "\n" + line).strip()
            else:
                data["aio"].append(line)
        elif sec in ("cited", "competitors", "fanout") and s and not s.startswith("#"):
            data[sec].append(s)
    if data["groups"]:
        data["aio"] = [g["text"] for g in data["groups"]]
        data["cited"] = list(dict.fromkeys(data["cited"] + [u for g in data["groups"] for u in g["cited"]]))
    data["aio_text"] = "\n".join(data["aio"]).strip()
    return data


ABBREV = re.compile(r"(?:^|\s)(?:vs|e\.g|i\.e|approx|Mt|St|Dr|Mr|Mrs|Ms)\.$", re.I)  # never ends a sentence (ISSUE-64)


def split_line(p):
    """One line cut at . ! ? but never after an ABBREV word; ledger.py's plain-text path uses it too (ISSUE-156)."""
    merged = []
    for x in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"“(])", p):
        if merged and ABBREV.search(merged[-1]):
            merged[-1] += " " + x
        else:
            merged.append(x)
    return merged


def split_sentences(text):
    out, lead = [], ""
    for para in re.split(r"\n+", text):
        p = re.sub(r"^\s*(?:[-*•▪◦]|\d+[.)])\s*", "", para).strip()
        if not p:
            continue
        merged = split_line(p)
        if lead:  # ISSUE-64: a lead-in ending in ':' stays with the sentence it leads into
            merged[0], lead = lead + " " + merged[0], ""
        if merged[-1].rstrip().endswith(":"):
            lead = merged.pop().strip()
        out += [x.strip() for x in merged if len(x.strip()) > 2]
    if len(lead) > 2:
        out.append(lead)
    return out


# ---------- text fragments (#:~:text=) ----------

def text_fragments(url):
    """Google's highlight of the cited passage: #:~:text=[prefix-,]start[,end][,-suffix]."""
    if "#:~:text=" not in url:
        return []
    frag = url.split("#:~:", 1)[1]
    out = []
    for d in frag.split("&"):
        if not d.startswith("text="):
            continue
        parts = [urllib.parse.unquote(x) for x in d[5:].split(",")]
        parts = [x for x in parts if not (x.endswith("-") or x.startswith("-"))]  # drop prefix-/-suffix context
        if parts:
            out.append(" … ".join(parts))
    return out


def clean_url(url):
    return url.split("#", 1)[0]


# ---------- page parsing ----------

class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.skip = 0
        self.stack, self.skip_idx = [], []  # open tags; stack index of each open skip tag
        self.heads = {}          # level -> text
        self.cur = None          # (tag, [text])
        self.cur_head = None
        self.blocks = []         # dict(type, text, heading_path, words_before)
        self.words = 0
        self.title = ""
        self.in_title = False
        self.ld = []
        self.in_ld = False
        self.ld_buf = []
        self.elements = []       # (words_before, element) for the fold proxy
        self.counts = {"table": 0, "ul": 0, "ol": 0, "img": 0, "form": 0, "button": 0, "iframe": 0, "video": 0}
        self.cskip, self.cskip_tag = 0, None  # readers' comments are not the page's content
        self.h1_hdr = False  # ISSUE-102: an H1 inside the page's <header> is still the page's H1
        self.hdr_block = None  # ISSUE-159: ...but only while no H1 outside the header is found

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if self.cskip:  # inside a readers' comment section: count only the same tag name (robust to unclosed tags)
            if tag == self.cskip_tag:
                self.cskip += 1
            return
        if tag not in VOID_TAGS and tag not in ("html", "body", "main") and \
                (COMMENT_TOKENS | FOOTER_TOKENS) & {t.lower() for k in ("id", "class") for t in str(a.get(k) or "").split()}:
            self.cskip, self.cskip_tag = 1, tag
            return
        if tag == "script" and (a.get("type") or "").lower() == "application/ld+json":
            self.in_ld, self.ld_buf = True, []
            return
        if tag not in VOID_TAGS:
            self.stack.append(tag)
        if tag in self.counts:
            self.counts[tag] += 1
            label = {"ul": "list", "ol": "list"}.get(tag, tag)
            self.elements.append((self.words, label))
        if tag in SKIP_TAGS:
            if tag in ("form",):
                self.elements.append((self.words, "form"))
            self.skip_idx.append(len(self.stack) - 1)
            self.skip = len(self.skip_idx)
            return
        if tag == "title":
            self.in_title = True
        if tag == "h1" and self.skip and all(self.stack[k] == "header" for k in self.skip_idx):
            self.h1_hdr, self.cur_head = True, (tag, [])
            return
        if self.skip:
            return
        if tag in HEAD_TAGS:
            self.cur_head = (tag, [])
        elif tag in BLOCK_TAGS and self.cur is None:
            self.cur = (tag, [])
        elif tag == "br" and self.cur:
            self.cur[1].append(" ")

    def handle_endtag(self, tag):
        if self.cskip:
            if tag == self.cskip_tag:
                self.cskip -= 1
            return
        if tag == "script" and self.in_ld:
            self.in_ld = False
            self.ld.append("".join(self.ld_buf))
            return
        if self.h1_hdr and tag in ("h1", "header"):  # ISSUE-159: an unclosed header H1 ends with its header
            self.h1_hdr = False
            if "h1" in self.stack:
                del self.stack[len(self.stack) - 1 - self.stack[::-1].index("h1"):]
            text = norm_space("".join(self.cur_head[1]))
            if text:
                self.heads = {1: text}
                self.hdr_block = {"type": "h1", "text": text, "heading": "", "words_before": self.words}
                self.blocks.append(self.hdr_block)
                self.words += len(text.split())
            self.cur_head = None
            if tag == "h1":
                return
        if tag in self.stack:  # a close ends everything opened inside it, so an unclosed skip tag cannot swallow the page
            i = len(self.stack) - 1 - self.stack[::-1].index(tag)
            del self.stack[i:]
            self.skip_idx = [k for k in self.skip_idx if k < i]
            was, self.skip = self.skip, len(self.skip_idx)
            if tag in SKIP_TAGS or was:
                return
        elif tag in SKIP_TAGS:
            return
        if tag == "title":
            self.in_title = False
        if self.skip:
            return
        if self.cur_head and tag == self.cur_head[0]:
            text = norm_space("".join(self.cur_head[1]))
            if text and tag == "h1" and self.hdr_block in self.blocks:  # the main H1 replaces the site header's
                self.drop_header_h1()
            if text:
                lvl = int(tag[1])
                self.heads = {k: v for k, v in self.heads.items() if k < lvl}
                self.heads[lvl] = text
                self.blocks.append({"type": tag, "text": text, "heading": self.path(exclude=lvl), "words_before": self.words})
                self.words += len(text.split())
            self.cur_head = None
        elif self.cur and tag == self.cur[0]:
            text = norm_space("".join(self.cur[1]))
            if len(text.split()) >= 3:
                kind = {"li": "list item", "td": "table cell", "th": "table cell"}.get(tag, "paragraph")
                self.blocks.append({"type": kind, "text": text, "heading": self.path(), "words_before": self.words})
                self.words += len(text.split())
            self.cur = None

    def handle_data(self, data):
        if self.cskip:
            return
        if self.in_ld:
            self.ld_buf.append(data); return
        if self.in_title:
            self.title += data
        if self.skip and not self.h1_hdr:
            return
        if self.cur_head:
            self.cur_head[1].append(data)
        elif self.cur:
            self.cur[1].append(data)

    def drop_header_h1(self):
        b, n = self.hdr_block, len(self.hdr_block["text"].split())
        i = self.blocks.index(b)
        del self.blocks[i]
        for x in self.blocks[i:]:
            x["words_before"] -= n
            x["heading"] = x["heading"].replace(f"H1: {b['text']} > ", "").replace(f"H1: {b['text']}", "")
        self.elements = [(w - n if w > b["words_before"] else w, el) for w, el in self.elements]
        self.words -= n
        self.heads = {k: v for k, v in self.heads.items() if k != 1}
        self.hdr_block = None

    def path(self, exclude=None):
        return " > ".join(f"H{k}: {v}" for k, v in sorted(self.heads.items()) if k != exclude)


def norm_space(s):
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


def schema_types(ld_list):
    types = []
    for raw in ld_list:
        types += re.findall(r'"@type"\s*:\s*"([^"]+)"', raw)
    return sorted(set(types))


def fetch(url, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read(4_000_000)
        enc = r.headers.get_content_charset() or "utf-8"
    return raw.decode(enc, errors="replace")


def load_page(url, saved):
    src = clean_url(url)
    try:
        if src in saved:
            text, how = open(saved[src], encoding="utf-8", errors="replace").read(), "saved file"
        else:
            text, how = fetch(src), "fetched"
    except Exception as e:  # noqa: BLE001 — any fetch failure is reported, never fatal
        return {"url": src, "status": f"not read: {type(e).__name__} {str(e)[:80]} — save the page and pass --html {src}=file.html", "blocks": []}
    p = PageParser()
    p.feed(text)
    if p.words == 0:
        return {"url": src, "status": "not read: 0 words from the saved file/fetch — check the HTML, pass a text copy", "title": norm_space(p.title),
                "blocks": [], "words": 0, "h1": "", "headings": 0, "counts": p.counts, "schema": schema_types(p.ld), "fold": [],
                "words_before_first_h2": None}
    first_h2 = next((b["words_before"] for b in p.blocks if b["type"] == "h2"), None)
    fold = sorted({el for w, el in p.elements if w <= FOLD_WORDS})
    return {"url": src, "status": how, "title": norm_space(p.title), "blocks": p.blocks, "words": p.words,
            "h1": next((b["text"] for b in p.blocks if b["type"] == "h1"), ""),
            "headings": sum(1 for b in p.blocks if b["type"].startswith("h")),
            "counts": p.counts, "schema": schema_types(p.ld), "fold": fold,
            "words_before_first_h2": first_h2}


# ---------- scoring ----------

def stem(w):
    for suf in ("ing", "edly", "ed", "es", "s"):
        if len(w) > 4 and w.endswith(suf):
            return w[: -len(suf)]
    return w


def tokens(s):
    return [stem(w) for w in re.findall(r"[a-z0-9]+(?:[.,][0-9]+)?", s.lower()) if w not in STOP]


def numbers(s):
    return set(re.sub(r"[,\s]", "", n) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", s))


def ngrams(words, n):
    return {" ".join(words[i:i + n]) for i in range(len(words) - n + 1)}


def shared_phrases(a, b, nmin=3):
    """Word sequences of nmin+ words that appear in both texts (stop words kept), longest first, no phrase inside another."""
    wa = re.findall(r"[a-z0-9]+(?:[.,][0-9]+)?", a.lower())
    wb = " " + " ".join(re.findall(r"[a-z0-9]+(?:[.,][0-9]+)?", b.lower())) + " "
    found = []
    for n in range(min(len(wa), 12), nmin - 1, -1):
        for g in ngrams(wa, n):
            if f" {g} " in wb and not any(g in f for f in found):
                if not all(w in STOP for w in g.split()):
                    found.append(g)
    return found


def build_index(pages):
    docs = []
    for pi, pg in enumerate(pages):
        bl = pg["blocks"]
        # a table-of-contents entry repeats a heading of the page ('5 Can I …?'): navigation, never the cited passage
        heads = {" ".join(plain_words(b["text"])) for b in bl if b["type"].startswith("h")}
        for bi, b in enumerate(bl):
            if b["type"].startswith("h"):
                continue
            if b["type"] == "list item" and " ".join(plain_words(re.sub(r"^\s*[\d.]+\s+", "", b["text"]))) in heads:
                continue
            nxt = bl[bi + 1]["text"] if bi + 1 < len(bl) and not bl[bi + 1]["type"].startswith("h") else ""
            docs.append({"page": pi, "block": bi, "text": b["text"], "window": (b["text"] + " " + nxt).strip(), "tok": tokens(b["text"])})
    df = {}
    for d in docs:
        for t in set(d["tok"]):
            df[t] = df.get(t, 0) + 1
    n = max(1, len(docs))
    idf = {t: math.log((n + 1) / (c + 0.5)) for t, c in df.items()}
    for d in docs:
        d["vec"] = tfidf(d["tok"], idf)
    return docs, idf


def tfidf(tok, idf):
    v = {}
    for t in tok:
        v[t] = v.get(t, 0) + idf.get(t, math.log(2))
    norm = math.sqrt(sum(x * x for x in v.values())) or 1
    return {t: x / norm for t, x in v.items()}


def cosine(a, b):
    if len(a) > len(b):
        a, b = b, a
    return sum(x * b.get(t, 0) for t, x in a.items())


def score(sentence_vec, sentence_nums, d):
    s = cosine(sentence_vec, d["vec"])
    if sentence_nums:
        s += 0.1 * len(sentence_nums & numbers(d["window"])) / len(sentence_nums)
    return round(s, 3)


# ---------- word-level match (U-108) ----------

def plain_words(s):
    """Words with stop words kept and numbers normalised (1,250 -> 1250), for runs of identical words."""
    s = re.sub(r"(\d),(\d{3})", r"\1\2", s.lower().replace("–", "-").replace("—", "-").replace("’", "'"))
    return re.findall(r"[a-z]+|\d+(?:\.\d+)?%?", s)


def content_set(s):
    return {w for w in plain_words(s) if w not in STOP}


def longest_run(a, b):
    """Longest run of identical consecutive words shared by word lists a and b, and the run itself."""
    pos = {}
    for j, w in enumerate(b):
        pos.setdefault(w, []).append(j)
    best, end, prev = 0, 0, {}
    for i, w in enumerate(a):
        cur = {}
        for j in pos.get(w, ()):
            cur[j] = prev.get(j - 1, 0) + 1
            if cur[j] > best:
                best, end = cur[j], i
        prev = cur
    return best, " ".join(a[end - best + 1: end + 1]) if best else ""


def match_type(run, cov):
    if run >= COPY_RUN or cov >= COPY_COV:
        return "copy"
    if run >= CLOSE_RUN or cov >= CLOSE_COV:
        return "close"
    return "paraphrase" if cov >= PARA_COV else "abstract"


def section_of(frac):
    return "top" if frac < TOP else "middle" if frac < MIDDLE else "bottom"


def zone_of(blocks, bi):
    """2026-11-13 (the user's request): where the passage sits in the page's structure, apart from the thirds.
    'intro (under H1)' = after the H1 and before the first H2 or deeper heading; 'before H1'; else 'body'."""
    h1 = next((i for i, x in enumerate(blocks) if x["type"] == "h1"), None)
    if h1 is None:
        return "no H1 on the page"
    if bi < h1:
        return "before H1"
    nxt = next((i for i in range(h1 + 1, len(blocks)) if re.fullmatch(r"h[2-6]", blocks[i]["type"])), len(blocks))
    return "intro (under H1)" if bi < nxt else "body"


_UNITS = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
                                     "sixteen seventeen eighteen nineteen".split())}
_UNITS.update({w: 20 + 10 * i for i, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split())})
_SCALE = {"hundred": 100, "thousand": 1000, "million": 1000000}


def words_to_numbers(s):
    """'forty-five hundred' -> {'4500'}. shortcut: a run counts only if it holds a scale word or a value of 10+,
    so 'one of the' is no number; upgrade if bare small number words must be matched too."""
    out, run = set(), []

    def flush():
        total = cur = 0
        for w in run:
            if w in _SCALE and w != "hundred":
                total, cur = total + max(cur, 1) * _SCALE[w], 0
            elif w == "hundred":
                cur = max(cur, 1) * 100
            else:
                cur += _UNITS[w]
        if run and any(w in _SCALE or _UNITS[w] >= 10 for w in run):
            out.add(str(total + cur))
        run.clear()
    for w in re.findall(r"[a-z]+", s.lower()):
        if w in _UNITS or w in _SCALE:
            run.append(w)
        elif not (w == "and" and run):
            flush()
    flush()
    return out


def norm_numbers(s):
    return set(re.findall(r"\d+(?:\.\d+)?", re.sub(r"(\d),(\d{3})", r"\1\2", s))) | words_to_numbers(s)


def block_details(page, bi, sentence):
    """Format, position, heading and wording facts of the best block (with the two blocks after it as its passage)."""
    bl = page["blocks"]
    b = bl[bi]
    nxt = [x for x in bl[bi + 1: bi + 3] if not x["type"].startswith("h")]
    window = " ".join([b["text"]] + [x["text"] for x in nxt])
    cs = content_set(sentence)
    cov = round(len(cs & content_set(window)) / max(1, len(cs)), 2)
    run, run_text = longest_run(plain_words(sentence), plain_words(" ".join(x["text"] for x in page["blocks"])))
    last_head = b["heading"].split(" > ")[-1] if b["heading"] else ""
    frac = b["words_before"] / max(1, page["words"])
    miss = sorted(norm_numbers(sentence) - norm_numbers(window), key=float)
    return {"match_type": match_type(run, cov), "coverage": cov, "longest_run": run, "run_text": run_text,
            "source_format": b["type"], "source_position": section_of(frac), "position_pct": round(100 * frac),
            "page_zone": zone_of(bl, bi),
            "question_heading": "yes" if last_head.rstrip().endswith("?") else "no",
            "first_after_heading": "yes" if bi > 0 and bl[bi - 1]["type"].startswith("h") else "no",
            "numbers_not_in_source": ", ".join(miss),
            "drift_hint": (f"numbers not in the cited passage: {', '.join(miss)} — check: two sources' ranges joined, the top of a "
                           f"range taken, a number changed or not on the page (U-109)") if miss else ""}


def pattern_summary(rows, pages):
    """Counts over the sentences with a match (the brief's aio_pattern, U-108) and the cited pages' own format mix."""
    ok = [r for r in rows if r.get("verdict") in ("match", "weak match") and r.get("source_format")]
    cnt = lambda key: {k: sum(1 for r in ok if r.get(key) == k) for k in sorted({r.get(key) for r in ok})}  # noqa: E731
    words = {}
    for p in pages:
        if p.get("role") != "cited":
            continue
        for b in p.get("blocks", []):
            t = "heading" if b["type"].startswith("h") else b["type"]
            words[t] = words.get(t, 0) + len(b["text"].split())
    total = sum(words.values()) or 1
    fmt, pos = cnt("source_format"), cnt("source_position")
    n = len(ok)
    style = []
    if n:
        top_fmt = max(fmt, key=fmt.get)
        style.append(f"{fmt.get(top_fmt, 0)} of {n} matched passages were a {top_fmt}; the cited pages hold "
                     f"{round(100 * words.get(top_fmt, 0) / total)}% of their words in that format")
        style.append(f"{pos.get('top', 0)} of {n} sat in the top third of the page, {pos.get('middle', 0)} in the middle, "
                     f"{pos.get('bottom', 0)} at the bottom")
        style.append(f"{sum(1 for r in ok if r.get('page_zone') == 'intro (under H1)')} of {n} came from the intro right under "
                     f"the H1, before the first H2")
        style.append(f"{sum(1 for r in ok if r.get('question_heading') == 'yes')} of {n} under a question heading; "
                     f"{sum(1 for r in ok if r.get('first_after_heading') == 'yes')} were the first block after their heading")
    return {"sentences": len(rows), "matched": n, "format": fmt, "position": pos, "match_type": cnt("match_type"),
            "question_heading": sum(1 for r in ok if r.get("question_heading") == "yes"),
            "first_after_heading": sum(1 for r in ok if r.get("first_after_heading") == "yes"),
            "drift_flags": sum(1 for r in rows if r.get("numbers_not_in_source")),
            "cited_pages_word_share": {k: f"{round(100 * v / total)}%" for k, v in sorted(words.items())},
            "style": style}


# ---------- audit ----------

def audit(data, saved):
    cited = [u for u in data["cited"] if u.startswith("http")]
    comp = [u for u in data["competitors"] if u.startswith("http") and clean_url(u) not in {clean_url(c) for c in cited}]
    urls = list(dict.fromkeys(clean_url(u) for u in cited + comp))
    pages = [load_page(u, saved) for u in urls]
    role = {clean_url(u): "cited" for u in cited}
    for p in pages:
        p["role"] = role.get(p["url"], "competitor")
    frags = {}
    for u in cited:
        for f in text_fragments(u):
            frags.setdefault(clean_url(u), []).append(f)
    docs, idf = build_index(pages)
    by_url = {p["url"]: pi for pi, p in enumerate(pages)}
    # each sentence with its own cited links (S-blocks) or, in the older form, with all cited links
    units = []
    if data.get("groups"):
        for g in data["groups"]:
            own = [clean_url(u) for u in g["cited"]]
            for s in split_sentences(g["text"]):
                units.append((s, own, g["n"]))
    else:
        units = [(s, None, None) for s in split_sentences(data["aio_text"])]
    rows = []
    for si, (s, own, gn) in enumerate(units, 1):
        sv, sn = tfidf(tokens(s), idf), numbers(s)
        best_per_page = {}
        for d in docs:
            sc = score(sv, sn, d)
            if sc > best_per_page.get(d["page"], (0, None))[0]:
                best_per_page[d["page"]] = (sc, d)
        ranked = sorted(best_per_page.items(), key=lambda kv: -kv[1][0])
        allowed = {by_url[u] for u in own if u in by_url} if own is not None else {pi for pi, p in enumerate(pages) if p["role"] == "cited"}
        best_cited = next(((pi, v) for pi, v in ranked if pi in allowed), None)
        best_any = ranked[0] if ranked else None
        top3 = [(pi, v[0]) for pi, v in ranked if pi in allowed][:3]
        row = {"n": si, "block": gn if gn is not None else "", "sentence": s, "numbers": ", ".join(sorted(sn)),
               "cited_urls": " ".join(own) if own is not None else "",
               "cited": ("yes" if own else "no") if own is not None else "",
               "top_3_cited": "; ".join(f"{pages[pi]['url']} ({sc})" for pi, sc in top3)}
        blocked = [u for u in (own or []) if u in by_url and not pages[by_url[u]]["blocks"]]
        if best_cited:
            pi, (sc, d) = best_cited
            b = pages[pi]["blocks"][d["block"]]
            row.update({"source": pages[pi]["url"], "score": sc,
                        "verdict": "match" if sc >= MATCH else ("weak match" if sc >= WEAK else "no cited passage found"),
                        "passage": d["window"][:1500], "heading": b["heading"], "format": b["type"],
                        "position": f"{b['words_before']} words into the page ({round(100 * b['words_before'] / max(1, pages[pi]['words']))}%)",
                        "shared_phrases": "; ".join(shared_phrases(s, d["window"])[:8]),
                        "numbers_on_page": ", ".join(sorted(sn & numbers(d["window"]))),
                        "google_highlight": " | ".join(f for f in frags.get(pages[pi]["url"], []) if cosine(sv, tfidf(tokens(f), idf)) >= WEAK)})
            row.update(block_details(pages[pi], d["block"], s))
        else:
            row.update({"source": "", "score": 0, "verdict": "no cited passage found"})
            if own is not None and own and len(blocked) == len(own):
                row.update({"match_type": "blocked", "source_format": "blocked", "source_position": "blocked",
                            "note": "every cited page of this sentence could not be read — save it and pass --html URL=file.html"})
        if best_any and pages[best_any[0]]["role"] == "competitor" and best_any[1][0] > row.get("score", 0) + 0.05:
            row["better_on_competitor"] = f"{pages[best_any[0]]['url']} ({best_any[1][0]})"
        if row["verdict"] == "no cited passage found" and not row.get("note"):
            row["note"] = "No cited page states this clearly: an open slot (U-69) — or the source was not in the list, or not read."
        if row["verdict"] == "no cited passage found" and row.get("match_type") != "blocked":
            row.setdefault("match_type", "none"); row.setdefault("source_format", "none"); row.setdefault("source_position", "none")
        rows.append(row)

    support = {}
    for r in rows:
        if r.get("verdict") in ("match", "weak match"):
            support.setdefault(r["source"], []).append(str(r["n"]))
    page_rows = []
    for p in pages:
        page_rows.append({"url": p["url"], "role": p["role"], "status": p["status"], "title": p.get("title", ""), "h1": p.get("h1", ""),
                          "words": p.get("words", 0), "headings": p.get("headings", 0),
                          "supports_sentences": ", ".join(support.get(p["url"], [])),
                          "google_highlights": " | ".join(frags.get(p["url"], [])),
                          "first_h2_after_words": p.get("words_before_first_h2"),
                          "above_fold_fetch_order": ", ".join(p.get("fold", [])),
                          "tables": p.get("counts", {}).get("table", 0), "lists": p.get("counts", {}).get("ul", 0) + p.get("counts", {}).get("ol", 0),
                          "images": p.get("counts", {}).get("img", 0), "forms": p.get("counts", {}).get("form", 0),
                          "buttons": p.get("counts", {}).get("button", 0), "schema": ", ".join(p.get("schema", []))})

    phrase_rows = []
    aio_words = re.findall(r"[a-z0-9]+(?:[.,][0-9]+)?", data["aio_text"].lower())
    seen = set()
    for n in (4, 3, 2):
        for g in sorted(ngrams(aio_words, n)):
            if g in seen or all(w in STOP for w in g.split()) or any(g in s for s in seen):
                continue
            on = [p["url"] for p in pages if p["blocks"] and f" {g} " in " " + " ".join(re.findall(r"[a-z0-9]+(?:[.,][0-9]+)?", " ".join(b["text"] for b in p["blocks"]).lower())) + " "]
            cited_on = [u for u in on if role.get(u) == "cited"]
            if on:
                seen.add(g)
                phrase_rows.append({"phrase": g, "words": n, "cited_pages_with_it": len(cited_on), "competitor_pages_with_it": len(on) - len(cited_on),
                                    "pages": " | ".join(on)})
    phrase_rows.sort(key=lambda r: (-r["cited_pages_with_it"], -r["words"], r["phrase"]))
    return {"query": data["query"], "sentences": rows, "pages": page_rows, "phrases": phrase_rows,
            "pattern": pattern_summary(rows, pages), "fanout": data.get("fanout", []),
            "per_sentence_citations": bool(data.get("groups"))}


# ---------- output ----------

NOTES = [
    "How to read this audit",
    "Sentences: each AI Overview sentence, the cited page whose passage is closest to it, the passage, its heading, its format and its position on the page.",
    "score: TF-IDF cosine between sentence and passage plus shared numbers; match >= 0.35, weak match >= 0.25 (skill thresholds, not Google's).",
    "google_highlight: the #:~:text= part of the cited link — Google's own pointer to the cited passage, when the link had one.",
    "no cited passage found: no cited page states the sentence clearly. Treat it as an open slot (U-69) after checking the source was read.",
    "better_on_competitor: a competitor page states the sentence more closely than any cited page — a page Google did not pick.",
    "Pages: words, headings, tables, lists, forms, buttons, schema types; above_fold_fetch_order lists what appears in the first 250 words of HTML order.",
    "HTML order is not the rendered layout. For the real above-the-fold view, take a screenshot (U-67 method: screenshot > browser > fetch order).",
    "Phrases: word sequences of the AI Overview found on the pages; phrases found on many cited pages are the consensus wording.",
    "Checked on 4 real AI Overviews (2026-10-14): the page Google linked to a block was the top word match for only 3 of 18 blocks and in the top 3 for 10 of 18 — Google rewrites and merges sources, so read top_3_cited, not only source.",
    "Limits: Google does not say which words it took; this is a lexical estimate. AI Overviews change by place, time and person — run the query 2-3 times.",
    "Next step in the koray skill: Step 3 item 8 — each sentence becomes entity | attribute | value with corroboration, cited yes/no and sources_confirming (U-31, U-69, U-80).",
    "U-108: with S1:/CITED: blocks each sentence is matched only against its own cited pages. match_type: copy (8+ identical words in a row, "
    "or 85%+ of the sentence's content words in the passage and the two blocks after it), close (5+ / 60%+), paraphrase (40%+), abstract "
    "(less) — skill thresholds from the 2026-10-17 study. source_position: top / middle / bottom third of the main content (header, nav, "
    "footer, aside and forms removed).",
    "U-109: numbers_not_in_source lists the sentence's numbers that its cited passage does not hold — Google joined two ranges, took the top "
    "of a range, changed a number or stated one no page gives. Record `drift` on the item; the page states the verified value, never the AI "
    "Overview's.",
    "Pattern sheet: the counts that go to the brief's aio_pattern; they set the Passage style (U-106 value in a sentence, U-107 early, "
    "U-111 label + sentence). Compare them with the cited pages' own word share per format before reading them as a preference.",
    "Then: python ledger.py aio-import <ledger.json> --name \"<AI Overview source>\" <this audit's JSON> copies the per-sentence fields onto "
    "the ledger's AI Overview items (K142, K143).",
]


def write_xlsx(res, out):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    wb = Workbook()
    pat = res.get("pattern") or {}
    pat_rows = [{"measure": k, "value": json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v}
                for k, v in pat.items() if k != "style"] + [{"measure": "style", "value": s} for s in pat.get("style", [])]
    sheets = [("Sentences", res["sentences"], ["n", "block", "sentence", "cited", "cited_urls", "verdict", "score", "match_type", "coverage",
                                               "longest_run", "run_text", "source", "top_3_cited", "heading", "question_heading",
                                               "first_after_heading", "format", "source_format", "position", "position_pct",
                                               "source_position", "page_zone", "passage", "shared_phrases", "numbers", "numbers_on_page",
                                               "numbers_not_in_source", "drift_hint", "google_highlight", "better_on_competitor", "note"]),
              ("Pattern", pat_rows, ["measure", "value"]),
              ("Pages", res["pages"], ["url", "role", "status", "title", "h1", "words", "headings", "supports_sentences", "google_highlights",
                                       "first_h2_after_words", "above_fold_fetch_order", "tables", "lists", "images", "forms", "buttons", "schema"]),
              ("Phrases", res["phrases"], ["phrase", "words", "cited_pages_with_it", "competitor_pages_with_it", "pages"])]
    first = True
    for title, rows, cols in sheets:
        ws = wb.active if first else wb.create_sheet(title)
        ws.title, first = title, False
        ws.append(cols)
        for c in ws[1]:
            c.font = Font(bold=True, color="FFFFFF"); c.fill = PatternFill("solid", fgColor="1F3864")
        for r in rows:
            ws.append([safe(r.get(c, "")) for c in cols])
        for row in ws.iter_rows(min_row=2):
            for c in row:
                c.alignment = Alignment(wrap_text=True, vertical="top")
                if c.data_type == "f":
                    c.data_type = "s"
        from openpyxl.utils import get_column_letter
        for i, c in enumerate(cols):
            ws.column_dimensions[get_column_letter(i + 1)].width = 60 if c in ("sentence", "passage", "pages", "heading", "value") else 18
        ws.freeze_panes = "B2"
    ws = wb.create_sheet("Notes")
    ws.append([f"Query: {res['query']}"])
    for line in NOTES:
        ws.append([line])
    ws.column_dimensions["A"].width = 140
    wb.save(out)


def safe(v):
    s = "" if v is None else v
    if isinstance(s, str) and s[:1] in ("=", "+", "-", "@"):
        s = "'" + s  # text from web pages is never turned into a spreadsheet formula
    return s


def main(argv):
    if len(argv) < 3:
        print(__doc__); return 2
    saved, jpath = {}, None
    i = 3
    while i < len(argv):
        if argv[i] == "--html" and i + 1 < len(argv):
            u, f = argv[i + 1].rsplit("=", 1); saved[clean_url(u)] = f; i += 2  # last "=": the URL may hold "?a=b"
        elif argv[i] == "--json" and i + 1 < len(argv):
            jpath = argv[i + 1]; i += 2
        else:
            i += 1
    if ".incomplete." in os.path.basename(argv[1]).lower():
        print(f"{os.path.basename(argv[1])} is incomplete: the SERP API dropped list items in the AI Overview. Copy them from "
              "the browser under their lead-in block and save the file as -aio.txt first (U-125)"); return 2
    data = read_input(argv[1])
    if not data["aio_text"] or not (data["cited"] or data["groups"]):
        print("aio.txt needs an AIO: section with the text (S1:, S2: … blocks, each with its CITED: links) or the text plus one "
              "CITED: section with at least one link."); return 2
    res = audit(data, saved)
    write_xlsx(res, argv[2])
    if jpath:
        json.dump(res, open(jpath, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    s = res["sentences"]
    print(f"query: {res['query']}")
    print(f"sentences: {len(s)} — match {sum(r['verdict'] == 'match' for r in s)}, weak {sum(r['verdict'] == 'weak match' for r in s)}, "
          f"open slots {sum(r['verdict'] == 'no cited passage found' for r in s)}"
          + ("" if res.get("per_sentence_citations") else " (one CITED list for all sentences — give S1:/CITED: blocks for per-sentence matching, U-108)"))
    pat = res.get("pattern") or {}
    print(f"pattern: format {pat.get('format')}, position {pat.get('position')}, match {pat.get('match_type')}, "
          f"drift flags {pat.get('drift_flags')}")
    for line in pat.get("style", []):
        print("  " + line)
    for p in res["pages"]:
        print(f"  {p['role']:<10} {p['status'][:60]:<60} {p['url']}  supports: {p['supports_sentences'] or '-'}")
    print(f"written: {argv[2]}")
    return 0


if __name__ == "__main__":
    import json as _json
    try:
        sys.exit(main(sys.argv))
    except FileNotFoundError as _e:
        sys.exit(f"ERROR: file not found: {_e.filename} — check the path")
    except _json.JSONDecodeError as _e:
        sys.exit(f"ERROR: not valid JSON ({_e.msg} at line {_e.lineno}, column {_e.colno}) — fix the file or rebuild it "
                 f"with the script that wrote it")
