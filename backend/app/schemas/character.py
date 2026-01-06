"""Character schemas for API request/response validation."""
from datetime import datetime
from typing import Literal, Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class CharacterBase(BaseModel):
    """Base character schema with common fields."""

    name: str = Field(
        ...,
        min_length=2,
        max_length=50,
        description="Character name",
        examples=["Thorin Oakenshield", "Elara Moonwhisper"]
    )
    race: str = Field(
        ...,
        min_length=2,
        max_length=30,
        description="Character race",
        examples=["Human", "Elf", "Dwarf", "Halfling"]
    )
    class_: str = Field(
        ...,
        alias="class",
        min_length=2,
        max_length=30,
        description="Character class",
        examples=["Fighter", "Wizard", "Rogue", "Cleric"]
    )
    level: int = Field(
        default=1,
        ge=1,
        le=20,
        description="Character level"
    )

    @field_validator('name', 'race', 'class_')
    @classmethod
    def text_must_be_valid(cls, v: str) -> str:
        """Validate and sanitize text fields."""
        v = v.strip()
        if not any(c.isalnum() for c in v):
            raise ValueError('Field must contain at least one alphanumeric character')
        return v

    model_config = {
        "populate_by_name": True
    }


class CharacterCreate(CharacterBase):
    """Schema for creating a new character with full stats."""

    strength: int = Field(ge=1, le=20, description="Strength ability score")
    dexterity: int = Field(ge=1, le=20, description="Dexterity ability score")
    constitution: int = Field(ge=1, le=20, description="Constitution ability score")
    intelligence: int = Field(ge=1, le=20, description="Intelligence ability score")
    wisdom: int = Field(ge=1, le=20, description="Wisdom ability score")
    charisma: int = Field(ge=1, le=20, description="Charisma ability score")
    max_hp: int = Field(ge=1, le=500, description="Maximum hit points")
    armor_class: int = Field(ge=1, le=30, description="Armor class")
    background: Optional[str] = Field(
        None,
        max_length=500,
        description="Character background story"
    )
    alignment: Optional[str] = Field(
        None,
        max_length=30,
        description="Character alignment",
        examples=["Lawful Good", "Chaotic Neutral"]
    )

    model_config = {
        "populate_by_name": True,
        "json_schema_extra": {
            "examples": [
                {
                    "name": "Thorin Oakenshield",
                    "race": "Dwarf",
                    "class": "Fighter",
                    "level": 1,
                    "strength": 16,
                    "dexterity": 12,
                    "constitution": 15,
                    "intelligence": 10,
                    "wisdom": 11,
                    "charisma": 9,
                    "max_hp": 13,
                    "armor_class": 16,
                    "background": "A seasoned warrior seeking to reclaim his homeland",
                    "alignment": "Lawful Good"
                }
            ]
        }
    }


class QuickStartCreate(BaseModel):
    """Schema for quick character creation with preset archetypes."""

    archetype: Literal["fighter", "wizard", "rogue", "cleric"] = Field(
        ...,
        description="Character archetype preset"
    )
    name: str = Field(
        ...,
        min_length=2,
        max_length=50,
        description="Character name"
    )
    gender: str = Field(
        default="neutral",
        description="Character gender for pronoun selection",
        examples=["male", "female", "non-binary", "neutral"]
    )

    @field_validator('name')
    @classmethod
    def name_must_be_valid(cls, v: str) -> str:
        """Validate and sanitize character name."""
        v = v.strip()
        if len(v) < 2:
            raise ValueError('Name must be at least 2 characters after trimming')
        if not any(c.isalnum() for c in v):
            raise ValueError('Name must contain at least one alphanumeric character')
        return v

    @field_validator('gender')
    @classmethod
    def gender_must_be_valid(cls, v: str) -> str:
        """Validate and normalize gender."""
        v = v.strip().lower()
        if not v:
            raise ValueError('Gender is required')
        return v

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "archetype": "fighter",
                    "name": "Bjorn Ironsides",
                    "gender": "male"
                },
                {
                    "archetype": "wizard",
                    "name": "Elara Moonwhisper",
                    "gender": "female"
                }
            ]
        }
    }


