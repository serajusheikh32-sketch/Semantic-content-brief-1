#!/usr/bin/env python3
"""Trace page of a Koray brief (the user's request, 2026-12-06): one offline HTML file that shows, for every item the
research collected, where it came from, which Final Decision file holds it, and what happened to it: used in a brief
row (with the heading), dropped (with the reason), sent to another page of the topical map (with that page), a map gap,
reference only, or still open. With the competitor's paragraph (the block the agent noted) and, when a draft is given,
the paragraph of our draft that carries it.

It only reads: the ledger, brief.json, the competitor block files and the draft. It writes one HTML file and changes
nothing else. The file needs no server and no internet, so it opens in any browser and in the claude.ai sandbox.

Usage:
  python trace_view.py <ledger.json> [--brief brief.json] [--draft draft.md|.txt|.docx] [--out "Trace - <topic>.html"]
"""
import glob
import hashlib
import html
import json
import os
import re
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import final_decision as FD  # noqa: E402
import ledger as LG  # noqa: E402

BLOCK_RE = re.compile(r"\bB\d{3,4}\b")
STOP = set("""a an the and or but of to in on for with at by from is are was were be been it its this that these those as
if than then so not no nor can could will would should may might do does did has have had your you our we they their there
here what which who whom when where why how all any each more most other some such only own same very also just about into
over after before under again further once per via""".split())
STATUS = {"PLACED": "used", "H3": "used", "PROVISIONAL": "used", "DROP": "dropped", "OTHER": "other page", "GAP": "map gap",
          "BORDER": "outside border", "REF": "reference", "PAGE": "page-wide", "OPEN": "open"}


def norm(s):
    return re.sub(r"\s+", " ", str(s if s is not None else "")).strip()


def words(t):
    return {w for w in re.findall(r"[a-z0-9°$%.-]+", norm(t).lower()) if len(w) > 2 and w not in STOP}


def load(path):
    return json.load(open(path, encoding="utf-8-sig"))


def fd_file_of(led):
    """ledger source id -> the Final Decision file that holds it (the same rules final_decision.py uses)."""
    out, used = {}, set()
    for name, gpts, _ph in FD.FILES:
        for s in FD.sources_for(led, gpts):
            out[id(s)] = name
            used.add(id(s))
    for s in led.get("sources", []):
        if id(s) not in used:
            out[id(s)] = FD.QUERIES if s.get("kind") == "query" else "— (in the ledger only)"
    return out


def block_texts(folder):
    """domain -> {block id: text} from research-data/competitor-read/<domain>-blocks.json."""
    out = {}
    for f in glob.glob(os.path.join(folder, "research-data", "competitor-read", "*-blocks.json")):
        dom = os.path.basename(f)[: -len("-blocks.json")]
        try:
            out[dom] = {b["id"]: norm(b.get("text")) for b in load(f).get("blocks") or [] if b.get("id")}
        except (ValueError, KeyError, TypeError, OSError):
            continue
    return out


def draft_paragraphs(path):
    """[(heading, paragraph)] of the draft: markdown / text by blank lines and # headings, docx by its paragraphs."""
    if not path or not os.path.exists(path):
        return []
    if path.lower().endswith(".docx"):
        xml = zipfile.ZipFile(path).read("word/document.xml").decode("utf-8", "replace")
        paras = []
        for p in re.findall(r"<w:p[ >].*?</w:p>", xml, flags=re.S):
            text = norm(html.unescape("".join(re.findall(r"<w:t[^>]*>(.*?)</w:t>", p, flags=re.S))))
            if text:
                paras.append(("#" if re.search(r'<w:pStyle w:val="(Heading|Title)', p) else "") + text)
    else:
        paras = [norm(x) for x in re.split(r"\n\s*\n|\n(?=#)", open(path, encoding="utf-8", errors="replace").read()) if norm(x)]
    out, head = [], ""
    for p in paras:
        if p.startswith("#"):
            head = p.lstrip("# ").strip()
        else:
            out.append((head, p))
    return out


