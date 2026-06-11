from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder


def payment_keyboard(reservation_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(
        text="✅ پرداخت کردم — ارسال رسید",
        callback_data=f"paid:{reservation_id}"
    ))
    builder.row(InlineKeyboardButton(
        text="❌ انصراف از پرداخت",
        callback_data=f"cancel_new:{reservation_id}"
    ))
    return builder.as_markup()


def admin_confirm_keyboard(
    payment_id: int,
    reservation_id: int,
    user_telegram_id: int
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(
            text="✅ تایید پرداخت",
            callback_data=f"admin_confirm:{payment_id}:{user_telegram_id}"
        ),
        InlineKeyboardButton(
            text="❌ رد پرداخت",
            callback_data=f"admin_reject:{payment_id}:{user_telegram_id}"
        )
    )
    return builder.as_markup()