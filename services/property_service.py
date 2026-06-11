from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_
from database.models import Property, PropertyImage, Favorite

PAGE_SIZE = 5


async def get_properties(
    session: AsyncSession,
    page: int = 0,
    city: str | None = None,
    min_capacity: int | None = None,
    max_price: int | None = None,
    min_rating: float | None = None,
) -> tuple[list[Property], int]:
    """دریافت لیست اقامتگاه‌ها با فیلتر و pagination"""

    filters = [Property.is_active == True]

    if city:
        filters.append(Property.city.ilike(f"%{city}%"))
    if min_capacity:
        filters.append(Property.capacity >= min_capacity)
    if max_price:
        filters.append(Property.price_weekday <= max_price)
    if min_rating:
        filters.append(Property.avg_rating >= min_rating)

    # تعداد کل
    count_result = await session.execute(
        select(func.count()).select_from(Property).where(and_(*filters))
    )
    total = count_result.scalar()

    # دریافت صفحه
    result = await session.execute(
        select(Property)
        .where(and_(*filters))
        .order_by(Property.is_featured.desc(), Property.avg_rating.desc())
        .offset(page * PAGE_SIZE)
        .limit(PAGE_SIZE)
    )
    properties = result.scalars().all()

    return list(properties), total


async def get_property_by_id(session: AsyncSession, property_id: int) -> Property | None:
    result = await session.execute(
        select(Property).where(Property.id == property_id)
    )
    return result.scalar_one_or_none()


async def get_property_images(session: AsyncSession, property_id: int) -> list[PropertyImage]:
    result = await session.execute(
        select(PropertyImage).where(PropertyImage.property_id == property_id)
    )
    return list(result.scalars().all())


async def is_favorite(session: AsyncSession, user_id: int, property_id: int) -> bool:
    result = await session.execute(
        select(Favorite).where(
            and_(Favorite.user_id == user_id, Favorite.property_id == property_id)
        )
    )
    return result.scalar_one_or_none() is not None


async def toggle_favorite(session: AsyncSession, user_id: int, property_id: int) -> bool:
    """اضافه یا حذف از علاقه‌مندی — True یعنی اضافه شد"""
    existing = await session.execute(
        select(Favorite).where(
            and_(Favorite.user_id == user_id, Favorite.property_id == property_id)
        )
    )
    fav = existing.scalar_one_or_none()

    if fav:
        await session.delete(fav)
        await session.commit()
        return False
    else:
        session.add(Favorite(user_id=user_id, property_id=property_id))
        await session.commit()
        return True


def format_price(price: int) -> str:
    """فرمت قیمت با جداکننده هزار"""
    return f"{price:,}"


def format_amenities(amenities_str: str | None) -> str:
    """نمایش امکانات"""
    if not amenities_str:
        return "—"
    items = amenities_str.split(",")
    return " | ".join(item.strip() for item in items)


def format_property_card(prop: Property) -> str:
    """کارت خلاصه اقامتگاه"""
    featured = "⭐️ ویژه\n" if prop.is_featured else ""
    stars = "⭐" * round(prop.avg_rating) if prop.avg_rating else "بدون امتیاز"

    return (
        f"{featured}"
        f"🏠 <b>{prop.name}</b>\n"
        f"📍 {prop.city}\n"
        f"👥 ظرفیت: <b>{prop.capacity} نفر</b>\n"
        f"🛏 اتاق خواب: {prop.bedrooms}\n"
        f"🚿 سرویس: {prop.bathrooms}\n"
        f"📐 متراژ: {prop.area} متر\n"
        f"⭐ امتیاز: {prop.avg_rating:.1f} {stars}\n"
        f"💰 از شبی <b>{format_price(prop.price_weekday)} تومان</b>"
    )


def format_property_detail(prop: Property) -> str:
    """صفحه کامل جزئیات اقامتگاه"""
    featured = "⭐️ ویژه\n" if prop.is_featured else ""
    stars = "⭐" * round(prop.avg_rating) if prop.avg_rating else ""

    return (
        f"{featured}"
        f"🏠 <b>{prop.name}</b>\n"
        f"{'─' * 25}\n"
        f"📍 <b>شهر:</b> {prop.city}\n"
        f"🗺 <b>آدرس:</b> {prop.address}\n\n"
        f"📝 <b>توضیحات:</b>\n{prop.description}\n\n"
        f"{'─' * 25}\n"
        f"👥 ظرفیت: <b>{prop.capacity} نفر</b>\n"
        f"🛏 اتاق خواب: <b>{prop.bedrooms}</b>\n"
        f"🚿 سرویس: <b>{prop.bathrooms}</b>\n"
        f"📐 متراژ: <b>{prop.area} متر</b>\n\n"
        f"🛎 <b>امکانات:</b>\n{format_amenities(prop.amenities)}\n\n"
        f"{'─' * 25}\n"
        f"💰 روز عادی: <b>{format_price(prop.price_weekday)} تومان</b>\n"
        f"💰 آخر هفته: <b>{format_price(prop.price_weekend)} تومان</b>\n"
        f"💰 تعطیلات: <b>{format_price(prop.price_holiday)} تومان</b>\n\n"
        f"⭐ امتیاز: <b>{prop.avg_rating:.1f}</b> {stars}"
    )