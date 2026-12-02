import asyncio
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

from aiogram.types import Chat, Message, Update, User

from db.database import Database
from filters import admin as admin_filter_module
from filters.admin import AdminFilter
from handlers.start import about_handler
from middlewares import user_tracking
from services.admin_service import AdminService


def test_admin_filter_allows_only_admins(monkeypatch) -> None:
    async def verify() -> None:
        monkeypatch.setattr(admin_filter_module, "ADMIN_IDS", [123])
        admin = SimpleNamespace(from_user=SimpleNamespace(id=123))
        regular_user = SimpleNamespace(from_user=SimpleNamespace(id=456))
        filter_instance = AdminFilter()
        assert await filter_instance(admin)
        assert not await filter_instance(regular_user)

    asyncio.run(verify())


def test_admin_statistics(tmp_path: Path) -> None:
    async def verify() -> None:
        database = Database(str(tmp_path / "admin-stats.db"))
        await database.connect()
        await database.init_db()
        service = AdminService(database)
        assert await service.track_user(10, "first", "First")
        assert await service.track_user(20, "second", "Second")
        assert database.connection is not None
        await database.connection.executemany(
            """
            INSERT INTO reminders (
                chat_id, text, run_at, done, repeat_type, repeat_day, repeat_time
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (10, "Faol", "2026-12-03T08:00:00+05:00", 0, None, None, None),
                (10, "Bajarilgan", "2026-12-03T08:00:00+05:00", 1, None, None, None),
                (20, "Takroriy", "2026-12-03T08:00:00+05:00", 0, "daily", None, "08:00"),
            ],
        )
        await database.connection.commit()

        stats = await service.statistics()
        assert stats.total_users == 2
        assert stats.joined_today == 2
        assert stats.active_last_7_days == 2
        assert stats.total_reminders == 3
        assert stats.active_reminders == 2
        assert stats.completed_reminders == 1
        assert stats.recurring_reminders == 1
        await database.close()

    asyncio.run(verify())


def test_blocked_user_update_is_rejected(monkeypatch) -> None:
    async def verify() -> None:
        track_mock = AsyncMock(return_value=False)
        monkeypatch.setattr(user_tracking.admin_service, "track_user", track_mock)
        message = Message(
            message_id=1,
            date=datetime.now(),
            chat=Chat(id=123, type="private"),
            from_user=User(id=123, is_bot=False, first_name="Blocked"),
            text="/start",
        )
        update = Update(update_id=1, message=message)
        handler = AsyncMock()
        middleware = user_tracking.UserTrackingMiddleware()

        result = await middleware(handler, update, {})
        assert result is None
        handler.assert_not_awaited()
        track_mock.assert_awaited_once()

    asyncio.run(verify())


def test_about_includes_developer_name() -> None:
    async def verify() -> None:
        message = SimpleNamespace(answer=AsyncMock())
        await about_handler(message)
        text = message.answer.await_args.args[0]
        assert "Meliyev Burxon" in text

    asyncio.run(verify())
