"""Engine table (Layer 3): every data source the plugin can use, its key, whether it costs money and what for.
`on` = every key it needs is set (or it needs none); `off` = a key is missing (a paid engine says how to turn it on);
`failed` = the last Evidence record of this engine ended with an error. Keys are read, never printed."""
import os

ENGINES = [
    {"name": "serpapi", "env": ["SERPAPI_KEY"], "paid": False, "cost": "monthly plan quota (serp_fetch.py prints what is left)",
     "used_for": "SERP, AI Overview, PAA, Autosuggest (serp_fetch.py)"},
    {"name": "textrazor", "env": ["TEXTRAZOR_KEY"], "paid": False, "cost": "free 500 requests/day",
     "used_for": "entity relevance and Wikidata ids (salience)"},
    {"name": "firecrawl", "env": ["FIRECRAWL_API_KEY"], "paid": False, "cost": "free plan credits",
     "used_for": "page fetch (ingest_page)"},
    {"name": "wikidata", "env": [], "paid": False, "cost": "free", "used_for": "entity facts (entity_check.py wiki)"},
    {"name": "knowledge_graph", "env": ["GOOGLE_ENTITY_KEY"], "paid": False, "cost": "free quota",
     "used_for": "Google entity check (entity_check.py kg)"},
    {"name": "gsc", "env": [], "paid": False, "cost": "free (OAuth file)", "used_for": "Search Console (gsc.py)"},
    {"name": "bing", "env": ["BING_WMT_KEY"], "paid": False, "cost": "free", "used_for": "Bing Webmaster (bing.py)"},
    {"name": "pagespeed", "env": ["PAGESPEED_KEY"], "paid": False, "cost": "free", "used_for": "audit speed"},
    {"name": "seomator", "env": [], "paid": False, "cost": "free (Node.js)", "used_for": "audit crawl"},
    {"name": "fastembed", "env": [], "paid": False, "cost": "free, offline",
     "used_for": "semantic groups, intent cross-check"},
    {"name": "gemini", "env": ["GEMINI_API_KEY"], "paid": False, "cost": "free tier; the search grounding this needs may need billing",
     "used_for": "Gemini API answer with citations (cross-check, surface: api)"},
    {"name": "perplexity", "env": ["PERPLEXITY_API_KEY"], "paid": False, "cost": "free Sonar credits on signup",
     "used_for": "Perplexity API answer with citations (surface: api)"},
    {"name": "openai", "env": ["OPENAI_API_KEY"], "paid": True, "cost": "about $0.01-0.03 per question",
     "used_for": "ChatGPT API answer with citations (surface: api)"},
    {"name": "dataforseo", "env": ["DATAFORSEO_LOGIN", "DATAFORSEO_PASSWORD"], "paid": True,
     "cost": "pay per request ($1 free credit)", "used_for": "ChatGPT / Gemini app answers (LLM Scraper)"},
]


def status(evidence=None):
    last = {}
    if evidence is not None:
        try:
            for r in evidence._load()["records"]:
                eng = (r.get("inputs") or {}).get("engine")
                if eng:
                    last[eng] = r.get("exit_code")
        except (OSError, ValueError):
            pass
    out = []
    for e in ENGINES:
        missing = [k for k in e["env"] if not os.environ.get(k, "").strip()]
        if missing:
            state = "off"
            text = (f"paid, set {' and '.join(missing)} to turn on ({e['cost']})" if e["paid"]
                    else f"set {' and '.join(missing)} to turn on")
        elif last.get(e["name"]) not in (None, 0):
            state, text = "failed", "the last call ended with an error (see its Evidence)"
        else:
            state, text = "on", e["cost"]
        out.append({**e, "state": state, "text": text})
    return out


def status_text(evidence=None):
    rows = status(evidence)
    return "engines:\n" + "\n".join(f"  {r['state']:6} {r['name']:15} {r['text']}" for r in rows)
