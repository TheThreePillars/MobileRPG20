"""
API route modules.

This module exports all API routers for the application.
"""
from app.api.routes.auth import router as auth_router
from app.api.routes.characters import router as characters_router
from app.api.routes.campaigns import router as campaigns_router
from app.api.routes.sessions import router as sessions_router
from app.api.routes.voice import router as voice_router
from app.api.routes.reference import router as reference_router
from app.api.routes.budget import router as budget_router

__all__ = [
    "auth_router",
    "characters_router",
    "campaigns_router",
    "sessions_router",
    "voice_router",
    "reference_router",
    "budget_router",
]
