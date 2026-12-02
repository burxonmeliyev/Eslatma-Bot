from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from aiogram import F, Router
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from config import DEVELOPER_NAME, TZ
from db.models import Reminder
from keyboards.inline import (
    ReminderDeliveryCallback,
    ReminderFlowCallback,
    ReminderListCallback,
    date_choice_keyboard,
    delete_confirmation_keyboard,
    main_menu_keyboard,
    reminder_list_keyboard,
    reminder_type_keyboard,
    save_confirmation_keyboard,
    time_choice_keyboard,
    weekday_choice_keyboard,
)
from services.reminder_service import reminder_service
from services.scheduler import (
    remove_reminder_job,
    schedule_reminder,
    schedule_snooze,
)
from utils.time_parser import (
    RepeatRule,
    build_local_datetime,
    parse_calendar_date,
    parse_clock_time,
    parse_month_day,
)


router = Router()
_WEEKDAY_NAMES = (
    "dushanba",
    "seshanba",
    "chorshanba",
    "payshanba",
    "juma",
    "shanba",
    "yakshanba",
)


class ReminderCreation(StatesGroup):
    waiting_text = State()
    choosing_type = State()
    choosing_date = State()
    waiting_date = State()
    choosing_weekday = State()
    waiting_month_day = State()
    choosing_time = State()
    waiting_time = State()
    confirming = State()


async def _send_time_prompt(message: Message, edit: bool = False) -> None:
    keyboard = await time_choice_keyboard()
    if edit:
        await message.edit_text("Soatni tanlang:", reply_markup=keyboard)
    else:
        await message.answer("Soatni tanlang:", reply_markup=keyboard)


async def _make_summary(data: dict[str, object]) -> str:
    reminder_text = str(data["text"])
    repeat_type = data.get("repeat_type")
    repeat_time = str(data["repeat_time"])
    if repeat_type is None:
        date_text = str(data["date"])
        label = f"Bir marta — {date_text} {repeat_time}"
    elif repeat_type == "daily":
        label = f"Har kuni {repeat_time}"
    elif repeat_type == "weekly":
        weekday = _WEEKDAY_NAMES[int(data["repeat_day"])]
        label = f"Har hafta {weekday} {repeat_time}"
    else:
        label = f"Har oy {data['repeat_day']}-kun {repeat_time}"
    return f"Eslatma: {reminder_text}\nTakrorlanishi: {label}"


async def _show_reminder_list(
    message: Message,
    chat_id: int,
    page: int,
    edit: bool,
) -> None:
    reminders = await reminder_service.list(chat_id)
    if not reminders:
        if edit:
            await message.edit_text("Eslatmalar yo'q.", reply_markup=None)
        else:
            await message.answer("Eslatmalar yo'q.")
        return

    page_count = (len(reminders) + 4) // 5
    page = max(0, min(page, page_count - 1))
    lines: list[str] = []
    for reminder in reminders[page * 5 : page * 5 + 5]:
        if reminder.repeat_type == "daily" and reminder.repeat_time is not None:
            label = f"🔁 har kuni {reminder.repeat_time}"
        elif reminder.repeat_type == "weekly" and reminder.repeat_time is not None:
            weekday = _WEEKDAY_NAMES[reminder.repeat_day or 0]
            label = f"🔁 har {weekday} {reminder.repeat_time}"
        elif reminder.repeat_type == "monthly" and reminder.repeat_time is not None:
            label = f"🔁 har oy {reminder.repeat_day} {reminder.repeat_time}"
        else:
            label = reminder.run_at.strftime("%Y-%m-%d %H:%M")
        lines.append(f"{reminder.id}. {label} — {reminder.text}")

    keyboard = await reminder_list_keyboard(reminders, page)
    text = "\n".join(lines)
    if edit:
        await message.edit_text(text, reply_markup=keyboard)
    else:
        await message.answer(text, reply_markup=keyboard)


