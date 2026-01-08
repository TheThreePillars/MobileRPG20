"""Campaign schemas for API request/response validation."""
from datetime import datetime
from typing import List, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class CampaignSettings(BaseModel):
    """Schema for campaign settings and preferences."""

    narration_length: Literal["short", "medium", "long"] = Field(
        default="medium",
        description="AI narration verbosity"
    )
    difficulty: Literal["easy", "normal", "hard", "deadly"] = Field(
        default="normal",
        description="Combat and challenge difficulty"
    )
    allow_pvp: bool = Field(
        default=False,
        description="Allow player vs player combat"
    )
    resurrection_allowed: bool = Field(
        default=True,
        description="Allow character resurrection"
    )
    voice_enabled: bool = Field(
        default=True,
        description="Enable voice narration"
    )
    auto_roll_saves: bool = Field(
        default=False,
        description="Automatically roll saving throws"
    )

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "narration_length": "medium",
                    "difficulty": "normal",
                    "allow_pvp": False,
                    "resurrection_allowed": True,
                    "voice_enabled": True,
                    "auto_roll_saves": False
                }
            ]
        }
    }


class CampaignCreate(BaseModel):
    """Schema for creating a new campaign."""

    name: str = Field(
        ...,
        min_length=3,
        max_length=100,
        description="Campaign name",
        examples=["The Lost Mines of Phandelver", "Dragon's Lair"]
    )
    description: Optional[str] = Field(
        None,
        max_length=2000,
        description="Campaign description and setting"
    )
    starting_level: int = Field(
        default=1,
        ge=1,
        le=20,
        description="Starting character level"
    )
    difficulty: Literal["easy", "normal", "hard", "deadly"] = Field(
        default="normal",
        description="Campaign difficulty"
    )
    max_players: int = Field(
        default=6,
        ge=1,
        le=10,
        description="Maximum number of players"
    )
    narration_length: Literal["short", "medium", "long"] = Field(
        default="medium",
        description="AI narration verbosity"
    )

    @field_validator('name')
    @classmethod
    def name_must_be_valid(cls, v: str) -> str:
        """Validate and sanitize campaign name."""
        v = v.strip()
        if len(v) < 3:
            raise ValueError('Name must be at least 3 characters after trimming')
        if not any(c.isalnum() for c in v):
            raise ValueError('Name must contain at least one alphanumeric character')
        return v

    @field_validator('description')
    @classmethod
    def description_must_be_valid(cls, v: Optional[str]) -> Optional[str]:
        """Validate and sanitize description if provided."""
        if v is None:
            return v
        v = v.strip()
        if not v:
            return None
        return v

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "name": "The Lost Mines of Phandelver",
                    "description": "A classic adventure for new heroes",
                    "starting_level": 1,
                    "difficulty": "normal",
                    "max_players": 6,
                    "narration_length": "medium"
                }
            ]
        }
    }


class CampaignResponse(BaseModel):
    """Schema for campaign response with full details."""

    id: UUID = Field(..., description="Campaign identifier")
    code: str = Field(..., description="4-letter join code")
    dm_id: UUID = Field(..., description="Dungeon Master player ID")
    name: str = Field(..., description="Campaign name")
    description: Optional[str] = Field(None, description="Campaign description")
    status: Literal["setup", "active", "paused", "completed"] = Field(
        ...,
        description="Campaign status"
    )
    starting_level: int = Field(..., description="Starting character level")
    max_players: int = Field(..., description="Maximum players allowed")
    player_count: int = Field(..., description="Current number of players")
    settings: CampaignSettings = Field(..., description="Campaign settings")
    created_at: datetime = Field(..., description="Creation timestamp")
    started_at: Optional[datetime] = Field(None, description="Start timestamp")
    last_activity: datetime = Field(..., description="Last activity timestamp")

    model_config = {
        "from_attributes": True,
        "json_schema_extra": {
            "examples": [
                {
                    "id": "770e8400-e29b-41d4-a716-446655440000",
                    "code": "ABCD",
                    "dm_id": "550e8400-e29b-41d4-a716-446655440000",
                    "name": "The Lost Mines",
                    "description": "A classic adventure",
                    "status": "active",
                    "starting_level": 1,
                    "max_players": 6,
                    "player_count": 3,
                    "settings": {
                        "narration_length": "medium",
                        "difficulty": "normal",
                        "allow_pvp": False,
                        "resurrection_allowed": True,
                        "voice_enabled": True,
                        "auto_roll_saves": False
                    },
                    "created_at": "2024-01-15T10:00:00Z",
                    "started_at": "2024-01-15T11:00:00Z",
                    "last_activity": "2024-01-15T14:30:00Z"
                }
            ]
        }
    }


