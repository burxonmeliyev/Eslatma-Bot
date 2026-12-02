from aiogram import Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    BufferedInputFile,
    CallbackQuery,
    Message,
)

from config import DEVELOPER_NAME
from filters.admin import AdminFilter
from keyboards.inline import (
    AdminCallback,
    admin_panel_keyboard,
    admin_user_actions_keyboard,
    admin_users_keyboard,
    broadcast_confirmation_keyboard,
)
from services.admin_service import AdminStats, UserSummary, admin_service


router = Router()
router.callback_query.filter(AdminFilter())


class AdminFlow(StatesGroup):
    waiting_broadcast = State()
    confirming_broadcast = State()
    waiting_search = State()
    waiting_block = State()


async def _panel_text() -> str:
    return f"🔐 Admin paneli\n👨‍💻 Dasturchi: {DEVELOPER_NAME}"


async def _stats_text(stats: AdminStats) -> str:
    return (
        "📊 Statistika\n"
        f"Foydalanuvchilar jami: {stats.total_users}\n"
        f"Bugun qo'shilganlar: {stats.joined_today}\n"
        f"7 kun ichida faol: {stats.active_last_7_days}\n\n"
        f"Eslatmalar jami: {stats.total_reminders}\n"
        f"Faol eslatmalar: {stats.active_reminders}\n"
        f"Bajarilgan eslatmalar: {stats.completed_reminders}\n"
        f"Takroriy eslatmalar: {stats.recurring_reminders}\n\n"
        f"👨‍💻 Dasturchi: {DEVELOPER_NAME}"
    )


async def _user_summary_text(summary: UserSummary) -> str:
    user = summary.user
    username = f"@{user.username}" if user.username else "yo'q"
    first_name = user.first_name or "Noma'lum"
    status = "Bloklangan" if user.is_blocked else "Faol"
    return (
        f"ID: {user.user_id}\n"
        f"Username: {username}\n"
        f"Ism: {first_name}\n"
        f"Eslatmalar soni: {summary.reminder_count}\n"
        f"Holati: {status}"
    )


