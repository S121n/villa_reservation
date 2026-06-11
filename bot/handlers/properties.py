from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, InputMediaPhoto
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from database.db import AsyncSessionLocal
from database.models import User
from services.property_service import (
    get_properties, get_property_by_id,
    get_property_images, is_favorite,
    toggle_favorite, format_property_card,
    format_property_detail
)
from services.user_service import get_user_by_telegram_id
from bot.keyboards.property_keyboards import (
    properties_list_keyboard, property_detail_keyboard, filter_keyboard
)

router = Router()


# ─── Helper: چک کاربر لاگین ─────────────────────

async def get_registered_user(telegram_id: int):
    async with AsyncSessionLocal() as session:
        return await get_user_by_telegram_id(session, telegram_id)


# ─── مشاهده اقامتگاه‌ها ──────────────────────────

@router.message(F.text == "🏠 مشاهده اقامتگاه‌ها")
async def show_properties(message: Message):
    user = await get_registered_user(message.from_user.id)
    if not user:
        await message.answer("⚠️ ابتدا ثبت‌نام کنید.")
        return

    async with AsyncSessionLocal() as session:
        properties, total = await get_properties(session, page=0)

    if not properties:
        await message.answer(
            "😔 در حال حاضر اقامتگاهی ثبت نشده است.\nبعداً مراجعه کنید."
        )
        return

    await message.answer(
        f"🏠 <b>لیست اقامتگاه‌ها</b>\n"
        f"تعداد کل: <b>{total}</b> اقامتگاه\n\n"
        "یک اقامتگاه را انتخاب کنید 👇",
        reply_markup=properties_list_keyboard(properties, page=0, total=total)
    )


# ─── صفحه‌بندی ───────────────────────────────────

@router.callback_query(F.data.startswith("props_page:"))
async def paginate_properties(callback: CallbackQuery):
    page = int(callback.data.split(":")[1])

    async with AsyncSessionLocal() as session:
        properties, total = await get_properties(session, page=page)

    if not properties:
        await callback.answer("صفحه‌ای وجود ندارد", show_alert=True)
        return

    await callback.message.edit_text(
        f"🏠 <b>لیست اقامتگاه‌ها</b>\n"
        f"تعداد کل: <b>{total}</b> اقامتگاه\n\n"
        "یک اقامتگاه را انتخاب کنید 👇",
        reply_markup=properties_list_keyboard(properties, page=page, total=total)
    )
    await callback.answer()


# ─── جزئیات اقامتگاه ─────────────────────────────

@router.callback_query(F.data.startswith("property:"))
async def show_property_detail(callback: CallbackQuery):
    property_id = int(callback.data.split(":")[1])

    async with AsyncSessionLocal() as session:
        prop = await get_property_by_id(session, property_id)
        if not prop:
            await callback.answer("❌ اقامتگاه یافت نشد", show_alert=True)
            return

        user = await get_user_by_telegram_id(session, callback.from_user.id)
        fav = await is_favorite(session, user.id, property_id) if user else False

        images = await get_property_images(session, property_id)

    text = format_property_detail(prop)
    keyboard = property_detail_keyboard(property_id, is_favorite=fav)

    # اگه تصویر اصلی داشت نشون بده
    main_image = next((img for img in images if img.is_main), None)
    if not main_image and images:
        main_image = images[0]

    if main_image:
        try:
            await callback.message.delete()
            await callback.message.answer_photo(
                photo=main_image.file_id,
                caption=text,
                reply_markup=keyboard
            )
        except Exception:
            await callback.message.edit_text(text, reply_markup=keyboard)
    else:
        await callback.message.edit_text(text, reply_markup=keyboard)

    await callback.answer()


# ─── تصاویر گالری ────────────────────────────────

@router.callback_query(F.data.startswith("images:"))
async def show_property_images(callback: CallbackQuery):
    property_id = int(callback.data.split(":")[1])

    async with AsyncSessionLocal() as session:
        images = await get_property_images(session, property_id)

    if not images:
        await callback.answer("📷 تصویری برای این اقامتگاه ثبت نشده است", show_alert=True)
        return

    if len(images) == 1:
        await callback.answer("فقط یک تصویر موجود است", show_alert=False)
        return

    media_group = [
        InputMediaPhoto(media=img.file_id)
        for img in images[:10]  # تلگرام max 10 تا
    ]

    await callback.message.answer_media_group(media=media_group)
    await callback.answer()


# ─── علاقه‌مندی ──────────────────────────────────

@router.callback_query(F.data.startswith("favorite:"))
async def toggle_fav(callback: CallbackQuery):
    property_id = int(callback.data.split(":")[1])

    async with AsyncSessionLocal() as session:
        user = await get_user_by_telegram_id(session, callback.from_user.id)
        if not user:
            await callback.answer("⚠️ ابتدا ثبت‌نام کنید", show_alert=True)
            return

        added = await toggle_favorite(session, user.id, property_id)

    if added:
        await callback.answer("❤️ به علاقه‌مندی‌ها اضافه شد", show_alert=False)
    else:
        await callback.answer("💔 از علاقه‌مندی‌ها حذف شد", show_alert=False)

    # آپدیت کیبورد
    prop_keyboard = property_detail_keyboard(property_id, is_favorite=added)
    try:
        await callback.message.edit_reply_markup(reply_markup=prop_keyboard)
    except Exception:
        pass


# ─── فیلتر ───────────────────────────────────────

@router.callback_query(F.data == "filter_properties")
async def show_filter(callback: CallbackQuery):
    await callback.message.edit_text(
        "🔍 <b>جستجو و فیلتر</b>\n\nیک گزینه فیلتر انتخاب کنید:",
        reply_markup=filter_keyboard()
    )
    await callback.answer()


# ─── فیلتر شهر ───────────────────────────────────

class FilterStates(StatesGroup):
    waiting_city = State()
    waiting_capacity = State()
    waiting_max_price = State()


@router.callback_query(F.data == "filter:city")
async def filter_by_city(callback: CallbackQuery, state: FSMContext):
    await state.set_state(FilterStates.waiting_city)
    await callback.message.edit_text("🏙 نام شهر را وارد کنید:\nمثال: رامسر")
    await callback.answer()


@router.message(FilterStates.waiting_city)
async def apply_city_filter(message: Message, state: FSMContext):
    await state.clear()
    city = message.text.strip()

    async with AsyncSessionLocal() as session:
        properties, total = await get_properties(session, city=city)

    if not properties:
        await message.answer(f"😔 اقامتگاهی در <b>{city}</b> یافت نشد.")
        return

    await message.answer(
        f"🏙 نتایج برای <b>{city}</b> — {total} اقامتگاه:",
        reply_markup=properties_list_keyboard(properties, page=0, total=total)
    )


# ─── برگشت به خانه ───────────────────────────────

@router.callback_query(F.data == "go_home")
async def go_home(callback: CallbackQuery):
    from bot.keyboards.main_menu import main_menu_keyboard
    await callback.message.delete()
    await callback.message.answer("🏠 منوی اصلی:", reply_markup=main_menu_keyboard())
    await callback.answer()