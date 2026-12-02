from aiogram.filters.callback_data import CallbackData
from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    ReplyKeyboardMarkup,
    KeyboardButton,
)

from db.models import Reminder


class ReminderFlowCallback(CallbackData, prefix="flow"):
    action: str
    value: str = ""


class ReminderListCallback(CallbackData, prefix="reminders"):
    action: str
    reminder_id: int = 0
    page: int = 0


class ReminderDeliveryCallback(CallbackData, prefix="delivery"):
    action: str
    reminder_id: int


class AdminCallback(CallbackData, prefix="admin"):
    action: str
    page: int = 0
    target_id: int = 0


async def main_menu_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="➕ Yangi eslatma")],
            [KeyboardButton(text="📋 Eslatmalarim")],
            [KeyboardButton(text="ℹ️ Yordam"), KeyboardButton(text="ℹ️ Bot haqida")],
        ],
        resize_keyboard=True,
    )


async def admin_panel_keyboard() -> InlineKeyboardMarkup:
    buttons = (
        ("📊 Statistika", "stats"),
        ("📣 Xabar yuborish", "broadcast"),
        ("👥 Foydalanuvchilar", "users"),
        ("🔍 Foydalanuvchi qidirish", "search"),
        ("🚫 Bloklash / Blokdan chiqarish", "block"),
        ("📤 Eksport", "export"),
    )
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=label,
                    callback_data=AdminCallback(action=action).pack(),
                )
            ]
            for label, action in buttons
        ]
    )


async def broadcast_confirmation_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅ Yuborish",
                    callback_data=AdminCallback(action="broadcast_send").pack(),
                ),
                InlineKeyboardButton(
                    text="❌ Bekor",
                    callback_data=AdminCallback(action="broadcast_cancel").pack(),
                ),
            ]
        ]
    )


async def admin_users_keyboard(
    page: int,
    has_previous: bool,
    has_next: bool,
) -> InlineKeyboardMarkup:
    navigation: list[InlineKeyboardButton] = []
    if has_previous:
        navigation.append(
            InlineKeyboardButton(
                text="◀️",
                callback_data=AdminCallback(action="users", page=page - 1).pack(),
            )
        )
    if has_next:
        navigation.append(
            InlineKeyboardButton(
                text="▶️",
                callback_data=AdminCallback(action="users", page=page + 1).pack(),
            )
        )
    rows = [navigation] if navigation else []
    rows.append(
        [
            InlineKeyboardButton(
                text="🏠 Admin paneli",
                callback_data=AdminCallback(action="panel").pack(),
            )
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def admin_user_actions_keyboard(
    user_id: int,
    is_blocked: bool,
) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅ Blokdan chiqarish" if is_blocked else "🚫 Bloklash",
                    callback_data=AdminCallback(
                        action="toggle_block",
                        target_id=user_id,
                    ).pack(),
                )
            ]
        ]
    )


async def reminder_type_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="Bir marta",
                    callback_data=ReminderFlowCallback(action="type", value="once").pack(),
                ),
                InlineKeyboardButton(
                    text="Har kuni",
                    callback_data=ReminderFlowCallback(action="type", value="daily").pack(),
                ),
            ],
            [
                InlineKeyboardButton(
                    text="Har hafta",
                    callback_data=ReminderFlowCallback(action="type", value="weekly").pack(),
                ),
                InlineKeyboardButton(
                    text="Har oy",
                    callback_data=ReminderFlowCallback(action="type", value="monthly").pack(),
                ),
            ],
        ]
    )


async def date_choice_keyboard() -> InlineKeyboardMarkup:
    choices = (
        ("Bugun", "today"),
        ("Ertaga", "tomorrow"),
        ("Indinga", "after"),
        ("Boshqa sana", "custom"),
    )
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=label,
                    callback_data=ReminderFlowCallback(action="date", value=value).pack(),
                )
            ]
            for label, value in choices
        ]
    )


