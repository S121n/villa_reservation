from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from datetime import date, datetime

from database.db import AsyncSessionLocal
from database.models import ReservationStatus
from services.user_service import get_user_by_telegram_id
from services.property_service import get_property_by_id
from services.reservation_service import (
    check_availability, calculate_price, create_reservation,
    get_user_reservations, get_reservation_by_id,
    cancel_reservation, format_reservation_summary, format_price
)
from bot.keyboards.reservation_keyboards import (
    guests_keyboard, confirm_reservation_keyboard,
    my_reservations_keyboard, reservation_detail_keyboard,
    confirm_cancel_keyboard
)
from bot.keyboards.main_menu import main_menu_keyboard
import jdatetime
from bot.keyboards.calendar_keyboard import (
    build_calendar, get_booked_dates,
    gregorian_to_jalali, jalali_to_gregorian,
    PERSIAN_MONTHS
)

router = Router()


class ReservationStates(StatesGroup):
    waiting_check_in = State()
    waiting_check_out = State()
    waiting_guests = State()
    confirming = State()


@router.callback_query(F.data.startswith("reserve:"))
async def start_reservation(callback: CallbackQuery, state: FSMContext):
    property_id = int(callback.data.split(":")[1])

    async with AsyncSessionLocal() as session:
        user = await get_user_by_telegram_id(session, callback.from_user.id)
        if not user:
            await callback.answer("⚠️ ابتدا ثبت‌نام کنید", show_alert=True)
            return
        prop = await get_property_by_id(session, property_id)
        if not prop:
            await callback.answer("❌ اقامتگاه یافت نشد", show_alert=True)
            return

        booked_dates, pending_dates = await get_booked_dates(session, property_id)

    await state.update_data(
        property_id=property_id,
        capacity=prop.capacity,
        booked_dates=[d.isoformat() for d in booked_dates],
        pending_dates=[d.isoformat() for d in pending_dates]
    )
    await state.set_state(ReservationStates.waiting_check_in)

    today_j = gregorian_to_jalali(date.today())
    calendar = await build_calendar(
        year=today_j.year,
        month=today_j.month,
        booked_dates=booked_dates,
        pending_dates=pending_dates,
        mode="checkin"
    )

    await callback.bot.send_message(
        chat_id=callback.from_user.id,
        text=(
            f"📅 <b>رزرو — {prop.name}</b>\n\n"
            f"<b>مرحله ۱/۳</b> — تاریخ ورود\n\n"
            f"✗ = رزرو شده\n"
            f"◌ = در انتظار پرداخت\n\n"
            f"لطفاً تاریخ ورود را انتخاب کنید 👇"
        ),
        reply_markup=calendar
    )
    await callback.answer()


# ─── ناوبری تقویم ─────────────────────────────────

@router.callback_query(F.data == "cal_ignore")
async def calendar_ignore(callback: CallbackQuery):
    await callback.answer()


