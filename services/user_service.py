from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from database.models import User


async def get_user_by_telegram_id(session: AsyncSession, telegram_id: int) -> User | None:
    result = await session.execute(
        select(User).where(User.telegram_id == telegram_id)
    )
    return result.scalar_one_or_none()


async def get_user_by_phone(session: AsyncSession, phone: str) -> User | None:
    result = await session.execute(
        select(User).where(User.phone == phone)
    )
    return result.scalar_one_or_none()


async def create_user(
    session: AsyncSession,
    telegram_id: int,
    username: str | None,
    first_name: str,
    last_name: str,
    phone: str
) -> User:
    user = User(
        telegram_id=telegram_id,
        username=username,
        first_name=first_name,
        last_name=last_name,
        phone=phone
    )
    session.add(user)
    await session.commit()
    await session.refresh(user)
    return user


async def is_registered(session: AsyncSession, telegram_id: int) -> bool:
    user = await get_user_by_telegram_id(session, telegram_id)
    return user is not None


def validate_phone(phone: str) -> bool:
    """اعتبارسنجی شماره موبایل ایرانی"""
    phone = phone.strip()
    return len(phone) == 11 and phone.startswith("09") and phone.isdigit()


def validate_name(name: str) -> bool:
    """اعتبارسنجی نام"""
    name = name.strip()
    return 2 <= len(name) <= 50