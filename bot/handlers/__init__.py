from aiogram import Router
from .start import router as start_router
from .reservations import router as reservations_router
from .properties import router as properties_router
from .payments import router as payments_router
from .admin import router as admin_router

router = Router()
router.include_router(admin_router)
router.include_router(payments_router)
router.include_router(start_router)
router.include_router(reservations_router)
router.include_router(properties_router)