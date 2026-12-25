import json
import os
from datetime import datetime, timedelta, timezone
from typing import Any, Dict

from core.db import STUDIO_DIR

SNS_CONFIG_PATH = os.path.join(STUDIO_DIR, "config", "sns_metrics_config.json")
KST = timezone(timedelta(hours=9))


def load_sns_config(config_path: str = None) -> Dict[str, Any]:
    path = config_path or SNS_CONFIG_PATH
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def get_pacific_date_str(now_utc: datetime = None) -> str:
    """
    Returns YYYY-MM-DD in America/Los_Angeles timezone (YouTube API quota reset zone).
    Falls back safely to UTC-8 when OS tzdata is unavailable.
    """
    ref = now_utc or datetime.now(timezone.utc)
    if ref.tzinfo is None:
        ref = ref.replace(tzinfo=timezone.utc)
    try:
        from zoneinfo import ZoneInfo

        tz = ZoneInfo("America/Los_Angeles")
        return ref.astimezone(tz).strftime("%Y-%m-%d")
    except Exception:
        pst = timezone(timedelta(hours=-8))
        return ref.astimezone(pst).strftime("%Y-%m-%d")
