from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_
from sqlalchemy.orm import selectinload
from database.models import Reservation, ReservationStatus, Payment, PaymentStatus, Property
from datetime import date, timedelta


WEEKDAYS = {0, 1, 2, 3}   # شنبه تا سه‌شنبه
WEEKENDS = {4, 5}          # چهارشنبه و پنج‌شنبه
HOLIDAYS = set()           # تعطیلات رسمی — بعداً پر می‌کنیم


def get_day_type(d: date) -> str:
    """نوع روز: weekday / weekend / holiday"""
    if d in HOLIDAYS:
        return "holiday"
    if d.weekday() in WEEKENDS:
        return "weekend"
    return "weekday"


def calculate_price(prop: Property, check_in: date, check_out: date) -> dict:
    """محاسبه قیمت کل بر اساس نوع روزها"""
    total = 0
    details = {"weekday": 0, "weekend": 0, "holiday": 0}
    current = check_in

    while current < check_out:
        day_type = get_day_type(current)
        if day_type == "holiday":
            total += prop.price_holiday
            details["holiday"] += 1
        elif day_type == "weekend":
            total += prop.price_weekend
            details["weekend"] += 1
        else:
            total += prop.price_weekday
            details["weekday"] += 1
        current += timedelta(days=1)

    return {
        "total": total,
        "nights": (check_out - check_in).days,
        "details": details,
        "price_weekday": prop.price_weekday,
        "price_weekend": prop.price_weekend,
        "price_holiday": prop.price_holiday,
    }


async def check_availability(
    session: AsyncSession,
    property_id: int,
    check_in: date,
    check_out: date,
    exclude_reservation_id: int | None = None
) -> bool:
    """چک تداخل رزرو"""
    filters = [
        Reservation.property_id == property_id,
        Reservation.status.in_([ReservationStatus.CONFIRMED, ReservationStatus.PENDING]),
        or_(
            and_(Reservation.check_in <= check_in, Reservation.check_out > check_in),
            and_(Reservation.check_in < check_out, Reservation.check_out >= check_out),
            and_(Reservation.check_in >= check_in, Reservation.check_out <= check_out),
        )
    ]
    if exclude_reservation_id:
        filters.append(Reservation.id != exclude_reservation_id)

    result = await session.execute(
        select(Reservation).where(and_(*filters))
    )
    conflict = result.scalar_one_or_none()
    return conflict is None  # True = آزاد


async def create_reservation(
    session: AsyncSession,
    user_id: int,
    property_id: int,
    check_in: date,
    check_out: date,
    guests: int,
    total_price: int
) -> Reservation:
    reservation = Reservation(
        user_id=user_id,
        property_id=property_id,
        check_in=check_in,
        check_out=check_out,
        guests=guests,
        total_price=total_price,
        status=ReservationStatus.PENDING
    )
    session.add(reservation)
    await session.commit()
    await session.refresh(reservation)
    return reservation


async def get_user_reservations(
    session: AsyncSession,
    user_id: int
) -> list[Reservation]:
    result = await session.execute(
        select(Reservation)
        .options(selectinload(Reservation.property))
        .where(Reservation.user_id == user_id)
        .order_by(Reservation.created_at.desc())
    )
    return list(result.scalars().all())


async def get_reservation_by_id(
    session: AsyncSession,
    reservation_id: int
) -> Reservation | None:
    result = await session.execute(
        select(Reservation)
        .options(
            selectinload(Reservation.property),
            selectinload(Reservation.user)
        )
        .where(Reservation.id == reservation_id)
    )
    return result.scalar_one_or_none()


async def cancel_reservation(
    session: AsyncSession,
    reservation: Reservation
) -> dict:
    """لغو رزرو و محاسبه بازگشت وجه"""
    today = date.today()
    days_until = (reservation.check_in - today).days

    if days_until > 7:
        refund_percent = 100
    elif days_until >= 3:
        refund_percent = 50
    else:
        refund_percent = 0

    refund_amount = int(reservation.total_price * refund_percent / 100)

    reservation.status = ReservationStatus.CANCELLED
    await session.commit()

    return {
        "refund_percent": refund_percent,
        "refund_amount": refund_amount,
        "days_until": days_until
    }


def format_price(price: int) -> str:
    return f"{price:,}"


def format_reservation_summary(
    prop: Property,
    check_in: date,
    check_out: date,
    guests: int,
    price_info: dict
) -> str:
    nights = price_info["nights"]
    details = price_info["details"]

    breakdown = ""
    if details["weekday"] > 0:
        breakdown += f"  • روز عادی × {details['weekday']}: {format_price(details['weekday'] * price_info['price_weekday'])} تومان\n"
    if details["weekend"] > 0:
        breakdown += f"  • آخر هفته × {details['weekend']}: {format_price(details['weekend'] * price_info['price_weekend'])} تومان\n"
    if details["holiday"] > 0:
        breakdown += f"  • تعطیلات × {details['holiday']}: {format_price(details['holiday'] * price_info['price_holiday'])} تومان\n"

    return (
        f"📋 <b>خلاصه رزرو</b>\n"
        f"{'─' * 25}\n"
        f"🏠 <b>{prop.name}</b>\n"
        f"📍 {prop.city}\n\n"
        f"📅 ورود: <b>{check_in.strftime('%Y/%m/%d')}</b>\n"
        f"📅 خروج: <b>{check_out.strftime('%Y/%m/%d')}</b>\n"
        f"🌙 تعداد شب: <b>{nights}</b>\n"
        f"👥 تعداد نفرات: <b>{guests}</b>\n\n"
        f"💰 <b>جزئیات قیمت:</b>\n"
        f"{breakdown}"
        f"{'─' * 25}\n"
        f"💵 جمع کل: <b>{format_price(price_info['total'])} تومان</b>"
    )