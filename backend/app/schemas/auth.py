"""Authentication schemas for API request/response validation."""
from pydantic import BaseModel, Field, field_validator

from .player import PlayerResponse


class RegisterRequest(BaseModel):
    """Schema for player registration request."""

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


class RegisterResponse(BaseModel):
    """Schema for registration response with player data and token."""

    player: PlayerResponse = Field(..., description="Created player data")
    token: str = Field(..., description="JWT authentication token")

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "player": {
                        "id": "550e8400-e29b-41d4-a716-446655440000",
                        "name": "Aragorn",
                        "created_at": "2024-01-15T10:30:00Z",
                        "last_active": "2024-01-15T10:30:00Z"
                    },
                    "token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
                }
            ]
        }
    }


class LoginRequest(BaseModel):
    """Schema for simple player login request (MVP)."""

    player_id: str = Field(
        ...,
        description="Player UUID as string",
        examples=["550e8400-e29b-41d4-a716-446655440000"]
    )

    @field_validator('player_id')
    @classmethod
    def player_id_must_be_uuid(cls, v: str) -> str:
        """Validate player ID format."""
        v = v.strip()
        # Basic UUID format validation
        if len(v) != 36:
            raise ValueError('Invalid player ID format')
        if v.count('-') != 4:
            raise ValueError('Invalid player ID format')
        return v

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "player_id": "550e8400-e29b-41d4-a716-446655440000"
                }
            ]
        }
    }


class TokenResponse(BaseModel):
    """Schema for token response."""

    access_token: str = Field(..., description="JWT access token")
    token_type: str = Field(default="bearer", description="Token type")

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
                    "token_type": "bearer"
                }
            ]
        }
    }
