"""Same-meaning groups (Layer 3), for the merges the workflow already asks for (KD Terms merged, Context & Perspective
headings merged, "a repeat written once, every unique item kept"). It only groups: every input item is in exactly one
group, nothing is removed, and the merge step still decides what one row says. Complete linkage: an item joins a group
only when it is close to every member, so A~B and B~C never put A and C together.
"""
import csv
import math
import os

SAME_MEANING = 0.86   # skill threshold, not a Koray rule: cosine similarity at or above it is "same meaning"
MODEL = "BAAI/bge-small-en-v1.5"
_MODEL = {}


def default_embed():
    def embed(texts):
        from fastembed import TextEmbedding
        if "m" not in _MODEL:
            _MODEL["m"] = TextEmbedding(MODEL)
        return [list(map(float, v)) for v in _MODEL["m"].embed(list(texts))]
    return embed


def _cos(a, b):
    na, nb = math.sqrt(sum(x * x for x in a)), math.sqrt(sum(x * x for x in b))
    return sum(x * y for x, y in zip(a, b)) / (na * nb) if na and nb else 0.0


def group(items, embed=None, threshold=SAME_MEANING):
    embed = embed or default_embed()
    vecs = embed([it["text"] for it in items])
    groups = []   # [(member indices)]
    for i in range(len(items)):
        for g in groups:
            if all(_cos(vecs[i], vecs[j]) >= threshold for j in g):
                g.append(i)
                break
        else:
            groups.append([i])
    out = []
    for n, g in enumerate(groups, 1):
        sims = [_cos(vecs[a], vecs[b]) for x, a in enumerate(g) for b in g[x + 1:]]
        out.append({"id": f"G-{n:03d}", "members": [items[i] for i in g],
                    "similarity_min": round(min(sims), 3) if sims else 1.0})
    return out


def read_items(path, column=""):
    """Items from a Markdown table (the column named, else the first non-number column), a CSV (the column named, else
    the first) or a plain list (one item per line). The source is the file name and the row number."""
    src = os.path.basename(path)
    text = open(path, encoding="utf-8-sig").read()
    lines = text.splitlines()
    rows = [ln for ln in lines if ln.strip().startswith("|")]
    if rows:
        head = [c.strip() for c in rows[0].strip().strip("|").split("|")]
        body = [[c.strip() for c in r.strip().strip("|").split("|")] for r in rows[1:]
                if not set(r.replace("|", "").strip()) <= set("-: ")]
        col = head.index(column) if column in head else next(
            (i for i in range(len(head)) if not all(r[i].isdigit() for r in body if i < len(r))), 0)
        return [{"text": r[col], "source": f"{src} row {n}"} for n, r in enumerate(body, 1) if col < len(r) and r[col]]
    if path.lower().endswith(".csv"):
        rd = list(csv.DictReader(text.splitlines()))
        col = column if rd and column in rd[0] else (list(rd[0])[0] if rd else "")
        return [{"text": r[col].strip(), "source": f"{src} row {n}"} for n, r in enumerate(rd, 1) if r.get(col, "").strip()]
    return [{"text": ln.strip(), "source": f"{src} line {n}"} for n, ln in enumerate(lines, 1) if ln.strip()]
