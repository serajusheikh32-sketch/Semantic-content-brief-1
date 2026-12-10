"""Intent cross-check of the Keyword Segregator clusters (Layer 3). The Segregator plugin's output stays the source the
brief uses; this lists every keyword whose meaning sits closer to another cluster than to its own, for the agent to look
at. Each keyword is compared with its own cluster without itself (leave-one-out) and with every other cluster whole.
A keyword alone in its cluster has nothing to compare with and is listed as unassigned."""
import math
import re

from server.engines.semantic import default_embed as _semantic_embed

MARGIN = 0.05   # skill threshold, not a Koray rule


def default_embed():
    return _semantic_embed()


def _mean(vs):
    return [sum(x) / len(vs) for x in zip(*vs)]


def _cos(a, b):
    na, nb = math.sqrt(sum(x * x for x in a)), math.sqrt(sum(x * x for x in b))
    return sum(x * y for x, y in zip(a, b)) / (na * nb) if na and nb else 0.0


def cross_check(clusters, embed=None):
    embed = embed or default_embed()
    names = list(clusters)
    all_kw = [k for n in names for k in clusters[n]]
    vec = dict(zip(all_kw, embed(all_kw)))
    whole = {n: _mean([vec[k] for k in clusters[n]]) for n in names if clusters[n]}
    res = {"agree": [], "disagree": [], "unassigned": []}
    for n in names:
        for k in clusters[n]:
            rest = [vec[x] for x in clusters[n] if x != k]
            if not rest:
                res["unassigned"].append({"keyword": k, "segregator_cluster": n})
                continue
            own = _cos(vec[k], _mean(rest))
            others = [(m, _cos(vec[k], c)) for m, c in whole.items() if m != n]
            best = max(others, key=lambda x: x[1]) if others else (n, own)
            if best[0] != n and best[1] - own >= MARGIN:
                res["disagree"].append({"keyword": k, "segregator_cluster": n, "nearest_cluster": best[0],
                                        "margin": round(best[1] - own, 3)})
            else:
                res["agree"].append({"keyword": k, "segregator_cluster": n})
    return res


def read_segregator(path):
    """{cluster heading: [queries]} from the Segregator's `### heading` / `- query (volume)` blocks."""
    clusters, cur = {}, None
    for line in open(path, encoding="utf-8-sig"):
        s = line.strip()
        if s.startswith("### "):
            cur = s[4:].strip()
            clusters.setdefault(cur, [])
        elif cur and s.startswith("- "):
            q = re.sub(r"\s*\([^()]*\)\s*$", "", s[2:]).strip()
            if q:
                clusters[cur].append(q)
    return {k: v for k, v in clusters.items() if v}
