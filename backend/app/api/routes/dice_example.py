"""
Example API Routes for Dice Rolling

This file demonstrates how to integrate the dice rolling service
with FastAPI endpoints for the AI DM application.
"""

from typing import Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.services.game.dice import DiceRoller, DiceResult


router = APIRouter(prefix="/api/dice", tags=["dice"])


# Request/Response Models
class RollRequest(BaseModel):
    """Request to roll dice."""
    notation: str = Field(..., example="1d20+5", description="Dice notation")


class RollResponse(BaseModel):
    """Response from a dice roll."""
    notation: str
    rolls: list[int]
    modifier: int
    total: int
    is_critical_success: bool
    is_critical_failure: bool
    kept_rolls: Optional[list[int]] = None
    dropped_rolls: Optional[list[int]] = None


class AttackRollRequest(BaseModel):
    """Request to roll an attack."""
    bab: int = Field(..., description="Base Attack Bonus")
    ability_modifier: int = Field(..., description="STR or DEX modifier")
    target_ac: int = Field(..., description="Target's Armor Class")
    weapon_bonus: int = Field(default=0, description="Weapon enhancement bonus")
    other_bonuses: int = Field(default=0, description="Other bonuses")
    damage_dice: Optional[str] = Field(None, example="1d8", description="Damage dice")
    damage_bonus: int = Field(default=0, description="Damage bonus")


class AttackRollResponse(BaseModel):
    """Response from an attack roll."""
    attack_roll: RollResponse
    hit: bool
    critical_threat: bool
    damage_roll: Optional[RollResponse] = None
    total_damage: Optional[int] = None


class SkillCheckRequest(BaseModel):
    """Request to roll a skill check."""
    skill_modifier: int = Field(..., description="Total skill modifier")
    dc: int = Field(..., description="Difficulty Class")
    skill_name: str = Field(default="Skill Check", example="Perception")


class SkillCheckResponse(BaseModel):
    """Response from a skill check."""
    roll: RollResponse
    success: bool
    margin: int
    skill_name: str
    dc: int


class SavingThrowRequest(BaseModel):
    """Request to roll a saving throw."""
    save_bonus: int = Field(..., description="Total save bonus")
    dc: int = Field(..., description="Difficulty Class")
    save_type: str = Field(default="Saving Throw", example="Fortitude")


class InitiativeRequest(BaseModel):
    """Request to roll initiative."""
    dex_modifier: int = Field(..., description="DEX modifier + other bonuses")


class DamageRollRequest(BaseModel):
    """Request to roll damage."""
    dice_notation: str = Field(..., example="2d6", description="Damage dice")
    bonus: int = Field(default=0, description="Damage bonus")


class AbilityScoresResponse(BaseModel):
    """Response from rolling ability scores."""
    strength: int = Field(..., alias="str")
    dexterity: int = Field(..., alias="dex")
    constitution: int = Field(..., alias="con")
    intelligence: int = Field(..., alias="int")
    wisdom: int = Field(..., alias="wis")
    charisma: int = Field(..., alias="cha")
    total: int
    average: float

    class Config:
        populate_by_name = True


# Helper function to convert DiceResult to response
def dice_result_to_response(result: DiceResult) -> RollResponse:
    """Convert DiceResult to RollResponse."""
    return RollResponse(
        notation=result.dice,
        rolls=result.rolls,
        modifier=result.modifier,
        total=result.total,
        is_critical_success=result.is_critical_success,
        is_critical_failure=result.is_critical_failure,
        kept_rolls=result.kept_rolls,
        dropped_rolls=result.dropped_rolls
    )


# Endpoints
@router.post("/roll", response_model=RollResponse)
async def roll_dice(
    request: RollRequest,
    db: Session = Depends(get_db)
):
    """
    Roll dice based on notation.

    Supports:
    - Simple rolls: 1d20, 2d6
    - Modifiers: 1d20+5, 2d6+3, 1d8-1
    - Keep highest: 4d6kh3
    - Keep lowest: 4d6kl1

    Example: `POST /api/dice/roll {"notation": "1d20+5"}`
    """
    try:
        roller = DiceRoller(db=db)
        result = roller.roll(request.notation)
        return dice_result_to_response(result)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/attack", response_model=AttackRollResponse)
async def roll_attack(
    request: AttackRollRequest,
    db: Session = Depends(get_db)
):
    """
    Roll an attack with optional damage.

    Returns hit/miss, damage if applicable, and critical threat status.

    Example:
    ```json
    {
        "bab": 5,
        "ability_modifier": 3,
        "target_ac": 17,
        "weapon_bonus": 1,
        "damage_dice": "1d8",
        "damage_bonus": 3
    }
    ```
    """
    roller = DiceRoller(db=db)
    result = roller.roll_attack(
        bab=request.bab,
        ability_modifier=request.ability_modifier,
        target_ac=request.target_ac,
        weapon_bonus=request.weapon_bonus,
        other_bonuses=request.other_bonuses,
        damage_dice=request.damage_dice,
        damage_bonus=request.damage_bonus
    )

    return AttackRollResponse(
        attack_roll=dice_result_to_response(result['attack_roll']),
        hit=result['hit'],
        critical_threat=result['critical_threat'],
        damage_roll=dice_result_to_response(result['damage_roll']) if result['damage_roll'] else None,
        total_damage=result['total_damage']
    )


