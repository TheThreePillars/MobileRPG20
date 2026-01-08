"""
Campaign management routes.
"""
import random
import logging
from datetime import datetime
from uuid import UUID
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status, Body
from sqlalchemy.orm import Session, selectinload
from sqlalchemy import func

from app.db.database import get_db
from app.core.security import get_current_player_id
from app.db.models import Campaign, CampaignParticipant, Character
from app.schemas.campaign import (
    CampaignCreate,
    CampaignResponse,
    CampaignSummary,
    CampaignJoinRequest,
    CampaignUpdate,
    CampaignSettings,
    CampaignParticipantsResponse,
    CampaignParticipantInfo,
    ParticipantCharacter,
    MyParticipationResponse,
)

logger = logging.getLogger(__name__)
router = APIRouter()


def generate_unique_campaign_code(db: Session, max_attempts: int = 10) -> str:
    """
    Generate a unique 4-letter campaign code.
    Uses only non-confusing uppercase letters (no O, I).
    """
    # Exclude confusing characters: O (zero), I (one)
    safe_letters = 'ABCDEFGHJKLMNPQRSTUVWXYZ'

    for _ in range(max_attempts):
        code = ''.join(random.choices(safe_letters, k=4))
        # Check if code already exists
        existing = db.query(Campaign).filter(Campaign.code == code).first()
        if not existing:
            return code

    # Fallback: If somehow we can't generate unique code after max_attempts
    raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="Unable to generate unique campaign code. Please try again."
    )


@router.get("", response_model=List[CampaignSummary])
async def get_campaigns(
    player_id: str = Depends(get_current_player_id),
    db: Session = Depends(get_db)
):
    """
    Get all campaigns for the current player (as creator or participant).
    Returns summary information for listing.
    """
    try:
        player_uuid = UUID(player_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid player ID format"
        )

    # Get all campaigns where player is a participant with player counts in single query
    # Uses subquery to count participants, avoiding N+1 problem
    participant_count_subq = db.query(
        CampaignParticipant.campaign_id,
        func.count(CampaignParticipant.id).label('player_count')
    ).group_by(CampaignParticipant.campaign_id).subquery()

    campaigns_with_counts = db.query(
        Campaign,
        func.coalesce(participant_count_subq.c.player_count, 0).label('player_count')
    ).join(
        CampaignParticipant,
        Campaign.id == CampaignParticipant.campaign_id
    ).outerjoin(
        participant_count_subq,
        Campaign.id == participant_count_subq.c.campaign_id
    ).filter(
        CampaignParticipant.player_id == player_uuid
    ).all()

    # Build response from single query results
    result = []
    for campaign, player_count in campaigns_with_counts:
        result.append(CampaignSummary(
            id=campaign.id,
            code=campaign.code,
            name=campaign.name,
            status=campaign.status,
            player_count=player_count,
            max_players=campaign.settings.get('max_players', 6) if campaign.settings else 6,
            last_activity=campaign.last_active
        ))

    return result


