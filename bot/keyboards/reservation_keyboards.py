from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder
from database.models import Reservation, ReservationStatus


def guests_keyboard(property_id: int, max_capacity: int) -> InlineKeyboardMarkup:
    """انتخاب تعداد نفرات"""
    builder = InlineKeyboardBuilder()
    buttons = []
    for i in range(1, min(max_capacity + 1, 11)):
        buttons.append(
            InlineKeyboardButton(
                text=f"{i} نفر",
                callback_data=f"guests:{property_id}:{i}"
            )
        )
    # دو تا دو تا نمایش بده
    for i in range(0, len(buttons), 2):
        row = buttons[i:i+2]
        builder.row(*row)

    builder.row(InlineKeyboardButton(text="❌ انصراف", callback_data=f"property:{property_id}"))
    return builder.as_markup()


def confirm_reservation_keyboard(reservation_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(
            text="✅ تایید و پرداخت",
            callback_data=f"confirm_res:{reservation_id}"  # ← pay:0 نباشه
        ),
        InlineKeyboardButton(
            text="❌ انصراف",
            callback_data=f"cancel_new:{reservation_id}"
        )
    )
    return builder.as_markup()


def my_reservations_keyboard(reservations: list[Reservation]) -> InlineKeyboardMarkup:
    """لیست رزروهای کاربر"""
    builder = InlineKeyboardBuilder()

    status_emoji = {
        ReservationStatus.PENDING: "🟡",
        ReservationStatus.CONFIRMED: "🟢",
        ReservationStatus.CANCELLED: "🔴",
        ReservationStatus.COMPLETED: "✅",
    }

    for res in reservations:
        emoji = status_emoji.get(res.status, "⚪")
        builder.row(
            InlineKeyboardButton(
                text=f"{emoji} {res.property.name} | {res.check_in}",
                callback_data=f"my_res:{res.id}"
            )
        )

    builder.row(InlineKeyboardButton(text="🏠 خانه", callback_data="go_home"))
    return builder.as_markup()


def reservation_detail_keyboard(reservation: Reservation) -> InlineKeyboardMarkup:
    """جزئیات یک رزرو"""
    builder = InlineKeyboardBuilder()

    if reservation.status == ReservationStatus.PENDING:
        builder.row(InlineKeyboardButton(
            text="💳 پرداخت", callback_data=f"pay:{reservation.id}"
        ))
        builder.row(InlineKeyboardButton(
            text="❌ لغو رزرو", callback_data=f"cancel_res:{reservation.id}"
        ))
    elif reservation.status == ReservationStatus.CONFIRMED:
        builder.row(InlineKeyboardButton(
            text="❌ لغو رزرو", callback_data=f"cancel_res:{reservation.id}"
        ))

    builder.row(InlineKeyboardButton(text="↩️ بازگشت", callback_data="my_reservations"))
    return builder.as_markup()


def confirm_cancel_keyboard(reservation_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="✅ بله، لغو شود", callback_data=f"do_cancel:{reservation_id}"),
        InlineKeyboardButton(text="❌ خیر", callback_data=f"my_res:{reservation_id}")
    )
    return builder.as_markup()