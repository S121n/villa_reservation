import jdatetime
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder
from datetime import date


PERSIAN_MONTHS = [
    "", "فروردین", "اردیبهشت", "خرداد",
    "تیر", "مرداد", "شهریور",
    "مهر", "آبان", "آذر",
    "دی", "بهمن", "اسفند"
]

PERSIAN_WEEKDAYS = ["ش", "ی", "د", "س", "چ", "پ", "ج"]


def gregorian_to_jalali(d: date) -> jdatetime.date:
    return jdatetime.date.fromgregorian(date=d)


def jalali_to_gregorian(jdate: jdatetime.date) -> date:
    return jdate.togregorian()


async def build_calendar(
    year: int,
    month: int,
    booked_dates: set[date],
    pending_dates: set[date],
    mode: str = "checkin",   # checkin یا checkout
    checkin_date: date | None = None
) -> InlineKeyboardMarkup:
    """
    ساخت تقویم شمسی
    mode: checkin → انتخاب تاریخ ورود
    mode: checkout → انتخاب تاریخ خروج
    """
    builder = InlineKeyboardBuilder()

    # ─── هدر: ماه و سال ───────────────────────────
    builder.row(
        InlineKeyboardButton(
            text=f"◀️",
            callback_data=f"cal_nav:{year}:{month}:-1:{mode}"
        ),
        InlineKeyboardButton(
            text=f"📅 {PERSIAN_MONTHS[month]} {year}",
            callback_data="cal_ignore"
        ),
        InlineKeyboardButton(
            text=f"▶️",
            callback_data=f"cal_nav:{year}:{month}:1:{mode}"
        )
    )

    # ─── روزهای هفته ──────────────────────────────
    builder.row(*[
        InlineKeyboardButton(text=d, callback_data="cal_ignore")
        for d in PERSIAN_WEEKDAYS
    ])

    # ─── روزهای ماه ───────────────────────────────
    jdate_first = jdatetime.date(year, month, 1)
    gdate_first = jalali_to_gregorian(jdate_first)

    # روز هفته اول ماه (شنبه=0)
    first_weekday = (gdate_first.weekday() + 2) % 7

    # تعداد روزهای ماه
    if month <= 6:
        days_in_month = 31
    elif month <= 11:
        days_in_month = 30
    else:
        days_in_month = 29 if not jdatetime.date(year, 1, 1).isleap() else 30

    today_j = gregorian_to_jalali(date.today())

    row_buttons = []

    # خانه‌های خالی اول ماه
    for _ in range(first_weekday):
        row_buttons.append(InlineKeyboardButton(text=" ", callback_data="cal_ignore"))

    for day in range(1, days_in_month + 1):
        jdate = jdatetime.date(year, month, day)
        gdate = jalali_to_gregorian(jdate)

        # تعیین وضعیت روز
        is_past = gdate < date.today()
        is_booked = gdate in booked_dates
        is_pending = gdate in pending_dates

        # برای checkout: قبل از checkin هم غیرفعاله
        is_before_checkin = (
            mode == "checkout" and
            checkin_date and
            gdate <= checkin_date
        )

        if is_past or is_booked or is_before_checkin:
            # روز غیرقابل انتخاب
            if is_booked:
                label = f"✗"
            elif is_pending:
                label = f"◌"
            else:
                label = f"{day}"
            row_buttons.append(
                InlineKeyboardButton(text=label, callback_data="cal_ignore")
            )
        else:
            # روز قابل انتخاب
            label = f"{day}"
            if mode == "checkin":
                cb = f"cal_pick_in:{year}:{month}:{day}"
            else:
                cb = f"cal_pick_out:{year}:{month}:{day}"
            row_buttons.append(
                InlineKeyboardButton(text=label, callback_data=cb)
            )

        # هر 7 تا یه ردیف
        if len(row_buttons) == 7:
            builder.row(*row_buttons)
            row_buttons = []

    # باقی‌مانده
    if row_buttons:
        while len(row_buttons) < 7:
            row_buttons.append(InlineKeyboardButton(text=" ", callback_data="cal_ignore"))
        builder.row(*row_buttons)

    # ─── راهنما ───────────────────────────────────
    builder.row(
        InlineKeyboardButton(text="🟢=آزاد", callback_data="cal_ignore"),
        InlineKeyboardButton(text="✗=رزرو", callback_data="cal_ignore"),
    )

    builder.row(InlineKeyboardButton(text="❌ انصراف", callback_data="cal_cancel"))

    return builder.as_markup()


async def get_booked_dates(session, property_id: int) -> tuple[set[date], set[date]]:
    """دریافت روزهای رزرو شده از دیتابیس"""
    from sqlalchemy import select, and_
    from database.models import Reservation, ReservationStatus
    from datetime import timedelta

    booked = set()
    pending = set()

    result = await session.execute(
        select(Reservation).where(
            and_(
                Reservation.property_id == property_id,
                Reservation.status.in_([
                    ReservationStatus.CONFIRMED,
                    ReservationStatus.PENDING
                ])
            )
        )
    )
    reservations = result.scalars().all()

    for res in reservations:
        current = res.check_in
        while current < res.check_out:
            if res.status == ReservationStatus.CONFIRMED:
                booked.add(current)
            else:
                pending.add(current)
            current += timedelta(days=1)

    return booked, pending