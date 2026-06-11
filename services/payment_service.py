from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from database.models import Payment, PaymentStatus, Reservation, ReservationStatus


async def create_payment(
    session: AsyncSession,
    reservation_id: int,
    amount: int
) -> Payment:
    payment = Payment(
        reservation_id=reservation_id,
        amount=amount,
        status=PaymentStatus.PENDING
    )
    session.add(payment)
    await session.commit()
    await session.refresh(payment)
    return payment


async def get_payment_by_reservation(
    session: AsyncSession,
    reservation_id: int
) -> Payment | None:
    result = await session.execute(
        select(Payment).where(Payment.reservation_id == reservation_id)
    )
    return result.scalar_one_or_none()


async def confirm_payment(
    session: AsyncSession,
    payment: Payment,
    ref_id: str = ""
) -> Payment:
    """تایید پرداخت توسط ادمین"""
    payment.status = PaymentStatus.PAID
    payment.ref_id = ref_id

    # رزرو رو هم تایید کن
    result = await session.execute(
        select(Reservation).where(Reservation.id == payment.reservation_id)
    )
    reservation = result.scalar_one_or_none()
    if reservation:
        reservation.status = ReservationStatus.CONFIRMED

    await session.commit()
    return payment


async def reject_payment(
    session: AsyncSession,
    payment: Payment
) -> Payment:
    """رد پرداخت توسط ادمین"""
    payment.status = PaymentStatus.FAILED

    result = await session.execute(
        select(Reservation).where(Reservation.id == payment.reservation_id)
    )
    reservation = result.scalar_one_or_none()
    if reservation:
        reservation.status = ReservationStatus.CANCELLED

    await session.commit()
    return payment