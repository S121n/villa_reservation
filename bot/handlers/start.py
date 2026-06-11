from aiogram import Router, F
from aiogram.types import Message, ReplyKeyboardRemove
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from config import ADMIN_TELEGRAM_ID

from database.db import AsyncSessionLocal
from services.user_service import (
    get_user_by_telegram_id,
    get_user_by_phone,
    create_user,
    validate_phone,
    validate_name
)
from bot.keyboards.main_menu import (
    main_menu_keyboard,
    register_keyboard,
    share_phone_keyboard,
    cancel_keyboard
)

router = Router()


# ─── States ──────────────────────────────────────

class RegisterStates(StatesGroup):
    waiting_first_name = State()
    waiting_last_name = State()
    waiting_phone = State()


# ─── /start ──────────────────────────────────────

@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()

    async with AsyncSessionLocal() as session:
        user = await get_user_by_telegram_id(session, message.from_user.id)

    is_admin = message.from_user.id == ADMIN_TELEGRAM_ID

    if user:
        if user.is_blocked:
            await message.answer("❌ حساب شما مسدود شده است.")
            return

        await message.answer(
            f"👋 خوش برگشتی <b>{user.first_name}</b>!\n\n"
            "از منوی زیر گزینه مورد نظر را انتخاب کنید:",
            reply_markup=main_menu_keyboard(is_admin=is_admin)
        )
    else:
        await message.answer(
            "🏡 <b>به سامانه رزرو خانه و ویلا خوش آمدید</b>\n\n"
            "✅ مشاهده اقامتگاه‌ها\n"
            "✅ رزرو آنلاین\n"
            "✅ پرداخت امن\n"
            "✅ مشاهده وضعیت رزروها\n"
            "✅ ثبت امتیاز و نظر\n"
            "✅ ارتباط با پشتیبانی\n\n"
            "برای شروع لطفاً ثبت‌نام خود را تکمیل نمایید 👇",
            reply_markup=register_keyboard()
        )

# ─── شروع ثبت‌نام ─────────────────────────────────

@router.message(F.text == "📋 ثبت نام")
async def start_register(message: Message, state: FSMContext):
    async with AsyncSessionLocal() as session:
        user = await get_user_by_telegram_id(session, message.from_user.id)

    if user:
        await message.answer("✅ شما قبلاً ثبت‌نام کرده‌اید!", reply_markup=main_menu_keyboard())
        return

    await state.set_state(RegisterStates.waiting_first_name)
    await message.answer(
        "📝 <b>فرآیند ثبت‌نام</b>\n\n"
        "لطفاً <b>نام</b> خود را وارد کنید:",
        reply_markup=cancel_keyboard()
    )


# ─── دریافت نام ──────────────────────────────────

@router.message(RegisterStates.waiting_first_name)
async def get_first_name(message: Message, state: FSMContext):
    if message.text == "❌ انصراف":
        await state.clear()
        await message.answer("❌ ثبت‌نام لغو شد.", reply_markup=register_keyboard())
        return

    if not validate_name(message.text):
        await message.answer("⚠️ نام باید بین 2 تا 50 حرف باشد. لطفاً دوباره وارد کنید:")
        return

    await state.update_data(first_name=message.text.strip())
    await state.set_state(RegisterStates.waiting_last_name)
    await message.answer("لطفاً <b>نام خانوادگی</b> خود را وارد کنید:")


# ─── دریافت نام خانوادگی ──────────────────────────

@router.message(RegisterStates.waiting_last_name)
async def get_last_name(message: Message, state: FSMContext):
    if message.text == "❌ انصراف":
        await state.clear()
        await message.answer("❌ ثبت‌نام لغو شد.", reply_markup=register_keyboard())
        return

    if not validate_name(message.text):
        await message.answer("⚠️ نام خانوادگی باید بین 2 تا 50 حرف باشد. لطفاً دوباره وارد کنید:")
        return

    await state.update_data(last_name=message.text.strip())
    await state.set_state(RegisterStates.waiting_phone)
    await message.answer(
        "لطفاً <b>شماره موبایل</b> خود را وارد کنید:\n\n"
        "می‌توانید دکمه زیر را بزنید یا عدد وارد کنید:\n"
        "مثال: <code>09123456789</code>",
        reply_markup=share_phone_keyboard()
    )


# ─── دریافت شماره (دستی) ──────────────────────────

@router.message(RegisterStates.waiting_phone, F.text)
async def get_phone_text(message: Message, state: FSMContext):
    if message.text == "❌ انصراف":
        await state.clear()
        await message.answer("❌ ثبت‌نام لغو شد.", reply_markup=register_keyboard())
        return

    phone = message.text.strip()

    if not validate_phone(phone):
        await message.answer(
            "⚠️ شماره موبایل نامعتبر است!\n"
            "شماره باید 11 رقم و با 09 شروع شود.\n"
            "مثال: <code>09123456789</code>"
        )
        return

    await finish_registration(message, state, phone)


# ─── دریافت شماره (Contact) ───────────────────────

@router.message(RegisterStates.waiting_phone, F.contact)
async def get_phone_contact(message: Message, state: FSMContext):
    phone = message.contact.phone_number
    if phone.startswith("+98"):
        phone = "0" + phone[3:]
    elif phone.startswith("98"):
        phone = "0" + phone[2:]

    await finish_registration(message, state, phone)


# ─── تکمیل ثبت‌نام ───────────────────────────────

async def finish_registration(message: Message, state: FSMContext, phone: str):
    data = await state.get_data()

    async with AsyncSessionLocal() as session:
        existing = await get_user_by_phone(session, phone)
        if existing:
            await state.clear()
            await message.answer(
                "⚠️ این شماره موبایل قبلاً ثبت شده است!\n"
                "اگر حساب شما است با پشتیبانی تماس بگیرید.",
                reply_markup=register_keyboard()
            )
            return

        user = await create_user(
            session=session,
            telegram_id=message.from_user.id,
            username=message.from_user.username,
            first_name=data["first_name"],
            last_name=data["last_name"],
            phone=phone
        )

    await state.clear()
    await message.answer(
        f"🎉 <b>ثبت‌نام با موفقیت انجام شد!</b>\n\n"
        f"👤 نام: <b>{user.first_name} {user.last_name}</b>\n"
        f"📱 موبایل: <code>{phone}</code>\n\n"
        "خوش آمدید! از منوی زیر گزینه مورد نظر را انتخاب کنید 👇",
        reply_markup=main_menu_keyboard()
    )