"""
Example API integration for DungeonMasterEngine

Shows how to integrate DM engine with FastAPI endpoints.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field
from typing import List, Optional, Literal

from app.db.database import get_db
from app.services.ai.dm_engine import create_dm_engine
from app.services.ai.token_budget import get_budget_manager


# Request/Response Models
class Character(BaseModel):
    """Character info for context."""
    name: str
    character_class: str = Field(alias='class')
    level: int
    race: str
    status: str = "Healthy"

    class Config:
        populate_by_name = True


class NarrationRequest(BaseModel):
    """Request for DM narration."""
    campaign_id: int
    player_actions: str
    game_mode: Literal['exploration', 'combat', 'roleplay'] = 'exploration'
    narration_style: Literal['brief', 'normal', 'detailed'] = 'normal'


class CombatActionRequest(BaseModel):
    """Request for combat action narration."""
    campaign_id: int
    action: str
    attacker_name: str
    target_name: Optional[str] = None


class SceneRequest(BaseModel):
    """Request for scene description."""
    campaign_id: int
    location: str
    focus: Optional[str] = None


class DialogueRequest(BaseModel):
    """Request for NPC dialogue."""
    campaign_id: int
    npc_name: str
    npc_role: str
    npc_personality: str
    player_message: str


class NarrationResponse(BaseModel):
    """Response with narration."""
    success: bool
    narration: str
    tokens_used: dict
    error: Optional[str] = None
    fallback_used: bool = False


class BudgetResponse(BaseModel):
    """Response with token budget info."""
    date: str
    mini_models: dict
    premium_models: dict
    total_requests: int
    resets_at: str


# Router
router = APIRouter(prefix="/api/dm", tags=["Dungeon Master"])


# Helper function to build context from database
def build_campaign_context(campaign_id: int, db: Session) -> dict:
    """
    Build context dict from campaign data.

    In real implementation, this would query database for:
    - Campaign details
    - Active party members
    - Current location
    - Active quests
    - Recent game events
    """
    # TODO: Replace with actual database queries
    # This is a simplified example

    # Example query structure:
    # campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
    # characters = db.query(Character).filter(Character.campaign_id == campaign_id).all()
    # events = db.query(GameEvent).filter(...).order_by(desc(created_at)).limit(5).all()

    # Placeholder data
    return {
        'campaign_name': f'Campaign {campaign_id}',
        'difficulty': 'normal',
        'party_level': 3,
        'characters': [
            {
                'name': 'Example Hero',
                'class': 'Fighter',
                'level': 3,
                'race': 'Human',
                'status': 'Healthy'
            }
        ],
        'current_location': 'Unknown Location',
        'active_quest': None,
        'recent_events': [],
        'narration_style': 'normal',
        'game_mode': 'exploration'
    }


# Endpoints

@router.post("/narrate", response_model=NarrationResponse)
async def generate_narration(
    request: NarrationRequest,
    db: Session = Depends(get_db)
):
    """
    Generate DM narration for player actions.

    Args:
        request: Narration request with campaign and action info
        db: Database session

    Returns:
        NarrationResponse with generated text
    """
    try:
        # Build context from database
        context = build_campaign_context(request.campaign_id, db)

        # Update context with request parameters
        context['game_mode'] = request.game_mode
        context['narration_style'] = request.narration_style

        # Create DM engine
        dm = create_dm_engine(db)

        # Generate narration
        result = await dm.generate_narration(
            request.player_actions,
            context
        )

        return NarrationResponse(**result)

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate narration: {str(e)}"
        )


@router.post("/combat", response_model=NarrationResponse)
async def process_combat_action(
    request: CombatActionRequest,
    db: Session = Depends(get_db)
):
    """
    Process and narrate a combat action.

    Args:
        request: Combat action request
        db: Database session

    Returns:
        NarrationResponse with combat narration
    """
    try:
        context = build_campaign_context(request.campaign_id, db)
        context['game_mode'] = 'combat'
        context['narration_style'] = 'brief'

        dm = create_dm_engine(db)

        # Build attacker/target dicts
        # TODO: Query actual character data from database
        attacker = {'name': request.attacker_name, 'class': 'Unknown', 'level': 1}
        target = {'name': request.target_name} if request.target_name else None

        result = await dm.process_combat_action(
            request.action,
            attacker,
            target,
            context
        )

        return NarrationResponse(**result)

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to process combat: {str(e)}"
        )


@router.post("/scene", response_model=NarrationResponse)
async def describe_scene(
    request: SceneRequest,
    db: Session = Depends(get_db)
):
    """
    Generate scene description.

    Args:
        request: Scene description request
        db: Database session

    Returns:
        NarrationResponse with scene description
    """
    try:
        context = build_campaign_context(request.campaign_id, db)
        context['game_mode'] = 'exploration'
        context['current_location'] = request.location

        dm = create_dm_engine(db)

        result = await dm.describe_scene(
            request.location,
            context,
            request.focus
        )

        return NarrationResponse(**result)

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to describe scene: {str(e)}"
        )


@router.post("/dialogue", response_model=NarrationResponse)
async def npc_dialogue(
    request: DialogueRequest,
    db: Session = Depends(get_db)
):
    """
    Generate NPC dialogue response.

    Args:
        request: Dialogue request
        db: Database session

    Returns:
        NarrationResponse with NPC dialogue
    """
    try:
        context = build_campaign_context(request.campaign_id, db)
        context['game_mode'] = 'roleplay'

        dm = create_dm_engine(db)

        npc = {
            'name': request.npc_name,
            'role': request.npc_role,
            'personality': request.npc_personality
        }

        result = await dm.respond_to_dialogue(
            npc,
            request.player_message,
            context
        )

        return NarrationResponse(**result)

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate dialogue: {str(e)}"
        )


@router.get("/budget", response_model=BudgetResponse)
async def get_token_budget(db: Session = Depends(get_db)):
    """
    Get current token budget usage.

    Args:
        db: Database session

    Returns:
        BudgetResponse with usage stats
    """
    try:
        budget = get_budget_manager(db)
        stats = budget.get_usage_stats()
        return BudgetResponse(**stats)

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get budget: {str(e)}"
        )


# Example usage in main app
"""
# In app/main.py:

