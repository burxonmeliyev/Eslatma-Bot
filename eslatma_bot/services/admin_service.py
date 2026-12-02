import asyncio
import csv
import io
import logging
from dataclasses import dataclass
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from aiogram import Bot
from aiogram.exceptions import TelegramForbiddenError
from aiosqlite import Row

from config import TZ
from db.database import Database, db


logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class AdminStats:
    total_users: int
    joined_today: int
    active_last_7_days: int
    total_reminders: int
    active_reminders: int
    completed_reminders: int
    recurring_reminders: int


@dataclass(frozen=True)
class UserRecord:
    user_id: int
    username: str | None
    first_name: str | None
    joined_at: str
    last_active: str
    is_blocked: bool


@dataclass(frozen=True)
class UserSummary:
    user: UserRecord
    reminder_count: int


@dataclass(frozen=True)
class BroadcastReport:
    sent: int
    blocked: int
    errors: int


class AdminService:
    def __init__(self, database: Database = db) -> None:
        self.database = database

    async def track_user(
        self,
        user_id: int,
        username: str | None,
        first_name: str | None,
    ) -> bool:
        connection = self.database.connection
        if connection is None:
            raise RuntimeError("Ma'lumotlar bazasi ulanishi mavjud emas")

        cursor = await connection.execute(
            "SELECT is_blocked FROM users WHERE user_id = ?",
            (user_id,),
        )
        current = await cursor.fetchone()
        if current is not None and bool(current["is_blocked"]):
            return False

        now = datetime.now(ZoneInfo(TZ)).isoformat()
        await connection.execute(
            """
            INSERT INTO users (
                user_id, username, first_name, joined_at, last_active, is_blocked
            ) VALUES (?, ?, ?, ?, ?, 0)
            ON CONFLICT(user_id) DO UPDATE SET
                username = excluded.username,
                first_name = excluded.first_name,
                last_active = excluded.last_active
            """,
            (user_id, username, first_name, now, now),
        )
        await connection.commit()
        return True

    async def statistics(self) -> AdminStats:
        connection = self.database.connection
        if connection is None:
            raise RuntimeError("Ma'lumotlar bazasi ulanishi mavjud emas")

        now = datetime.now(ZoneInfo(TZ))
        today = now.date().isoformat()
        week_ago = (now - timedelta(days=7)).isoformat()
        cursor = await connection.execute(
            """
            SELECT
                COUNT(*) AS total,
                SUM(CASE WHEN substr(joined_at, 1, 10) = ? THEN 1 ELSE 0 END) AS today,
                SUM(CASE WHEN last_active >= ? THEN 1 ELSE 0 END) AS active
            FROM users
            """,
            (today, week_ago),
        )
        user_counts = await cursor.fetchone()
        cursor = await connection.execute(
            """
            SELECT
                COUNT(*) AS total,
                SUM(CASE WHEN done = 0 THEN 1 ELSE 0 END) AS active,
                SUM(CASE WHEN done = 1 THEN 1 ELSE 0 END) AS completed,
                SUM(CASE WHEN repeat_type IS NOT NULL THEN 1 ELSE 0 END) AS recurring
            FROM reminders
            """
        )
        reminder_counts = await cursor.fetchone()
        return AdminStats(
            total_users=user_counts["total"] or 0,
            joined_today=user_counts["today"] or 0,
            active_last_7_days=user_counts["active"] or 0,
            total_reminders=reminder_counts["total"] or 0,
            active_reminders=reminder_counts["active"] or 0,
            completed_reminders=reminder_counts["completed"] or 0,
            recurring_reminders=reminder_counts["recurring"] or 0,
        )

    async def list_users(self, offset: int = 0, limit: int = 10) -> list[UserRecord]:
        connection = self.database.connection
        if connection is None:
            raise RuntimeError("Ma'lumotlar bazasi ulanishi mavjud emas")

        cursor = await connection.execute(
            """
            SELECT user_id, username, first_name, joined_at, last_active, is_blocked
            FROM users
            ORDER BY joined_at DESC
            LIMIT ? OFFSET ?
            """,
            (limit, offset),
        )
        users: list[UserRecord] = []
        for row in await cursor.fetchall():
            users.append(await self._row_to_user(row))
        return users

    async def count_users(self) -> int:
        connection = self.database.connection
        if connection is None:
            raise RuntimeError("Ma'lumotlar bazasi ulanishi mavjud emas")

        cursor = await connection.execute("SELECT COUNT(*) AS total FROM users")
        row = await cursor.fetchone()
        return row["total"] if row is not None else 0

    async def search_user(self, query: str) -> UserSummary | None:
        connection = self.database.connection
        if connection is None:
            raise RuntimeError("Ma'lumotlar bazasi ulanishi mavjud emas")

        search_value = query.strip()
        if search_value.startswith("@"):
            search_value = search_value[1:]
        if not search_value:
            return None

        if search_value.isdigit():
            condition = "user_id = ?"
            parameter: int | str = int(search_value)
        else:
            condition = "lower(username) = lower(?)"
            parameter = search_value

        cursor = await connection.execute(
            f"""
            SELECT users.user_id, users.username, users.first_name,
                   users.joined_at, users.last_active, users.is_blocked,
                   (SELECT COUNT(*) FROM reminders
                    WHERE reminders.chat_id = users.user_id) AS reminder_count
            FROM users
            WHERE {condition}
            """,
            (parameter,),
        )
        row = await cursor.fetchone()
        if row is None:
            return None
        return UserSummary(
            user=await self._row_to_user(row),
            reminder_count=row["reminder_count"],
        )

    async def toggle_user_block(self, user_id: int) -> bool | None:
        connection = self.database.connection
        if connection is None:
            raise RuntimeError("Ma'lumotlar bazasi ulanishi mavjud emas")

        cursor = await connection.execute(
            "SELECT is_blocked FROM users WHERE user_id = ?",
            (user_id,),
        )
        row = await cursor.fetchone()
        if row is None:
            return None
        blocked = not bool(row["is_blocked"])
        await connection.execute(
            "UPDATE users SET is_blocked = ? WHERE user_id = ?",
            (int(blocked), user_id),
        )
        await connection.commit()
        return blocked

    async def set_user_blocked(self, user_id: int, blocked: bool) -> None:
        connection = self.database.connection
        if connection is None:
            raise RuntimeError("Ma'lumotlar bazasi ulanishi mavjud emas")

        await connection.execute(
            "UPDATE users SET is_blocked = ? WHERE user_id = ?",
            (int(blocked), user_id),
        )
        await connection.commit()

    async def export_users_csv(self) -> bytes:
        connection = self.database.connection
        if connection is None:
            raise RuntimeError("Ma'lumotlar bazasi ulanishi mavjud emas")

        cursor = await connection.execute(
            """
            SELECT user_id, username, first_name, joined_at, last_active, is_blocked
            FROM users
            ORDER BY joined_at DESC
            """
        )
        rows: list[Row] = await cursor.fetchall()
        output = io.StringIO(newline="")
        writer = csv.writer(output)
        writer.writerow(
            ("user_id", "username", "first_name", "joined_at", "last_active", "is_blocked")
        )
        for row in rows:
            writer.writerow(
                (
                    row["user_id"],
                    row["username"] or "",
                    row["first_name"] or "",
                    row["joined_at"],
                    row["last_active"],
                    row["is_blocked"],
                )
            )
        return output.getvalue().encode("utf-8-sig")

    async def broadcast(self, bot: Bot, text: str) -> BroadcastReport:
        connection = self.database.connection
        if connection is None:
            raise RuntimeError("Ma'lumotlar bazasi ulanishi mavjud emas")
        cursor = await connection.execute(
            "SELECT user_id FROM users WHERE is_blocked = 0 ORDER BY joined_at"
        )
        user_ids = [row["user_id"] for row in await cursor.fetchall()]
        sent = 0
        blocked = 0
        errors = 0

        for index, user_id in enumerate(user_ids):
            try:
                await bot.send_message(chat_id=user_id, text=text)
                sent += 1
            except TelegramForbiddenError:
                blocked += 1
                await self.set_user_blocked(user_id, True)
                logger.info("Xabar yuborib bo'lmadi, foydalanuvchi blokladi: %s", user_id)
            except Exception:
                errors += 1
                logger.exception("Ommaviy xabar yuborishda xatolik: %s", user_id)

            if index + 1 < len(user_ids):
                await asyncio.sleep(1 / 25)

        return BroadcastReport(sent=sent, blocked=blocked, errors=errors)

    async def _row_to_user(self, row: Row) -> UserRecord:
        return UserRecord(
            user_id=row["user_id"],
            username=row["username"],
            first_name=row["first_name"],
            joined_at=row["joined_at"],
            last_active=row["last_active"],
            is_blocked=bool(row["is_blocked"]),
        )


admin_service = AdminService()
