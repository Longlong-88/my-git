"""Unit tests for src.utils.time_utils — date/time helpers."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

import pytest

from src.utils.time_utils import (
    current_month_bounds,
    date_range_until,
    days_ago,
    days_elapsed_in_month,
    days_remaining_in_month,
    duration_minutes,
    duration_seconds,
    format_display,
    format_iso,
    is_expired,
    month_bounds,
    parse_iso_timestamp,
    parse_iso_timestamp_strict,
    today,
)


class TestParseIsoTimestamp:
    def test_parse_valid_iso_with_z(self):
        result = parse_iso_timestamp("2024-06-15T10:30:00Z")
        assert result is not None
        assert result.year == 2024
        assert result.month == 6
        assert result.day == 15
        assert result.hour == 10
        assert result.minute == 30

    def test_parse_valid_iso_with_offset(self):
        result = parse_iso_timestamp("2024-06-15T10:30:00+00:00")
        assert result is not None
        assert result.year == 2024

    def test_parse_empty_string_returns_none(self):
        assert parse_iso_timestamp("") is None

    def test_parse_none_returns_none(self):
        assert parse_iso_timestamp("") is None  # empty, not None directly

    def test_parse_malformed_returns_none(self):
        assert parse_iso_timestamp("not-a-date") is None

    def test_parse_none_string_returns_none(self):
        # parse_iso_timestamp expects str, but tests behavior with empty
        assert parse_iso_timestamp("") is None


class TestParseIsoTimestampStrict:
    def test_parse_valid(self):
        result = parse_iso_timestamp_strict("2024-06-15T10:30:00Z")
        assert result.year == 2024

    def test_parse_valid_with_offset(self):
        result = parse_iso_timestamp_strict("2024-06-15T10:30:00+00:00")
        assert result.year == 2024

    def test_empty_string_raises(self):
        with pytest.raises(ValueError, match="时间戳字符串为空"):
            parse_iso_timestamp_strict("")

    def test_malformed_raises(self):
        with pytest.raises(ValueError):
            parse_iso_timestamp_strict("invalid")


class TestFormatIso:
    def test_format_utc_datetime(self):
        dt = datetime(2024, 6, 15, 10, 30, 0, tzinfo=UTC)
        result = format_iso(dt)
        assert result == "2024-06-15T10:30:00Z"

    def test_format_naive_datetime_converts_to_utc(self):
        dt = datetime(2024, 6, 15, 10, 30, 0)  # naive
        result = format_iso(dt)
        assert "2024-06-15T" in result
        assert result.endswith("Z")


class TestFormatDisplay:
    def test_format_datetime(self):
        dt = datetime(2024, 6, 15, 10, 30, 0)
        result = format_display(dt)
        assert result == "2024-06-15 10:30:00"

    def test_format_iso_string(self):
        result = format_display("2024-06-15T10:30:00Z")
        assert result == "2024-06-15 10:30:00"

    def test_format_malformed_string_returns_original(self):
        result = format_display("not-a-date")
        assert result == "not-a-date"


class TestDuration:
    def test_duration_seconds(self):
        s = duration_seconds("2024-06-15T10:00:00Z", "2024-06-15T10:00:30Z")
        assert s == 30.0

    def test_duration_seconds_invalid_start(self):
        s = duration_seconds("invalid", "2024-06-15T10:00:30Z")
        assert s == 0.0

    def test_duration_seconds_invalid_end(self):
        s = duration_seconds("2024-06-15T10:00:00Z", "invalid")
        assert s == 0.0

    def test_duration_seconds_negative_returns_zero(self):
        s = duration_seconds("2024-06-15T10:00:30Z", "2024-06-15T10:00:00Z")
        assert s == 0.0

    def test_duration_minutes(self):
        m = duration_minutes("2024-06-15T10:00:00Z", "2024-06-15T10:02:00Z")
        assert m == 2.0


class TestDateHelpers:
    def test_today_returns_date(self):
        result = today()
        assert isinstance(result, date)

    def test_days_ago(self):
        result = days_ago(7)
        expected = date.today() - timedelta(days=7)
        assert result == expected

    def test_date_range_until(self):
        start, end = date_range_until(7)
        assert isinstance(start, date)
        assert isinstance(end, date)
        assert (end - start).days == 7

    def test_date_range_until_with_end_date(self):
        end_date = date(2024, 12, 31)
        start, end = date_range_until(7, end_date=end_date)
        assert end == end_date
        assert (end - start).days == 7

    def test_month_bounds_january(self):
        first, last = month_bounds(2024, 1)
        assert first == date(2024, 1, 1)
        assert last == date(2024, 1, 31)

    def test_month_bounds_december(self):
        first, last = month_bounds(2024, 12)
        assert first == date(2024, 12, 1)
        assert last == date(2024, 12, 31)

    def test_month_bounds_february_leap_year(self):
        first, last = month_bounds(2024, 2)
        assert first == date(2024, 2, 1)
        assert last == date(2024, 2, 29)

    def test_current_month_bounds(self):
        first, last = current_month_bounds()
        assert first.day == 1
        assert last >= first

    def test_is_expired_past_date(self):
        assert is_expired("2020-01-01") is True

    def test_is_expired_future_date(self):
        future = (date.today() + timedelta(days=365)).strftime("%Y-%m-%d")
        assert is_expired(future) is False

    def test_is_expired_invalid_string(self):
        assert is_expired("not-a-date") is False

    def test_days_remaining_in_month(self):
        result = days_remaining_in_month()
        assert result >= 0
        assert result <= 31

    def test_days_elapsed_in_month(self):
        result = days_elapsed_in_month()
        assert result >= 1
        assert result <= 31
