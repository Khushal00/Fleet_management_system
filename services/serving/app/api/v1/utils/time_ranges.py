"""Utilities for period-based time range parsing."""
from datetime import datetime, timedelta, timezone


def period_to_window(period: str) -> tuple[str, datetime, datetime]:
    """Convert API period string into normalized period + UTC window."""
    normalized = (period or "day").strip().lower()
    now = datetime.now(timezone.utc)

    if normalized == "hour":
        return normalized, now - timedelta(hours=1), now
    if normalized == "day":
        return normalized, now - timedelta(days=1), now
    if normalized == "week":
        return normalized, now - timedelta(days=7), now
    if normalized == "month":
        return normalized, now - timedelta(days=30), now

    # Safe fallback so invalid values don't crash handlers.
    return "day", now - timedelta(days=1), now
