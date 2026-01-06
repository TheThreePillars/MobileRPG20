"""Game session schemas for API request/response validation."""
from datetime import datetime
from typing import Literal, Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class PlayerAction(BaseModel):
    """Schema for player action submission."""

    action_text: str = Field(
        ...,
        min_length=1,
        max_length=500,
        description="Player's intended action in natural language",
        examples=[
            "I attack the goblin with my sword",
            "I search the room for traps",
            "I try to persuade the guard to let us pass"
        ]
    )

    @field_validator('action_text')
    @classmethod
    def action_must_be_valid(cls, v: str) -> str:
        """Validate and sanitize action text."""
        v = v.strip()
        if len(v) < 1:
            raise ValueError('Action cannot be empty')
        if len(v) > 500:
            raise ValueError('Action is too long (max 500 characters)')
        return v

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "action_text": "I attack the goblin with my longsword"
                }
            ]
        }
    }


class DiceRollRequest(BaseModel):
    """Schema for requesting a dice roll."""

    dice: str = Field(
        ...,
        description="Dice notation (e.g., '1d20', '2d6', '3d8+5')",
        examples=["1d20", "2d6", "3d8+5", "1d20+3"]
    )
    modifier: int = Field(
        default=0,
        ge=-20,
        le=20,
        description="Additional modifier to add to the roll"
    )
    roll_type: str = Field(
        default="generic",
        description="Type of roll (attack, damage, ability, saving_throw, skill)",
        examples=["attack", "damage", "ability", "saving_throw", "skill"]
    )

    @field_validator('dice')
    @classmethod
    def dice_must_be_valid(cls, v: str) -> str:
        """Validate dice notation format."""
        v = v.strip().lower()
        if not v:
            raise ValueError('Dice notation cannot be empty')

        # Basic validation of dice notation format (XdY or XdY+Z or XdY-Z)
        import re
        pattern = r'^\d+d\d+([+-]\d+)?$'
        if not re.match(pattern, v):
            raise ValueError('Invalid dice notation. Use format like "1d20" or "2d6+3"')

        return v

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "dice": "1d20",
                    "modifier": 5,
                    "roll_type": "attack"
                },
                {
                    "dice": "2d6+3",
                    "modifier": 0,
                    "roll_type": "damage"
                }
            ]
        }
    }


class DiceRollResponse(BaseModel):
    """Schema for dice roll result."""

    dice: str = Field(..., description="Original dice notation")
    raw_result: list[int] = Field(..., description="Individual die results")
    modifier: int = Field(..., description="Applied modifier")
    total: int = Field(..., description="Total result")
    roll_type: str = Field(..., description="Type of roll")
    success: Optional[bool] = Field(
        None,
        description="Whether the roll succeeded (if applicable)"
    )
    critical: Optional[bool] = Field(
        None,
        description="Whether the roll was a critical (natural 20 or 1)"
    )

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "dice": "1d20",
                    "raw_result": [15],
                    "modifier": 5,
                    "total": 20,
                    "roll_type": "attack",
                    "success": True,
                    "critical": False
                },
                {
                    "dice": "1d20",
                    "raw_result": [20],
                    "modifier": 3,
                    "total": 23,
                    "roll_type": "attack",
                    "success": True,
                    "critical": True
                }
            ]
        }
    }


class NarrationResponse(BaseModel):
    """Schema for AI DM narration response."""

    text: str = Field(
        ...,
        min_length=1,
        description="Narration text from the DM"
    )
    speaker: str = Field(
        default="DM",
        description="Speaker identifier (DM, NPC name, etc.)"
    )
    narration_type: Literal["description", "dialogue", "combat", "result"] = Field(
        default="description",
        description="Type of narration"
    )
    timestamp: datetime = Field(
        default_factory=datetime.utcnow,
        description="When this narration was created"
    )
    voice_url: Optional[str] = Field(
        None,
        description="URL to audio file if voice is enabled"
    )

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "text": "The goblin shrieks in pain as your blade finds its mark, dealing 8 damage. It staggers backward, clutching its wound.",
                    "speaker": "DM",
                    "narration_type": "combat",
                    "timestamp": "2024-01-15T14:30:00Z",
                    "voice_url": None
                }
            ]
        }
    }


