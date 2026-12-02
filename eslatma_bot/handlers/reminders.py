from datetime import datetime
from zoneinfo import ZoneInfo

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from config import TZ
from services.reminder_service import reminder_service
from services.scheduler import remove_reminder_job, schedule_reminder
from utils.time_parser import parse_datetime, parse_natural, parse_recurring


router = Router()


@router.message(Command("add"))
async def add_reminder(message: Message) -> None:
    if message.text is None:
        await message.answer(
            "Tushunib bo'lmadi. Misol: /add ertaga 18:00 dars tayyorlash"
        )
        return

    command_parts = message.text.strip().split(maxsplit=1)
    if len(command_parts) != 2:
        await message.answer(
            "Tushunib bo'lmadi. Misol: /add ertaga 18:00 dars tayyorlash"
        )
        return

    input_text = command_parts[1].strip()
    now = datetime.now(ZoneInfo(TZ))
    recurring = parse_recurring(input_text)
    if recurring is not None:
        repeat_rule, reminder_text = recurring
        run_at = None
    else:
        parsed = await parse_natural(input_text, now)
        if parsed is not None:
            run_at, reminder_text = parsed
        else:
            fallback_parts = input_text.split(maxsplit=2)
            run_at = None
            reminder_text = ""
            if len(fallback_parts) == 3:
                date_text, time_text, text_part = fallback_parts
                try:
                    run_at = await parse_datetime(f"{date_text} {time_text}")
                    reminder_text = text_part.strip()
                except ValueError:
                    run_at = None

            if run_at is None or not reminder_text:
                await message.answer(
                    "Tushunib bo'lmadi. Misol: /add har kuni 8:00 dori ichish"
                )
                return

    if recurring is not None:
        reminder = await reminder_service.add(
            message.chat.id,
            reminder_text,
            None,
            repeat_rule,
        )
    else:
        if run_at is None:
            await message.answer(
                "Tushunib bo'lmadi. Misol: /add har kuni 8:00 dori ichish"
            )
            return
        if run_at <= now:
            await message.answer("Vaqt o'tib ketgan.")
            return
        reminder = await reminder_service.add(message.chat.id, reminder_text, run_at)
    if reminder.id is not None:
        await schedule_reminder(
            bot=message.bot,
            reminder_id=reminder.id,
            chat_id=message.chat.id,
            text=reminder_text,
            run_at=reminder.run_at,
            repeat_type=reminder.repeat_type,
            repeat_day=reminder.repeat_day,
            repeat_time=reminder.repeat_time,
        )

    await message.answer(f"✅ Saqlandi (ID: {reminder.id})")


@router.message(Command("list"))
async def list_reminders(message: Message) -> None:
    reminders = await reminder_service.list(message.chat.id)
    if not reminders:
        await message.answer("Eslatmalar yo'q.")
        return

    lines: list[str] = []
    weekday_names = (
        "dushanba",
        "seshanba",
        "chorshanba",
        "payshanba",
        "juma",
        "shanba",
        "yakshanba",
    )
    for reminder in reminders:
        if reminder.id is None:
            continue
        if reminder.repeat_type == "daily" and reminder.repeat_time is not None:
            label = f"🔁 har kuni {reminder.repeat_time}"
        elif reminder.repeat_type == "weekly" and reminder.repeat_time is not None:
            weekday = weekday_names[reminder.repeat_day or 0]
            label = f"🔁 har {weekday} {reminder.repeat_time}"
        elif reminder.repeat_type == "monthly" and reminder.repeat_time is not None:
            label = f"🔁 har oy {reminder.repeat_day} {reminder.repeat_time}"
        else:
            label = reminder.run_at.strftime("%Y-%m-%d %H:%M")
        lines.append(f"{reminder.id}. {label} — {reminder.text}")
    await message.answer("\n".join(lines))


@router.message(Command("del"))
async def delete_reminder(message: Message) -> None:
    if message.text is None:
        await message.answer("Format: /del ID")
        return

    parts = message.text.strip().split()
    if len(parts) != 2:
        await message.answer("Format: /del ID")
        return

    try:
        reminder_id = int(parts[1])
    except ValueError:
        await message.answer("Format: /del ID")
        return

    deleted = await reminder_service.delete(reminder_id, message.chat.id)
    if not deleted:
        await message.answer("Bunday eslatma yo'q.")
        return

    await remove_reminder_job(reminder_id)
    await message.answer("🗑 O'chirildi.")
