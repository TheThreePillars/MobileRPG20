"""
Authentication routes.
"""
from uuid import UUID
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import Player
from app.core.security import create_access_token, get_current_player_id
from app.schemas.auth import (
    RegisterRequest,
    RegisterResponse,
    LoginRequest,
    TokenResponse,
)
from app.schemas.player import PlayerResponse

router = APIRouter()


@router.post("/register", response_model=RegisterResponse, status_code=status.HTTP_201_CREATED)
async def register(
    request: RegisterRequest,
    db: Session = Depends(get_db)
):
    """
    Register a new player.

    Creates a new player account with the provided name and returns
    a JWT token for authentication.

    Args:
        request: Registration request with player name (2-30 chars)
        db: Database session

    Returns:
        RegisterResponse with player info and JWT token

    Raises:
        HTTPException: 400 if validation fails
    """
    try:
        # Create new player
        new_player = Player(
            name=request.name,
            settings={},
            voice_preferences={}
        )

        db.add(new_player)
        db.commit()
        db.refresh(new_player)

        # Generate JWT token
        access_token = create_access_token(
            data={"sub": str(new_player.id)}
        )

        # Convert to response model
        player_response = PlayerResponse.model_validate(new_player)

        return RegisterResponse(
            player=player_response,
            token=access_token
        )

    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to register player: {str(e)}"
        )


@router.post("/login", response_model=RegisterResponse)
async def login(
    request: LoginRequest,
    db: Session = Depends(get_db)
):
    """
    Login and get JWT token.

    For MVP, accepts player_id (no password required yet).
    Validates player exists, updates last_active timestamp,
    and returns a new JWT token.

    Args:
        request: Login request with player_id
        db: Database session

    Returns:
        RegisterResponse with player info and new JWT token

    Raises:
        HTTPException: 404 if player not found
    """
    try:
        # Parse UUID
        player_uuid = UUID(request.player_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid player ID format"
        )

    # Find player
    player = db.query(Player).filter(Player.id == player_uuid).first()

    if not player:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Player not found"
        )

    # Update last_active timestamp
    player.last_active = datetime.utcnow()
    db.commit()
    db.refresh(player)

    # Generate new JWT token
    access_token = create_access_token(
        data={"sub": str(player.id)}
    )

    # Convert to response model
    player_response = PlayerResponse.model_validate(player)

    return RegisterResponse(
        player=player_response,
        token=access_token
    )


@router.get("/me", response_model=PlayerResponse)
async def get_current_player(
    player_id: str = Depends(get_current_player_id),
    db: Session = Depends(get_db)
):
    """
    Get current authenticated player information.

    Protected route that requires a valid JWT token.
    Returns the current player's information.

    Args:
        player_id: Player ID extracted from JWT token
        db: Database session

    Returns:
        PlayerResponse with current player data

    Raises:
        HTTPException: 404 if player not found
    """
    try:
        player_uuid = UUID(player_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid player ID in token"
        )

    # Find player
    player = db.query(Player).filter(Player.id == player_uuid).first()

    if not player:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Player not found"
        )

    # Update last_active timestamp
    player.last_active = datetime.utcnow()
    db.commit()
    db.refresh(player)

    return PlayerResponse.model_validate(player)
