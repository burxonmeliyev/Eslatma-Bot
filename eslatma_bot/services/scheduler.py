from datetime import datetime
from datetime import timedelta
from uuid import uuid4
from zoneinfo import ZoneInfo

from aiogram import Bot
from apscheduler.jobstores.base import JobLookupError
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.date import DateTrigger

from config import TZ
from keyboards.inline import reminder_delivery_keyboard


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
    repeat_type: str | None = None,
    repeat_day: int | None = None,
    repeat_time: str | None = None,
) -> None:
    if reminder_id is None:
        return

    if run_at.tzinfo is None:
        run_at = run_at.replace(tzinfo=ZoneInfo(TZ))

    kwargs = {
        "rid": reminder_id,
        "chat_id": chat_id,
        "text": text,
        "bot": bot,
        "repeat_type": repeat_type,
    }
    if repeat_type is None:
        trigger = DateTrigger(run_date=run_at)
    else:
        if repeat_time is None:
            raise ValueError("Takroriy eslatma uchun vaqt ko'rsatilishi kerak")
        hour_text, minute_text = repeat_time.split(":")
        cron_fields: dict[str, int] = {
            "hour": int(hour_text),
            "minute": int(minute_text),
        }
        if repeat_type == "weekly":
            if repeat_day is None:
                raise ValueError("Haftalik eslatma uchun hafta kuni ko'rsatilishi kerak")
            cron_fields["day_of_week"] = repeat_day
        elif repeat_type == "monthly":
            if repeat_day is None:
                raise ValueError("Oylik eslatma uchun kun ko'rsatilishi kerak")
            # APScheduler o'tkazib yuboradi: 29-31-kun bo'lmagan oylarda job ishlamaydi.
            cron_fields["day"] = repeat_day
        elif repeat_type != "daily":
            raise ValueError(f"Noma'lum takrorlanish turi: {repeat_type}")
        trigger = CronTrigger(timezone=ZoneInfo(TZ), **cron_fields)

    scheduler.add_job(
        send_reminder,
        trigger=trigger,
        id=f"r{reminder_id}",
        replace_existing=True,
        kwargs=kwargs,
    )


async def remove_reminder_job(reminder_id: int) -> None:
    related_jobs = [
        job.id
        for job in scheduler.get_jobs()
        if job.id == f"r{reminder_id}" or job.kwargs.get("rid") == reminder_id
    ]
    for job_id in related_jobs:
        try:
            scheduler.remove_job(job_id)
        except JobLookupError:
            continue


async def schedule_snooze(
    bot: Bot,
    reminder_id: int,
    chat_id: int,
    text: str,
    delay_minutes: int,
    repeat_type: str | None,
) -> None:
    run_at = datetime.now(ZoneInfo(TZ)) + timedelta(minutes=delay_minutes)
    scheduler.add_job(
        send_reminder,
        trigger=DateTrigger(run_date=run_at),
        id=f"s{reminder_id}-{uuid4().hex}",
        replace_existing=False,
        kwargs={
            "rid": reminder_id,
            "chat_id": chat_id,
            "text": text,
            "bot": bot,
            "repeat_type": repeat_type,
        },
    )


async def send_reminder(
    rid: int,
    chat_id: int,
    text: str,
    bot: Bot,
    repeat_type: str | None = None,
) -> None:
    await bot.send_message(
        chat_id=chat_id,
        text=f"Eslatma:\n{text}",
        reply_markup=await reminder_delivery_keyboard(rid),
    )

    if repeat_type is None:
        from services.reminder_service import reminder_service

        await reminder_service.mark_done(rid)
