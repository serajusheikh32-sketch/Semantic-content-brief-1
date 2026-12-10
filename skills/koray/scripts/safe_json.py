"""Write a JSON record whole or not at all: a crash or a usage limit in the middle of a write leaves the old file as it was."""
import json
import os
import tempfile
import time


def write(path, obj):
    text = json.dumps(obj, indent=1, ensure_ascii=False)
    path = os.path.abspath(path)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), prefix=".tmp-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        for n in range(6):
            try:
                os.replace(tmp, path)
                return
            except PermissionError:  # Windows: another program has the file open for a moment
                if n == 5:
                    raise
                time.sleep(0.2)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
