"""
WebSocket module for real-time game communication.

This module provides WebSocket connectivity for real-time gameplay:
- Connection management per campaign
- Player action handling
- Turn management
- Dice rolling
- Chat messaging
"""

from app.websocket.router import router as ws_router
from app.websocket.connection_manager import connection_manager
from app.websocket.game_handler import game_handler

__all__ = [
    "ws_router",
    "connection_manager",
    "game_handler",
]