class GameStateResponse(BaseModel):
    """Schema for current game state information."""

    campaign_id: UUID = Field(..., description="Campaign identifier")
    current_turn_player_id: Optional[UUID] = Field(
        None,
        description="Player whose turn it is"
    )
    turn_number: int = Field(default=0, description="Current turn number")
    in_combat: bool = Field(default=False, description="Whether party is in combat")
    active_players: int = Field(..., description="Number of active players")
    recent_narrations: list[NarrationResponse] = Field(
        default_factory=list,
        description="Recent DM narrations"
    )

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "campaign_id": "770e8400-e29b-41d4-a716-446655440000",
                    "current_turn_player_id": "550e8400-e29b-41d4-a716-446655440000",
                    "turn_number": 15,
                    "in_combat": True,
                    "active_players": 4,
                    "recent_narrations": []
                }
            ]
        }
    }


class TurnSubmission(BaseModel):
    """Schema for submitting a complete turn."""

    character_id: UUID = Field(..., description="Character taking the action")
    action: PlayerAction = Field(..., description="The action being taken")
    dice_rolls: Optional[list[DiceRollRequest]] = Field(
        None,
        description="Any dice rolls requested"
    )

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "character_id": "660e8400-e29b-41d4-a716-446655440000",
                    "action": {
                        "action_text": "I attack the goblin with my longsword"
                    },
                    "dice_rolls": [
                        {
                            "dice": "1d20",
                            "modifier": 5,
                            "roll_type": "attack"
                        }
                    ]
                }
            ]
        }
    }


class TurnResult(BaseModel):
    """Schema for turn resolution result."""

    character_id: UUID = Field(..., description="Character who acted")
    action_text: str = Field(..., description="Action taken")
    dice_results: Optional[list[DiceRollResponse]] = Field(
        None,
        description="Results of dice rolls"
    )
    narration: NarrationResponse = Field(..., description="DM's narration response")
    next_turn_player_id: Optional[UUID] = Field(
        None,
        description="Next player's turn"
    )
    timestamp: datetime = Field(
        default_factory=datetime.utcnow,
        description="When turn was resolved"
    )

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "character_id": "660e8400-e29b-41d4-a716-446655440000",
                    "action_text": "I attack the goblin with my longsword",
                    "dice_results": [
                        {
                            "dice": "1d20",
                            "raw_result": [15],
                            "modifier": 5,
                            "total": 20,
                            "roll_type": "attack",
                            "success": True,
                            "critical": False
                        }
                    ],
                    "narration": {
                        "text": "Your blade strikes true!",
                        "speaker": "DM",
                        "narration_type": "combat",
                        "timestamp": "2024-01-15T14:30:00Z",
                        "voice_url": None
                    },
                    "next_turn_player_id": "550e8400-e29b-41d4-a716-446655440001",
                    "timestamp": "2024-01-15T14:30:00Z"
                }
            ]
        }
    }


class WebSocketMessage(BaseModel):
    """Schema for WebSocket messages."""

    type: Literal[
        "player_joined",
        "player_left",
        "turn_start",
        "turn_end",
        "narration",
        "dice_roll",
        "character_update",
        "campaign_update",
        "error"
    ] = Field(..., description="Message type")
    data: dict = Field(..., description="Message payload")
    timestamp: datetime = Field(
        default_factory=datetime.utcnow,
        description="Message timestamp"
    )

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "type": "player_joined",
                    "data": {
                        "player_id": "550e8400-e29b-41d4-a716-446655440000",
                        "character_name": "Thorin"
                    },
                    "timestamp": "2024-01-15T14:30:00Z"
                }
            ]
        }
    }
