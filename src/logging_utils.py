from __future__ import annotations
from datetime import datetime, timezone
from pathlib import Path

LOG_PATH = Path("Logs.md")

def log_event(level: str, message: str) -> None:
    timestamp = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    if not LOG_PATH.exists():
        LOG_PATH.write_text("# Extraction Logs\n\n| Timestamp | Level | Event |\n|---|---|---|\n", encoding="utf-8")
    safe = message.replace("|", r"\|").replace("\n", " ")
    with LOG_PATH.open("a", encoding="utf-8") as handle:
        handle.write(f"| {timestamp} | {level} | {safe} |\n")
