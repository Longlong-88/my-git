"""Shared date/time helpers used across analysis, monitoring, and dashboard.

Consolidates the repeated ISO-8601 parsing, period-boundary calculation,
and duration-formatting patterns that were previously scattered across
a dozen modules.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta


def parse_iso_timestamp(ts: str) -> datetime | None:
    """Parse an ISO-8601 timestamp string, returning a timezone-aware datetime.

    Returns ``None`` when *ts* is empty, ``None``, or malformed (no exception raised).
    """
    if not ts:
        return None
    try:
        # Normalise trailing 'Z' to +00:00 for fromisoformat compat
        return datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except (ValueError, TypeError, AttributeError):
        return None


def parse_iso_timestamp_strict(ts: str) -> datetime:
    """Like :func:`parse_iso_timestamp` but raises ValueError on failure."""
    if not ts:
        raise ValueError("时间戳字符串为空")
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


def format_iso(ts: datetime) -> str:
    """Format a datetime as ISO-8601 string (UTC, 'Z' suffix)."""
    return ts.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def format_display(ts: datetime | str) -> str:
    """Format a timestamp for human-readable display (YYYY-MM-DD HH:MM:SS)."""
    if isinstance(ts, str):
        dt = parse_iso_timestamp(ts)
        if dt is None:
            return ts
        return dt.strftime("%Y-%m-%d %H:%M:%S")
    return ts.strftime("%Y-%m-%d %H:%M:%S")


def duration_seconds(start: str, end: str) -> float:
    """Return wall-clock seconds between two ISO-8601 timestamps."""
    s = parse_iso_timestamp(start)
    e = parse_iso_timestamp(end)
    if s is None or e is None:
        return 0.0
    return max(0.0, (e - s).total_seconds())


def duration_minutes(start: str, end: str) -> float:
    """Return wall-clock minutes between two ISO-8601 timestamps."""
    return duration_seconds(start, end) / 60.0


def today() -> date:
    """Return today's date (local timezone)."""
    return date.today()


def days_ago(n: int) -> date:
    """Return the date *n* days before today."""
    return today() - timedelta(days=n)


def date_range_until(
    days_back: int, end_date: date | None = None,
) -> tuple[date, date]:
    """Return ``(start, end)`` for the *days_back* days up to *end_date*.

    Example: ``date_range_until(7)`` → (7 days ago, today).
    """
    end = end_date or today()
    start = end - timedelta(days=days_back)
    return start, end


def month_bounds(year: int, month: int) -> tuple[date, date]:
    """Return the first and last day of the given month."""
    first = date(year, month, 1)
    # Advance to next month, then back one day
    if month == 12:
        last = date(year + 1, 1, 1) - timedelta(days=1)
    else:
        last = date(year, month + 1, 1) - timedelta(days=1)
    return first, last


def current_month_bounds() -> tuple[date, date]:
    """Return the first and last day of the current month."""
    d = today()
    return month_bounds(d.year, d.month)


def is_expired(expiry_date_str: str) -> bool:
    """Check whether a YYYY-MM-DD discount / key has passed."""
    try:
        return datetime.strptime(expiry_date_str, "%Y-%m-%d").date() < today()
    except (ValueError, TypeError):
        return False


def days_remaining_in_month() -> int:
    """Return the number of calendar days left in the current month."""
    _, last = current_month_bounds()
    return max(0, (last - today()).days + 1)


def days_elapsed_in_month() -> int:
    """Return the number of calendar days passed in the current month."""
    first, _ = current_month_bounds()
    return max(1, (today() - first).days + 1)
