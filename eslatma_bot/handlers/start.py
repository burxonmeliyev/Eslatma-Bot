from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import Message

from config import BOT_NAME, BOT_VERSION, DEVELOPER_NAME
from keyboards.inline import main_menu_keyboard


router = Router()


@router.message(Command("start"))
async def start_handler(message: Message) -> None:
    await message.answer(
        "Assalomu alaykum! Men eslatma botman.\nKerakli bo'limni tanlang.\n\n"
        f"👨‍💻 Dasturchi: {DEVELOPER_NAME}",
        reply_markup=await main_menu_keyboard(),
    )


@router.message(Command("menu"))
async def menu_handler(message: Message) -> None:
    await message.answer(
        "Asosiy menyu:",
        reply_markup=await main_menu_keyboard(),
    )


@router.message(Command("help"))
async def help_handler(message: Message) -> None:
    await message.answer(
        "Eslatma yaratish uchun «➕ Yangi eslatma» tugmasini bosing.\n"
        "«📋 Eslatmalarim» orqali eslatmalarni ko'ring va o'chiring.\n\n"
        "Buyruqlar: /add, /list, /del, /menu, /cancel\n\n"
        f"👨‍💻 Dasturchi: {DEVELOPER_NAME}",
        reply_markup=await main_menu_keyboard(),
    )


@router.message(Command("about"))
@router.message(F.text == "ℹ️ Bot haqida")
async def about_handler(message: Message) -> None:
    await message.answer(
        f"🤖 {BOT_NAME}\n"
        f"Versiya: {BOT_VERSION}\n"
        f"👨‍💻 Dasturchi: {DEVELOPER_NAME}",
        reply_markup=await main_menu_keyboard(),
    )
