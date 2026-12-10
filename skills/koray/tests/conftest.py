import os
import sys

# children (plugin scripts run by tests) must write UTF-8, not the Windows code page
os.environ.setdefault("PYTHONUTF8", "1")
os.environ.setdefault("PYTHONIOENCODING", "utf-8")

HERE = os.path.dirname(os.path.abspath(__file__))
KORAY = os.path.dirname(HERE)
if KORAY not in sys.path:
    sys.path.insert(0, KORAY)
