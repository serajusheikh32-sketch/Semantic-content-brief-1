#!/usr/bin/env python3
"""Why They Rank (U-83): one shared check and one shared sheet for the map (A26) and the brief (K139).

For every competitor the user gave data for, each ranking system gets one row: what was seen on the competitor, where that
observation came from, where our site stands, and what we do about it (with a home: a brief row, a map node or a site task).

The evidence level of each system is fixed here, from references/ranking-research.md, so it is never typed by hand and a
patent-only idea is never presented as a confirmed Google system. A pattern is a signal that likely helps a page, never "the
reason" it ranks (U-58): links, domain history and click data do not show on the page.
"""
import re

# system key -> (label, evidence level, primary source). Levels: Confirmed = Google docs or sworn testimony; Court = DOJ trial
# exhibits and opinions; Leak = attribute named in the May 2024 Content Warehouse leak (weight unknown); Patent = a patent only;
# Inference = practitioners' reading. Keep in step with references/ranking-research.md.
SYSTEMS = {
    "topicality":   ("Topicality T* (anchors, body words, clicks)", "Court", "DOJ exhibit PXR0356 (HJ Kim, 2025-02-18)"),
    "passage":      ("Passage ranking", "Confirmed", "Google ranking systems guide (2025-12-10); US10783156B1 for the scoring"),
    "clicks":       ("NavBoost / Glue — satisfied clicks, 13 months", "Court", "DOJ remedies opinion 2025-09-02; Nayak testimony"),
    "site_quality": ("Q* site quality and trust (site-level, slow to change)", "Court", "PXR0356; leak siteAuthority 'applied in Qstar'"),
    "links":        ("Links — PageRank as distance from trusted seeds", "Confirmed", "Ranking systems guide; PXR0356; US9165040B1"),
    "freshness":    ("Freshness (query deserves freshness)", "Confirmed", "Google ranking systems guide"),
    "trust_eeat":   ("Trust and E-E-A-T (raters tune RankEmbedBERT)", "Court", "Liz Reid declaration 2026; Google: E-E-A-T is not a direct factor"),
    "original":     ("Original content and first-hand data", "Confirmed", "Ranking systems guide (original content, reviews system)"),
    "aio":          ("AI Overview citation (fan-out, passage linkification)", "Patent", "US11769017B1, US11663201B2, US12158907B1; fan-out confirmed by Google"),
    "layout":       ("Page type and functional layout (visual semantics)", "Inference", "Koray, Search Engine Land 2026-07-14"),
    "brand":        ("Brand demand (searches that name the site)", "Patent", "US9031929B1 site quality score; Q* is site-level (PXR0356)"),
    "focus":        ("Site focus on one topic", "Leak", "leak siteFocusScore, siteRadius"),
}
# Every competitor gets these. The others are added when the data shows them.
CORE = ("topicality", "passage", "clicks", "site_quality", "links", "freshness", "trust_eeat", "original")
LEVEL_ORDER = {"Confirmed": 0, "Court": 1, "Leak": 2, "Patent": 3, "Inference": 4}
OUR_STATUS = ("ahead", "equal", "behind", "unknown")
# Systems whose values never show on a page: they need the user's own data (off-page export, GSC) or "not supplied".
OFF_PAGE = ("links", "brand")
DATA_SOURCES = ("off-page", "gsc", "user")
CAUSAL_RE = re.compile(r"\b(the reason (it|they|this page|the page|that page)s? ranks?|ranks? because|ranking because|is why (it|they) ranks?)\b", re.I)


def _s(x):
    return re.sub(r"\s+", " ", str(x if x is not None else "")).strip()


def _key(c):
    c = _s(c).lower()
    c = re.sub(r"^https?://", "", c).removeprefix("www.")
    return c.split("/")[0]


MIN_OBSERVED_WORDS = 6  # skill threshold: an observation names what was seen and where, not a one-word verdict