async def _show_user_page(message: Message, page: int, edit: bool) -> None:
    page_size = 10
    total = await admin_service.count_users()
    last_page = max((total - 1) // page_size, 0)
    page = max(0, min(page, last_page))
    users = await admin_service.list_users(
        offset=page * page_size,
        limit=page_size,
    )
    if not users:
        content = "Foydalanuvchilar topilmadi."
    else:
        lines: list[str] = []
        for user in users:
            username = f"@{user.username}" if user.username else "username yo'q"
            first_name = user.first_name or "Noma'lum"
            lines.append(
                f"{user.user_id} — {first_name} ({username})"
            )
        content = f"👥 Foydalanuvchilar ({page + 1}-sahifa)\n" + "\n".join(lines)

    keyboard = await admin_users_keyboard(
        page=page,
        has_previous=page > 0,
        has_next=(page + 1) * page_size < total,
    )
    if edit:
        await message.edit_text(content, reply_markup=keyboard)
    else:
        await message.answer(content, reply_markup=keyboard)


async def _show_user_search_result(
    message: Message,
    query: str,
    with_actions: bool,
) -> None:
    summary = await admin_service.search_user(query)
    if summary is None:
        await message.answer("Foydalanuvchi topilmadi.")
        return
    keyboard = (
        await admin_user_actions_keyboard(
            summary.user.user_id,
            summary.user.is_blocked,
        )
        if with_actions
        else None
    )
    await message.answer(
        await _user_summary_text(summary),
        reply_markup=keyboard,
    )


@router.message(Command("admin"), AdminFilter())
async def show_admin_panel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(
        await _panel_text(),
        reply_markup=await admin_panel_keyboard(),
    )


@router.message(Command("admin"))
async def ignore_unauthorized_admin_command(message: Message) -> None:
    return None


@router.message(AdminFlow.waiting_broadcast, AdminFilter())
async def capture_broadcast_text(message: Message, state: FSMContext) -> None:
    if message.text is None or not message.text.strip():
        await message.answer("Xabar matnini yuboring.")
        return

    text = message.text.strip()
    await state.update_data(broadcast_text=text)
    await state.set_state(AdminFlow.confirming_broadcast)
    await message.answer(
        f"Xabarni barcha foydalanuvchilarga yuborish:\n\n{text}",
        reply_markup=await broadcast_confirmation_keyboard(),
    )


@router.message(AdminFlow.waiting_search, AdminFilter())
async def capture_user_search(message: Message, state: FSMContext) -> None:
    if message.text is None or not message.text.strip():
        await message.answer("Foydalanuvchi ID yoki @username yuboring.")
        return

    await state.clear()
    await _show_user_search_result(message, message.text, with_actions=True)


@router.message(AdminFlow.waiting_block, AdminFilter())
async def capture_user_to_block(message: Message, state: FSMContext) -> None:
    if message.text is None or not message.text.strip():
        await message.answer("Bloklash uchun ID yoki @username yuboring.")
        return

    await state.clear()
    await _show_user_search_result(message, message.text, with_actions=True)


@router.callback_query(AdminCallback.filter())
async def handle_admin_callback(
    callback: CallbackQuery,
    callback_data: AdminCallback,
    state: FSMContext,
) -> None:
    await callback.answer()
    if callback.message is None:
        return

    action = callback_data.action
    if action == "panel":
        await state.clear()
        await callback.message.edit_text(
            await _panel_text(),
            reply_markup=await admin_panel_keyboard(),
        )
    elif action == "stats":
        await state.clear()
        stats = await admin_service.statistics()
        await callback.message.edit_text(
            await _stats_text(stats),
            reply_markup=await admin_panel_keyboard(),
        )
    elif action == "broadcast":
        await state.set_state(AdminFlow.waiting_broadcast)
        await callback.message.edit_text("Barcha foydalanuvchilarga yuboriladigan matnni kiriting.")
    elif action == "broadcast_cancel":
        await state.clear()
        await callback.message.edit_text(
            "Xabar yuborish bekor qilindi.",
            reply_markup=await admin_panel_keyboard(),
        )
    elif action == "broadcast_send":
        if await state.get_state() != AdminFlow.confirming_broadcast.state:
            return
        data = await state.get_data()
        text = data.get("broadcast_text")
        if not isinstance(text, str) or not text:
            await state.clear()
            await callback.message.edit_text("Yuborish uchun xabar matni topilmadi.")
            return
        report = await admin_service.broadcast(callback.bot, text)
        await state.clear()
        await callback.message.edit_text(
            "📣 Xabar yuborish yakunlandi:\n"
            f"Yuborildi: {report.sent}\n"
            f"Bloklagan: {report.blocked}\n"
            f"Xato: {report.errors}",
            reply_markup=await admin_panel_keyboard(),
        )
    elif action == "users":
        await state.clear()
        await _show_user_page(callback.message, callback_data.page, edit=True)
    elif action == "search":
        await state.set_state(AdminFlow.waiting_search)
        await callback.message.edit_text("Foydalanuvchi ID yoki @username yuboring.")
    elif action == "block":
        await state.set_state(AdminFlow.waiting_block)
        await callback.message.edit_text("Bloklash yoki blokdan chiqarish uchun ID yoki @username yuboring.")
    elif action == "toggle_block":
        blocked = await admin_service.toggle_user_block(callback_data.target_id)
        if blocked is None:
            await callback.message.edit_text("Bunday foydalanuvchi topilmadi.")
            return
        summary = await admin_service.search_user(str(callback_data.target_id))
        if summary is None:
            await callback.message.edit_text("Bunday foydalanuvchi topilmadi.")
            return
        await callback.message.edit_text(
            await _user_summary_text(summary),
            reply_markup=await admin_user_actions_keyboard(
                summary.user.user_id,
                summary.user.is_blocked,
            ),
        )
    elif action == "export":
        data = await admin_service.export_users_csv()
        document = BufferedInputFile(data, filename="foydalanuvchilar.csv")
        await callback.message.answer_document(document=document)
