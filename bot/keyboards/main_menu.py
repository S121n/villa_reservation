from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton


def main_menu_keyboard(is_admin: bool = False) -> ReplyKeyboardMarkup:
    buttons = [
        [KeyboardButton(text="🏠 مشاهده اقامتگاه‌ها")],
        [KeyboardButton(text="📋 رزروهای من"), KeyboardButton(text="❤️ علاقه‌مندی‌ها")],
        [KeyboardButton(text="👤 پروفایل"), KeyboardButton(text="📞 پشتیبانی")],
        [KeyboardButton(text="ℹ️ راهنما")],
    ]

    if is_admin:
        buttons.append([KeyboardButton(text="⚙️ پنل مدیریت")])

    return ReplyKeyboardMarkup(
        keyboard=buttons,
        resize_keyboard=True,
        input_field_placeholder="یک گزینه انتخاب کنید..."
    )


def register_keyboard() -> ReplyKeyboardMarkup:
    """دکمه ثبت‌نام"""
    keyboard = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📋 ثبت نام")],
        ],
        resize_keyboard=True
    )
    return keyboard


def share_phone_keyboard() -> ReplyKeyboardMarkup:
    """دکمه اشتراک‌گذاری شماره"""
    keyboard = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📱 ارسال شماره موبایل", request_contact=True)],
            [KeyboardButton(text="❌ انصراف")],
        ],
        resize_keyboard=True,
        one_time_keyboard=True
    )
    return keyboard


def cancel_keyboard() -> ReplyKeyboardMarkup:
    keyboard = ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="❌ انصراف")]],
        resize_keyboard=True
    )
    return keyboard