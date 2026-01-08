"""
WebSocket Router

Handles WebSocket endpoint for real-time game communication.
"""
import logging
from uuid import UUID
from typing import Optional

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import Campaign, CampaignParticipant, Player
from app.core.security import decode_access_token
from app.websocket.connection_manager import connection_manager
from app.websocket.game_handler import game_handler

logger = logging.getLogger(__name__)

router = APIRouter()


async def get_player_from_token(token: str) -> Optional[str]:
    """
    Extract player ID from JWT token.

    Args:
        token: JWT access token

    Returns:
        Player ID as string, or None if invalid
    """
    if not token:
        return None

    payload = decode_access_token(token)
    if not payload:
        return None

    player_id = payload.get("sub")
    return player_id


async def verify_campaign_access(
    campaign_id: UUID,
    player_id: UUID,
    db: Session
) -> bool:
    """
    Verify that a player has access to a campaign.

    Args:
        campaign_id: Campaign identifier
        player_id: Player identifier
        db: Database session

    Returns:
        True if player is in the campaign, False otherwise
    """
    # Check if campaign exists
    campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
    if not campaign:
        return False

    # Check if player is a participant
    participant = db.query(CampaignParticipant).filter(
        CampaignParticipant.campaign_id == campaign_id,
        CampaignParticipant.player_id == player_id
    ).first()

    return participant is not None


@router.websocket("/ws/game/{campaign_id}")
async def websocket_game_endpoint(
    websocket: WebSocket,
    campaign_id: UUID,
    token: str = Query(..., description="JWT access token"),
    db: Session = Depends(get_db)
):
    """
    WebSocket endpoint for real-time game communication.

    Query Parameters:
        token: JWT access token for authentication

    Path Parameters:
        campaign_id: UUID of the campaign to join

    Message Format (Incoming):
        {
            "type": "player_action" | "dice_roll" | "end_turn" | "ready_check" | "chat_message",
            "data": { ... }
        }

    Message Format (Outgoing):
        {
            "type": "dm_narration" | "turn_update" | "dice_result" | "player_joined" | "player_left" | "error",
            "data": { ... },
            "timestamp": "ISO-8601 timestamp"
        }

    Connection Flow:
        1. Authenticate via JWT token
        2. Verify player is in campaign
        3. Accept WebSocket connection
        4. Handle incoming messages
        5. Clean up on disconnect
    """
    player_id_str = None
    player_id = None

    try:
        # Authenticate player from token
        player_id_str = await get_player_from_token(token)
        if not player_id_str:
            logger.warning(f"WebSocket connection rejected: Invalid token")
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Invalid authentication token")
            return

        try:
            player_id = UUID(player_id_str)
        except ValueError:
            logger.warning(f"WebSocket connection rejected: Invalid player ID format")
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Invalid player ID")
            return

        # Verify campaign access
        has_access = await verify_campaign_access(campaign_id, player_id, db)
        if not has_access:
            logger.warning(
                f"WebSocket connection rejected: Player {player_id} not in campaign {campaign_id}"
            )
            await websocket.close(
                code=status.WS_1008_POLICY_VIOLATION,
                reason="Not a member of this campaign"
            )
            return

        # Accept connection and register with manager
        await connection_manager.connect(websocket, campaign_id, player_id)

        # Notify other players that this player joined
        await game_handler.handle_player_joined(campaign_id, player_id, db)

        logger.info(f"WebSocket connected: player {player_id} to campaign {campaign_id}")

        # Main message loop
        while True:
            try:
                # Receive message from client
                message = await websocket.receive_json()

                # Validate message structure
                if not isinstance(message, dict) or "type" not in message:
                    logger.warning(f"Invalid message format from player {player_id}: {message}")
                    await connection_manager.send_to_player(
                        campaign_id,
                        player_id,
                        {
                            "type": "error",
                            "data": {"message": "Invalid message format. Expected {'type': ..., 'data': ...}"},
                            "timestamp": ""
                        }
                    )
                    continue

                # Handle the message
                await game_handler.handle_message(
                    campaign_id,
                    player_id,
                    message,
                    db
                )

            except WebSocketDisconnect:
                logger.info(f"WebSocket disconnected: player {player_id} from campaign {campaign_id}")
                break

            except Exception as e:
                logger.error(
                    f"Error processing message from player {player_id}: {e}",
                    exc_info=True
                )
                # Try to send error to client
                try:
                    await connection_manager.send_to_player(
                        campaign_id,
                        player_id,
                        {
                            "type": "error",
                            "data": {"message": "Failed to process message"},
                            "timestamp": ""
                        }
                    )
                except:
                    # If we can't send error, connection is likely broken
                    break

    except Exception as e:
        logger.error(f"WebSocket connection error: {e}", exc_info=True)

    finally:
        # Clean up connection
        if player_id:
            connection_info = await connection_manager.disconnect(websocket)

            if connection_info:
                # Notify other players that this player left
                try:
                    await game_handler.handle_player_left(campaign_id, player_id, db)
                except Exception as cleanup_error:
                    logger.error(f"Error during player left cleanup: {cleanup_error}", exc_info=True)

            logger.info(f"WebSocket cleanup complete for player {player_id}")


@router.get("/ws/status/{campaign_id}")
async def get_websocket_status(
    campaign_id: UUID,
    db: Session = Depends(get_db)
):
    """
    Get WebSocket connection status for a campaign.

    Useful for debugging and monitoring.

    Returns:
        {
            "campaign_id": "...",
            "active_players": 3,
            "total_connections": 4,
            "players": [...]
        }
    """
    # Verify campaign exists
    campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
    if not campaign:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Campaign not found"
        )

    # Get active players
    active_players = connection_manager.get_active_players(campaign_id)
    total_connections = connection_manager.get_connection_count(campaign_id)

    # Get player/character names
    player_info = []
    for player_id in active_players:
        participant = db.query(CampaignParticipant).filter(
            CampaignParticipant.campaign_id == campaign_id,
            CampaignParticipant.player_id == player_id
        ).first()

        if participant:
            character_name = "Unknown"
            if participant.character_id:
                from app.db.models import Character
                character = db.query(Character).filter(
                    Character.id == participant.character_id
                ).first()
                if character:
                    character_name = character.name

            player_info.append({
                "player_id": str(player_id),
                "character_name": character_name,
                "is_creator": participant.is_creator
            })

    return {
        "campaign_id": str(campaign_id),
        "campaign_code": campaign.code,
        "campaign_name": campaign.name,
        "active_player_count": len(active_players),
        "total_connections": total_connections,
        "players": player_info
    }
