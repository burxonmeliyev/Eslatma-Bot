import asyncio
import logging
from pathlib import Path

from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage

from config import BOT_TOKEN
from db.database import db
from handlers.admin import router as admin_router
from handlers.fsm import router as fsm_router
from handlers.reminders import router as reminders_router
from handlers.start import router as start_router
from middlewares.user_tracking import UserTrackingMiddleware
from services.scheduler import start_scheduler, stop_scheduler
from services.reminder_service import reminder_service


async def main() -> None:
    log_file = Path(__file__).resolve().parent / "logs" / "bot.log"
    log_file.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[
            logging.FileHandler(log_file, encoding="utf-8"),
            logging.StreamHandler(),
        ],
    )

    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher(storage=MemoryStorage())

    dp.update.outer_middleware(UserTrackingMiddleware())
    dp.include_router(admin_router)
    dp.include_router(start_router)
    dp.include_router(reminders_router)
    dp.include_router(fsm_router)

    await db.connect()
    await db.init_db()
    await start_scheduler(bot)
    await reminder_service.restore_pending(bot)

    try:
        await dp.start_polling(bot)
    finally:
        await stop_scheduler()
        await db.close()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
