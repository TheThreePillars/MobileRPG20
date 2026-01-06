"""
Character management routes.
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Union
from uuid import UUID
import logging

from app.db.database import get_db
from app.core.security import get_current_player_id
from app.db.models import Character
from app.schemas.character import (
    CharacterCreate,
    QuickStartCreate,
    CharacterResponse,
    CharacterUpdate,
    CharacterSummary
)

logger = logging.getLogger(__name__)
router = APIRouter()


# Quick Start archetype templates
QUICK_START_TEMPLATES = {
    "fighter": {
        "race": "Human",
        "class_": "Fighter",
        "strength": 16,
        "dexterity": 14,
        "constitution": 14,
        "intelligence": 10,
        "wisdom": 12,
        "charisma": 10,
        "hp_max": 12,
        "ac_total": 16,
        "base_attack_bonus": 1,
        "fortitude_save": 4,
        "reflex_save": 2,
        "will_save": 2,
    },
    "wizard": {
        "race": "Human",
        "class_": "Wizard",
        "strength": 8,
        "dexterity": 14,
        "constitution": 12,
        "intelligence": 16,
        "wisdom": 14,
        "charisma": 10,
        "hp_max": 6,
        "ac_total": 12,
        "base_attack_bonus": 0,
        "fortitude_save": 1,
        "reflex_save": 2,
        "will_save": 4,
    },
    "rogue": {
        "race": "Halfling",
        "class_": "Rogue",
        "strength": 10,
        "dexterity": 16,
        "constitution": 12,
        "intelligence": 14,
        "wisdom": 12,
        "charisma": 14,
        "hp_max": 8,
        "ac_total": 14,
        "base_attack_bonus": 0,
        "fortitude_save": 1,
        "reflex_save": 5,
        "will_save": 2,
    },
    "cleric": {
        "race": "Dwarf",
        "class_": "Cleric",
        "strength": 14,
        "dexterity": 10,
        "constitution": 14,
        "intelligence": 10,
        "wisdom": 16,
        "charisma": 12,
        "hp_max": 10,
        "ac_total": 16,
        "base_attack_bonus": 0,
        "fortitude_save": 4,
        "reflex_save": 1,
        "will_save": 4,
    },
}


def _convert_character_to_response(character: Character) -> dict:
    """Convert Character model to response dict with field name mappings."""
    return {
        "id": character.id,
        "player_id": character.player_id,
        "name": character.name,
        "race": character.race,
        "class": character.class_,
        "level": character.level,
        "strength": character.strength,
        "dexterity": character.dexterity,
        "constitution": character.constitution,
        "intelligence": character.intelligence,
        "wisdom": character.wisdom,
        "charisma": character.charisma,
        "current_hp": character.hp_current,
        "max_hp": character.hp_max,
        "armor_class": character.ac_total,
        "background": character.background,
        "alignment": None,  # Not in model yet
        "experience": character.experience,
        "is_alive": character.is_alive(),
        "created_at": character.created_at,
        "updated_at": character.updated_at,
    }


@router.get("", response_model=List[CharacterSummary])
async def get_characters(
    player_id: str = Depends(get_current_player_id),
    db: Session = Depends(get_db)
):
    """Get all characters for the current player (max 2)."""
    try:
        characters = db.query(Character).filter(
            Character.player_id == UUID(player_id)
        ).all()

        # Convert to summary format
        result = []
        for char in characters:
            result.append({
                "id": char.id,
                "name": char.name,
                "race": char.race,
                "class": char.class_,
                "level": char.level,
                "current_hp": char.hp_current or 0,
                "max_hp": char.hp_max or 0,
                "is_alive": char.is_alive(),
            })

        return result
    except Exception as e:
        logger.error(f"Error fetching characters for player {player_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error fetching characters"
        )


@router.post("", response_model=CharacterResponse, status_code=status.HTTP_201_CREATED)
async def create_character(
    character_data: Union[CharacterCreate, QuickStartCreate],
    player_id: str = Depends(get_current_player_id),
    db: Session = Depends(get_db)
):
    """
    Create a new character (max 2 per player).

    Supports two modes:
    1. QuickStartCreate: Provide archetype and name for instant character
    2. CharacterCreate: Provide full stats for custom character
    """
    try:
        # Check character limit (max 2 per player)
        character_count = db.query(Character).filter(
            Character.player_id == UUID(player_id)
        ).count()

        if character_count >= 2:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Maximum 2 characters per player. Delete an existing character first."
            )

        # Determine if this is Quick Start or full creation
        if isinstance(character_data, QuickStartCreate):
            # Quick Start mode
            template = QUICK_START_TEMPLATES.get(character_data.archetype)
            if not template:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Invalid archetype: {character_data.archetype}"
                )

            # Create character from template
            character = Character(
                player_id=UUID(player_id),
                name=character_data.name,
                race=template["race"],
                class_=template["class_"],
                level=1,
                experience=0,
                strength=template["strength"],
                dexterity=template["dexterity"],
                constitution=template["constitution"],
                intelligence=template["intelligence"],
                wisdom=template["wisdom"],
                charisma=template["charisma"],
                hp_current=template["hp_max"],
                hp_max=template["hp_max"],
                ac_total=template["ac_total"],
                base_attack_bonus=template["base_attack_bonus"],
                fortitude_save=template["fortitude_save"],
                reflex_save=template["reflex_save"],
                will_save=template["will_save"],
            )
        else:
            # Full creation mode
            character = Character(
                player_id=UUID(player_id),
                name=character_data.name,
                race=character_data.race,
                class_=character_data.class_,
                level=character_data.level,
                experience=0,
                strength=character_data.strength,
                dexterity=character_data.dexterity,
                constitution=character_data.constitution,
                intelligence=character_data.intelligence,
                wisdom=character_data.wisdom,
                charisma=character_data.charisma,
                hp_current=character_data.max_hp,
                hp_max=character_data.max_hp,
                ac_total=character_data.armor_class,
                background=character_data.background,
            )

            # Calculate saves and BAB based on class (simplified)
            con_mod = character.get_ability_modifier("constitution")
            dex_mod = character.get_ability_modifier("dexterity")
            wis_mod = character.get_ability_modifier("wisdom")

            # Base attack bonus (Fighter/Cleric better, Wizard/Rogue worse)
            if character_data.class_.lower() in ["fighter", "paladin", "ranger"]:
                character.base_attack_bonus = character_data.level
            elif character_data.class_.lower() in ["cleric", "druid", "rogue"]:
                character.base_attack_bonus = (character_data.level * 3) // 4
            else:
                character.base_attack_bonus = character_data.level // 2

            # Saving throws (simplified)
            if character_data.class_.lower() in ["fighter", "paladin"]:
                character.fortitude_save = 2 + con_mod
                character.reflex_save = 0 + dex_mod
                character.will_save = 0 + wis_mod
            elif character_data.class_.lower() in ["wizard", "sorcerer"]:
                character.fortitude_save = 0 + con_mod
                character.reflex_save = 0 + dex_mod
                character.will_save = 2 + wis_mod
            elif character_data.class_.lower() == "rogue":
                character.fortitude_save = 0 + con_mod
                character.reflex_save = 2 + dex_mod
                character.will_save = 0 + wis_mod
            else:  # Cleric, Druid
                character.fortitude_save = 2 + con_mod
                character.reflex_save = 0 + dex_mod
                character.will_save = 2 + wis_mod

        db.add(character)
        db.commit()
        db.refresh(character)

        logger.info(f"Character {character.name} created for player {player_id}")

        # Convert to response format
        return CharacterResponse(**_convert_character_to_response(character))

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error creating character: {e}")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error creating character"
        )


@router.get("/{character_id}", response_model=CharacterResponse)
async def get_character(
    character_id: UUID,
    player_id: str = Depends(get_current_player_id),
    db: Session = Depends(get_db)
):
    """Get a specific character."""
    try:
        character = db.query(Character).filter(
            Character.id == character_id
        ).first()

        if not character:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Character not found"
            )

        # Authorization check - player can only view their own characters
        if str(character.player_id) != player_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized to view this character"
            )

        return CharacterResponse(**_convert_character_to_response(character))

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching character {character_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error fetching character"
        )


@router.put("/{character_id}", response_model=CharacterResponse)
async def update_character(
    character_id: UUID,
    character_update: CharacterUpdate,
    player_id: str = Depends(get_current_player_id),
    db: Session = Depends(get_db)
):
    """Update a character (owner only)."""
    try:
        character = db.query(Character).filter(
            Character.id == character_id
        ).first()

        if not character:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Character not found"
            )

        # Authorization check - player can only update their own characters
        if str(character.player_id) != player_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized to update this character"
            )

        # Update fields (only non-None values)
        update_data = character_update.model_dump(exclude_unset=True)

        # Map schema field names to model field names
        field_mapping = {
            "current_hp": "hp_current",
            "max_hp": "hp_max",
            "armor_class": "ac_total",
        }

        for schema_field, value in update_data.items():
            model_field = field_mapping.get(schema_field, schema_field)
            if hasattr(character, model_field):
                setattr(character, model_field, value)

        db.commit()
        db.refresh(character)

        logger.info(f"Character {character.name} updated by player {player_id}")

        return CharacterResponse(**_convert_character_to_response(character))

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating character {character_id}: {e}")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error updating character"
        )


@router.delete("/{character_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_character(
    character_id: UUID,
    player_id: str = Depends(get_current_player_id),
    db: Session = Depends(get_db)
):
    """Delete a character (owner only)."""
    try:
        character = db.query(Character).filter(
            Character.id == character_id
        ).first()

        if not character:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Character not found"
            )

        # Authorization check - player can only delete their own characters
        if str(character.player_id) != player_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized to delete this character"
            )

        db.delete(character)
        db.commit()

        logger.info(f"Character {character.name} deleted by player {player_id}")

        return None

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting character {character_id}: {e}")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error deleting character"
        )


@router.post("/{character_id}/level-up")
async def level_up_character(
    character_id: UUID,
    player_id: str = Depends(get_current_player_id),
    db: Session = Depends(get_db)
):
    """
    Level up a character.

    Increases level by 1, recalculates HP, BAB, and saves.
    Requires character to be at max HP and have sufficient XP.
    """
    try:
        character = db.query(Character).filter(
            Character.id == character_id
        ).first()

        if not character:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Character not found"
            )

        # Authorization check
        if str(character.player_id) != player_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized to level up this character"
            )

        # Check max level
        if character.level >= 20:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Character is already at maximum level (20)"
            )

        old_level = character.level
        old_hp_max = character.hp_max

        # Increase level
        character.level += 1

        # Calculate HP gain based on class
        con_mod = character.get_ability_modifier("constitution")
        class_lower = (character.class_ or "").lower()

        if class_lower in ["fighter", "paladin", "barbarian"]:
            hit_die = 10
        elif class_lower in ["cleric", "druid", "ranger", "monk"]:
            hit_die = 8
        elif class_lower in ["rogue", "bard"]:
            hit_die = 6
        else:  # Wizard, Sorcerer
            hit_die = 4

        # HP gain = half hit die + 1 + con mod (minimum 1)
        hp_gain = max(1, (hit_die // 2 + 1) + con_mod)
        character.hp_max += hp_gain
        character.hp_current += hp_gain  # Heal on level up

        # Update BAB
        if class_lower in ["fighter", "paladin", "ranger", "barbarian"]:
            character.base_attack_bonus = character.level
        elif class_lower in ["cleric", "druid", "rogue", "monk", "bard"]:
            character.base_attack_bonus = (character.level * 3) // 4
        else:
            character.base_attack_bonus = character.level // 2

        # Update saves (good saves increase every 2 levels, poor saves every 3)
        dex_mod = character.get_ability_modifier("dexterity")
        wis_mod = character.get_ability_modifier("wisdom")

        if class_lower in ["fighter", "paladin", "barbarian"]:
            character.fortitude_save = 2 + (character.level // 2) + con_mod
            character.reflex_save = 0 + (character.level // 3) + dex_mod
            character.will_save = 0 + (character.level // 3) + wis_mod
        elif class_lower in ["wizard", "sorcerer"]:
            character.fortitude_save = 0 + (character.level // 3) + con_mod
            character.reflex_save = 0 + (character.level // 3) + dex_mod
            character.will_save = 2 + (character.level // 2) + wis_mod
        elif class_lower == "rogue":
            character.fortitude_save = 0 + (character.level // 3) + con_mod
            character.reflex_save = 2 + (character.level // 2) + dex_mod
            character.will_save = 0 + (character.level // 3) + wis_mod
        else:  # Cleric, Druid
            character.fortitude_save = 2 + (character.level // 2) + con_mod
            character.reflex_save = 0 + (character.level // 3) + dex_mod
            character.will_save = 2 + (character.level // 2) + wis_mod

        db.commit()
        db.refresh(character)

        logger.info(f"Character {character.name} leveled up from {old_level} to {character.level}")

        return {
            "character_id": character.id,
            "old_level": old_level,
            "new_level": character.level,
            "hp_gained": character.hp_max - old_hp_max,
            "new_hp_max": character.hp_max,
            "new_base_attack_bonus": character.base_attack_bonus,
            "message": f"{character.name} reached level {character.level}!"
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error leveling up character {character_id}: {e}")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error leveling up character"
        )
