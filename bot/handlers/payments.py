from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from database.db import AsyncSessionLocal
from database.models import ReservationStatus
from services.user_service import get_user_by_telegram_id
from services.reservation_service import (
    get_reservation_by_id, format_price
)
from services.payment_service import (
    create_payment, get_payment_by_reservation,
    confirm_payment, reject_payment
)
from bot.keyboards.payment_keyboards import (
    payment_keyboard, admin_confirm_keyboard
)
from bot.keyboards.main_menu import main_menu_keyboard
from config import ADMIN_TELEGRAM_ID

router = Router()

CARD_NUMBER = "5022-2910-8863-2763"
CARD_HOLDER = "مصطفی ..."  # اسمت رو بذار


class PaymentStates(StatesGroup):
    waiting_receipt = State()


# ─── نمایش صفحه پرداخت ───────────────────────────

@router.callback_query(F.data.startswith("pay:"))
async def show_payment_page(callback: CallbackQuery):
    reservation_id = int(callback.data.split(":")[1])
    if reservation_id == 0:
        await callback.answer()
        return

    async with AsyncSessionLocal() as session:
        res = await get_reservation_by_id(session, reservation_id)
        if not res:
            await callback.answer("❌ رزرو یافت نشد", show_alert=True)
            return

        # چک کن قبلاً پرداخت نشده باشه
        existing = await get_payment_by_reservation(session, reservation_id)
        if existing and existing.status.value == "paid":
            await callback.answer("✅ این رزرو قبلاً پرداخت شده", show_alert=True)
            return

    await callback.message.answer(
        f"💳 <b>پرداخت رزرو #{res.id}</b>\n"
        f"{'─' * 25}\n"
        f"🏠 {res.property.name}\n"
        f"📅 {res.check_in} تا {res.check_out}\n\n"
        f"💰 مبلغ قابل پرداخت:\n"
        f"<b>{format_price(res.total_price)} تومان</b>\n\n"
        f"{'─' * 25}\n"
        f"💳 <b>شماره کارت:</b>\n"
        f"<code>{CARD_NUMBER}</code>\n"
        f"👤 به نام: {CARD_HOLDER}\n\n"
        f"{'─' * 25}\n"
        f"⚠️ <b>مراحل پرداخت:</b>\n"
        f"1️⃣ مبلغ را به کارت واریز کنید\n"
        f"2️⃣ دکمه زیر را بزنید\n"
        f"3️⃣ اسکرین‌شات رسید را ارسال کنید\n"
        f"4️⃣ منتظر تایید ادمین بمانید",
        reply_markup=payment_keyboard(reservation_id)
    )
    await callback.answer()


# ─── کاربر گفت پرداخت کردم ───────────────────────

@router.callback_query(F.data.startswith("paid:"))
async def ask_for_receipt(callback: CallbackQuery, state: FSMContext):
    reservation_id = int(callback.data.split(":")[1])

    async with AsyncSessionLocal() as session:
        res = await get_reservation_by_id(session, reservation_id)
        if not res:
            await callback.answer("❌ رزرو یافت نشد", show_alert=True)
            return

        # ساخت رکورد پرداخت
        existing = await get_payment_by_reservation(session, reservation_id)
        if not existing:
            await create_payment(session, reservation_id, res.total_price)

    await state.update_data(reservation_id=reservation_id)
    await state.set_state(PaymentStates.waiting_receipt)

    await callback.message.answer(
        "📸 <b>ارسال رسید پرداخت</b>\n\n"
        "لطفاً اسکرین‌شات یا تصویر رسید پرداخت را ارسال کنید:\n\n"
        "⚠️ فقط تصویر قبول می‌شود"
    )
    await callback.answer()


# ─── دریافت رسید از کاربر ────────────────────────

@router.message(PaymentStates.waiting_receipt, F.photo)
async def receive_receipt(message: Message, state: FSMContext):
    data = await state.get_data()
    reservation_id = data["reservation_id"]
    await state.clear()

    async with AsyncSessionLocal() as session:
        res = await get_reservation_by_id(session, reservation_id)
        user = await get_user_by_telegram_id(session, message.from_user.id)

    # بزرگ‌ترین سایز عکس
    photo = message.photo[-1]

    # ─── ارسال به ادمین ───────────────────────────
    payment_record = None
    async with AsyncSessionLocal() as session:
        payment_record = await get_payment_by_reservation(session, reservation_id)

    admin_text = (
        f"🔔 <b>رسید پرداخت جدید</b>\n"
        f"{'─' * 25}\n"
        f"👤 کاربر: {user.first_name} {user.last_name}\n"
        f"📱 موبایل: {user.phone}\n"
        f"🆔 تلگرام: @{message.from_user.username or 'ندارد'}\n\n"
        f"🏠 اقامتگاه: {res.property.name}\n"
        f"📅 ورود: {res.check_in}\n"
        f"📅 خروج: {res.check_out}\n"
        f"👥 نفرات: {res.guests}\n\n"
        f"💰 مبلغ: <b>{format_price(res.total_price)} تومان</b>\n"
        f"🔖 شماره رزرو: #{reservation_id}"
    )

    await message.bot.send_photo(
        chat_id=ADMIN_TELEGRAM_ID,
        photo=photo.file_id,
        caption=admin_text,
        reply_markup=admin_confirm_keyboard(
            payment_id=payment_record.id,
            reservation_id=reservation_id,
            user_telegram_id=message.from_user.id
        )
    )

    # ─── پیام به کاربر ────────────────────────────
    await message.answer(
        "✅ <b>رسید شما با موفقیت ارسال شد!</b>\n\n"
        "🕐 منتظر تایید ادمین بمانید.\n"
        "معمولاً در کمتر از چند ساعت تایید می‌شود.\n\n"
        "پس از تایید، پیام اطلاع‌رسانی دریافت خواهید کرد.",
        reply_markup=main_menu_keyboard()
    )