async def weekday_choice_keyboard() -> InlineKeyboardMarkup:
    weekdays = (
        ("Du", "0"),
        ("Se", "1"),
        ("Chor", "2"),
        ("Pay", "3"),
        ("Ju", "4"),
        ("Sha", "5"),
        ("Yak", "6"),
    )
    buttons = [
        InlineKeyboardButton(
            text=label,
            callback_data=ReminderFlowCallback(action="weekday", value=value).pack(),
        )
        for label, value in weekdays
    ]
    return InlineKeyboardMarkup(
        inline_keyboard=[buttons[:4], buttons[4:]]
    )


async def time_choice_keyboard() -> InlineKeyboardMarkup:
    times = ("08:00", "09:00", "12:00", "18:00", "21:00")
    buttons = [
        InlineKeyboardButton(
            text=value,
            callback_data=ReminderFlowCallback(
                action="time",
                value=value.replace(":", ""),
            ).pack(),
        )
        for value in times
    ]
    buttons.append(
        InlineKeyboardButton(
            text="Boshqa vaqt",
            callback_data=ReminderFlowCallback(action="time", value="custom").pack(),
        )
    )
    return InlineKeyboardMarkup(
        inline_keyboard=[buttons[:3], buttons[3:]]
    )


async def save_confirmation_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅ Saqlash",
                    callback_data=ReminderFlowCallback(action="save").pack(),
                ),
                InlineKeyboardButton(
                    text="❌ Bekor qilish",
                    callback_data=ReminderFlowCallback(action="cancel").pack(),
                ),
            ]
        ]
    )


async def reminder_list_keyboard(
    reminders: list[Reminder],
    page: int,
    per_page: int = 5,
) -> InlineKeyboardMarkup:
    start = page * per_page
    page_reminders = reminders[start : start + per_page]
    rows = [
        [
            InlineKeyboardButton(
                text=f"🗑 {reminder.id}",
                callback_data=ReminderListCallback(
                    action="delete",
                    reminder_id=reminder.id or 0,
                    page=page,
                ).pack(),
            )
        ]
        for reminder in page_reminders
        if reminder.id is not None
    ]

    page_count = max((len(reminders) + per_page - 1) // per_page, 1)
    navigation: list[InlineKeyboardButton] = []
    if page > 0:
        navigation.append(
            InlineKeyboardButton(
                text="◀️",
                callback_data=ReminderListCallback(action="page", page=page - 1).pack(),
            )
        )
    if page + 1 < page_count:
        navigation.append(
            InlineKeyboardButton(
                text="▶️",
                callback_data=ReminderListCallback(action="page", page=page + 1).pack(),
            )
        )
    if navigation:
        rows.append(navigation)
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def delete_confirmation_keyboard(
    reminder_id: int,
    page: int,
) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="Ha",
                    callback_data=ReminderListCallback(
                        action="confirm",
                        reminder_id=reminder_id,
                        page=page,
                    ).pack(),
                ),
                InlineKeyboardButton(
                    text="Yo'q",
                    callback_data=ReminderListCallback(
                        action="cancel",
                        page=page,
                    ).pack(),
                ),
            ]
        ]
    )


async def reminder_delivery_keyboard(
    reminder_id: int,
) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅ Bajarildi",
                    callback_data=ReminderDeliveryCallback(
                        action="done",
                        reminder_id=reminder_id,
                    ).pack(),
                )
            ],
            [
                InlineKeyboardButton(
                    text="⏰ 5 minutga kechiktirish",
                    callback_data=ReminderDeliveryCallback(
                        action="snooze5",
                        reminder_id=reminder_id,
                    ).pack(),
                )
            ],
            [
                InlineKeyboardButton(
                    text="⏰ 1 soatga kechiktirish",
                    callback_data=ReminderDeliveryCallback(
                        action="snooze60",
                        reminder_id=reminder_id,
                    ).pack(),
                )
            ],
        ]
    )
