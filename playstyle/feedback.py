"""Real-user feedback log: one JSON object per line (JSONL) in feedback/feedback.jsonl.

Note: Streamlit Community Cloud wipes the disk when the app restarts. After a user test,
download the log from the admin view (?admin=1).
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from .config import FEEDBACK_DIR

LOG_PATH = FEEDBACK_DIR / "feedback.jsonl"


def log_event(kind: str, path: Path = LOG_PATH, **fields) -> None:
    """kind: 'vote' (thumbs on one pick) | 'overall' (overall satisfaction)"""
    path.parent.mkdir(parents=True, exist_ok=True)
    record = {"ts": int(time.time()), "kind": kind, **fields}
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")


def read_log(path: Path = LOG_PATH) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
