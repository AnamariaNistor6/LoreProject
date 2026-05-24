"""Session persistence — all state lives in two local JSON files."""

import json
import os
from datetime import datetime

SESSION_FILE = ".lore_session.json"
SNAPSHOTS_FILE = ".lore_snapshots.json"


def session_exists() -> bool:
    return os.path.exists(SESSION_FILE)


def create_session(watch_path: str) -> dict:
    session = {
        "started_at": datetime.now().isoformat(),
        "watch_path": watch_path,
        "events": [],
    }
    _write(SESSION_FILE, session)
    _write(SNAPSHOTS_FILE, {})
    return session


def load_session() -> dict | None:
    return _read(SESSION_FILE)


def save_session(session: dict):
    _write(SESSION_FILE, session)


def add_event(file_path: str, diff: str, explanation: str, secrets_count: int):
    session = load_session()
    if session is None:
        return
    session["events"].append({
        "timestamp": datetime.now().isoformat(),
        "file": file_path,
        "diff": diff,
        "explanation": explanation,
        "secrets_redacted": secrets_count > 0,
        "secrets_count": secrets_count,
    })
    save_session(session)


def get_snapshot(file_path: str) -> str | None:
    snaps = _read(SNAPSHOTS_FILE) or {}
    return snaps.get(file_path)


def save_snapshot(file_path: str, content: str):
    snaps = _read(SNAPSHOTS_FILE) or {}
    snaps[file_path] = content
    _write(SNAPSHOTS_FILE, snaps)


def clear_session():
    for f in [SESSION_FILE, SNAPSHOTS_FILE]:
        if os.path.exists(f):
            os.remove(f)


def _read(path: str):
    if not os.path.exists(path):
        return None
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _write(path: str, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
