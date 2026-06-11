from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder
from database.models import Property


def properties_list_keyboard(properties: list[Property], page: int = 0, total: int = 0) -> InlineKeyboardMarkup:
    """کیبورد لیست اقامتگاه‌ها با pagination"""
    builder = InlineKeyboardBuilder()

    for prop in properties:
        builder.row(
            InlineKeyboardButton(
                text=f"🏠 {prop.name} — {prop.city}",
                callback_data=f"property:{prop.id}"
            )
        )

    # دکمه‌های صفحه‌بندی
    nav_buttons = []
    if page > 0:
        nav_buttons.append(InlineKeyboardButton(text="◀️ قبلی", callback_data=f"props_page:{page-1}"))
    if (page + 1) * 5 < total:
        nav_buttons.append(InlineKeyboardButton(text="بعدی ▶️", callback_data=f"props_page:{page+1}"))

    if nav_buttons:
        builder.row(*nav_buttons)

    builder.row(InlineKeyboardButton(text="🔍 جستجو و فیلتر", callback_data="filter_properties"))
    builder.row(InlineKeyboardButton(text="🏠 خانه", callback_data="go_home"))

    return builder.as_markup()


def property_detail_keyboard(property_id: int, is_favorite: bool = False) -> InlineKeyboardMarkup:
    """کیبورد صفحه جزئیات اقامتگاه"""
    builder = InlineKeyboardBuilder()

    builder.row(InlineKeyboardButton(text="📅 رزرو", callback_data=f"reserve:{property_id}"))

    fav_text = "💔 حذف از علاقه‌مندی" if is_favorite else "❤️ افزودن به علاقه‌مندی"
    builder.row(InlineKeyboardButton(text=fav_text, callback_data=f"favorite:{property_id}"))

    builder.row(InlineKeyboardButton(text="⭐ نظرات", callback_data=f"reviews:{property_id}"))
    builder.row(InlineKeyboardButton(text="🖼 تصاویر", callback_data=f"images:{property_id}"))
    builder.row(InlineKeyboardButton(text="↩️ بازگشت به لیست", callback_data="props_page:0"))

    return builder.as_markup()


def filter_keyboard() -> InlineKeyboardMarkup:
    """کیبورد فیلتر"""
    builder = InlineKeyboardBuilder()

    builder.row(InlineKeyboardButton(text="🏙 فیلتر بر اساس شهر", callback_data="filter:city"))
    builder.row(InlineKeyboardButton(text="👥 فیلتر بر اساس ظرفیت", callback_data="filter:capacity"))
    builder.row(InlineKeyboardButton(text="💰 فیلتر بر اساس قیمت", callback_data="filter:price"))
    builder.row(InlineKeyboardButton(text="⭐ فیلتر بر اساس امتیاز", callback_data="filter:rating"))
    builder.row(InlineKeyboardButton(text="🔄 نمایش همه", callback_data="props_page:0"))
    builder.row(InlineKeyboardButton(text="🏠 خانه", callback_data="go_home"))

    return builder.as_markup()