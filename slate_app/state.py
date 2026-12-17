"""Persistent state for Slate (settings, bookmarks, session)."""

import json
import os
import uuid
from datetime import datetime
from pathlib import Path

APP_NAME = "Slate"


def app_dir():
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    path = Path(base) / APP_NAME
    path.mkdir(parents=True, exist_ok=True)
    return path


STATE_FILE = app_dir() / "state.json"


DEFAULT_GROUPS = [
    {"id": "work", "name": "Work", "color": "#4F8EF7"},
    {"id": "personal", "name": "Personal", "color": "#33C47A"},
    {"id": "today", "name": "Today", "color": "#F2A93B"},
]


def new_id():
    return uuid.uuid4().hex[:12]


def now_iso():
    return datetime.now().isoformat(timespec="seconds")


def default_state():
    return {
        "version": 1,
        "theme": "dark",
        "word_wrap": True,
        "show_statusbar": True,
        "show_sidebar": True,
        "show_explorer": False,
        "bookmark_mode": "list",
        "sidebar_view": "bookmarks",
        "search_scope": "open",
        "search_folder": "",
        "sidebar_width": 300,
        "font": {"family": "Consolas", "size": 11, "bold": False, "italic": False},
        # Editor / workbench motion settings (mirrors VS Code settings).
        "cursor_smooth_caret": True,
        "cursor_blinking": "smooth",
        "editor_smooth_scrolling": True,
        "list_smooth_scrolling": True,
        "typewriter_mode": False,
        "show_typing_speed": True,
        "ui_motion": True,
        "animation_speed": 1.0,
        "auto_save": True,
        "auto_save_interval": 5,
        "zoom_per_tab": True,
        "groups": [dict(g) for g in DEFAULT_GROUPS],
        "active_group_id": "work",
        "bookmarks": [],
        "reel_group_id": "__all__",
        "session": {"tabs": [], "active": 0},
    }


def load_state():
    if not STATE_FILE.exists():
        return default_state()
    try:
        data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except Exception:
        return default_state()

    merged = default_state()
    for key, value in data.items():
        if key == "groups" and not value:
            continue
        merged[key] = value

    if not merged.get("groups"):
        merged["groups"] = [dict(g) for g in DEFAULT_GROUPS]
    if not isinstance(merged.get("bookmarks"), list):
        merged["bookmarks"] = []
    if not isinstance(merged.get("session"), dict):
        merged["session"] = {"tabs": [], "active": 0}
    return merged


def save_state(state):
    tmp = STATE_FILE.with_suffix(".json.tmp")
    tmp.write_text(
        json.dumps(state, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    tmp.replace(STATE_FILE)
