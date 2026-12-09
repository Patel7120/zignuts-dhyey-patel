"""The one place "today" comes from, so tests can pin it (the fixed_today fixture)."""

import datetime as dt
from zoneinfo import ZoneInfo

from app.core.config import get_settings


def today() -> dt.date:
    """Today's date in APP_TIMEZONE (default UTC)."""
    return dt.datetime.now(ZoneInfo(get_settings().APP_TIMEZONE)).date()
