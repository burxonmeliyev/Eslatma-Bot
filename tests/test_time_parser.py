import asyncio
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from utils.time_parser import parse_natural


TZ = ZoneInfo("Asia/Tashkent")


def parse(text: str, now: datetime) -> tuple[datetime, str] | None:
    return asyncio.run(parse_natural(text, now))


@pytest.mark.parametrize(
    ("text", "expected", "reminder_text"),
    [
        ("bugun 18:00 kutubxona", datetime(2026, 12, 2, 18, 0, tzinfo=TZ), "kutubxona"),
        ("bugun 9:30 ishga borish", datetime(2026, 12, 2, 9, 30, tzinfo=TZ), "ishga borish"),
    ],
)
def test_today(text: str, expected: datetime, reminder_text: str) -> None:
    now = datetime(2026, 12, 2, 8, 0, tzinfo=TZ)
    result = parse(text, now)
    assert result is not None
    assert result == (expected, reminder_text)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("ertaga 9:30 dars", datetime(2026, 12, 3, 9, 30, tzinfo=TZ)),
        ("indinga 10:00 safar", datetime(2026, 12, 4, 10, 0, tzinfo=TZ)),
    ],
)
def test_relative_days(text: str, expected: datetime) -> None:
    now = datetime(2026, 12, 2, 8, 0, tzinfo=TZ)
    result = parse(text, now)
    assert result is not None
    assert result[0] == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("2 soatdan keyin uchrashuv", datetime(2026, 12, 2, 10, 0, tzinfo=TZ)),
        ("30 minutdan keyin qong'iroq", datetime(2026, 12, 2, 8, 30, tzinfo=TZ)),
    ],
)
def test_relative_hours_and_minutes(text: str, expected: datetime) -> None:
    now = datetime(2026, 12, 2, 8, 0, tzinfo=TZ)
    result = parse(text, now)
    assert result is not None
    assert result[0] == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("3 kundan keyin dam olish", datetime(2026, 12, 5, 8, 0, tzinfo=TZ)),
        ("3 kun keyin sayohat", datetime(2026, 12, 5, 8, 0, tzinfo=TZ)),
    ],
)
def test_relative_days_unit(text: str, expected: datetime) -> None:
    now = datetime(2026, 12, 2, 8, 0, tzinfo=TZ)
    result = parse(text, now)
    assert result is not None
    assert result[0] == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("dushanba 8:00 yigilish", datetime(2026, 12, 7, 8, 0, tzinfo=TZ)),
        ("yakshanba 10:00 oila", datetime(2026, 12, 6, 10, 0, tzinfo=TZ)),
    ],
)
def test_weekdays(text: str, expected: datetime) -> None:
    now = datetime(2026, 12, 2, 8, 0, tzinfo=TZ)
    result = parse(text, now)
    assert result is not None
    assert result[0] == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("05.12 18:30 uchrashuv", datetime(2026, 12, 5, 18, 30, tzinfo=TZ)),
        ("05.12.2026 18:30 uchrashuv", datetime(2026, 12, 5, 18, 30, tzinfo=TZ)),
    ],
)
def test_dot_dates(text: str, expected: datetime) -> None:
    now = datetime(2026, 12, 2, 8, 0, tzinfo=TZ)
    result = parse(text, now)
    assert result is not None
    assert result[0] == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("2026-12-05 18:30 uchrashuv", datetime(2026, 12, 5, 18, 30, tzinfo=TZ)),
        ("2026-12-06 9:30 dars", datetime(2026, 12, 6, 9, 30, tzinfo=TZ)),
    ],
)
def test_iso_dates(text: str, expected: datetime) -> None:
    now = datetime(2026, 12, 2, 8, 0, tzinfo=TZ)
    result = parse(text, now)
    assert result is not None
    assert result[0] == expected


def test_missing_text_is_none() -> None:
    now = datetime(2026, 12, 2, 8, 0, tzinfo=TZ)
    assert parse("ertaga 18:00", now) is None


def test_past_time_is_none() -> None:
    now = datetime(2026, 12, 2, 18, 30, tzinfo=TZ)
    assert parse("bugun 18:00 matn", now) is None
