"""Build one Excel workbook for a research folder from the skill outputs in it.

Usage: python -I md_to_xlsx.py "<folder>"

<folder> is a competitor folder ("Nepal Hiking Team - Everest Base Camp Trek Cost") or the
"All Competitors - <Topic>" folder. The script reads every .md (and the Page Text .txt) in
"<folder>\\source (md)\\" and writes "<folder>\\<folder name>.xlsx" with one or more tabs per
skill. Run it again after any skill adds or updates a file; the workbook is rebuilt.

Markdown handling:
- "| Field | Analysis |" tables (context-and-perspective heading blocks) are pivoted into one
  row per heading.
- Other tables with the same header row are merged into one tab, with a Section column
  naming the heading they came from.
- All non-table text goes to a "<skill> - Notes" tab, in order.
"""
import re
import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

SHORT = {
    "context and perspective": "C&P",
    "entity and attributes": "E&A",
    "kd terms": "KD Terms",
    "ontology": "Ontology",
    "frame semantics": "Frames",
    "serp analysis": "SERP",
    "keyword segregation": "Keywords",
    "competitor differential": "Part D",
    "page text": "Page Text",
}
ORDER = list(SHORT)

FONT = Font(name="Arial", size=10)
BOLD = Font(name="Arial", size=10, bold=True)
TITLE = Font(name="Arial", size=13, bold=True)
HEAD_FONT = Font(name="Arial", size=10, bold=True, color="FFFFFF")
HEAD_FILL = PatternFill("solid", fgColor="1F4E78")
WRAP = Alignment(wrap_text=True, vertical="top")


def clean(text):
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    text = re.sub(r"`([^`]*)`", r"\1", text)
    return text.strip()


def cells(line):
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|"):
        line = line[:-1]
    return [clean(c) for c in line.split("|")]


def parse(md):
    """Return blocks: ('table', heading_path, header, rows) or ('text', heading_path, level, text)."""
    blocks, path, lines, i = [], {}, md.splitlines(), 0
    while i < len(lines):
        line = lines[i]
        m = re.match(r"^(#{1,6})\s+(.*)", line)
        if m:
            level = len(m.group(1))
            path = {k: v for k, v in path.items() if k < level}
            path[level] = clean(m.group(2))
            blocks.append(("text", dict(path), level, clean(m.group(2))))
            i += 1
            continue
        if line.strip().startswith("|") and i + 1 < len(lines) and re.match(r"^\s*\|?\s*:?-{2,}", lines[i + 1]):
            header = cells(line)
            rows, i = [], i + 2
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append(cells(lines[i]))
                i += 1
            blocks.append(("table", dict(path), header, rows))
            continue
        if line.strip() and line.strip() != "---":
            blocks.append(("text", dict(path), 0, clean(line)))
        i += 1
    return blocks


def deepest(path, below=0):
    keys = [k for k in sorted(path) if k > below]
    return path[keys[-1]] if keys else ""


def label(text, room):
    """Short tab label: drop numbering and anything after a dash, colon or bracket; cut on a word."""
    text = re.sub(r"^(\d+\.|H\d\s*:)\s*", "", text)
    text = re.split(r"\s+[—–(]|\s+-\s+|:\s|\s\(", text)[0].strip()
    if len(text) > room:
        text = text[:room].rsplit(" ", 1)[0]
    return text.rstrip(" &,-")


def safe_title(name, used):
    name = re.sub(r"[\[\]:*?/\\]", "-", name)[:31].strip()
    base, n = name, 2
    while name.lower() in used:
        suffix = f" ({n})"
        name = base[: 31 - len(suffix)] + suffix
        n += 1
    used.add(name.lower())
    return name


def style_sheet(ws, header_row, widths):
    for col, w in widths.items():
        ws.column_dimensions[get_column_letter(col)].width = max(10, min(w + 2, 60))
    for row in ws.iter_rows(min_row=header_row + 1):
        for c in row:
            c.font, c.alignment = FONT, WRAP
    for c in ws[header_row]:
        c.font, c.fill, c.alignment = HEAD_FONT, HEAD_FILL, WRAP
    ws.freeze_panes = ws.cell(row=header_row + 1, column=1)
    ws.auto_filter.ref = f"A{header_row}:{get_column_letter(ws.max_column)}{ws.max_row}"


def put(ws, r, c, value):
    cell = ws.cell(row=r, column=c, value=value)
    if isinstance(value, str) and value.startswith("="):
        cell.data_type = "s"
    return cell


def write_table(ws, title, subtitle, header, rows):
    ws.cell(row=1, column=1, value=title).font = TITLE
    if subtitle:
        ws.cell(row=2, column=1, value=subtitle).font = FONT
    hr = 4
    widths = {}
    for j, h in enumerate(header, 1):
        put(ws, hr, j, h)
        widths[j] = len(h)
    for i, row in enumerate(rows, hr + 1):
        for j, v in enumerate(row, 1):
            put(ws, i, j, v)
            widths[j] = max(widths.get(j, 0), min(len(v), 60))
    style_sheet(ws, hr, widths)


