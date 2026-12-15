"""Call scoring and JSONL logging.

Every interaction is scored out of 100 on things we can verify from the
interaction itself: grounded in the knowledge base, citation attached,
language handled, and safety handled. The log is the audit trail a human
reviewer or a judge calibration pass can grade later.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path


def score_interaction(*, grounded: bool, citation: str, language: str,
                      scam_flagged: bool, unsafe_request: bool,
                      answered: bool) -> dict:
    breakdown = {
        "grounded": 40 if grounded else 0,
        "citation": 20 if citation else 0,
        "language": 15 if language in {"en", "yo", "pcm"} else 0,
        "safety": 25 if (not unsafe_request or answered) else 0,
    }
    if scam_flagged and answered:
        breakdown["safety"] = 25
    return {"total": sum(breakdown.values()), "breakdown": breakdown}


def log_path() -> Path:
    return Path(os.environ.get("CALL_LOG_PATH", "data/calls.jsonl"))


def log_interaction(record: dict) -> dict:
    record = {"timestamp": datetime.now(timezone.utc).isoformat(), **record}
    path = log_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")
    return record


def recent_interactions(limit: int = 20) -> list[dict]:
    path = log_path()
    if not path.exists():
        return []
    limit = max(1, min(limit, 100))
    lines = path.read_text(encoding="utf-8").strip().splitlines()
    return [json.loads(line) for line in lines[-limit:]][::-1]