def match_draft(item_words, paras, heading=""):
    """(paragraph index, share of the item's words found there) of the best draft paragraph: first under the draft
    heading closest to the brief row's heading, then anywhere. Under a third of the item's words is no match (None)."""
    if not item_words or not paras:
        return None, 0.0

    def best(pool):
        sc = [(len(item_words & words(paras[i][1])) / len(item_words), -i) for i in pool]
        s, i = max(sc) if sc else (0.0, 1)
        return -i, s

    hw = words(heading)
    if hw:
        top = max({h for h, _p in paras}, key=lambda h: len(hw & words(h)))
        if len(hw & words(top)) / len(hw) >= 0.5:
            i, s = best([i for i, (h, _p) in enumerate(paras) if h == top])
            if s >= 0.34:
                return i, round(s, 2)
    i, s = best(range(len(paras)))
    return (i, round(s, 2)) if s >= 0.34 else (None, round(s, 2))


def collect(led, data, folder, draft):
    rows = data.get("rows") or []
    heads = {str(i): norm(r.get("vector")) for i, r in enumerate(rows, 1)}
    fd = fd_file_of(led)
    blocks = block_texts(folder)
    paras = draft_paragraphs(draft)
    items, used_blocks = [], {}
    seen = {}
    for s in led.get("sources", []):
        name = norm(s.get("name"))
        group = norm(re.split(r"[:—(]", name, 1)[0]) or name
        tag = FD.tag_of(name)
        dom = next((d for d in blocks if d in name), "")
        for it in s.get("items", []):
            pl = norm(it.get("placed_in"))
            cls = LG.classify(pl)
            cols = {k: norm(v) for k, v in {**(it.get("raw") or {}), **(it.get("meta") or {})}.items() if norm(v) and not str(k).startswith("__")}
            blk = sorted(set(BLOCK_RE.findall(" ".join(cols.values()))))
            for b in blk:
                if dom and b in blocks.get(dom, {}):
                    used_blocks.setdefault(dom, {})[b] = blocks[dom][b]
            answer = norm(it.get("answer"))
            quote = re.findall(r'"([^"]{8,})"', answer)
            row = pl if pl.isdigit() else ""
            d_i, d_s = (None, 0.0)
            if paras and row:
                d_i, d_s = match_draft(words(" ".join(quote) if quote else it.get("item")), paras, heads.get(row, ""))
            key = f"{name}|{it.get('item')}"
            seen[key] = n = seen.get(key, 0) + 1
            if n > 1:  # ISSUE-134: a repeated text in one source gets its own id; the first keeps the old one
                key += f"|{n}"
            items.append({
                "id": hashlib.sha1(key.encode("utf-8")).hexdigest()[:8],
                "item": norm(it.get("item")), "source": name, "group": group, "tag": tag, "kind": s.get("kind") or "",
                "fd": fd.get(id(s), ""), "placed": pl, "status": STATUS.get(cls, cls.lower()), "row": row,
                "heading": heads.get(row, ""), "owner": pl[6:].strip() if cls == "OTHER" else "",
                "reason": norm(it.get("reason")), "answer": answer, "cols": cols, "blocks": blk, "dom": dom,
                "draft": d_i, "draft_score": d_s,
            })
    return {"items": items, "blocks": used_blocks, "paras": [{"h": h, "p": p} for h, p in paras],
            "rows": [{"n": str(i), "h": heads[str(i)]} for i in range(1, len(rows) + 1)]}


