"""Evidence store of the koray MCP server (Layer 2).

Every tool call becomes one record in <project>/.koray/evidence.json: an id (E-0001 ...), the tool, its inputs, the
SHA-256 of every input and output file, the time, the exit code and the note. Stdout and stderr are kept whole in
E-nnnn.out.txt / E-nnnn.err.txt, so a tool can answer with a summary and the id (summary-first, as REA does).
Key values are never stored: redact() replaces them before anything is written.
"""
import datetime
import hashlib
import json
import os
import re
import tempfile

KEY_ENVS = ("SERPAPI_KEY", "TEXTRAZOR_KEY", "FIRECRAWL_API_KEY", "GEMINI_API_KEY", "PERPLEXITY_API_KEY",
            "OPENAI_API_KEY", "DATAFORSEO_LOGIN", "DATAFORSEO_PASSWORD", "GOOGLE_ENTITY_KEY", "PAGESPEED_KEY",
            "BING_WMT_KEY")
KEY_PATTERNS = (re.compile(r"AIza[0-9A-Za-z_-]{20,}"), re.compile(r"\bfc-[0-9A-Za-z]{16,}"),
                re.compile(r"\bsk-[0-9A-Za-z_-]{16,}"), re.compile(r"\bpplx-[0-9A-Za-z]{16,}"))
SUMMARY_CHARS = 2000
RECORD_DIR = ".koray"   # a dot folder: ids.py and the data scans skip it, so the server's own files never get a data ID


def redact(text):
    if not isinstance(text, str):
        text = json.dumps(text, ensure_ascii=False) if not isinstance(text, (int, float, type(None))) else text
        if not isinstance(text, str):
            return text
    for env in KEY_ENVS:
        v = os.environ.get(env, "").strip()
        if len(v) >= 4:
            text = text.replace(v, "<key>")
    for p in KEY_PATTERNS:
        text = p.sub("<key>", text)
    return text


def _redact_obj(obj):
    if isinstance(obj, str):
        return redact(obj)
    if isinstance(obj, list):
        return [_redact_obj(x) for x in obj]
    if isinstance(obj, dict):
        return {k: _redact_obj(v) for k, v in obj.items()}
    return obj


def file_info(path):
    p = os.path.abspath(path)
    if not os.path.isfile(p):
        return {"file": p, "exists": False, "sha256": None, "bytes": None}
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return {"file": p, "exists": True, "sha256": h.hexdigest(), "bytes": os.path.getsize(p)}


def _atomic_write(path, text):
    d = os.path.dirname(path)
    fd, tmp = tempfile.mkstemp(dir=d, prefix=".tmp-", suffix=".json")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, path)


class Evidence:
    def __init__(self, project_dir):
        self.dir = os.path.join(os.path.abspath(project_dir), RECORD_DIR)
        self.file = os.path.join(self.dir, "evidence.json")

    def _load(self):
        if not os.path.isfile(self.file):
            return {"records": []}
        with open(self.file, encoding="utf-8") as f:
            return json.load(f)

    def record(self, tool, inputs, files_in, files_out, exit_code, stdout, stderr, path, note=""):
        os.makedirs(self.dir, exist_ok=True)
        data = self._load()
        eid = f"E-{len(data['records']) + 1:04d}"
        stdout, stderr = redact(stdout or ""), redact(stderr or "")
        for suffix, text in (("out", stdout), ("err", stderr)):
            with open(os.path.join(self.dir, f"{eid}.{suffix}.txt"), "w", encoding="utf-8") as f:
                f.write(text)
        data["records"].append({
            "id": eid, "tool": tool, "path": path,
            "time": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
            "inputs": _redact_obj(inputs or {}),
            "files_in": [file_info(p) for p in files_in or []],
            "files_out": [file_info(p) for p in files_out or []],
            "exit_code": exit_code, "stdout_chars": len(stdout), "stderr_chars": len(stderr),
            "note": redact(note or ""),
        })
        _atomic_write(self.file, json.dumps(data, indent=1, ensure_ascii=False))
        return eid

    def get(self, eid):
        for r in self._load()["records"]:
            if r["id"] == eid:
                return r
        raise KeyError(f"no evidence {eid}")

    def view(self, eid, offset=0, limit=SUMMARY_CHARS, part="stdout"):
        rec = self.get(eid)
        name = {"stdout": "out", "stderr": "err"}.get(part)
        if not name:
            raise ValueError("part is stdout or stderr")
        with open(os.path.join(self.dir, f"{eid}.{name}.txt"), encoding="utf-8") as f:
            text = f.read()
        end = offset + limit
        return {"id": eid, "tool": rec["tool"], "exit_code": rec["exit_code"], "text": text[offset:end],
                "total_chars": len(text), "next_offset": end if end < len(text) else None}

    def summary(self, eid):
        page = self.view(eid, 0, SUMMARY_CHARS)
        out = page["text"]
        if page["next_offset"] is not None:
            out += f"\n… full output: evidence_view('{eid}', offset={page['next_offset']})"
        return out

    def last(self, n=5):
        return [r["id"] for r in self._load()["records"][-n:]]
