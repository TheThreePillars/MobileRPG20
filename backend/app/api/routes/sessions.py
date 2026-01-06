"""
Game session routes.
"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.core.security import get_current_player_id

router = APIRouter()


@router.get("/{session_id}")
async def get_session(
    session_id: str,
    player_id: str = Depends(get_current_player_id),
    db: Session = Depends(get_db)
):
    """Get session details."""
    # TODO: Implement
    return {"session_id": session_id}


@router.get("/{session_id}/events")
async def get_session_events(
    session_id: str,
    player_id: str = Depends(get_current_player_id),
    db: Session = Depends(get_db)
):
    """Get all events in a session."""
    # TODO: Implement
    return {"events": []}


@router.get("/{session_id}/transcript")
async def get_session_transcript(
    session_id: str,
    player_id: str = Depends(get_current_player_id),
    db: Session = Depends(get_db)
):
    """Get session transcript for export."""
    # TODO: Implement
    return {"transcript": ""}
