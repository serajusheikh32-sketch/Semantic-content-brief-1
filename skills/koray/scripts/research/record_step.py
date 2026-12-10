import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import safe_json
p, sid, step, done, note = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4].lower() == "true", sys.argv[5]
d = json.load(open(p, encoding="utf-8"))
d.setdefault("steps_done", [])
d["steps_done"] = [s for s in d["steps_done"] if str(s.get("id")) != sid] + [{"id": sid, "step": step, "done": done, "note": note}]
safe_json.write(p, d)
print(f"recorded step {sid}: done={done}")
