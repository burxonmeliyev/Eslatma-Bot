import asyncio
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock
from zoneinfo import ZoneInfo

from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage

from db.models import Reminder
from handlers import fsm
from keyboards.inline import (
    ReminderDeliveryCallback,
    ReminderFlowCallback,
    ReminderListCallback,
)
from utils.time_parser import RepeatRule


def test_callback_data_pack_unpack() -> None:
    flow = ReminderFlowCallback(action="type", value="weekly")
    assert ReminderFlowCallback.unpack(flow.pack()) == flow

    reminders = ReminderListCallback(action="confirm", reminder_id=12, page=2)
    assert ReminderListCallback.unpack(reminders.pack()) == reminders

    delivery = ReminderDeliveryCallback(action="snooze5", reminder_id=12)
    assert ReminderDeliveryCallback.unpack(delivery.pack()) == delivery


def test_fsm_text_type_time_save_flow(monkeypatch) -> None:
    async def run_flow() -> None:
        storage = MemoryStorage()
        state = FSMContext(
            storage=storage,
            key=StorageKey(bot_id=1, chat_id=55, user_id=55),
        )
        message = SimpleNamespace(
            text="Dori ichish",
            chat=SimpleNamespace(id=55),
            answer=AsyncMock(),
        )
        callback_message = SimpleNamespace(
            chat=SimpleNamespace(id=55),
            edit_text=AsyncMock(),
        )
        callback = SimpleNamespace(
            message=callback_message,
            bot=object(),
            answer=AsyncMock(),
        )
        reminder = Reminder(
            id=77,
            chat_id=55,
            text="Dori ichish",
            run_at=datetime.now(ZoneInfo("Asia/Tashkent")),
            repeat_type="daily",
            repeat_time="18:00",
        )
        add_mock = AsyncMock(return_value=reminder)
        schedule_mock = AsyncMock()
        monkeypatch.setattr(fsm.reminder_service, "add", add_mock)
        monkeypatch.setattr(fsm, "schedule_reminder", schedule_mock)

        await fsm.start_creation(message, state)
        message.text = "Dori ichish"
        await fsm.capture_reminder_text(message, state)
        await fsm.handle_flow_callback(
            callback,
            ReminderFlowCallback(action="type", value="daily"),
            state,
        )
        await fsm.handle_flow_callback(
            callback,
            ReminderFlowCallback(action="time", value="18:00"),
            state,
        )
        await fsm.handle_flow_callback(
            callback,
            ReminderFlowCallback(action="save"),
            state,
        )

        add_mock.assert_awaited_once_with(
            55,
            "Dori ichish",
            None,
            RepeatRule("daily", None, "18:00"),
        )
        schedule_mock.assert_awaited_once()
        callback.answer.assert_awaited()
        assert await state.get_state() is None
        await storage.close()

    asyncio.run(run_flow())