@router.message(Command("cancel"))
async def cancel_fsm(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(
        "Amal bekor qilindi.",
        reply_markup=await main_menu_keyboard(),
    )


@router.message(StateFilter(None), F.text == "➕ Yangi eslatma")
async def start_creation(message: Message, state: FSMContext) -> None:
    await state.set_state(ReminderCreation.waiting_text)
    await message.answer("Nima haqida eslatay?")


@router.message(StateFilter(None), F.text == "📋 Eslatmalarim")
async def open_reminder_list(message: Message) -> None:
    await _show_reminder_list(message, message.chat.id, 0, edit=False)


@router.message(StateFilter(None), F.text == "ℹ️ Yordam")
async def menu_help(message: Message) -> None:
    await message.answer(
        "Eslatma yaratish uchun «➕ Yangi eslatma» tugmasini bosing.\n"
        "Buyruqlar: /add, /list, /del, /menu, /cancel\n"
        f"👨‍💻 Dasturchi: {DEVELOPER_NAME}",
        reply_markup=await main_menu_keyboard(),
    )


@router.message(ReminderCreation.waiting_text)
async def capture_reminder_text(message: Message, state: FSMContext) -> None:
    if message.text is None or not message.text.strip():
        await message.answer("Eslatma matnini yuboring.")
        return

    await state.update_data(text=message.text.strip())
    await state.set_state(ReminderCreation.choosing_type)
    await message.answer(
        "Eslatma turini tanlang:",
        reply_markup=await reminder_type_keyboard(),
    )


@router.message(ReminderCreation.waiting_date)
async def capture_reminder_date(message: Message, state: FSMContext) -> None:
    if message.text is None:
        await message.answer("Sanani YYYY-MM-DD yoki DD.MM formatida yuboring.")
        return

    parsed_date = parse_calendar_date(message.text, datetime.now(ZoneInfo(TZ)))
    if parsed_date is None:
        await message.answer("Sana noto'g'ri. YYYY-MM-DD yoki DD.MM formatida kiriting.")
        return

    await state.update_data(date=parsed_date.isoformat())
    await state.set_state(ReminderCreation.choosing_time)
    await _send_time_prompt(message)


@router.message(ReminderCreation.waiting_month_day)
async def capture_month_day(message: Message, state: FSMContext) -> None:
    repeat_day = parse_month_day(message.text or "")
    if repeat_day is None:
        await message.answer("Oyning kunini 1 dan 31 gacha kiriting.")
        return

    await state.update_data(repeat_day=repeat_day)
    await state.set_state(ReminderCreation.choosing_time)
    await _send_time_prompt(message)


@router.message(ReminderCreation.waiting_time)
async def capture_custom_time(message: Message, state: FSMContext) -> None:
    repeat_time = parse_clock_time(message.text or "")
    if repeat_time is None:
        await message.answer("Vaqtni HH:MM formatida kiriting, masalan 08:30.")
        return

    await state.update_data(repeat_time=repeat_time)
    data = await state.get_data()
    await state.set_state(ReminderCreation.confirming)
    await message.answer(
        await _make_summary(data),
        reply_markup=await save_confirmation_keyboard(),
    )


@router.callback_query(ReminderFlowCallback.filter())
async def handle_flow_callback(
    callback: CallbackQuery,
    callback_data: ReminderFlowCallback,
    state: FSMContext,
) -> None:
    await callback.answer()
    if callback.message is None:
        return

    action = callback_data.action
    value = callback_data.value
    expected_states = {
        "type": ReminderCreation.choosing_type.state,
        "date": ReminderCreation.choosing_date.state,
        "weekday": ReminderCreation.choosing_weekday.state,
        "time": ReminderCreation.choosing_time.state,
        "save": ReminderCreation.confirming.state,
        "cancel": ReminderCreation.confirming.state,
    }
    if action not in expected_states or await state.get_state() != expected_states[action]:
        return

    if action == "type":
        if value == "once":
            await state.update_data(repeat_type=None)
            await state.set_state(ReminderCreation.choosing_date)
            await callback.message.edit_text(
                "Sanani tanlang:",
                reply_markup=await date_choice_keyboard(),
            )
        elif value == "daily":
            await state.update_data(repeat_type="daily", repeat_day=None)
            await state.set_state(ReminderCreation.choosing_time)
            await _send_time_prompt(callback.message, edit=True)
        elif value == "weekly":
            await state.update_data(repeat_type="weekly")
            await state.set_state(ReminderCreation.choosing_weekday)
            await callback.message.edit_text(
                "Hafta kunini tanlang:",
                reply_markup=await weekday_choice_keyboard(),
            )
        elif value == "monthly":
            await state.update_data(repeat_type="monthly")
            await state.set_state(ReminderCreation.waiting_month_day)
            await callback.message.edit_text("Oyning kunini 1-31 oralig'ida yuboring.")
        return

    if action == "date":
        if value == "custom":
            await state.set_state(ReminderCreation.waiting_date)
            await callback.message.edit_text(
                "Sanani YYYY-MM-DD yoki DD.MM formatida yuboring.",
                reply_markup=None,
            )
            return

        offsets = {"today": 0, "tomorrow": 1, "after": 2}
        if value not in offsets:
            return
        selected_date = (
            datetime.now(ZoneInfo(TZ)) + timedelta(days=offsets[value])
        ).date()
        await state.update_data(date=selected_date.isoformat())
        await state.set_state(ReminderCreation.choosing_time)
        await _send_time_prompt(callback.message, edit=True)
        return

    if action == "weekday":
        try:
            repeat_day = int(value)
        except ValueError:
            return
        if not 0 <= repeat_day <= 6:
            return
        await state.update_data(repeat_day=repeat_day, repeat_type="weekly")
        await state.set_state(ReminderCreation.choosing_time)
        await _send_time_prompt(callback.message, edit=True)
        return

    if action == "time":
        if value == "custom":
            await state.set_state(ReminderCreation.waiting_time)
            await callback.message.edit_text(
                "Vaqtni HH:MM formatida yuboring, masalan 08:30.",
                reply_markup=None,
            )
            return
        time_value = f"{value[:2]}:{value[2:]}" if value.isdigit() and len(value) == 4 else value
        repeat_time = parse_clock_time(time_value)
        if repeat_time is None:
            return
        await state.update_data(repeat_time=repeat_time)
        data = await state.get_data()
        await state.set_state(ReminderCreation.confirming)
        await callback.message.edit_text(
            await _make_summary(data),
            reply_markup=await save_confirmation_keyboard(),
        )
        return

    if action == "cancel":
        await state.clear()
        await callback.message.edit_text("Eslatma yaratish bekor qilindi.")
        return

    if action == "save":
        data = await state.get_data()
        repeat_type = data.get("repeat_type")
        repeat_time = str(data.get("repeat_time", ""))
        repeat_rule: RepeatRule | None = None
        run_at: datetime | None = None
        if repeat_type is None:
            run_at = build_local_datetime(str(data.get("date", "")), repeat_time)
            if run_at is None:
                await callback.message.edit_text("Sana yoki vaqt noto'g'ri.")
                await state.clear()
                return
            if run_at <= datetime.now(ZoneInfo(TZ)):
                await callback.message.edit_text(
                    "Tanlangan vaqt o'tib ketgan. Eslatmani qaytadan yarating."
                )
                await state.clear()
                return
        else:
            repeat_rule = RepeatRule(
                repeat_type=str(repeat_type),
                repeat_day=(
                    int(data["repeat_day"])
                    if data.get("repeat_day") is not None
                    else None
                ),
                repeat_time=repeat_time,
            )

        reminder: Reminder = await reminder_service.add(
            callback.message.chat.id,
            str(data["text"]),
            run_at,
            repeat_rule,
        )
        if reminder.id is not None:
            await schedule_reminder(
                bot=callback.bot,
                reminder_id=reminder.id,
                chat_id=reminder.chat_id,
                text=reminder.text,
                run_at=reminder.run_at,
                repeat_type=reminder.repeat_type,
                repeat_day=reminder.repeat_day,
                repeat_time=reminder.repeat_time,
            )
        await state.clear()
        await callback.message.edit_text(f"✅ Saqlandi (ID: {reminder.id})")


@router.callback_query(ReminderListCallback.filter())
async def handle_reminder_list_callback(
    callback: CallbackQuery,
    callback_data: ReminderListCallback,
) -> None:
    await callback.answer()
    if callback.message is None:
        return

    chat_id = callback.message.chat.id
    action = callback_data.action
    if action == "page":
        await _show_reminder_list(
            callback.message,
            chat_id,
            callback_data.page,
            edit=True,
        )
        return

    if action == "delete":
        reminder = await reminder_service.get(callback_data.reminder_id, chat_id)
        if reminder is None:
            await callback.message.edit_text("Bunday eslatma yo'q.", reply_markup=None)
            return
        await callback.message.edit_text(
            "Rostdan o'chirilsinmi?",
            reply_markup=await delete_confirmation_keyboard(
                callback_data.reminder_id,
                callback_data.page,
            ),
        )
        return

    if action == "cancel":
        await _show_reminder_list(
            callback.message,
            chat_id,
            callback_data.page,
            edit=True,
        )
        return

    if action == "confirm":
        deleted = await reminder_service.delete(callback_data.reminder_id, chat_id)
        if deleted:
            await remove_reminder_job(callback_data.reminder_id)
        await _show_reminder_list(
            callback.message,
            chat_id,
            callback_data.page,
            edit=True,
        )


@router.callback_query(ReminderDeliveryCallback.filter())
async def handle_delivery_callback(
    callback: CallbackQuery,
    callback_data: ReminderDeliveryCallback,
) -> None:
    if callback.message is None:
        await callback.answer()
        return

    reminder = await reminder_service.get(
        callback_data.reminder_id,
        callback.message.chat.id,
    )
    if reminder is None:
        await callback.answer("Bu eslatma sizga tegishli emas.", show_alert=True)
        return

    await callback.answer()
    if callback_data.action == "done":
        await callback.message.edit_text("✅ Bajarildi", reply_markup=None)
    elif callback_data.action in ("snooze5", "snooze60"):
        delay_minutes = 5 if callback_data.action == "snooze5" else 60
        await schedule_snooze(
            bot=callback.bot,
            reminder_id=reminder.id or callback_data.reminder_id,
            chat_id=reminder.chat_id,
            text=reminder.text,
            delay_minutes=delay_minutes,
            repeat_type=reminder.repeat_type,
        )
        delay_label = "5 minutga" if delay_minutes == 5 else "1 soatga"
        await callback.message.edit_text(
            f"⏰ Eslatma {delay_label} kechiktirildi.",
            reply_markup=None,
        )
