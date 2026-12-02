from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message


router = Router()


@router.message(Command("start"))
async def start_handler(message: Message) -> None:
    await message.answer(
        "Assalomu alaykum! Men eslatma botman.\n"
        "Eslatmalar bilan ishlash uchun /help buyrug'ini yuboring."
    )


@router.message(Command("help"))
async def help_handler(message: Message) -> None:
    await message.answer(
        "Hozircha mavjud buyruqlar:\n"
        "/start — botni ishga tushirish\n"
        "/help — yordam\n\n"
        "/add, /list va /del buyruqlari keyingi bosqichda qo'shiladi."
    )
