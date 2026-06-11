import asyncio
from database.db import init_db, AsyncSessionLocal
from database.models import Property, PropertyImage


async def add_test_property():
    await init_db()

    async with AsyncSessionLocal() as session:
        prop = Property(
            name="ویلای ساحلی رامسر",
            city="رامسر",
            address="رامسر، خیابان ساحلی، پلاک 12",
            description="ویلایی زیبا با منظره دریا، مناسب برای خانواده‌ها. فضای سبز اختصاصی و استخر.",
            capacity=6,
            bedrooms=2,
            bathrooms=2,
            area=150,
            amenities="استخر, پارکینگ, WiFi, باربیکیو, تلویزیون, یخچال",
            price_weekday=3_000_000,
            price_weekend=4_000_000,
            price_holiday=5_000_000,
            avg_rating=4.8,
            is_featured=True,
            is_active=True
        )
        session.add(prop)
        await session.flush()

        prop2 = Property(
            name="کلبه جنگلی شمال",
            city="لاهیجان",
            address="لاهیجان، روستای سراوان",
            description="کلبه‌ای دنج در دل جنگل، آرامش کامل دور از شهر.",
            capacity=4,
            bedrooms=1,
            bathrooms=1,
            area=80,
            amenities="WiFi, شومینه, باغ اختصاصی",
            price_weekday=2_000_000,
            price_weekend=2_800_000,
            price_holiday=3_500_000,
            avg_rating=4.5,
            is_featured=False,
            is_active=True
        )
        session.add(prop2)
        await session.commit()

        print("✅ اقامتگاه‌های نمونه اضافه شدند!")


asyncio.run(add_test_property())