from app.services.ai.api_integration_example import router as dm_router

app = FastAPI()
app.include_router(dm_router)


# Frontend usage examples:

// Generate narration
const response = await fetch('/api/dm/narrate', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({
        campaign_id: 123,
        player_actions: "I search for traps",
        game_mode: "exploration",
        narration_style: "normal"
    })
});

const data = await response.json();
console.log(data.narration);


// Process combat
const combatResponse = await fetch('/api/dm/combat', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({
        campaign_id: 123,
        action: "attack with sword",
        attacker_name: "Theron",
        target_name: "Goblin"
    })
});


// Check token budget
const budgetResponse = await fetch('/api/dm/budget');
const budget = await budgetResponse.json();
console.log(`Remaining: ${budget.mini_models.remaining} tokens`);
"""


# WebSocket integration example
"""
from fastapi import WebSocket

@router.websocket("/ws/dm/{campaign_id}")
async def dm_websocket(
    websocket: WebSocket,
    campaign_id: int,
    db: Session = Depends(get_db)
):
    await websocket.accept()

    dm = create_dm_engine(db)
    context = build_campaign_context(campaign_id, db)

    try:
        while True:
            # Receive player action
            data = await websocket.receive_json()
            action = data.get('action')

            # Update context if needed
            if 'game_mode' in data:
                context['game_mode'] = data['game_mode']

            # Generate narration
            result = await dm.generate_narration(action, context)

            # Send response
            await websocket.send_json({
                'type': 'narration',
                'narration': result['narration'],
                'success': result['success'],
                'tokens_used': result['tokens_used']
            })

    except WebSocketDisconnect:
        # Clean up
        dm.clear_history()
"""
