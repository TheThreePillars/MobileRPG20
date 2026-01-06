"""Player schemas for API request/response validation."""
from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class PlayerCreate(BaseModel):
    """Schema for creating a new player."""

    name: str = Field(
        ...,
        min_length=2,
        max_length=30,
        description="Player display name",
        examples=["Aragorn", "Gandalf"]
    )

    @field_validator('name')
    @classmethod
    def name_must_be_valid(cls, v: str) -> str:
        """Validate and sanitize player name."""
        v = v.strip()
        if len(v) < 2:
            raise ValueError('Name must be at least 2 characters after trimming')
        if len(v) > 30:
            raise ValueError('Name must be at most 30 characters')
        if not any(c.isalnum() for c in v):
            raise ValueError('Name must contain at least one alphanumeric character')
        return v

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "name": "Aragorn"
                }
            ]
        }
    }


class PlayerResponse(BaseModel):
    """Schema for player response data."""

    id: UUID = Field(..., description="Unique player identifier")
    name: str = Field(..., description="Player display name")
    created_at: datetime = Field(..., description="Account creation timestamp")
    last_active: datetime = Field(..., description="Last activity timestamp")

    model_config = {
        "from_attributes": True,
        "json_schema_extra": {
            "examples": [
                {
                    "id": "550e8400-e29b-41d4-a716-446655440000",
                    "name": "Aragorn",
                    "created_at": "2024-01-15T10:30:00Z",
                    "last_active": "2024-01-15T14:45:00Z"
                }
            ]
        }
    }


class PlayerUpdate(BaseModel):
    """Schema for updating player data."""

    name: Optional[str] = Field(
        None,
        min_length=2,
        max_length=30,
        description="Updated player name"
    )
    settings: Optional[dict] = Field(
        None,
        description="Player preferences and settings"
    )

    @field_validator('name')
    @classmethod
    def name_must_be_valid(cls, v: Optional[str]) -> Optional[str]:
        """Validate and sanitize player name if provided."""
        if v is None:
            return v
        v = v.strip()
        if len(v) < 2:
            raise ValueError('Name must be at least 2 characters after trimming')
        if len(v) > 30:
            raise ValueError('Name must be at most 30 characters')
        if not any(c.isalnum() for c in v):
            raise ValueError('Name must contain at least one alphanumeric character')
        return v

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "name": "Strider",
                    "settings": {
                        "theme": "dark",
                        "notifications_enabled": True
                    }
                }
            ]
        }
    }