def problems(rows, competitors, valid_home, source_ok=None):
    """rows: the why_rank list. competitors: the domains or URLs that need an analysis. valid_home(home) -> True when the
    home is a real row / node / site task. source_ok(source, competitor) -> None, or a problem when the named source does not
    exist for that competitor (the observation must be traceable to data the user can open). Returns problem strings."""
    p = []
    rows = rows or []
    if not rows:
        return ["no why_rank — for every competitor, record what each ranking system shows and what our site does about it (U-83)"]
    seen = {}
    for i, r in enumerate(rows, 1):
        tag = f"why_rank {i}"
        sysk = _s(r.get("system")).lower()
        if sysk not in SYSTEMS:
            p.append(f"{tag}: system '{r.get('system')}' unknown — use one of {', '.join(SYSTEMS)}")
            continue
        comp = _key(r.get("competitor"))
        if not comp:
            p.append(f"{tag}: competitor missing")
        seen.setdefault(comp, set()).add(sysk)
        obs, src = _s(r.get("observed")), _s(r.get("source"))
        if not obs:
            p.append(f"{tag} ({comp}, {sysk}): observed is empty — write what was seen, or 'not supplied'")
        if not src:
            p.append(f"{tag} ({comp}, {sysk}): source is empty — name the competitor read, ledger source or file")
        elif src.lower() == "none":
            if not obs.lower().startswith("not supplied"):
                p.append(f"{tag} ({comp}, {sysk}): source 'none' is only for 'not supplied' — name where this observation came from")
        elif source_ok:
            why = source_ok(src, comp)
            if why:
                p.append(f"{tag} ({comp}, {sysk}): {why}")
        if obs and not obs.lower().startswith("not supplied") and len(obs.split()) < MIN_OBSERVED_WORDS:
            p.append(f"{tag} ({comp}, {sysk}): observed '{obs}' is too short — say what was seen and where (heading, table, page)")
        if sysk in OFF_PAGE and not src.lower().startswith(DATA_SOURCES) and not obs.lower().startswith("not supplied"):
            p.append(f"{tag} ({comp}, {sysk}): this signal does not show on the page — give it from an 'Off-page: …' or GSC source, "
                     f"or write 'not supplied' and what it limits; never estimate it")
        for f in ("observed", "our_action"):
            if CAUSAL_RE.search(_s(r.get(f))):
                p.append(f"{tag} ({comp}, {sysk}): {f} calls a pattern the reason the page ranks — write what likely helps it (U-58, U-83)")
        st = _s(r.get("our_status")).lower()
        if st not in OUR_STATUS:
            p.append(f"{tag} ({comp}, {sysk}): our_status must be one of {', '.join(OUR_STATUS)}")
        if st in ("behind", "unknown"):
            if not _s(r.get("our_action")):
                p.append(f"{tag} ({comp}, {sysk}): we are {st} — our_action is empty")
            home = _s(r.get("home"))
            if not home:
                p.append(f"{tag} ({comp}, {sysk}): our_action has no home (row, node or 'SITE: <task>')")
            elif not valid_home(home):
                p.append(f"{tag} ({comp}, {sysk}): home '{home}' is not a row, node or 'SITE: <task>' of this work")
    # Every declared competitor AND every competitor the rows name gets every core system: a half analysis never passes,
    # even when no competitor list was declared.
    for k in dict.fromkeys([_key(c) for c in competitors or []] + list(seen)):
        if not k:
            continue
        miss = [s for s in CORE if s not in seen.get(k, set())]
        if miss:
            p.append(f"{k}: no why_rank row for {', '.join(miss)}")
    return p


def site_task(home):
    return _s(home).upper().startswith("SITE:") and len(_s(home)) > 6


def plan(rows):
    """Our actions where we are behind or unknown, strongest evidence first, one line per action and home."""
    out, done = [], set()
    for r in sorted(rows or [], key=lambda r: (LEVEL_ORDER.get(SYSTEMS.get(_s(r.get("system")).lower(), ("", "Inference"))[1], 9),
                                               list(SYSTEMS).index(_s(r.get("system")).lower()) if _s(r.get("system")).lower() in SYSTEMS else 99)):
        if _s(r.get("our_status")).lower() not in ("behind", "unknown"):
            continue
        k = (_s(r.get("our_action")).lower(), _s(r.get("home")).lower())
        if not k[0] or k in done:
            continue
        done.add(k)
        sysk = _s(r.get("system")).lower()
        out.append((SYSTEMS[sysk][0], SYSTEMS[sysk][1], _s(r.get("our_action")), _s(r.get("home")),
                    ", ".join(sorted({_key(x.get("competitor")) for x in rows if _s(x.get("our_action")).lower() == k[0]}))))
    return out


def write_sheet(wb, rows, header, body_row, title="Why They Rank"):
    """header(ws, cols, widths) and body_row(ws, values, fill, bold_first) are the calling builder's own helpers."""
    ws = wb.create_sheet(title)
    header(ws, ["Competitor", "Ranking system", "Evidence level", "What we saw on the competitor", "Source of that observation",
                "Our site now", "What we do", "Where (row / node / site task)"], [26, 30, 12, 50, 28, 11, 50, 24])
    fills = {"behind": "F8CBAD", "unknown": "FFE699", "equal": "FFFFFF", "ahead": "E2EFDA"}
    order = list(SYSTEMS)
    for r in sorted(rows or [], key=lambda r: (_key(r.get("competitor")), order.index(_s(r.get("system")).lower())
                                               if _s(r.get("system")).lower() in order else 99)):
        sysk = _s(r.get("system")).lower()
        label, level, _src = SYSTEMS.get(sysk, (r.get("system"), "", ""))
        st = _s(r.get("our_status")).lower()
        body_row(ws, [_key(r.get("competitor")), label, level, _s(r.get("observed")), _s(r.get("source")), st,
                      _s(r.get("our_action")) or "—", _s(r.get("home")) or "—"], fills.get(st, "FFFFFF"))
    body_row(ws, ["OUR PLAN — strongest evidence first (Confirmed, Court, Leak, Patent, Inference). A signal that likely helps a "
                  "page, never proof of why it ranks.", "", "", "", "", "", "", ""], "DDEBF7", True)
    for label, level, action, home, comps in plan(rows):
        body_row(ws, [comps, label, level, "", "", "", action, home])
    body_row(ws, ["EVIDENCE LEVELS", "", "", "Confirmed = Google docs or sworn testimony; Court = DOJ trial record; Leak = 2024 API "
                  "leak attribute, weight unknown; Patent = a patent only, not proof it runs; Inference = practitioners' reading. "
                  "Sources: references/ranking-research.md.", "", "", "", ""], "F2F2F2", True)
    return ws
