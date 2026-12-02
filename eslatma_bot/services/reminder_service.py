from datetime import datetime
from typing import Iterable
from zoneinfo import ZoneInfo

from aiogram import Bot
from aiosqlite import Row

from db.database import db
from db.models import Reminder
from services.scheduler import schedule_reminder
from config import TZ
from utils.time_parser import RepeatRule


class ReminderService:
    async def add(
        self,
        chat_id: int,
        text: str,
        run_at: datetime | None,
        repeat_rule: RepeatRule | None = None,
    ) -> Reminder:
        if db.connection is None:
            raise RuntimeError("Ma'lumotlar bazasi ulanishi mavjud emas")

        if run_at is None:
            run_at = datetime.now(ZoneInfo(TZ))

        cursor = await db.connection.execute(
            """
            INSERT INTO reminders (
                chat_id, text, run_at, done, repeat_type, repeat_day, repeat_time
            ) VALUES (?, ?, ?, 0, ?, ?, ?)
            """,
            (
                chat_id,
                text,
                run_at.isoformat(),
                repeat_rule.repeat_type if repeat_rule else None,
                repeat_rule.repeat_day if repeat_rule else None,
                repeat_rule.repeat_time if repeat_rule else None,
            ),
        )
        await db.connection.commit()

        return Reminder(
            id=cursor.lastrowid,
            chat_id=chat_id,
            text=text,
            run_at=run_at,
            done=False,
            repeat_type=repeat_rule.repeat_type if repeat_rule else None,
            repeat_day=repeat_rule.repeat_day if repeat_rule else None,
            repeat_time=repeat_rule.repeat_time if repeat_rule else None,
        )

    async def list(self, chat_id: int) -> list[Reminder]:
        if db.connection is None:
            raise RuntimeError("Ma'lumotlar bazasi ulanishi mavjud emas")

        cursor = await db.connection.execute(
            """
            SELECT id, chat_id, text, run_at, done,
                   repeat_type, repeat_day, repeat_time
            FROM reminders
            WHERE chat_id = ? AND done = 0
            ORDER BY run_at
            """,
            (chat_id,),
        )
        rows = await cursor.fetchall()
        reminders: list[Reminder] = []
        for row in rows:
            reminders.append(await self._row_to_reminder(row))
        return reminders

    async def get(self, reminder_id: int, chat_id: int) -> Reminder | None:
        if db.connection is None:
            raise RuntimeError("Ma'lumotlar bazasi ulanishi mavjud emas")

        cursor = await db.connection.execute(
            """
            SELECT id, chat_id, text, run_at, done,
                   repeat_type, repeat_day, repeat_time
            FROM reminders
            WHERE id = ? AND chat_id = ?
            """,
            (reminder_id, chat_id),
        )
        row = await cursor.fetchone()
        if row is None:
            return None
        return await self._row_to_reminder(row)

    async def delete(self, reminder_id: int, chat_id: int) -> bool:
        if db.connection is None:
            raise RuntimeError("Ma'lumotlar bazasi ulanishi mavjud emas")

        cursor = await db.connection.execute(
            "DELETE FROM reminders WHERE id = ? AND chat_id = ?",
            (reminder_id, chat_id),
        )
        await db.connection.commit()
        return cursor.rowcount > 0

    async def mark_done(self, reminder_id: int) -> None:
        if db.connection is None:
            return

        await db.connection.execute(
            "UPDATE reminders SET done = 1 WHERE id = ?",
            (reminder_id,),
        )
        await db.connection.commit()

    async def restore_pending(self, bot: Bot) -> None:
        if db.connection is None:
            raise RuntimeError("Ma'lumotlar bazasi ulanishi mavjud emas")

        cursor = await db.connection.execute(
            """
            SELECT id, chat_id, text, run_at, done,
                   repeat_type, repeat_day, repeat_time
            FROM reminders
            WHERE done = 0
            """
        )
        rows: Iterable[Row] = await cursor.fetchall()

        for row in rows:
            reminder = await self._row_to_reminder(row)
            await schedule_reminder(
                bot=bot,
                reminder_id=reminder.id,
                chat_id=reminder.chat_id,
                text=reminder.text,
                run_at=reminder.run_at,
                repeat_type=reminder.repeat_type,
                repeat_day=reminder.repeat_day,
                repeat_time=reminder.repeat_time,
            )

    async def _row_to_reminder(self, row: Row) -> Reminder:
        return Reminder(
            id=row["id"],
            chat_id=row["chat_id"],
            text=row["text"],
            run_at=datetime.fromisoformat(row["run_at"]),
            done=bool(row["done"]),
            repeat_type=row["repeat_type"],
            repeat_day=row["repeat_day"],
            repeat_time=row["repeat_time"],
        )


reminder_service = ReminderService()
