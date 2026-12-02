import asyncio
import sqlite3
from pathlib import Path

import pytest

from db.database import Database
from utils.time_parser import RepeatRule, parse_recurring


@pytest.mark.parametrize(
    ("text", "repeat_time", "reminder_text"),
    [
        ("har kuni 8:00 dori ichish", "08:00", "dori ichish"),
        ("har kuni 18:45 yurish", "18:45", "yurish"),
    ],
)
def test_daily_recurring(text: str, repeat_time: str, reminder_text: str) -> None:
    parsed = parse_recurring(text)
    assert parsed is not None
    rule, parsed_text = parsed
    assert rule == RepeatRule("daily", None, repeat_time)
    assert parsed_text == reminder_text


@pytest.mark.parametrize(
    ("text", "repeat_day", "repeat_time", "reminder_text"),
    [
        ("har dushanba 9:00 yig'ilish", 0, "09:00", "yig'ilish"),
        ("har hafta juma 18:00 dars", 4, "18:00", "dars"),
    ],
)
def test_weekly_recurring(
    text: str,
    repeat_day: int,
    repeat_time: str,
    reminder_text: str,
) -> None:
    parsed = parse_recurring(text)
    assert parsed is not None
    rule, parsed_text = parsed
    assert rule == RepeatRule("weekly", repeat_day, repeat_time)
    assert parsed_text == reminder_text


@pytest.mark.parametrize(
    ("text", "repeat_day", "repeat_time", "reminder_text"),
    [
        ("har oy 1 10:00 ijara", 1, "10:00", "ijara"),
        ("har oy 31 8:30 hisob-kitob", 31, "08:30", "hisob-kitob"),
    ],
)
def test_monthly_recurring(
    text: str,
    repeat_day: int,
    repeat_time: str,
    reminder_text: str,
) -> None:
    parsed = parse_recurring(text)
    assert parsed is not None
    rule, parsed_text = parsed
    assert rule == RepeatRule("monthly", repeat_day, repeat_time)
    assert parsed_text == reminder_text


@pytest.mark.parametrize(
    "text",
    [
        "har kuni 25:00 dori",
        "har dushanba 12:60 yig'ilish",
        "har hafta yakshanba 24:00 dam",
        "har oy 32 10:00 to'lov",
        "har kuni matnsiz",
    ],
)
def test_invalid_recurring_returns_none(text: str) -> None:
    assert parse_recurring(text) is None


def test_recurring_time_defaults_to_nine() -> None:
    parsed = parse_recurring("har kuni dori ichish")
    assert parsed is not None
    rule, reminder_text = parsed
    assert rule == RepeatRule("daily", None, "09:00")
    assert reminder_text == "dori ichish"


def test_old_database_migrates_recurring_columns(tmp_path: Path) -> None:
    database_path = tmp_path / "old-reminders.db"
    connection = sqlite3.connect(database_path)
    connection.execute(
        """
        CREATE TABLE reminders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id INTEGER NOT NULL,
            text TEXT NOT NULL,
            run_at TEXT NOT NULL,
            done INTEGER NOT NULL DEFAULT 0
        )
        """
    )
    connection.execute(
        "INSERT INTO reminders (chat_id, text, run_at) VALUES (1, 'old', '2026-12-03T09:00:00')"
    )
    connection.commit()
    connection.close()

    async def verify_migration() -> None:
        database = Database(str(database_path))
        await database.connect()
        await database.init_db()
        assert database.connection is not None
        cursor = await database.connection.execute("PRAGMA table_info(reminders)")
        columns = {row["name"] for row in await cursor.fetchall()}
        assert {"repeat_type", "repeat_day", "repeat_time"} <= columns
        cursor = await database.connection.execute(
            "SELECT repeat_type, repeat_day, repeat_time FROM reminders WHERE id = 1"
        )
        row = await cursor.fetchone()
        assert row is not None
        assert tuple(row) == (None, None, None)
        await database.close()

    asyncio.run(verify_migration())
