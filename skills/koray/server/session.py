"""One path per session (U-134): brief, map or audit. The state lives in <project>/.koray/session.json, so a restarted
server keeps the same lock; another path needs reset=True, which only the user asks for."""
import datetime
import json
import os
import tempfile

PATHS = ("brief", "map", "audit")
PATH_FOLDERS = {"brief": "koray-brief", "map": "koray-map", "audit": "koray-audit"}


class PathLockError(Exception):
    pass


class Session:
    def __init__(self, state_file):
        self.file = os.path.abspath(state_file)

    def current(self):
        if not os.path.isfile(self.file):
            return None
        with open(self.file, encoding="utf-8") as f:
            return json.load(f)

    def require(self):
        cur = self.current()
        if not cur:
            raise PathLockError("start_path first: start_path('brief' | 'map' | 'audit', '<project folder>')")
        return cur

    def start(self, path, project_dir, reset=False):
        if path not in PATHS:
            raise PathLockError(f"unknown path '{path}': brief, map or audit")
        cur = self.current()
        if cur and cur["path"] == path:
            return cur
        if cur and not reset:
            raise PathLockError(f"this project is locked to the {cur['path']} path; another path needs "
                                f"start_path(..., reset=True), asked by the user")
        state = {"path": path, "project_dir": os.path.abspath(project_dir),
                 "started": datetime.datetime.now().astimezone().isoformat(timespec="seconds")}
        if cur:
            state["previous"] = cur["path"]
        os.makedirs(os.path.dirname(self.file), exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(self.file), prefix=".tmp-")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=1)
        os.replace(tmp, self.file)
        return state