@router.post("/skill-check", response_model=SkillCheckResponse)
async def roll_skill_check(
    request: SkillCheckRequest,
    db: Session = Depends(get_db)
):
    """
    Roll a skill check.

    Returns success/failure and margin of success.

    Example:
    ```json
    {
        "skill_modifier": 7,
        "dc": 15,
        "skill_name": "Perception"
    }
    ```
    """
    roller = DiceRoller(db=db)
    result = roller.roll_skill_check(
        skill_modifier=request.skill_modifier,
        dc=request.dc,
        skill_name=request.skill_name
    )

    return SkillCheckResponse(
        roll=dice_result_to_response(result['roll']),
        success=result['success'],
        margin=result['margin'],
        skill_name=result['skill_name'],
        dc=result['dc']
    )


@router.post("/saving-throw", response_model=SkillCheckResponse)
async def roll_saving_throw(
    request: SavingThrowRequest,
    db: Session = Depends(get_db)
):
    """
    Roll a saving throw (Fortitude, Reflex, or Will).

    Natural 1 always fails, natural 20 always succeeds.

    Example:
    ```json
    {
        "save_bonus": 5,
        "dc": 14,
        "save_type": "Fortitude"
    }
    ```
    """
    roller = DiceRoller(db=db)
    result = roller.roll_saving_throw(
        save_bonus=request.save_bonus,
        dc=request.dc,
        save_type=request.save_type
    )

    return SkillCheckResponse(
        roll=dice_result_to_response(result['roll']),
        success=result['success'],
        margin=result['margin'],
        skill_name=result['save_type'],
        dc=result['dc']
    )


@router.post("/initiative", response_model=RollResponse)
async def roll_initiative(
    request: InitiativeRequest,
    db: Session = Depends(get_db)
):
    """
    Roll initiative for combat.

    Example:
    ```json
    {
        "dex_modifier": 3
    }
    ```
    """
    roller = DiceRoller(db=db)
    result = roller.roll_initiative(dex_modifier=request.dex_modifier)

    return dice_result_to_response(result['roll'])


@router.post("/damage", response_model=RollResponse)
async def roll_damage(
    request: DamageRollRequest,
    db: Session = Depends(get_db)
):
    """
    Roll damage dice.

    Example:
    ```json
    {
        "dice_notation": "2d6",
        "bonus": 4
    }
    ```
    """
    try:
        roller = DiceRoller(db=db)
        result = roller.roll_damage(
            dice_notation=request.dice_notation,
            bonus=request.bonus
        )

        return dice_result_to_response(result['roll'])
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/ability-scores", response_model=AbilityScoresResponse)
async def roll_ability_scores(
    method: str = "4d6kh3",
    db: Session = Depends(get_db)
):
    """
    Roll ability scores for character creation.

    Methods:
    - `4d6kh3`: Roll 4d6, keep highest 3 (default, standard Pathfinder)
    - `3d6`: Classic 3d6
    - `2d6+6`: Heroic (minimum score 8, maximum 18)

    Example: `POST /api/dice/ability-scores?method=4d6kh3`
    """
    try:
        roller = DiceRoller(db=db)
        scores = roller.roll_ability_scores(method=method)

        total = sum(scores.values())
        average = total / 6

        return AbilityScoresResponse(
            str=scores['str'],
            dex=scores['dex'],
            con=scores['con'],
            int=scores['int'],
            wis=scores['wis'],
            cha=scores['cha'],
            total=total,
            average=average
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/history/{session_id}")
async def get_roll_history(
    session_id: UUID,
    limit: int = 50,
    db: Session = Depends(get_db)
):
    """
    Get roll history for a session.

    Returns the last `limit` rolls for the specified session.
    """
    from app.db.models.dice_roll import DiceRoll

    rolls = db.query(DiceRoll)\
        .filter(DiceRoll.session_id == session_id)\
        .order_by(DiceRoll.timestamp.desc())\
        .limit(limit)\
        .all()

    return {
        "session_id": session_id,
        "count": len(rolls),
        "rolls": [
            {
                "id": str(roll.id),
                "roll_type": roll.roll_type,
                "notation": roll.dice,
                "raw_result": roll.raw_result,
                "modifier": roll.modifier,
                "total": roll.total_result,
                "success": roll.success,
                "is_critical_success": roll.is_critical_success(),
                "is_critical_failure": roll.is_critical_failure(),
                "timestamp": roll.timestamp.isoformat()
            }
            for roll in rolls
        ]
    }