@router.callback_query(F.data == "cal_cancel")
async def calendar_cancel(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text("❌ رزرو لغو شد.")
    await callback.answer()


@router.callback_query(F.data.startswith("cal_nav:"))
async def calendar_navigate(callback: CallbackQuery, state: FSMContext):
    # cal_nav:year:month:direction:mode
    _, year, month, direction, mode = callback.data.split(":")
    year, month, direction = int(year), int(month), int(direction)

    # محاسبه ماه جدید
    month += direction
    if month > 12:
        month = 1
        year += 1
    elif month < 1:
        month = 12
        year -= 1

    data = await state.get_data()
    booked_dates = {date.fromisoformat(d) for d in data.get("booked_dates", [])}
    pending_dates = {date.fromisoformat(d) for d in data.get("pending_dates", [])}
    checkin_date = None
    if mode == "checkout" and data.get("check_in"):
        checkin_date = date.fromisoformat(data["check_in"])

    calendar = await build_calendar(
        year=year,
        month=month,
        booked_dates=booked_dates,
        pending_dates=pending_dates,
        mode=mode,
        checkin_date=checkin_date
    )

    await callback.message.edit_reply_markup(reply_markup=calendar)
    await callback.answer()


# ─── انتخاب تاریخ ورود ───────────────────────────

@router.callback_query(F.data.startswith("cal_pick_in:"), ReservationStates.waiting_check_in)
async def pick_checkin(callback: CallbackQuery, state: FSMContext):
    _, year, month, day = callback.data.split(":")
    jdate = jdatetime.date(int(year), int(month), int(day))
    checkin = jalali_to_gregorian(jdate)

    data = await state.get_data()
    booked_dates = {date.fromisoformat(d) for d in data.get("booked_dates", [])}
    pending_dates = {date.fromisoformat(d) for d in data.get("pending_dates", [])}

    await state.update_data(check_in=checkin.isoformat())
    await state.set_state(ReservationStates.waiting_check_out)

    today_j = gregorian_to_jalali(date.today())
    calendar = await build_calendar(
        year=today_j.year,
        month=today_j.month,
        booked_dates=booked_dates,
        pending_dates=pending_dates,
        mode="checkout",
        checkin_date=checkin
    )

    await callback.message.edit_text(
        f"✅ تاریخ ورود: <b>{jdate.day} {PERSIAN_MONTHS[jdate.month]} {jdate.year}</b>\n\n"
        f"<b>مرحله ۲/۳</b> — تاریخ خروج\n\n"
        f"لطفاً تاریخ خروج را انتخاب کنید 👇",
        reply_markup=calendar
    )
    await callback.answer()


# ─── انتخاب تاریخ خروج ───────────────────────────

@router.callback_query(F.data.startswith("cal_pick_out:"), ReservationStates.waiting_check_out)
async def pick_checkout(callback: CallbackQuery, state: FSMContext):
    _, year, month, day = callback.data.split(":")
    jdate = jdatetime.date(int(year), int(month), int(day))
    checkout = jalali_to_gregorian(jdate)

    data = await state.get_data()
    checkin = date.fromisoformat(data["check_in"])
    property_id = data["property_id"]
    capacity = data["capacity"]

    nights = (checkout - checkin).days
    if nights > 30:
        await callback.answer("⚠️ حداکثر 30 شب!", show_alert=True)
        return

    async with AsyncSessionLocal() as session:
        prop = await get_property_by_id(session, property_id)
        available = await check_availability(session, property_id, checkin, checkout)

    if not available:
        await state.clear()
        await callback.message.edit_text(
            "❌ <b>این اقامتگاه در بازه انتخابی رزرو است!</b>\n\n"
            "لطفاً تاریخ دیگری انتخاب کنید."
        )
        await callback.answer()
        return

    checkin_j = gregorian_to_jalali(checkin)
    price_info = calculate_price(prop, checkin, checkout)
    summary = format_reservation_summary(prop, checkin, checkout, 0, price_info)

    await state.update_data(
        check_out=checkout.isoformat(),
        total_price=price_info["total"]
    )
    await state.set_state(ReservationStates.waiting_guests)

    await callback.message.edit_text(
        f"✅ تاریخ خروج: <b>{jdate.day} {PERSIAN_MONTHS[jdate.month]} {jdate.year}</b>\n"
        f"🌙 {nights} شب\n\n"
        f"<b>مرحله ۳/۳</b> — تعداد نفرات\n\n"
        f"لطفاً تعداد نفرات را انتخاب کنید:",
        reply_markup=guests_keyboard(property_id, capacity)
    )
    await callback.answer()

@router.callback_query(F.data.startswith("guests:"), ReservationStates.waiting_guests)
async def select_guests(callback: CallbackQuery, state: FSMContext):
    _, property_id, guests = callback.data.split(":")
    property_id = int(property_id)
    guests = int(guests)

    data = await state.get_data()
    check_in = date.fromisoformat(data["check_in"])
    check_out = date.fromisoformat(data["check_out"])

    async with AsyncSessionLocal() as session:
        prop = await get_property_by_id(session, property_id)
        price_info = calculate_price(prop, check_in, check_out)

    summary = format_reservation_summary(prop, check_in, check_out, guests, price_info)

    await state.update_data(
        guests=guests,
        total_price=price_info["total"]
    )
    await state.set_state(ReservationStates.confirming)

    # ← edit به جای answer تا state حفظ بشه
    await callback.message.edit_text(
        f"{summary}\n\n"
        f"آیا این رزرو را تایید می‌کنید؟",
        reply_markup=confirm_reservation_keyboard(0)
    )
    await callback.answer()


@router.callback_query(F.data == "pay:0", ReservationStates.confirming)

@router.callback_query(F.data == "confirm_res:0", ReservationStates.confirming)
async def confirm_and_create(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()

    # چک کن data خالی نباشه
    if not data.get("property_id"):
        await callback.answer("⚠️ اطلاعات رزرو پیدا نشد. دوباره امتحان کنید.", show_alert=True)
        return

    await state.clear()

    async with AsyncSessionLocal() as session:
        user = await get_user_by_telegram_id(session, callback.from_user.id)
        res = await create_reservation(
            session=session,
            user_id=user.id,
            property_id=data["property_id"],
            check_in=date.fromisoformat(data["check_in"]),
            check_out=date.fromisoformat(data["check_out"]),
            guests=data["guests"],
            total_price=data["total_price"]
        )

    from bot.keyboards.payment_keyboards import payment_keyboard

    CARD_NUMBER = "5022-2910-8863-2763"
    CARD_HOLDER = "مصطفی ..."

    await callback.message.edit_text(
        f"🎉 <b>رزرو ثبت شد!</b>\n"
        f"🔖 شماره رزرو: <b>#{res.id}</b>\n\n"
        f"{'─' * 25}\n"
        f"💳 <b>پرداخت</b>\n\n"
        f"💰 مبلغ: <b>{format_price(res.total_price)} تومان</b>\n\n"
        f"💳 <b>شماره کارت:</b>\n"
        f"<code>{CARD_NUMBER}</code>\n"
        f"👤 به نام: {CARD_HOLDER}\n\n"
        f"{'─' * 25}\n"
        f"1️⃣ مبلغ را واریز کنید\n"
        f"2️⃣ دکمه زیر را بزنید\n"
        f"3️⃣ رسید را ارسال کنید\n"
        f"4️⃣ منتظر تایید ادمین بمانید",
        reply_markup=payment_keyboard(res.id)
    )
    await callback.answer("✅ رزرو ثبت شد!")

@router.callback_query(F.data.startswith("cancel_new:"))
async def cancel_new_reservation(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text("❌ رزرو لغو شد.")
    await callback.answer()


@router.message(F.text == "📋 رزروهای من")
async def my_reservations(message: Message):
    async with AsyncSessionLocal() as session:
        user = await get_user_by_telegram_id(session, message.from_user.id)
        if not user:
            await message.answer("⚠️ ابتدا ثبت‌نام کنید.")
            return
        reservations = await get_user_reservations(session, user.id)

    if not reservations:
        await message.answer(
            "📋 هنوز رزروی ندارید.\n\n"
            "از 🏠 مشاهده اقامتگاه‌ها شروع کنید."
        )
        return

    await message.answer(
        f"📋 <b>رزروهای شما</b> ({len(reservations)} رزرو)\n"
        "یک رزرو را انتخاب کنید:",
        reply_markup=my_reservations_keyboard(reservations)
    )


@router.callback_query(F.data == "my_reservations")
async def my_reservations_cb(callback: CallbackQuery):
    async with AsyncSessionLocal() as session:
        user = await get_user_by_telegram_id(session, callback.from_user.id)
        reservations = await get_user_reservations(session, user.id)

    await callback.message.edit_text(
        f"📋 <b>رزروهای شما</b>\nیک رزرو را انتخاب کنید:",
        reply_markup=my_reservations_keyboard(reservations)
    )
    await callback.answer()


@router.callback_query(F.data.startswith("my_res:"))
async def reservation_detail(callback: CallbackQuery):
    reservation_id = int(callback.data.split(":")[1])

    async with AsyncSessionLocal() as session:
        res = await get_reservation_by_id(session, reservation_id)
        if not res:
            await callback.answer("❌ رزرو یافت نشد", show_alert=True)
            return

        # ← اینا رو داخل session بگیر وگرنه crash میکنه
        prop_name = res.property.name
        prop_city = res.property.city
        check_in = res.check_in
        check_out = res.check_out
        guests = res.guests
        total_price = res.total_price
        status = res.status
        keyboard = reservation_detail_keyboard(res)

    nights = (check_out - check_in).days
    # بعد از session از متغیرها استفاده کن

@router.callback_query(F.data.startswith("cancel_res:"))
async def ask_cancel(callback: CallbackQuery):
    reservation_id = int(callback.data.split(":")[1])

    async with AsyncSessionLocal() as session:
        res = await get_reservation_by_id(session, reservation_id)
        if not res:
            await callback.answer("❌ رزرو یافت نشد", show_alert=True)
            return

    days_until = (res.check_in - date.today()).days
    if days_until > 7:
        refund_text = "💚 بازگشت ۱۰۰٪"
    elif days_until >= 3:
        refund_text = "🟡 بازگشت ۵۰٪"
    else:
        refund_text = "🔴 بدون بازگشت وجه"

    await callback.message.edit_text(
        f"⚠️ <b>لغو رزرو</b>\n\n"
        f"🏠 {res.property.name}\n"
        f"📅 {res.check_in} تا {res.check_out}\n\n"
        f"قانون لغو: {refund_text}\n\n"
        f"مطمئن هستید؟",
        reply_markup=confirm_cancel_keyboard(reservation_id)
    )
    await callback.answer()


@router.callback_query(F.data.startswith("do_cancel:"))
async def do_cancel(callback: CallbackQuery):
    reservation_id = int(callback.data.split(":")[1])

    async with AsyncSessionLocal() as session:
        res = await get_reservation_by_id(session, reservation_id)
        if not res:
            await callback.answer("❌ یافت نشد", show_alert=True)
            return
        result = await cancel_reservation(session, res)

    await callback.message.edit_text(
        f"✅ <b>رزرو لغو شد</b>\n\n"
        f"💰 مبلغ بازگشتی: <b>{format_price(result['refund_amount'])} تومان</b>\n"
        f"({result['refund_percent']}٪ از مبلغ کل)"
    )
    await callback.answer("✅ لغو شد")