@router.post("", response_model=CampaignResponse, status_code=status.HTTP_201_CREATED)
async def create_campaign(
    campaign_data: CampaignCreate,
    player_id: str = Depends(get_current_player_id),
    db: Session = Depends(get_db)
):
    """
    Create a new campaign with a unique 4-letter code.
    Creator automatically joins as a participant.
    Player must have at least one character to create a campaign.
    """
    try:
        player_uuid = UUID(player_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid player ID format"
        )

    # Check if player has at least one character
    character_count = db.query(func.count(Character.id)).filter(
        Character.player_id == player_uuid
    ).scalar()

    if character_count == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You must create a character before creating a campaign"
        )

    # Generate unique campaign code
    code = generate_unique_campaign_code(db)

    # Build campaign settings from request
    settings = {
        "difficulty": campaign_data.difficulty,
        "narration_length": campaign_data.narration_length,
        "max_players": campaign_data.max_players,
        "allow_pvp": False,
        "resurrection_allowed": True,
        "voice_enabled": True,
        "auto_roll_saves": False,
    }

    # Create campaign
    new_campaign = Campaign(
        code=code,
        creator_id=player_uuid,
        name=campaign_data.name,
        description=campaign_data.description,
        settings=settings,
        status="setup",
        game_state={},
        created_at=datetime.utcnow(),
        last_active=datetime.utcnow()
    )

    db.add(new_campaign)
    db.flush()  # Flush to get the campaign ID

    # Automatically add creator as participant (without character for now)
    participant = CampaignParticipant(
        campaign_id=new_campaign.id,
        player_id=player_uuid,
        character_ids=[],  # Will be set when they join with a character
        is_creator=True,
        joined_at=datetime.utcnow()
    )

    db.add(participant)
    db.commit()
    db.refresh(new_campaign)

    logger.info(f"Campaign created: {new_campaign.code} by player {player_id}")

    # Check for party_founder achievement
    from app.services.game.achievements import AchievementService
    AchievementService.check_and_unlock(
        player_uuid, "party_founder", db, campaign_id=new_campaign.id
    )

    # Build response
    return CampaignResponse(
        id=new_campaign.id,
        code=new_campaign.code,
        dm_id=new_campaign.creator_id,
        name=new_campaign.name,
        description=new_campaign.description,
        status=new_campaign.status,
        starting_level=campaign_data.starting_level,
        max_players=campaign_data.max_players,
        player_count=1,  # Creator just joined
        settings=CampaignSettings(**settings),
        created_at=new_campaign.created_at,
        started_at=None,
        last_activity=new_campaign.last_active
    )


@router.get("/{code}", response_model=CampaignResponse)
async def get_campaign(
    code: str,
    db: Session = Depends(get_db)
):
    """
    Get campaign details by 4-letter code.
    Public endpoint - anyone can view campaign details before joining.
    """
    # Normalize code
    code = code.strip().upper()

    if len(code) != 4 or not code.isalpha():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Campaign code must be exactly 4 letters"
        )

    # Find campaign
    campaign = db.query(Campaign).filter(Campaign.code == code).first()

    if not campaign:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Campaign with code '{code}' not found"
        )

    # Get player count
    player_count = db.query(func.count(CampaignParticipant.id)).filter(
        CampaignParticipant.campaign_id == campaign.id
    ).scalar()

    # Extract settings
    settings_dict = campaign.settings or {}

    return CampaignResponse(
        id=campaign.id,
        code=campaign.code,
        dm_id=campaign.creator_id,
        name=campaign.name,
        description=campaign.description,
        status=campaign.status,
        starting_level=settings_dict.get('starting_level', 1),
        max_players=settings_dict.get('max_players', 6),
        player_count=player_count or 0,
        settings=CampaignSettings(**{
            'narration_length': settings_dict.get('narration_length', 'medium'),
            'difficulty': settings_dict.get('difficulty', 'normal'),
            'allow_pvp': settings_dict.get('allow_pvp', False),
            'resurrection_allowed': settings_dict.get('resurrection_allowed', True),
            'voice_enabled': settings_dict.get('voice_enabled', True),
            'auto_roll_saves': settings_dict.get('auto_roll_saves', False),
        }),
        created_at=campaign.created_at,
        started_at=None,
        last_activity=campaign.last_active
    )


