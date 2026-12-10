"""DevTools record (plan Task 12): per page and view, what the DevTools check could read (full / partial / blocked, with the
reason), what was measured (observed) and what was read into it (inferred), with the hash of the page's extractor JSON
and screenshot. It sits beside the brief's devtools fields, which keep their form (K239, K244 unchanged).
Inferred values stay patterns (U-215: "a signal is never called the reason")."""
import glob
import json
import os
import re
import tempfile

from server.evidence import file_info

STATUSES = ("full", "partial", "blocked")
REASON_RE = re.compile(r"\bbecause google\b|\bthe reason\b|\bwhy it ranks\b|\bcauses? (?:it|the page) to rank\b", re.I)


class RecordError(Exception):
    pass


def check(status, reason, inferred):
    if status not in STATUSES:
        raise RecordError(f"status is {', '.join(STATUSES)}")
    if status != "full" and not reason.strip():
        raise RecordError(f"a {status} page needs the reason (what blocked or hid it)")
    for k, v in (inferred or {}).items():
        if REASON_RE.search(str(v)):
            raise RecordError(f"inferred '{k}' calls a signal the reason; patterns only (U-215)")


def write(project, page_key, url, status, reason, observed, inferred, eid):
    d = os.path.join(project, "research-data", "devtools")
    os.makedirs(d, exist_ok=True)
    files = sorted(glob.glob(os.path.join(d, f"{page_key}-*.json")), key=os.path.getmtime)[-1:] + \
        [p for p in [os.path.join(d, f"{page_key}-mobile.png")] if os.path.isfile(p)]
    target = os.path.join(d, "visual-evidence.json")
    data = json.load(open(target, encoding="utf-8")) if os.path.isfile(target) else {"pages": []}
    data["pages"] = [p for p in data["pages"] if p["page_key"] != page_key] + [{
        "page_key": page_key, "url": url, "status": status, "reason": reason, "observed": observed or {},
        "inferred": inferred or {}, "files": [file_info(f) for f in files], "evidence": eid}]
    fd, tmp = tempfile.mkstemp(dir=d, prefix=".tmp-")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
    os.replace(tmp, target)
    return target, files
