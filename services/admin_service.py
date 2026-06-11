from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_
from sqlalchemy.orm import selectinload
from database.models import (
    Property, PropertyImage, Reservation,
    ReservationStatus, Payment, PaymentStatus, User
)
from datetime import date


async def get_all_properties(session: AsyncSession) -> list[Property]:
    result = await session.execute(
        select(Property).order_by(Property.created_at.desc())
    )
    return list(result.scalars().all())


async def create_property(session: AsyncSession, data: dict) -> Property:
    prop = Property(**data)
    session.add(prop)
    await session.commit()
    await session.refresh(prop)
    return prop


async def update_property(session: AsyncSession, property_id: int, data: dict) -> Property:
    result = await session.execute(
        select(Property).where(Property.id == property_id)
    )
    prop = result.scalar_one_or_none()
    if prop:
        for key, value in data.items():
            setattr(prop, key, value)
        await session.commit()
        await session.refresh(prop)
    return prop


async def delete_property(session: AsyncSession, property_id: int) -> bool:
    result = await session.execute(
        select(Property).where(Property.id == property_id)
    )
    prop = result.scalar_one_or_none()
    if prop:
        await session.delete(prop)
        await session.commit()
        return True
    return False


async def toggle_property_active(session: AsyncSession, property_id: int) -> bool:
    result = await session.execute(
        select(Property).where(Property.id == property_id)
    )
    prop = result.scalar_one_or_none()
    if prop:
        prop.is_active = not prop.is_active
        await session.commit()
        return prop.is_active
    return False


async def add_property_image(
    session: AsyncSession,
    property_id: int,
    file_id: str,
    is_main: bool = False
) -> PropertyImage:
    if is_main:
        # قبلی رو غیر اصلی کن
        result = await session.execute(
            select(PropertyImage).where(
                and_(PropertyImage.property_id == property_id, PropertyImage.is_main == True)
            )
        )
        old_main = result.scalar_one_or_none()
        if old_main:
            old_main.is_main = False

    image = PropertyImage(property_id=property_id, file_id=file_id, is_main=is_main)
    session.add(image)
    await session.commit()
    return image


async def get_all_reservations(
    session: AsyncSession,
    status: str = "all"
) -> list[Reservation]:
    filters = []
    if status != "all":
        status_map = {
            "pending": ReservationStatus.PENDING,
            "confirmed": ReservationStatus.CONFIRMED,
            "cancelled": ReservationStatus.CANCELLED,
            "completed": ReservationStatus.COMPLETED,
        }
        if status in status_map:
            filters.append(Reservation.status == status_map[status])

    result = await session.execute(
        select(Reservation)
        .options(
            selectinload(Reservation.property),
            selectinload(Reservation.user)
        )
        .where(and_(*filters) if filters else True)
        .order_by(Reservation.created_at.desc())
        .limit(20)
    )
    return list(result.scalars().all())


async def get_stats(session: AsyncSession) -> dict:
    """آمار کلی"""
    # تعداد کاربران
    users_count = await session.execute(select(func.count()).select_from(User))

    # تعداد رزروها
    res_count = await session.execute(select(func.count()).select_from(Reservation))

    # رزروهای تایید شده
    confirmed_count = await session.execute(
        select(func.count()).select_from(Reservation)
        .where(Reservation.status == ReservationStatus.CONFIRMED)
    )

    # درآمد کل
    total_income = await session.execute(
        select(func.sum(Payment.amount))
        .where(Payment.status == PaymentStatus.PAID)
    )

    # تعداد اقامتگاه‌ها
    prop_count = await session.execute(
        select(func.count()).select_from(Property)
        .where(Property.is_active == True)
    )

    # لغو شده‌ها
    cancelled_count = await session.execute(
        select(func.count()).select_from(Reservation)
        .where(Reservation.status == ReservationStatus.CANCELLED)
    )

    return {
        "users": users_count.scalar() or 0,
        "reservations": res_count.scalar() or 0,
        "confirmed": confirmed_count.scalar() or 0,
        "cancelled": cancelled_count.scalar() or 0,
        "income": total_income.scalar() or 0,
        "properties": prop_count.scalar() or 0,
    }