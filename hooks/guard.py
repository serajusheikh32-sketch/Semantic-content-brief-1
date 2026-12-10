#!/usr/bin/env python3
"""PreToolUse guard of koray-seo 3.0.0: the koray MCP server is the only way the scripts run and the record files change.

Blocks (exit 2, reason on stderr):
- Edit / Write / MultiEdit / NotebookEdit of a record file (PROTECTED, any folder);
- Bash that runs a script of skills/koray/scripts directly (`python $S/x.py`, `python ".../scripts/x.py"`);
- Bash that writes a record file (redirect, tee, sed -i, mv, cp, rm, python -c / node -e naming it).
Everything else is allowed, including reading a record file. brief.json and map.json are not record files: they are the
brief and the map, written by the conversation as the workflow says.
"""
import json
import os
import re
import sys

PROTECTED = ("ledger.json", "evidence.json", "session.json", "ids.json", "brief.validated.json",
             "map.validated.json", "koray_rules.txt", "koray_rules.lock")
NAMES = "|".join(re.escape(n) for n in PROTECTED)
NAME_RE = re.compile(rf"(?:^|[\s/\\'\"=>]){'(?:' + NAMES + ')'}(?=$|[\s'\";|&)])", re.I)
SCRIPT_RE = re.compile(r"\b(?:python3?|py)(?:\.exe)?\s+(?:-[A-Za-z]+\s+)*[\"']?"
                       r"(?:(?:\$\{?S\}?|\$\{?R\}?)[/\\](?P<rel>[^\s\"']+\.py)|"
                       r"[^\s\"']*[/\\]skills[/\\]koray[/\\]scripts[/\\][^\s\"']+\.py)", re.I)
try:  # $S is not always the koray folder, so $S/x.py is blocked only when x.py is a real koray script
    _D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "skills", "koray", "scripts")
    REAL = {os.path.relpath(os.path.join(r, f), _D).replace("\\", "/").lower()
            for r, _, fs in os.walk(_D) for f in fs if f.endswith(".py")} or None
except OSError:
    REAL = None  # cannot read the folder: fail closed, block every $S/ match


def is_koray_script(cmd):
    for m in SCRIPT_RE.finditer(cmd):
        rel = m.group("rel")
        if rel is None or REAL is None or rel.replace("\\", "/").lower() in REAL:
            return True
    return False
CMD = r"(?:^|[;&|(\n]\s*|\bsudo\s+)"    # a word only counts as a command at a command position, not inside code or text
WRITE_RE = re.compile(rf"(?:>>?\s*[\"']?[^\s\"']*(?:{NAMES}))|(?:\|\s*tee\b[^|;&\n]*(?:{NAMES}))|"
                      rf"(?:{CMD}sed\s+(?:-[^\s]*\s+)*-i[^|;&\n]*(?:{NAMES}))|"
                      rf"(?:{CMD}(?:mv|cp|rm|del|move|copy|Remove-Item|Set-Content|Out-File)\b[^|;&\n]*(?:{NAMES}))", re.I)
INLINE_RE = re.compile(rf"\b(?:python3?|py|node)(?:\.exe)?\s+-[ce]\b.*(?:{NAMES})", re.I | re.S)


def block(reason):
    sys.stderr.write(f"koray-seo guard: {reason}\n")
    sys.exit(2)


def main():
    try:
        data = json.load(sys.stdin)
    except ValueError:
        sys.exit(0)
    tool = data.get("tool_name", "")
    inp = data.get("tool_input") or {}
    if tool in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
        path = str(inp.get("file_path") or inp.get("notebook_path") or "")
        name = re.split(r"[/\\]", path)[-1].lower()
        if name in PROTECTED:
            block(f"{name} is written only by the koray MCP server (run / start_path); never by hand")
        sys.exit(0)
    if tool == "Bash":
        cmd = str(inp.get("command") or "")
        if is_koray_script(cmd):
            block("run it through the koray MCP tool run(script, args), so it is recorded as Evidence")
        if WRITE_RE.search(cmd) or INLINE_RE.search(cmd):
            block("this command writes a record file; only the koray MCP server writes it")
    sys.exit(0)


if __name__ == "__main__":
    main()
