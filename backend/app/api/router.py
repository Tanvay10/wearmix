"""Main API router."""

from fastapi import APIRouter

from app.api.analytics import router as analytics_router
from app.api.auth import router as auth_router
from app.api.families import router as families_router
from app.api.health import router as health_router
from app.api.images import router as images_router
from app.api.items import router as items_router
from app.api.learning import router as learning_router
from app.api.notifications import router as notifications_router
from app.api.outfits import router as outfits_router
from app.api.pairings import router as pairings_router
from app.api.preferences import router as preferences_router
from app.api.outfit_scans import router as outfit_scans_router, wardrobe_router
from app.api.split import router as split_router
from app.api.outfit_scans import router as outfit_scans_router
from app.api.users import router as users_router
from app.api.weather import router as weather_router
from app.api.ai_usage import router as ai_usage_router
from app.api.visual_similarity import router as visual_similarity_router
from app.api.purchase_compatibility import router as purchase_compatibility_router
from app.api.cloudinary_assets import router as cloudinary_assets_router
from app.api.beta import admin_router as beta_admin_router, public_router as beta_public_router

api_router = APIRouter()

# Include sub-routers
api_router.include_router(health_router, tags=["health"])
api_router.include_router(auth_router)
api_router.include_router(users_router)
api_router.include_router(items_router)
api_router.include_router(split_router)
api_router.include_router(outfit_scans_router)
api_router.include_router(wardrobe_router)
api_router.include_router(outfit_scans_router)
api_router.include_router(images_router)
api_router.include_router(preferences_router)
api_router.include_router(families_router)
api_router.include_router(weather_router)
api_router.include_router(outfits_router)
api_router.include_router(pairings_router)
api_router.include_router(notifications_router, prefix="/notifications", tags=["notifications"])
api_router.include_router(analytics_router)
api_router.include_router(learning_router)
api_router.include_router(ai_usage_router)
api_router.include_router(visual_similarity_router)
api_router.include_router(purchase_compatibility_router)
api_router.include_router(cloudinary_assets_router)
api_router.include_router(beta_public_router)
api_router.include_router(beta_admin_router)