class CharacterResponse(BaseModel):
    """Schema for full character response with all stats."""

    id: UUID = Field(..., description="Unique character identifier")
    player_id: UUID = Field(..., description="Owner player identifier")
    name: str = Field(..., description="Character name")
    race: str = Field(..., description="Character race")
    class_: str = Field(..., alias="class", description="Character class")
    level: int = Field(..., description="Character level")

    # Ability scores
    strength: int = Field(..., description="Strength ability score")
    dexterity: int = Field(..., description="Dexterity ability score")
    constitution: int = Field(..., description="Constitution ability score")
    intelligence: int = Field(..., description="Intelligence ability score")
    wisdom: int = Field(..., description="Wisdom ability score")
    charisma: int = Field(..., description="Charisma ability score")

    # Combat stats
    current_hp: int = Field(..., description="Current hit points")
    max_hp: int = Field(..., description="Maximum hit points")
    armor_class: int = Field(..., description="Armor class")

    # Optional fields
    background: Optional[str] = Field(None, description="Character background")
    alignment: Optional[str] = Field(None, description="Character alignment")
    experience: int = Field(default=0, description="Experience points")

    # Metadata
    is_alive: bool = Field(default=True, description="Character alive status")
    created_at: datetime = Field(..., description="Creation timestamp")
    updated_at: datetime = Field(..., description="Last update timestamp")

    model_config = {
        "from_attributes": True,
        "populate_by_name": True,
        "json_schema_extra": {
            "examples": [
                {
                    "id": "660e8400-e29b-41d4-a716-446655440000",
                    "player_id": "550e8400-e29b-41d4-a716-446655440000",
                    "name": "Thorin Oakenshield",
                    "race": "Dwarf",
                    "class": "Fighter",
                    "level": 1,
                    "strength": 16,
                    "dexterity": 12,
                    "constitution": 15,
                    "intelligence": 10,
                    "wisdom": 11,
                    "charisma": 9,
                    "current_hp": 13,
                    "max_hp": 13,
                    "armor_class": 16,
                    "background": "A seasoned warrior",
                    "alignment": "Lawful Good",
                    "experience": 0,
                    "is_alive": True,
                    "created_at": "2024-01-15T10:30:00Z",
                    "updated_at": "2024-01-15T10:30:00Z"
                }
            ]
        }
    }


class CharacterUpdate(BaseModel):
    """Schema for updating character data."""

    name: Optional[str] = Field(
        None,
        min_length=2,
        max_length=50,
        description="Updated character name"
    )
    level: Optional[int] = Field(None, ge=1, le=20, description="Updated level")
    current_hp: Optional[int] = Field(None, ge=0, description="Updated current HP")
    max_hp: Optional[int] = Field(None, ge=1, le=500, description="Updated max HP")
    armor_class: Optional[int] = Field(None, ge=1, le=30, description="Updated AC")
    experience: Optional[int] = Field(None, ge=0, description="Updated XP")
    background: Optional[str] = Field(None, max_length=500, description="Updated background")
    alignment: Optional[str] = Field(None, max_length=30, description="Updated alignment")
    is_alive: Optional[bool] = Field(None, description="Updated alive status")

    @field_validator('name')
    @classmethod
    def name_must_be_valid(cls, v: Optional[str]) -> Optional[str]:
        """Validate and sanitize character name if provided."""
        if v is None:
            return v
        v = v.strip()
        if len(v) < 2:
            raise ValueError('Name must be at least 2 characters after trimming')
        if not any(c.isalnum() for c in v):
            raise ValueError('Name must contain at least one alphanumeric character')
        return v

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "current_hp": 8,
                    "experience": 150
                }
            ]
        }
    }


class CharacterSummary(BaseModel):
    """Schema for minimal character info in lists."""

    id: UUID = Field(..., description="Character identifier")
    name: str = Field(..., description="Character name")
    race: str = Field(..., description="Character race")
    class_: str = Field(..., alias="class", description="Character class")
    level: int = Field(..., description="Character level")
    current_hp: int = Field(..., description="Current hit points")
    max_hp: int = Field(..., description="Maximum hit points")
    is_alive: bool = Field(..., description="Character alive status")

    model_config = {
        "from_attributes": True,
        "populate_by_name": True,
        "json_schema_extra": {
            "examples": [
                {
                    "id": "660e8400-e29b-41d4-a716-446655440000",
                    "name": "Thorin Oakenshield",
                    "race": "Dwarf",
                    "class": "Fighter",
                    "level": 1,
                    "current_hp": 13,
                    "max_hp": 13,
                    "is_alive": True
                }
            ]
        }
    }
