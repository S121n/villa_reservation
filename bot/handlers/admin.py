from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.filters import Command

from database.db import AsyncSessionLocal
from database.models import ReservationStatus
from services.admin_service import (
    get_all_properties, create_property, update_property,
    delete_property, toggle_property_active,
    add_property_image, get_all_reservations, get_stats
)
from services.property_service import get_property_by_id, format_price
from services.reservation_service import get_reservation_by_id
from bot.keyboards.admin_keyboards import (
    admin_main_keyboard, property_management_keyboard,
    admin_property_actions, confirm_delete_keyboard,
    admin_reservations_keyboard
)
from bot.keyboards.main_menu import main_menu_keyboard
from config import ADMIN_TELEGRAM_ID

router = Router()

@router.message(F.text == "⚙️ پنل مدیریت")
async def admin_panel_button(message: Message):
    if not is_admin(message.from_user.id):
        return
    await message.answer(
        "👨‍💼 <b>پنل مدیریت</b>\n\nخوش آمدید!",
        reply_markup=admin_main_keyboard()
    )

# ─── فیلتر ادمین ─────────────────────────────────

def is_admin(telegram_id: int) -> bool:
    return telegram_id == ADMIN_TELEGRAM_ID


# ─── ورود به پنل ادمین ───────────────────────────

@router.message(Command("admin"))
async def admin_panel(message: Message):
    if not is_admin(message.from_user.id):
        await message.answer("❌ دسترسی ندارید.")
        return

    await message.answer(
        "👨‍💼 <b>پنل مدیریت</b>\n\n"
        "خوش آمدید! یک گزینه انتخاب کنید:",
        reply_markup=admin_main_keyboard()
    )


@router.message(F.text == "🔙 خروج از پنل ادمین")
async def exit_admin(message: Message):
    if not is_admin(message.from_user.id):
        return
    await message.answer("خارج شدید.", reply_markup=main_menu_keyboard())


# ─── آمار ────────────────────────────────────────

@router.message(F.text == "📊 آمار")
async def show_stats(message: Message):
    if not is_admin(message.from_user.id):
        return

    async with AsyncSessionLocal() as session:
        stats = await get_stats(session)

    cancel_rate = 0
    if stats["reservations"] > 0:
        cancel_rate = round(stats["cancelled"] / stats["reservations"] * 100)

    await message.answer(
        f"📊 <b>آمار کلی سامانه</b>\n"
        f"{'─' * 25}\n"
        f"👥 کاربران: <b>{stats['users']}</b>\n"
        f"🏠 اقامتگاه‌های فعال: <b>{stats['properties']}</b>\n\n"
        f"📋 کل رزروها: <b>{stats['reservations']}</b>\n"
        f"🟢 تایید شده: <b>{stats['confirmed']}</b>\n"
        f"🔴 لغو شده: <b>{stats['cancelled']}</b>\n"
        f"📉 نرخ لغو: <b>{cancel_rate}٪</b>\n\n"
        f"💰 درآمد کل: <b>{format_price(stats['income'])} تومان</b>"
    )


# ─── مدیریت اقامتگاه‌ها ──────────────────────────

@router.message(F.text == "🏠 مدیریت اقامتگاه‌ها")
async def property_management(message: Message):
    if not is_admin(message.from_user.id):
        return
    await message.answer(
        "🏠 <b>مدیریت اقامتگاه‌ها</b>",
        reply_markup=property_management_keyboard()
    )


