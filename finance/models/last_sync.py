"""When this account's budget was last synced, in words. ``sync_now`` writes
``last_sync_profile.json`` at the end of every successful sync, so the file's
time is the time of the sync."""

from __future__ import annotations

import json
import time
from typing import Optional

from ..utils.app_paths import account_firebase_dir
from ..utils.safe import PARSE_ERRORS
from .firebase_session import FirebaseSessionStore


def describe_age(seconds: float) -> str:
    minutes = int(max(0.0, seconds) // 60)
    if minutes < 1:
        return "סונכרן עכשיו"
    if minutes < 60:
        return "סונכרן לפני דקה" if minutes == 1 else f"סונכרן לפני {minutes} דק׳"
    hours = minutes // 60
    if hours < 24:
        return "סונכרן לפני שעה" if hours == 1 else f"סונכרן לפני {hours} שעות"
    days = hours // 24
    return "סונכרן אתמול" if days == 1 else f"סונכרן לפני {days} ימים"


def last_sync_text(now: Optional[float] = None) -> str:
    """Empty when logged out, or when this budget was never synced here."""
    try:
        session = FirebaseSessionStore().load()
        wid = str(session.workspace_id or "").strip()
        if not (session.is_logged_in and wid):
            return ""
        path = account_firebase_dir() / "last_sync_profile.json"
        if json.loads(path.read_text(encoding="utf-8")).get("workspace_id") != wid:
            return ""
        return describe_age((time.time() if now is None else now) - path.stat().st_mtime)
    except (OSError, *PARSE_ERRORS):
        return ""