# ─── کاربر فایل یا متن فرستاد (نه عکس) ──────────

@router.message(PaymentStates.waiting_receipt)
async def wrong_receipt_format(message: Message):
    await message.answer(
        "⚠️ لطفاً فقط <b>تصویر</b> ارسال کنید!\n\n"
        "اسکرین‌شات رسید پرداخت را به عنوان عکس بفرستید."
    )


# ─── ادمین: تایید پرداخت ─────────────────────────

@router.callback_query(F.data.startswith("admin_confirm:"))
async def admin_confirm(callback: CallbackQuery):
    if callback.from_user.id != ADMIN_TELEGRAM_ID:
        await callback.answer("❌ دسترسی ندارید", show_alert=True)
        return

    _, payment_id, user_telegram_id = callback.data.split(":")
    payment_id = int(payment_id)
    user_telegram_id = int(user_telegram_id)

    async with AsyncSessionLocal() as session:
        from sqlalchemy import select
        from database.models import Payment
        result = await session.execute(
            select(Payment).where(Payment.id == payment_id)
        )
        payment = result.scalar_one_or_none()
        if not payment:
            await callback.answer("❌ پرداخت یافت نشد", show_alert=True)
            return

        await confirm_payment(session, payment, ref_id="manual")
        res = await get_reservation_by_id(session, payment.reservation_id)

    # ─── ویرایش پیام ادمین ───────────────────────
    await callback.message.edit_caption(
        caption=callback.message.caption + "\n\n✅ <b>تایید شد</b>"
    )

    # ─── اطلاع به کاربر ──────────────────────────
    await callback.bot.send_message(
        chat_id=user_telegram_id,
        text=(
            f"🎉 <b>پرداخت شما تایید شد!</b>\n\n"
            f"✅ رزرو شما قطعی شد\n\n"
            f"🏠 {res.property.name}\n"
            f"📅 ورود: <b>{res.check_in.strftime('%Y/%m/%d')}</b>\n"
            f"📅 خروج: <b>{res.check_out.strftime('%Y/%m/%d')}</b>\n"
            f"👥 نفرات: {res.guests}\n\n"
            f"🔖 شماره رزرو: <b>#{res.id}</b>\n\n"
            f"از اقامت شما لذت ببرید! 🏡"
        )
    )
    await callback.answer("✅ تایید شد و به کاربر اطلاع داده شد")


# ─── ادمین: رد پرداخت ────────────────────────────

@router.callback_query(F.data.startswith("admin_reject:"))
async def admin_reject(callback: CallbackQuery):
    if callback.from_user.id != ADMIN_TELEGRAM_ID:
        await callback.answer("❌ دسترسی ندارید", show_alert=True)
        return

    _, payment_id, user_telegram_id = callback.data.split(":")
    payment_id = int(payment_id)
    user_telegram_id = int(user_telegram_id)

    async with AsyncSessionLocal() as session:
        from sqlalchemy import select
        from database.models import Payment
        result = await session.execute(
            select(Payment).where(Payment.id == payment_id)
        )
        payment = result.scalar_one_or_none()
        if not payment:
            await callback.answer("❌ پرداخت یافت نشد", show_alert=True)
            return

        await reject_payment(session, payment)

    # ─── ویرایش پیام ادمین ───────────────────────
    await callback.message.edit_caption(
        caption=callback.message.caption + "\n\n❌ <b>رد شد</b>"
    )

    # ─── اطلاع به کاربر ──────────────────────────
    await callback.bot.send_message(
        chat_id=user_telegram_id,
        text=(
            f"❌ <b>رسید پرداخت شما تایید نشد</b>\n\n"
            f"دلایل احتمالی:\n"
            f"• مبلغ اشتباه واریز شده\n"
            f"• رسید ناخوانا بود\n"
            f"• رسید مربوط به رزرو دیگری است\n\n"
            f"لطفاً با پشتیبانی تماس بگیرید 📞"
        )
    )
    await callback.answer("❌ رد شد و به کاربر اطلاع داده شد")