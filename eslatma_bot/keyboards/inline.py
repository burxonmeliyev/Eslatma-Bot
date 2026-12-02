from aiogram.types import InlineKeyboardMarkup


async def empty_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[])