def add_skill(wb, used, folder_name, skill, md):
    short = SHORT.get(skill.lower(), skill[:20])
    title = f"{folder_name} - {skill}"
    blocks = parse(md)
    subtitle = next((b[3] for b in blocks if b[0] == "text" and b[2] == 0), "")

    # 1. Field | Analysis blocks -> one row per heading
    pivot, fields = [], []
    for kind, path, header, rows in (b for b in blocks if b[0] == "table"):
        if [h.lower() for h in header] == ["field", "analysis"]:
            rec = {"Heading": deepest(path)}
            for r in rows:
                if len(r) >= 2:
                    rec[r[0]] = r[1]
                    if r[0] not in fields:
                        fields.append(r[0])
            pivot.append(rec)
    if pivot:
        header = ["Level", "Heading"] + fields
        rows = []
        for rec in pivot:
            m = re.match(r"^(H\d)\s*:\s*(.*)", rec["Heading"])
            level, heading = (m.group(1), m.group(2)) if m else ("", rec["Heading"])
            rows.append([level, heading] + [rec.get(f, "") for f in fields])
        write_table(wb.create_sheet(safe_title(f"{short} - Headings", used)), title, subtitle, header, rows)

    # 2. Other tables, merged by identical header
    groups = {}
    for kind, path, header, rows in (b for b in blocks if b[0] == "table"):
        if [h.lower() for h in header] == ["field", "analysis"]:
            continue
        key = tuple(header)
        groups.setdefault(key, []).append((path, rows))
    for header, parts in groups.items():
        sections = {deepest(p, 1) for p, _ in parts}
        name = deepest(parts[0][0], 1) or deepest(parts[0][0]) or "Table"
        name = re.sub(r"^(Part [A-D]|Cluster \d+)\s*[—-]\s*", "", name)
        multi = len(sections) > 1
        out_header = (["Section"] if multi else []) + list(header)
        out_rows = []
        for p, rows in parts:
            for r in rows:
                r = (r + [""] * len(header))[: len(header)]
                out_rows.append(([deepest(p, 1)] if multi else []) + r)
        tab = f"{short} - {'Main' if multi else label(name, 28 - len(short))}"
        write_table(wb.create_sheet(safe_title(tab, used)), title, subtitle, out_header, out_rows)

    # 3. Text -> Notes
    notes = [b for b in blocks if b[0] == "text"]
    if notes:
        ws = wb.create_sheet(safe_title(f"{short} - Notes", used))
        ws.cell(row=1, column=1, value=title).font = TITLE
        put(ws, 3, 1, "Section")
        put(ws, 3, 2, "Text")
        r = 4
        for kind, path, level, text in notes:
            put(ws, r, 1, deepest(path, 1) if level == 0 else "")
            put(ws, r, 2, text)
            r += 1
        style_sheet(ws, 3, {1: 35, 2: 120})
        # headings bold (style_sheet resets fonts)
        r = 4
        for kind, path, level, text in notes:
            if level:
                ws.cell(row=r, column=2).font = BOLD
            r += 1


def add_page_text(wb, used, folder_name, text):
    ws = wb.create_sheet(safe_title("Page Text", used))
    ws.cell(row=1, column=1, value=f"{folder_name} - Page Text (fetched)").font = TITLE
    put(ws, 3, 1, "Line")
    put(ws, 3, 2, "Tag")
    put(ws, 3, 3, "Text")
    for n, line in enumerate(text.splitlines(), 1):
        m = re.match(r"^\[(H\d|TITLE)\]\s*(.*)|^(TITLE):\s*(.*)", line)
        tag, body = ("", line)
        if m:
            tag, body = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(4))
        put(ws, n + 3, 1, n)
        put(ws, n + 3, 2, tag)
        put(ws, n + 3, 3, body)
    style_sheet(ws, 3, {1: 6, 2: 6, 3: 120})


def skill_of(stem, folder_name):
    topic = folder_name.split(" - ", 1)[-1]
    for prefix in (folder_name + " - ", topic + " - "):
        if stem.startswith(prefix):
            return stem[len(prefix):]
    return stem


def main(folder):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    folder = Path(folder)
    src = folder / "source (md)"
    if not src.is_dir():
        sys.exit(f"No 'source (md)' folder in {folder}")
    files = sorted(src.glob("*.md")) + sorted(src.glob("*Page Text.txt"))

    def rank(f):
        s = skill_of(f.stem, folder.name).lower()
        s = re.sub(r"\s*\(.*\)$", "", s)
        return (ORDER.index(s) if s in ORDER else len(ORDER), f.name)

    wb = Workbook()
    wb.remove(wb.active)
    used = set()
    for f in sorted(files, key=rank):
        text = f.read_text(encoding="utf-8", errors="replace")
        skill = skill_of(f.stem, folder.name)
        if f.suffix == ".txt":
            add_page_text(wb, used, folder.name, text)
        else:
            add_skill(wb, used, folder.name, skill, text)
    out = folder / f"{folder.name}.xlsx"
    wb.save(out)
    print(f"{out} — tabs: {', '.join(wb.sheetnames)}")


if __name__ == "__main__":
    main(sys.argv[1])