@router.post("/{code}/join", response_model=dict, status_code=status.HTTP_200_OK)
async def join_campaign(
    code: str,
    join_request: CampaignJoinRequest,
    player_id: str = Depends(get_current_player_id),
    db: Session = Depends(get_db)
):
    """
    Join a campaign with 1-2 characters.
    Validates campaign exists, max players not exceeded, and player not already joined.
    """
    try:
        player_uuid = UUID(player_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid player ID format"
        )

    # Normalize code
    code = code.strip().upper()

    # Find campaign
    campaign = db.query(Campaign).filter(Campaign.code == code).first()

    if not campaign:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Campaign with code '{code}' not found"
        )

    # Check if campaign is accepting players
    if campaign.status == "completed":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot join a completed campaign"
        )

    # Verify all characters exist and belong to player
    characters = []
    for char_id in join_request.character_ids:
        character = db.query(Character).filter(
            Character.id == char_id,
            Character.player_id == player_uuid
        ).first()

        if not character:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Character {char_id} not found or does not belong to you"
            )
        characters.append(character)

    # Convert UUIDs to strings for JSON storage
    character_id_strings = [str(cid) for cid in join_request.character_ids]

    # Check if player already in campaign
    existing_participant = db.query(CampaignParticipant).filter(
        CampaignParticipant.campaign_id == campaign.id,
        CampaignParticipant.player_id == player_uuid
    ).first()

    if existing_participant:
        # If creator is rejoining with characters, update their character_ids
        if existing_participant.is_creator and not existing_participant.character_ids:
            existing_participant.character_ids = character_id_strings
            db.commit()
            character_names = [c.name for c in characters]
            return {
                "message": "Characters assigned to campaign",
                "campaign_code": campaign.code,
                "character_names": character_names
            }
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="You are already in this campaign"
            )

    # Check max players limit
    current_player_count = db.query(func.count(CampaignParticipant.id)).filter(
        CampaignParticipant.campaign_id == campaign.id
    ).scalar()

    max_players = campaign.settings.get('max_players', 6) if campaign.settings else 6

    if current_player_count >= max_players:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Campaign is full (max {max_players} players)"
        )

    # Add participant with character_ids array
    participant = CampaignParticipant(
        campaign_id=campaign.id,
        player_id=player_uuid,
        character_ids=character_id_strings,
        is_creator=False,
        joined_at=datetime.utcnow()
    )

    db.add(participant)

    # Update campaign last_active
    campaign.last_active = datetime.utcnow()

    db.commit()

    character_names = [c.name for c in characters]
    logger.info(f"Player {player_id} joined campaign {campaign.code} with characters: {character_names}")

    # Check for party_member achievement (only for non-creators)
    if not existing_participant or not existing_participant.is_creator:
        from app.services.game.achievements import AchievementService
        AchievementService.check_and_unlock(
            player_uuid, "party_member", db, campaign_id=campaign.id
        )

    return {
        "message": "Successfully joined campaign",
        "campaign_code": campaign.code,
        "campaign_name": campaign.name,
        "character_names": character_names,
        "character_count": len(characters)
    }


@router.post("/{campaign_id}/leave", response_model=dict)
async def leave_campaign(
    campaign_id: UUID,
    player_id: str = Depends(get_current_player_id),
    db: Session = Depends(get_db)
):
    """
    Leave a campaign.
    If creator leaves and others remain, assigns a new creator.
    """
    try:
        player_uuid = UUID(player_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid player ID format"
        )

    # Find campaign
    campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()

    if not campaign:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Campaign not found"
        )

    # Find participant
    participant = db.query(CampaignParticipant).filter(
        CampaignParticipant.campaign_id == campaign_id,
        CampaignParticipant.player_id == player_uuid
    ).first()

    if not participant:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="You are not in this campaign"
        )

    is_creator = participant.is_creator

    # Remove participant
    db.delete(participant)
    db.flush()

    # If creator left, check if others remain
    if is_creator:
        remaining_participants = db.query(CampaignParticipant).filter(
            CampaignParticipant.campaign_id == campaign_id
        ).all()

        if remaining_participants:
            # Assign first remaining participant as new creator
            new_creator = remaining_participants[0]
            new_creator.is_creator = True
            campaign.creator_id = new_creator.player_id

            logger.info(f"Assigned new creator for campaign {campaign.code}: player {new_creator.player_id}")
        else:
            # No one left, mark campaign as completed
            campaign.status = "completed"
            logger.info(f"Campaign {campaign.code} marked as completed - all players left")

    # Update last_active
    campaign.last_active = datetime.utcnow()

    db.commit()

    logger.info(f"Player {player_id} left campaign {campaign.code}")

    return {
        "message": "Successfully left campaign",
        "campaign_code": campaign.code
    }


