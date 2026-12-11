import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("CALL_LOG_PATH", "data/test-calls.jsonl")
