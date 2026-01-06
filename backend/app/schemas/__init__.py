"""Pydantic schemas for API request/response validation.

This module exports all schema classes for use throughout the application.
"""

# Player schemas
from .player import (
    PlayerCreate,
    PlayerResponse,
    PlayerUpdate,
)

# Auth schemas
from .auth import (
    RegisterRequest,
    RegisterResponse,
    LoginRequest,
    TokenResponse,
)

# Character schemas
from .character import (
    CharacterBase,
    CharacterCreate,
    QuickStartCreate,
    CharacterResponse,
    CharacterUpdate,
    CharacterSummary,
)

# Campaign schemas
from .campaign import (
    CampaignSettings,
    CampaignCreate,
    CampaignResponse,
    CampaignJoinRequest,
    CampaignUpdate,
    CampaignSummary,
)

# Game schemas
from .game import (
    PlayerAction,
    DiceRollRequest,
    DiceRollResponse,
    NarrationResponse,
    GameStateResponse,
    TurnSubmission,
    TurnResult,
    WebSocketMessage,
)

__all__ = [
    # Player
    "PlayerCreate",
    "PlayerResponse",
    "PlayerUpdate",
    # Auth
    "RegisterRequest",
    "RegisterResponse",
    "LoginRequest",
    "TokenResponse",
    # Character
    "CharacterBase",
    "CharacterCreate",
    "QuickStartCreate",
    "CharacterResponse",
    "CharacterUpdate",
    "CharacterSummary",
    # Campaign
    "CampaignSettings",
    "CampaignCreate",
    "CampaignResponse",
    "CampaignJoinRequest",
    "CampaignUpdate",
    "CampaignSummary",
    # Game
    "PlayerAction",
    "DiceRollRequest",
    "DiceRollResponse",
    "NarrationResponse",
    "GameStateResponse",
    "TurnSubmission",
    "TurnResult",
    "WebSocketMessage",
]
