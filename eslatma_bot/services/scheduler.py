from datetime import datetime
from zoneinfo import ZoneInfo

from aiogram import Bot
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.date import DateTrigger

from config import TZ


scheduler = AsyncIOScheduler(timezone=ZoneInfo(TZ))


async def start_scheduler(bot: Bot) -> None:
    if not scheduler.running:
        scheduler.start()


async def stop_scheduler() -> None:
    if scheduler.running:
        scheduler.shutdown(wait=False)


async def schedule_reminder(
    bot: Bot,
    reminder_id: int | None,
    chat_id: int,
    text: str,
    run_at: datetime,
) -> None:
    if reminder_id is None:
        return

    if run_at.tzinfo is None:
        run_at = run_at.replace(tzinfo=ZoneInfo(TZ))

    scheduler.add_job(
        send_reminder,
        trigger=DateTrigger(run_date=run_at),
        id=f"reminder-{reminder_id}",
        replace_existing=True,
        kwargs={
            "rid": reminder_id,
            "chat_id": chat_id,
            "text": text,
            "bot": bot,
        },
    )


async def send_reminder(rid: int, chat_id: int, text: str, bot: Bot) -> None:
    await bot.send_message(chat_id=chat_id, text=f"Eslatma:\n{text}")

    from services.reminder_service import reminder_service

    await reminder_service.mark_done(rid)