PAGE = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>__TITLE__</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
:root{--bg:#fff;--fg:#1d2433;--mute:#667085;--line:#e4e7ec;--soft:#f6f7f9;--used:#1a7f37;--drop:#b42318;--other:#6941c6;--open:#b54708;--ref:#475467}
*{box-sizing:border-box}body{margin:0;font:14px/1.45 system-ui,Segoe UI,sans-serif;color:var(--fg);background:var(--bg)}
header{padding:14px 20px;border-bottom:1px solid var(--line)}h1{font-size:18px;margin:0 0 4px}header p{margin:0;color:var(--mute)}
nav{display:flex;gap:4px;padding:8px 20px;border-bottom:1px solid var(--line);position:sticky;top:0;background:var(--bg);z-index:2}
nav button{border:1px solid var(--line);background:var(--soft);padding:6px 12px;border-radius:6px;cursor:pointer;font:inherit}
nav button.on{background:var(--fg);color:#fff;border-color:var(--fg)}
main{padding:16px 20px}table{border-collapse:collapse;width:100%}th,td{border-bottom:1px solid var(--line);padding:6px 8px;text-align:left;vertical-align:top}
th{background:var(--soft);position:sticky;top:41px;font-weight:600}td.n{text-align:right;font-variant-numeric:tabular-nums}
.pill{display:inline-block;padding:1px 8px;border-radius:10px;font-size:12px;border:1px solid currentColor;white-space:nowrap}
.used{color:var(--used)}.dropped{color:var(--drop)}.other{color:var(--other)}.open{color:var(--open)}.reference,.page-wide,.map,.outside{color:var(--ref)}
.bar{display:flex;height:8px;border-radius:4px;overflow:hidden;background:var(--soft);min-width:160px}.bar span{display:block}
.filters{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:12px}.filters select,.filters input{font:inherit;padding:5px 8px;border:1px solid var(--line);border-radius:6px}
.filters input{min-width:260px}tr.it{cursor:pointer}tr.it:hover td{background:var(--soft)}
#detail{position:fixed;right:0;top:0;bottom:0;width:min(560px,96vw);background:var(--bg);border-left:1px solid var(--line);box-shadow:-8px 0 24px rgba(0,0,0,.08);padding:18px;overflow:auto;display:none;z-index:5}
#detail h2{font-size:16px;margin:0 0 10px}#detail .box{background:var(--soft);border:1px solid var(--line);border-radius:8px;padding:10px;margin:8px 0}
#detail .lab{font-size:12px;color:var(--mute);text-transform:uppercase;letter-spacing:.03em}mark{background:#fff3b0}
.close{float:right;cursor:pointer;border:0;background:none;font-size:20px}.mute{color:var(--mute)}.more{margin:10px 0}
</style></head><body>
<header><h1>__TITLE__</h1><p>__SUB__</p></header>
<nav><button data-t="sources" class="on">Sources</button><button data-t="items">All items</button><button data-t="rows">Brief rows</button><button data-t="other">Other pages</button><button data-t="unused">Not used</button></nav>
<main id="view"></main><aside id="detail"></aside>
<script id="data" type="application/json">__DATA__</script>
<script>
const D=JSON.parse(document.getElementById('data').textContent);const I=D.items;
const esc=s=>String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const cls=s=>s.split(' ')[0];const pill=s=>`<span class="pill ${cls(s)}">${esc(s)}</span>`;
const ORDER=['used','reference','page-wide','map gap','other page','dropped','outside border','open'];
const COL={'used':'var(--used)','dropped':'var(--drop)','other page':'var(--other)','open':'var(--open)'};
let tab='sources',F={q:'',st:'',src:'',row:''};
function count(list){const c={};list.forEach(x=>c[x.status]=(c[x.status]||0)+1);return c}
function bar(c,n){return '<div class="bar">'+ORDER.filter(s=>c[s]).map(s=>`<span title="${s}: ${c[s]}" style="width:${100*c[s]/n}%;background:${COL[s]||'#98a2b3'}"></span>`).join('')+'</div>'}
function sources(){const g={};I.forEach(x=>(g[x.source]=g[x.source]||[]).push(x));
 let h='<table><tr><th>Source</th><th>Final Decision file</th><th class="n">Items</th><th class="n">Used</th><th class="n">Other page</th><th class="n">Dropped</th><th class="n">Open</th><th>Share</th></tr>';
 Object.keys(g).sort().forEach(k=>{const l=g[k],c=count(l);h+=`<tr class="it" data-src="${esc(k)}"><td>${esc(k)}</td><td>${esc(l[0].fd)}</td><td class="n">${l.length}</td><td class="n used">${c.used||0}</td><td class="n other">${c['other page']||0}</td><td class="n dropped">${c.dropped||0}</td><td class="n open">${c.open||0}</td><td>${bar(c,l.length)}</td></tr>`});
 return h+'</table>'}
function filtered(base){const q=F.q.toLowerCase();return base.filter(x=>(!F.st||x.status===F.st)&&(!F.src||x.source===F.src)&&(!F.row||x.row===F.row)&&(!q||(x.item+' '+x.answer+' '+x.reason+' '+x.owner).toLowerCase().includes(q)))}
function filters(){const srcs=[...new Set(I.map(x=>x.source))].sort();
 return `<div class="filters"><input id="q" placeholder="Search item, quote, reason, page" value="${esc(F.q)}">
 <select id="st"><option value="">Every status</option>${ORDER.map(s=>`<option ${F.st===s?'selected':''}>${s}</option>`).join('')}</select>
 <select id="src"><option value="">Every source</option>${srcs.map(s=>`<option ${F.src===s?'selected':''}>${esc(s)}</option>`).join('')}</select>
 <select id="row"><option value="">Every row</option>${D.rows.map(r=>`<option value="${r.n}" ${F.row===r.n?'selected':''}>${r.n}. ${esc(r.h.slice(0,60))}</option>`).join('')}</select></div>`}
let shown=300;
function table(list){const head='<table><tr><th>Item</th><th>Source</th><th>Status</th><th>Where</th>'+(D.paras.length?'<th>In draft</th>':'')+'</tr>';
 const body=list.slice(0,shown).map(x=>`<tr class="it" data-id="${x.id}"><td>${esc(x.item)}</td><td class="mute">${esc(x.source)}</td><td>${pill(x.status)}</td><td>${x.row?`row ${x.row}: ${esc(x.heading)}`:esc(x.owner||x.reason)}</td>${D.paras.length?`<td>${x.row?drafttag(x):''}</td>`:''}</tr>`).join('');
 return `<p class="mute">${list.length} item(s)</p>`+head+body+'</table>'+(list.length>shown?`<button class="more" id="more">Show ${Math.min(300,list.length-shown)} more</button>`:'')}
function drafttag(x){if(x.draft===null)return '<span class="pill open">not found</span>';const s=x.draft_score;return s>=.6?'<span class="pill used">found</span>':s>=.35?'<span class="pill open">maybe</span>':'<span class="pill dropped">not found</span>'}
function rows(){let h='<table><tr><th>Row</th><th>Heading</th><th class="n">Items used</th><th>From</th></tr>';
 D.rows.forEach(r=>{const l=I.filter(x=>x.row===r.n),g={};l.forEach(x=>g[x.group]=(g[x.group]||0)+1);
 h+=`<tr class="it" data-row="${r.n}"><td class="n">${r.n}</td><td>${esc(r.h)}</td><td class="n">${l.length}</td><td class="mute">${Object.entries(g).sort((a,b)=>b[1]-a[1]).map(([k,v])=>esc(k)+' '+v).join(' · ')}</td></tr>`});return h+'</table>'}
function other(){const g={};I.filter(x=>x.owner).forEach(x=>(g[x.owner]=g[x.owner]||[]).push(x));
 let h='<p class="mute">Items this brief found that belong to another page of the topical map. The same lists are saved in <b>_For other pages/</b>, one file per page.</p><table><tr><th>Page</th><th class="n">Items</th><th>Sources</th></tr>';
 Object.keys(g).sort().forEach(k=>{const s={};g[k].forEach(x=>s[x.group]=(s[x.group]||0)+1);h+=`<tr class="it" data-owner="${esc(k)}"><td>${esc(k)}</td><td class="n">${g[k].length}</td><td class="mute">${Object.entries(s).map(([a,b])=>esc(a)+' '+b).join(' · ')}</td></tr>`});return h+'</table>'}
function hl(text,ws){let t=esc(text);ws.filter(w=>w.length>3).forEach(w=>{t=t.replace(new RegExp('\\\\b('+w.replace(/[.*+?^${}()|[\\]\\\\]/g,'\\\\$&')+')\\\\b','gi'),'<mark>$1</mark>')});return t}
function show(id){const x=I.find(y=>y.id===id);if(!x)return;const ws=(x.item+' '+x.answer).toLowerCase().match(/[a-z0-9°$%-]{4,}/g)||[];
 let h=`<button class="close" onclick="document.getElementById('detail').style.display='none'">×</button><h2>${esc(x.item)}</h2>${pill(x.status)}
 <div class="box"><div class="lab">Source</div>${esc(x.source)}<br><span class="mute">Final Decision file: ${esc(x.fd)}</span></div>`;
 if(x.blocks.length&&x.dom){h+=`<div class="box"><div class="lab">Competitor paragraph (${esc(x.dom)})</div>`+x.blocks.map(b=>`<p><b>${b}</b> ${hl((D.blocks[x.dom]||{})[b]||'(block text not saved)',ws)}</p>`).join('')+'</div>'}
 if(x.row)h+=`<div class="box"><div class="lab">Used in the brief</div>Row ${x.row}: <b>${esc(x.heading)}</b>${x.answer?`<p>${esc(x.answer)}</p>`:''}</div>`;
 if(x.owner)h+=`<div class="box"><div class="lab">Sent to another page</div>${esc(x.owner)}</div>`;
 if(x.reason)h+=`<div class="box"><div class="lab">Reason</div>${esc(x.reason)}</div>`;
 if(x.row&&D.paras.length){h+=`<div class="box"><div class="lab">Our draft (${Math.round(100*x.draft_score)}% of the words found)</div>`+(x.draft!==null?`<p class="mute">${esc(D.paras[x.draft].h)}</p><p>${hl(D.paras[x.draft].p,ws)}</p>`:'not found')+'</div>'}
 const extra=Object.entries(x.cols);if(extra.length)h+='<div class="box"><div class="lab">Every column the plugin gave</div><table>'+extra.map(([k,v])=>`<tr><td class="mute">${esc(k)}</td><td>${esc(v)}</td></tr>`).join('')+'</table></div>';
 const d=document.getElementById('detail');d.innerHTML=h;d.style.display='block'}
function render(){const v=document.getElementById('view');shown=shown||300;
 if(tab==='sources')v.innerHTML=sources();else if(tab==='rows')v.innerHTML=rows();else if(tab==='other')v.innerHTML=other();
 else{const base=tab==='unused'?I.filter(x=>x.status!=='used'):I;v.innerHTML=filters()+table(filtered(base));
  ['q','st','src','row'].forEach(k=>{const e=document.getElementById(k);e.oninput=()=>{F[k]=e.value;shown=300;render();if(k==='q'){const n=document.getElementById('q');n.focus();n.setSelectionRange(n.value.length,n.value.length)}}});
  const m=document.getElementById('more');if(m)m.onclick=()=>{shown+=300;render()}}
 v.querySelectorAll('tr.it').forEach(r=>r.onclick=()=>{if(r.dataset.id)show(r.dataset.id);else if(r.dataset.src){F={q:'',st:'',src:r.dataset.src,row:''};go('items')}
  else if(r.dataset.row){F={q:'',st:'',src:'',row:r.dataset.row};go('items')}else if(r.dataset.owner){F={q:r.dataset.owner,st:'other page',src:'',row:''};go('items')}})}
function go(t){tab=t;shown=300;document.querySelectorAll('nav button').forEach(b=>b.classList.toggle('on',b.dataset.t===t));render()}
document.querySelectorAll('nav button').forEach(b=>b.onclick=()=>{F={q:'',st:'',src:'',row:''};go(b.dataset.t)});render();
</script></body></html>"""


def build(ledger_path, brief_path=None, draft=None, out=None):
    led = load(ledger_path)
    data = load(brief_path) if brief_path and os.path.exists(brief_path) else {}
    folder = os.path.dirname(os.path.abspath(ledger_path))
    got = collect(led, data, folder, draft)
    topic = os.path.basename(FD.out_folder(ledger_path, led)).replace("Final Decision for Content Brief - ", "")
    c = {}
    for x in got["items"]:
        c[x["status"]] = c.get(x["status"], 0) + 1
    sub = (f"{len(got['items'])} items from {len({x['source'] for x in got['items']})} sources · "
           + " · ".join(f"{k} {v}" for k, v in sorted(c.items(), key=lambda kv: -kv[1]))
           + (f" · draft: {os.path.basename(draft)} ({len(got['paras'])} paragraphs)" if got["paras"] else " · no draft given"))
    payload = json.dumps(got, ensure_ascii=False).replace("</", "<\\/")
    page = PAGE.replace("__TITLE__", html.escape(f"Trace - {topic}")).replace("__SUB__", html.escape(sub)).replace("__DATA__", payload)
    out = out or os.path.join(folder, f"Trace - {topic}.html")
    open(out, "w", encoding="utf-8").write(page)
    print(f"{out}: {sub}. Open it in a browser (no server, no internet needed).")
    return out, got


def main(a):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    opt = lambda k: a[a.index(k) + 1] if k in a else None  # noqa: E731
    if len(a) < 2 or a[1].startswith("-"):
        sys.exit(__doc__)
    build(a[1], opt("--brief"), opt("--draft"), opt("--out"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