@router.callback_query(F.data == "admin_list_properties")
async def list_properties_admin(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return

    async with AsyncSessionLocal() as session:
        properties = await get_all_properties(session)

    if not properties:
        await callback.message.edit_text("😔 هیچ اقامتگاهی ثبت نشده.")
        return

    from aiogram.utils.keyboard import InlineKeyboardBuilder
    from aiogram.types import InlineKeyboardButton
    builder = InlineKeyboardBuilder()

    for prop in properties:
        status = "✅" if prop.is_active else "❌"
        builder.row(InlineKeyboardButton(
            text=f"{status} {prop.name} — {prop.city}",
            callback_data=f"admin_prop_detail:{prop.id}"
        ))

    builder.row(InlineKeyboardButton(
        text="➕ افزودن اقامتگاه",
        callback_data="admin_add_property"
    ))

    await callback.message.edit_text(
        f"🏠 <b>لیست اقامتگاه‌ها</b> ({len(properties)} مورد)",
        reply_markup=builder.as_markup()
    )
    await callback.answer()


@router.callback_query(F.data.startswith("admin_prop_detail:"))
async def property_detail_admin(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return

    property_id = int(callback.data.split(":")[1])

    async with AsyncSessionLocal() as session:
        prop = await get_property_by_id(session, property_id)

    if not prop:
        await callback.answer("❌ یافت نشد", show_alert=True)
        return

    status = "✅ فعال" if prop.is_active else "❌ غیرفعال"
    text = (
        f"🏠 <b>{prop.name}</b>\n"
        f"📍 {prop.city}\n"
        f"👥 ظرفیت: {prop.capacity}\n"
        f"💰 قیمت عادی: {format_price(prop.price_weekday)} تومان\n"
        f"📊 وضعیت: {status}\n"
        f"⭐ امتیاز: {prop.avg_rating}"
    )

    await callback.message.edit_text(
        text,
        reply_markup=admin_property_actions(property_id)
    )
    await callback.answer()


# ─── حذف اقامتگاه ────────────────────────────────

@router.callback_query(F.data.startswith("admin_delete:"))
async def delete_property_ask(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return
    property_id = int(callback.data.split(":")[1])
    await callback.message.edit_text(
        "⚠️ <b>آیا مطمئن هستید؟</b>\n\nاین اقامتگاه حذف می‌شود!",
        reply_markup=confirm_delete_keyboard(property_id)
    )
    await callback.answer()


@router.callback_query(F.data.startswith("admin_confirm_delete:"))
async def delete_property_confirm(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return
    property_id = int(callback.data.split(":")[1])

    async with AsyncSessionLocal() as session:
        success = await delete_property(session, property_id)

    if success:
        await callback.message.edit_text("✅ اقامتگاه حذف شد.")
    else:
        await callback.message.edit_text("❌ خطا در حذف.")
    await callback.answer()


# ─── فعال/غیرفعال ────────────────────────────────

@router.callback_query(F.data.startswith("admin_toggle:"))
async def toggle_property(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return
    property_id = int(callback.data.split(":")[1])

    async with AsyncSessionLocal() as session:
        is_active = await toggle_property_active(session, property_id)

    status = "فعال ✅" if is_active else "غیرفعال ❌"
    await callback.answer(f"اقامتگاه {status} شد", show_alert=True)
    await property_detail_admin(callback)


# ─── افزودن اقامتگاه ─────────────────────────────

class AddPropertyStates(StatesGroup):
    name = State()
    city = State()
    address = State()
    description = State()
    capacity = State()
    bedrooms = State()
    bathrooms = State()
    area = State()
    amenities = State()
    price_weekday = State()
    price_weekend = State()
    price_holiday = State()
    images = State()


@router.callback_query(F.data == "admin_add_property")
async def start_add_property(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        return
    await state.set_state(AddPropertyStates.name)
    await callback.message.answer(
        "➕ <b>افزودن اقامتگاه جدید</b>\n\n"
        "نام اقامتگاه را وارد کنید:\n"
        "مثال: ویلای ساحلی رامسر\n\n"
        "برای انصراف: /cancel"
    )
    await callback.answer()


@router.message(Command("cancel"))
async def cancel_admin(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("❌ لغو شد.", reply_markup=admin_main_keyboard())


@router.message(AddPropertyStates.name)
async def add_name(message: Message, state: FSMContext):
    await state.update_data(name=message.text.strip())
    await state.set_state(AddPropertyStates.city)
    await message.answer("🏙 شهر را وارد کنید:\nمثال: رامسر")


@router.message(AddPropertyStates.city)
async def add_city(message: Message, state: FSMContext):
    await state.update_data(city=message.text.strip())
    await state.set_state(AddPropertyStates.address)
    await message.answer("📍 آدرس کامل را وارد کنید:")


@router.message(AddPropertyStates.address)
async def add_address(message: Message, state: FSMContext):
    await state.update_data(address=message.text.strip())
    await state.set_state(AddPropertyStates.description)
    await message.answer("📝 توضیحات را وارد کنید:")


@router.message(AddPropertyStates.description)
async def add_description(message: Message, state: FSMContext):
    await state.update_data(description=message.text.strip())
    await state.set_state(AddPropertyStates.capacity)
    await message.answer("👥 ظرفیت (تعداد نفر) را وارد کنید:\nمثال: 6")


@router.message(AddPropertyStates.capacity)
async def add_capacity(message: Message, state: FSMContext):
    if not message.text.strip().isdigit():
        await message.answer("⚠️ عدد وارد کنید!")
        return
    await state.update_data(capacity=int(message.text.strip()))
    await state.set_state(AddPropertyStates.bedrooms)
    await message.answer("🛏 تعداد اتاق خواب:")


@router.message(AddPropertyStates.bedrooms)
async def add_bedrooms(message: Message, state: FSMContext):
    if not message.text.strip().isdigit():
        await message.answer("⚠️ عدد وارد کنید!")
        return
    await state.update_data(bedrooms=int(message.text.strip()))
    await state.set_state(AddPropertyStates.bathrooms)
    await message.answer("🚿 تعداد سرویس بهداشتی:")


@router.message(AddPropertyStates.bathrooms)
async def add_bathrooms(message: Message, state: FSMContext):
    if not message.text.strip().isdigit():
        await message.answer("⚠️ عدد وارد کنید!")
        return
    await state.update_data(bathrooms=int(message.text.strip()))
    await state.set_state(AddPropertyStates.area)
    await message.answer("📐 متراژ (متر مربع):")


@router.message(AddPropertyStates.area)
async def add_area(message: Message, state: FSMContext):
    if not message.text.strip().isdigit():
        await message.answer("⚠️ عدد وارد کنید!")
        return
    await state.update_data(area=int(message.text.strip()))
    await state.set_state(AddPropertyStates.amenities)
    await message.answer(
        "🛎 امکانات را با کاما جدا کنید:\n"
        "مثال: استخر, WiFi, پارکینگ, باربیکیو"
    )


@router.message(AddPropertyStates.amenities)
async def add_amenities(message: Message, state: FSMContext):
    await state.update_data(amenities=message.text.strip())
    await state.set_state(AddPropertyStates.price_weekday)
    await message.answer(
        "💰 قیمت روز عادی (تومان):\n"
        "مثال: 3000000"
    )


@router.message(AddPropertyStates.price_weekday)
async def add_price_weekday(message: Message, state: FSMContext):
    if not message.text.strip().isdigit():
        await message.answer("⚠️ فقط عدد وارد کنید (بدون کاما)!")
        return
    await state.update_data(price_weekday=int(message.text.strip()))
    await state.set_state(AddPropertyStates.price_weekend)
    await message.answer("💰 قیمت آخر هفته (تومان):")


@router.message(AddPropertyStates.price_weekend)
async def add_price_weekend(message: Message, state: FSMContext):
    if not message.text.strip().isdigit():
        await message.answer("⚠️ فقط عدد وارد کنید!")
        return
    await state.update_data(price_weekend=int(message.text.strip()))
    await state.set_state(AddPropertyStates.price_holiday)
    await message.answer("💰 قیمت تعطیلات رسمی (تومان):")


@router.message(AddPropertyStates.price_holiday)
async def add_price_holiday(message: Message, state: FSMContext):
    if not message.text.strip().isdigit():
        await message.answer("⚠️ فقط عدد وارد کنید!")
        return
    await state.update_data(price_holiday=int(message.text.strip()))
    await state.set_state(AddPropertyStates.images)
    await message.answer(
        "🖼 تصاویر اقامتگاه را ارسال کنید.\n\n"
        "• اولین تصویر به عنوان تصویر اصلی ذخیره می‌شود\n"
        "• بعد از ارسال همه تصاویر، /done را بزنید"
    )


@router.message(AddPropertyStates.images, F.photo)
async def add_images(message: Message, state: FSMContext):
    data = await state.get_data()
    images = data.get("image_ids", [])
    images.append(message.photo[-1].file_id)
    await state.update_data(image_ids=images)
    await message.answer(
        f"✅ تصویر {len(images)} دریافت شد.\n"
        f"تصویر بعدی را بفرستید یا /done بزنید."
    )


@router.message(AddPropertyStates.images, Command("done"))
async def finish_add_property(message: Message, state: FSMContext):
    data = await state.get_data()
    await state.clear()

    image_ids = data.pop("image_ids", [])

    async with AsyncSessionLocal() as session:
        prop = await create_property(session, {
            "name": data["name"],
            "city": data["city"],
            "address": data["address"],
            "description": data["description"],
            "capacity": data["capacity"],
            "bedrooms": data["bedrooms"],
            "bathrooms": data["bathrooms"],
            "area": data["area"],
            "amenities": data["amenities"],
            "price_weekday": data["price_weekday"],
            "price_weekend": data["price_weekend"],
            "price_holiday": data["price_holiday"],
            "is_active": True,
            "avg_rating": 0.0,
        })

        for i, file_id in enumerate(image_ids):
            await add_property_image(session, prop.id, file_id, is_main=(i == 0))

    await message.answer(
        f"✅ <b>اقامتگاه با موفقیت ثبت شد!</b>\n\n"
        f"🏠 {prop.name}\n"
        f"📍 {prop.city}\n"
        f"🖼 {len(image_ids)} تصویر",
        reply_markup=admin_main_keyboard()
    )


# ─── مدیریت رزروها ───────────────────────────────

@router.message(F.text == "📋 مدیریت رزروها")
async def manage_reservations(message: Message):
    if not is_admin(message.from_user.id):
        return
    await message.answer(
        "📋 <b>مدیریت رزروها</b>\nفیلتر انتخاب کنید:",
        reply_markup=admin_reservations_keyboard()
    )


@router.callback_query(F.data.startswith("admin_res_filter:"))
async def filter_reservations(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return

    status = callback.data.split(":")[1]

    async with AsyncSessionLocal() as session:
        reservations = await get_all_reservations(session, status)

    if not reservations:
        await callback.answer("هیچ رزروی یافت نشد", show_alert=True)
        return

    status_emoji = {
        ReservationStatus.PENDING: "🟡",
        ReservationStatus.CONFIRMED: "🟢",
        ReservationStatus.CANCELLED: "🔴",
        ReservationStatus.COMPLETED: "✅",
    }

    from aiogram.utils.keyboard import InlineKeyboardBuilder
    from aiogram.types import InlineKeyboardButton
    builder = InlineKeyboardBuilder()

    for res in reservations:
        emoji = status_emoji.get(res.status, "⚪")
        builder.row(InlineKeyboardButton(
            text=f"{emoji} #{res.id} {res.property.name} | {res.check_in}",
            callback_data=f"admin_res_detail:{res.id}"
        ))

    builder.row(*[
        InlineKeyboardButton(text=t, callback_data=f"admin_res_filter:{s}")
        for t, s in [("🟡", "pending"), ("🟢", "confirmed"), ("🔴", "cancelled"), ("📋", "all")]
    ])

    await callback.message.edit_text(
        f"📋 <b>رزروها</b> ({len(reservations)} مورد)",
        reply_markup=builder.as_markup()
    )
    await callback.answer()


@router.callback_query(F.data.startswith("admin_res_detail:"))
async def reservation_detail_admin(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return

    reservation_id = int(callback.data.split(":")[1])

    async with AsyncSessionLocal() as session:
        res = await get_reservation_by_id(session, reservation_id)

    if not res:
        await callback.answer("❌ یافت نشد", show_alert=True)
        return

    status_text = {
        ReservationStatus.PENDING: "🟡 در انتظار پرداخت",
        ReservationStatus.CONFIRMED: "🟢 تایید شده",
        ReservationStatus.CANCELLED: "🔴 لغو شده",
        ReservationStatus.COMPLETED: "✅ تکمیل شده",
    }

    text = (
        f"📋 <b>رزرو #{res.id}</b>\n"
        f"{'─' * 25}\n"
        f"👤 {res.user.first_name} {res.user.last_name}\n"
        f"📱 {res.user.phone}\n\n"
        f"🏠 {res.property.name} — {res.property.city}\n"
        f"📅 {res.check_in} تا {res.check_out}\n"
        f"👥 {res.guests} نفر\n\n"
        f"💰 {format_price(res.total_price)} تومان\n"
        f"📊 {status_text.get(res.status, '—')}"
    )

    from aiogram.utils.keyboard import InlineKeyboardBuilder
    from aiogram.types import InlineKeyboardButton
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="↩️ بازگشت", callback_data="admin_res_filter:all"))

    await callback.message.edit_text(text, reply_markup=builder.as_markup())
    await callback.answer()


# ─── کاربران ─────────────────────────────────────

@router.message(F.text == "👥 کاربران")
async def manage_users(message: Message):
    if not is_admin(message.from_user.id):
        return

    async with AsyncSessionLocal() as session:
        from sqlalchemy import select
        from database.models import User
        result = await session.execute(
            select(User).order_by(User.created_at.desc()).limit(20)
        )
        users = result.scalars().all()

    if not users:
        await message.answer("هیچ کاربری ثبت نشده.")
        return

    from aiogram.utils.keyboard import InlineKeyboardBuilder
    from aiogram.types import InlineKeyboardButton
    builder = InlineKeyboardBuilder()

    for user in users:
        blocked = "🚫" if user.is_blocked else "👤"
        builder.row(InlineKeyboardButton(
            text=f"{blocked} {user.first_name} {user.last_name} | {user.phone}",
            callback_data=f"admin_user:{user.id}"
        ))

    await message.answer(
        f"👥 <b>کاربران</b> ({len(users)} نفر اخیر)",
        reply_markup=builder.as_markup()
    )


@router.callback_query(F.data.startswith("admin_user:"))
async def user_detail_admin(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return

    user_id = int(callback.data.split(":")[1])

    async with AsyncSessionLocal() as session:
        from sqlalchemy import select
        from database.models import User
        result = await session.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()

    if not user:
        await callback.answer("❌ یافت نشد", show_alert=True)
        return

    from aiogram.utils.keyboard import InlineKeyboardBuilder
    from aiogram.types import InlineKeyboardButton
    builder = InlineKeyboardBuilder()

    block_text = "✅ رفع مسدودیت" if user.is_blocked else "🚫 مسدود کردن"
    builder.row(InlineKeyboardButton(
        text=block_text,
        callback_data=f"admin_toggle_block:{user.id}"
    ))

    text = (
        f"👤 <b>{user.first_name} {user.last_name}</b>\n"
        f"📱 {user.phone}\n"
        f"🆔 @{user.username or 'ندارد'}\n"
        f"💰 کیف پول: {format_price(user.wallet_balance)} تومان\n"
        f"📅 عضویت: {user.created_at.strftime('%Y/%m/%d')}\n"
        f"وضعیت: {'🚫 مسدود' if user.is_blocked else '✅ فعال'}"
    )

    await callback.message.edit_text(text, reply_markup=builder.as_markup())
    await callback.answer()


@router.callback_query(F.data.startswith("admin_toggle_block:"))
async def toggle_block_user(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return

    user_id = int(callback.data.split(":")[1])

    async with AsyncSessionLocal() as session:
        from sqlalchemy import select
        from database.models import User
        result = await session.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()
        if user:
            user.is_blocked = not user.is_blocked
            await session.commit()
            status = "مسدود" if user.is_blocked else "فعال"
            await callback.answer(f"کاربر {status} شد", show_alert=True)

    await user_detail_admin(callback)