@router.put("/{campaign_id}", response_model=CampaignResponse)
async def update_campaign(
    campaign_id: UUID,
    update_data: CampaignUpdate,
    player_id: str = Depends(get_current_player_id),
    db: Session = Depends(get_db)
):
    """
    Update campaign settings.
    Only the campaign creator can update settings.
    """
    try:
        player_uuid = UUID(player_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid player ID format"
        )

    # Find campaign
    campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()

    if not campaign:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Campaign not found"
        )

    # Verify player is the creator
    if campaign.creator_id != player_uuid:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the campaign creator can update settings"
        )

    # Update fields if provided
    if update_data.name is not None:
        campaign.name = update_data.name

    if update_data.description is not None:
        campaign.description = update_data.description

    if update_data.status is not None:
        campaign.status = update_data.status

    # Update settings
    current_settings = campaign.settings or {}

    if update_data.max_players is not None:
        current_settings['max_players'] = update_data.max_players

    if update_data.settings is not None:
        # Merge new settings
        current_settings.update(update_data.settings.model_dump(exclude_none=True))

    campaign.settings = current_settings
    campaign.last_active = datetime.utcnow()

    db.commit()
    db.refresh(campaign)

    logger.info(f"Campaign {campaign.code} updated by creator {player_id}")

    # Get player count
    player_count = db.query(func.count(CampaignParticipant.id)).filter(
        CampaignParticipant.campaign_id == campaign.id
    ).scalar()

    # Build response
    settings_dict = campaign.settings or {}

    return CampaignResponse(
        id=campaign.id,
        code=campaign.code,
        dm_id=campaign.creator_id,
        name=campaign.name,
        description=campaign.description,
        status=campaign.status,
        starting_level=settings_dict.get('starting_level', 1),
        max_players=settings_dict.get('max_players', 6),
        player_count=player_count or 0,
        settings=CampaignSettings(**{
            'narration_length': settings_dict.get('narration_length', 'medium'),
            'difficulty': settings_dict.get('difficulty', 'normal'),
            'allow_pvp': settings_dict.get('allow_pvp', False),
            'resurrection_allowed': settings_dict.get('resurrection_allowed', True),
            'voice_enabled': settings_dict.get('voice_enabled', True),
            'auto_roll_saves': settings_dict.get('auto_roll_saves', False),
        }),
        created_at=campaign.created_at,
        started_at=None,
        last_activity=campaign.last_active
    )


@router.get("/{campaign_id}/participants", response_model=CampaignParticipantsResponse)
async def get_campaign_participants(
    campaign_id: UUID,
    db: Session = Depends(get_db)
):
    """
    Get all participants in a campaign with their characters.
    Public endpoint - anyone can view participant list.
    Optimized: Fetches all characters in single query to avoid N+1.
    """
    # Find campaign
    campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()

    if not campaign:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Campaign not found"
        )

    # Get all participants
    participants = db.query(CampaignParticipant).filter(
        CampaignParticipant.campaign_id == campaign_id
    ).all()

    # Collect all character IDs from all participants first (avoiding N+1)
    all_character_ids = []
    for participant in participants:
        if participant.character_ids:
            all_character_ids.extend(participant.get_character_uuids())

    # Fetch all characters in single query
    character_map = {}
    if all_character_ids:
        all_chars = db.query(Character).filter(Character.id.in_(all_character_ids)).all()
        character_map = {char.id: char for char in all_chars}

    # Build participant info list using pre-fetched characters
    participant_infos = []
    total_characters = 0

    for participant in participants:
        character_ids = participant.get_character_uuids() if participant.character_ids else []
        characters = []

        for char_id in character_ids:
            char = character_map.get(char_id)
            if char:
                characters.append(ParticipantCharacter(
                    id=char.id,
                    name=char.name,
                    class_=char.class_ or "Unknown",
                    level=char.level,
                    race=char.race or "Unknown",
                    hp_current=char.hp_current,
                    hp_max=char.hp_max
                ))
                total_characters += 1

        participant_infos.append(CampaignParticipantInfo(
            player_id=participant.player_id,
            is_creator=participant.is_creator,
            joined_at=participant.joined_at,
            characters=characters
        ))

    return CampaignParticipantsResponse(
        campaign_id=campaign.id,
        campaign_name=campaign.name,
        player_count=len(participants),
        character_count=total_characters,
        participants=participant_infos
    )


