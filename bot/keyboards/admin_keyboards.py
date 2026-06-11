from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder


def admin_main_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🏠 مدیریت اقامتگاه‌ها")],
            [KeyboardButton(text="📋 مدیریت رزروها"), KeyboardButton(text="💰 پرداخت‌ها")],
            [KeyboardButton(text="👥 کاربران"), KeyboardButton(text="📊 آمار")],
            [KeyboardButton(text="💬 پیام‌های پشتیبانی")],
            [KeyboardButton(text="🔙 خروج از پنل ادمین")],
        ],
        resize_keyboard=True
    )


def property_management_keyboard() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="➕ افزودن اقامتگاه", callback_data="admin_add_property"))
    builder.row(InlineKeyboardButton(text="📋 لیست اقامتگاه‌ها", callback_data="admin_list_properties"))
    return builder.as_markup()


def admin_property_actions(property_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="✏️ ویرایش", callback_data=f"admin_edit:{property_id}"),
        InlineKeyboardButton(text="🖼 تصاویر", callback_data=f"admin_images:{property_id}"),
    )
    builder.row(
        InlineKeyboardButton(text="✅ فعال/غیرفعال", callback_data=f"admin_toggle:{property_id}"),
        InlineKeyboardButton(text="🗑 حذف", callback_data=f"admin_delete:{property_id}"),
    )
    builder.row(InlineKeyboardButton(text="↩️ بازگشت", callback_data="admin_list_properties"))
    return builder.as_markup()


def confirm_delete_keyboard(property_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="✅ بله حذف شود", callback_data=f"admin_confirm_delete:{property_id}"),
        InlineKeyboardButton(text="❌ خیر", callback_data=f"admin_prop_detail:{property_id}"),
    )
    return builder.as_markup()


def admin_reservations_keyboard(status_filter: str = "all") -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(
            text="🟡 در انتظار" + (" ✓" if status_filter == "pending" else ""),
            callback_data="admin_res_filter:pending"
        ),
        InlineKeyboardButton(
            text="🟢 تایید شده" + (" ✓" if status_filter == "confirmed" else ""),
            callback_data="admin_res_filter:confirmed"
        ),
    )
    builder.row(
        InlineKeyboardButton(
            text="🔴 لغو شده" + (" ✓" if status_filter == "cancelled" else ""),
            callback_data="admin_res_filter:cancelled"
        ),
        InlineKeyboardButton(
            text="📋 همه" + (" ✓" if status_filter == "all" else ""),
            callback_data="admin_res_filter:all"
        ),
    )
    return builder.as_markup()