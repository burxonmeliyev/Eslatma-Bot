import logging
from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject, Update

from services.admin_service import admin_service


logger = logging.getLogger(__name__)


class UserTrackingMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        if not isinstance(event, Update):
            return await handler(event, data)

        user = None
        if event.message is not None:
            user = event.message.from_user
        elif event.edited_message is not None:
            user = event.edited_message.from_user
        elif event.callback_query is not None:
            user = event.callback_query.from_user

        if user is not None:
            try:
                allowed = await admin_service.track_user(
                    user_id=user.id,
                    username=user.username,
                    first_name=user.first_name,
                )
            except Exception:
                logger.exception("Foydalanuvchini qayd etishda xatolik: %s", user.id)
                raise
            if not allowed:
                logger.info("Bloklangan foydalanuvchi so'rovi rad etildi: %s", user.id)
                return None

        return await handler(event, data)