@router.get("/{campaign_id}/my-participation", response_model=MyParticipationResponse)
async def get_my_participation(
    campaign_id: UUID,
    player_id: str = Depends(get_current_player_id),
    db: Session = Depends(get_db)
):
    """
    Get current player's participation details in a campaign.
    Requires authentication.
    """
    try:
        player_uuid = UUID(player_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid player ID format"
        )

    # Find campaign
    campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()

    if not campaign:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Campaign not found"
        )

    # Find participant
    participant = db.query(CampaignParticipant).filter(
        CampaignParticipant.campaign_id == campaign_id,
        CampaignParticipant.player_id == player_uuid
    ).first()

    if not participant:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="You are not a participant in this campaign"
        )

    # Get character IDs
    character_ids = participant.get_character_uuids() if participant.character_ids else []

    # Fetch characters
    characters = []
    if character_ids:
        chars = db.query(Character).filter(Character.id.in_(character_ids)).all()
        for char in chars:
            characters.append(ParticipantCharacter(
                id=char.id,
                name=char.name,
                class_=char.class_ or "Unknown",
                level=char.level,
                race=char.race or "Unknown",
                hp_current=char.hp_current,
                hp_max=char.hp_max
            ))

    return MyParticipationResponse(
        campaign_id=campaign.id,
        player_id=participant.player_id,
        is_creator=participant.is_creator,
        character_ids=character_ids,
        characters=characters
    )


@router.delete("/{campaign_id}", response_model=dict)
async def delete_campaign(
    campaign_id: UUID,
    player_id: str = Depends(get_current_player_id),
    db: Session = Depends(get_db)
):
    """
    Delete a campaign.
    Only the campaign creator can delete the campaign.
    This will remove all participants and associated data.
    """
    try:
        player_uuid = UUID(player_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid player ID format"
        )

    # Find campaign
    campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()

    if not campaign:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Campaign not found"
        )

    # Verify player is the creator
    if campaign.creator_id != player_uuid:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the campaign creator can delete the campaign"
        )

    campaign_code = campaign.code
    campaign_name = campaign.name

    # Clear campaign_id references in player achievements (preserve achievement records)
    try:
        from app.db.models.achievement import PlayerAchievement
        db.query(PlayerAchievement).filter(
            PlayerAchievement.campaign_id == campaign_id
        ).update({PlayerAchievement.campaign_id: None})
    except Exception as e:
        logger.warning(f"Could not clear achievement references: {e}")

    # Delete all participants (due to foreign key constraints)
    db.query(CampaignParticipant).filter(
        CampaignParticipant.campaign_id == campaign_id
    ).delete()

    # Delete the campaign (sessions and dice_rolls cascade automatically)
    db.delete(campaign)
    db.commit()

    logger.info(f"Campaign {campaign_code} ({campaign_name}) deleted by player {player_id}")

    return {
        "message": "Campaign deleted successfully",
        "campaign_code": campaign_code,
        "campaign_name": campaign_name
    }