class CampaignJoinRequest(BaseModel):
    """Schema for joining a campaign with 1-2 characters."""

    character_ids: List[UUID] = Field(
        ...,
        min_length=1,
        max_length=2,
        description="Character(s) to join with (1-2 characters)"
    )

    @field_validator('character_ids')
    @classmethod
    def validate_character_ids(cls, v: List[UUID]) -> List[UUID]:
        """Ensure no duplicate character IDs."""
        if len(v) != len(set(v)):
            raise ValueError('Duplicate character IDs not allowed')
        return v

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "character_ids": ["660e8400-e29b-41d4-a716-446655440000"]
                },
                {
                    "character_ids": [
                        "660e8400-e29b-41d4-a716-446655440000",
                        "770e8400-e29b-41d4-a716-446655440001"
                    ]
                }
            ]
        }
    }


class CampaignUpdate(BaseModel):
    """Schema for updating campaign settings."""

    name: Optional[str] = Field(
        None,
        min_length=3,
        max_length=100,
        description="Updated campaign name"
    )
    description: Optional[str] = Field(
        None,
        max_length=2000,
        description="Updated description"
    )
    status: Optional[Literal["setup", "active", "paused", "completed"]] = Field(
        None,
        description="Updated status"
    )
    max_players: Optional[int] = Field(
        None,
        ge=1,
        le=10,
        description="Updated max players"
    )
    settings: Optional[CampaignSettings] = Field(
        None,
        description="Updated settings"
    )

    @field_validator('name')
    @classmethod
    def name_must_be_valid(cls, v: Optional[str]) -> Optional[str]:
        """Validate and sanitize campaign name if provided."""
        if v is None:
            return v
        v = v.strip()
        if len(v) < 3:
            raise ValueError('Name must be at least 3 characters after trimming')
        if not any(c.isalnum() for c in v):
            raise ValueError('Name must contain at least one alphanumeric character')
        return v

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "status": "paused",
                    "settings": {
                        "narration_length": "short",
                        "difficulty": "hard"
                    }
                }
            ]
        }
    }


class CampaignSummary(BaseModel):
    """Schema for minimal campaign info in lists."""

    id: UUID = Field(..., description="Campaign identifier")
    code: str = Field(..., description="4-letter join code")
    name: str = Field(..., description="Campaign name")
    status: Literal["setup", "active", "paused", "completed"] = Field(
        ...,
        description="Campaign status"
    )
    player_count: int = Field(..., description="Current players")
    max_players: int = Field(..., description="Maximum players")
    last_activity: datetime = Field(..., description="Last activity")

    model_config = {
        "from_attributes": True,
        "json_schema_extra": {
            "examples": [
                {
                    "id": "770e8400-e29b-41d4-a716-446655440000",
                    "code": "ABCD",
                    "name": "The Lost Mines",
                    "status": "active",
                    "player_count": 3,
                    "max_players": 6,
                    "last_activity": "2024-01-15T14:30:00Z"
                }
            ]
        }
    }


class ParticipantCharacter(BaseModel):
    """Character info for participant display."""
    id: UUID
    name: str
    class_: str = Field(..., alias="class")
    level: int
    race: str
    hp_current: Optional[int] = None
    hp_max: Optional[int] = None

    model_config = {"from_attributes": True, "populate_by_name": True}


class CampaignParticipantInfo(BaseModel):
    """Participant with their characters."""
    player_id: UUID
    is_creator: bool
    joined_at: datetime
    characters: List[ParticipantCharacter]


class CampaignParticipantsResponse(BaseModel):
    """Response for campaign participants list."""
    campaign_id: UUID
    campaign_name: str
    player_count: int
    character_count: int
    participants: List[CampaignParticipantInfo]


class MyParticipationResponse(BaseModel):
    """Response for current player's participation in a campaign."""
    campaign_id: UUID
    player_id: UUID
    is_creator: bool
    character_ids: List[UUID]
    characters: List[ParticipantCharacter]
