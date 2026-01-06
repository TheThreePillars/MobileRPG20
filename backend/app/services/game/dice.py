"""
Dice Rolling Service for Pathfinder 1e

Provides comprehensive dice rolling functionality including:
- Dice notation parsing (1d20, 2d6+3, 4d6kh3, etc.)
- Pathfinder-specific roll types (attack, skill check, saving throw, etc.)
- Critical success/failure detection
- Roll history tracking
"""

import re
import random
from dataclasses import dataclass
from typing import List, Optional, Tuple, Dict, Any
from datetime import datetime, timezone
import uuid

from sqlalchemy.orm import Session

from app.db.models.dice_roll import DiceRoll


@dataclass
class DiceResult:
    """
    Represents the result of a dice roll.

    Attributes:
        dice: Dice notation used (e.g., "1d20+5")
        rolls: Individual die results [15, 3, 12]
        modifier: Numeric modifier applied (+5, -2, etc.)
        total: Final total after modifier
        is_critical_success: True if natural 20 on d20
        is_critical_failure: True if natural 1 on d20
        kept_rolls: For "keep highest/lowest" rolls, which dice were kept
        dropped_rolls: For "keep highest/lowest" rolls, which dice were dropped
    """
    dice: str
    rolls: List[int]
    modifier: int
    total: int
    is_critical_success: bool = False
    is_critical_failure: bool = False
    kept_rolls: Optional[List[int]] = None
    dropped_rolls: Optional[List[int]] = None

    def __str__(self) -> str:
        """Human-readable string representation."""
        roll_str = f"{self.dice} → "

        if self.kept_rolls is not None:
            roll_str += f"[{', '.join(map(str, self.rolls))}] "
            roll_str += f"keep {self.kept_rolls} "
        else:
            roll_str += f"[{', '.join(map(str, self.rolls))}]"

        if self.modifier != 0:
            sign = '+' if self.modifier > 0 else ''
            roll_str += f" {sign}{self.modifier}"

        roll_str += f" = {self.total}"

        if self.is_critical_success:
            roll_str += " ★ CRITICAL SUCCESS! ★"
        elif self.is_critical_failure:
            roll_str += " ✗ CRITICAL FAILURE! ✗"

        return roll_str


class DiceRoller:
    """
    Comprehensive dice rolling service for Pathfinder 1e.

    Handles all dice rolling operations including parsing complex dice notation,
    applying Pathfinder-specific rules, and tracking roll history.
    """

    # Regex patterns for dice notation parsing
    DICE_PATTERN = re.compile(
        r'^(\d+)d(\d+)'  # XdY (e.g., 2d6)
        r'(?:kh(\d+)|kl(\d+))?'  # Optional keep highest/lowest
        r'(?:([+-]\d+))?$',  # Optional modifier
        re.IGNORECASE
    )

    def __init__(self, db: Optional[Session] = None):
        """
        Initialize the dice roller.

        Args:
            db: Optional database session for storing roll history
        """
        self.db = db
        # Seed random for better randomness
        random.seed()

    def parse_dice_notation(self, notation: str) -> Tuple[int, int, int, Optional[int], Optional[int]]:
        """
        Parse dice notation into components.

        Supports formats:
        - "1d20" → (1, 20, 0, None, None)
        - "2d6+3" → (2, 6, 3, None, None)
        - "1d8-1" → (1, 8, -1, None, None)
        - "4d6kh3" → (4, 6, 0, 3, None)  # Keep highest 3
        - "4d6kl1" → (4, 6, 0, None, 1)  # Keep lowest 1
        - "3d6kh2+4" → (3, 6, 4, 2, None)

        Args:
            notation: Dice notation string

        Returns:
            Tuple of (count, sides, modifier, keep_highest, keep_lowest)

        Raises:
            ValueError: If notation is invalid
        """
        notation = notation.strip().lower().replace(' ', '')

        match = self.DICE_PATTERN.match(notation)
        if not match:
            raise ValueError(
                f"Invalid dice notation: {notation}. "
                f"Expected format: XdY[khN|klN][+/-Z] (e.g., 2d6+3, 4d6kh3)"
            )

        count = int(match.group(1))
        sides = int(match.group(2))
        keep_highest = int(match.group(3)) if match.group(3) else None
        keep_lowest = int(match.group(4)) if match.group(4) else None
        modifier = int(match.group(5)) if match.group(5) else 0

        # Validation
        if count < 1 or count > 100:
            raise ValueError(f"Dice count must be 1-100, got {count}")
        if sides < 2 or sides > 1000:
            raise ValueError(f"Dice sides must be 2-1000, got {sides}")
        if keep_highest and (keep_highest < 1 or keep_highest >= count):
            raise ValueError(f"Keep highest must be 1 to {count-1}, got {keep_highest}")
        if keep_lowest and (keep_lowest < 1 or keep_lowest >= count):
            raise ValueError(f"Keep lowest must be 1 to {count-1}, got {keep_lowest}")

        return count, sides, modifier, keep_highest, keep_lowest

    def roll(self, notation: str) -> DiceResult:
        """
        Roll dice based on notation.

        Args:
            notation: Dice notation (e.g., "1d20+5", "2d6", "4d6kh3")

        Returns:
            DiceResult with complete roll information

        Example:
            >>> roller = DiceRoller()
            >>> result = roller.roll("1d20+5")
            >>> print(result.total)  # 23 (if rolled 18)
            >>> print(result.is_critical_success)  # False
        """
        count, sides, modifier, keep_highest, keep_lowest = self.parse_dice_notation(notation)

        # Roll the dice
        rolls = [random.randint(1, sides) for _ in range(count)]

        # Handle keep highest/lowest
        kept_rolls = None
        dropped_rolls = None

        if keep_highest:
            sorted_rolls = sorted(rolls, reverse=True)
            kept_rolls = sorted_rolls[:keep_highest]
            dropped_rolls = sorted_rolls[keep_highest:]
            rolls_to_sum = kept_rolls
        elif keep_lowest:
            sorted_rolls = sorted(rolls)
            kept_rolls = sorted_rolls[:keep_lowest]
            dropped_rolls = sorted_rolls[keep_lowest:]
            rolls_to_sum = kept_rolls
        else:
            rolls_to_sum = rolls

        # Calculate total
        total = sum(rolls_to_sum) + modifier

        # Check for critical success/failure (only for d20 rolls)
        is_critical_success = False
        is_critical_failure = False

        if sides == 20 and count == 1 and not keep_highest and not keep_lowest:
            if rolls[0] == 20:
                is_critical_success = True
            elif rolls[0] == 1:
                is_critical_failure = True

        return DiceResult(
            dice=notation,
            rolls=rolls,
            modifier=modifier,
            total=total,
            is_critical_success=is_critical_success,
            is_critical_failure=is_critical_failure,
            kept_rolls=kept_rolls,
            dropped_rolls=dropped_rolls
        )

    def roll_multiple(self, notations: List[str]) -> List[DiceResult]:
        """
        Roll multiple dice notations at once.

        Args:
            notations: List of dice notation strings

        Returns:
            List of DiceResult objects

        Example:
            >>> results = roller.roll_multiple(["1d20+5", "2d6+3"])
        """
        return [self.roll(notation) for notation in notations]

    def roll_attack(
        self,
        bab: int,
        ability_modifier: int,
        target_ac: int,
        weapon_bonus: int = 0,
        other_bonuses: int = 0,
        damage_dice: Optional[str] = None,
        damage_bonus: int = 0
    ) -> Dict[str, Any]:
        """
        Roll an attack roll for Pathfinder.

        Args:
            bab: Base Attack Bonus
            ability_modifier: STR or DEX modifier
            target_ac: Target's Armor Class
            weapon_bonus: Enhancement bonus from weapon (+1, +2, etc.)
            other_bonuses: Other situational bonuses
            damage_dice: Damage dice notation (e.g., "1d8") - if provided, rolls damage on hit
            damage_bonus: Damage bonus (usually STR modifier)

        Returns:
            Dictionary with:
                - attack_roll: DiceResult for the attack
                - hit: bool indicating if attack succeeded
                - critical_threat: bool indicating if it's a critical threat (natural 20)
                - damage_roll: Optional DiceResult if hit and damage_dice provided
                - total_damage: Optional int if damage was rolled

        Example:
            >>> result = roller.roll_attack(
            ...     bab=5, ability_modifier=3, target_ac=17,
            ...     damage_dice="1d8", damage_bonus=3
            ... )
            >>> if result['hit']:
            ...     print(f"Hit for {result['total_damage']} damage!")
        """
        # Calculate total attack modifier
        attack_modifier = bab + ability_modifier + weapon_bonus + other_bonuses

        # Roll attack
        attack_notation = f"1d20{attack_modifier:+d}" if attack_modifier != 0 else "1d20"
        attack_roll = self.roll(attack_notation)

        # Check if hit
        hit = attack_roll.total >= target_ac
        critical_threat = attack_roll.is_critical_success

        result = {
            'attack_roll': attack_roll,
            'hit': hit,
            'critical_threat': critical_threat,
            'damage_roll': None,
            'total_damage': None
        }

        # Roll damage if hit and damage dice provided
        if hit and damage_dice:
            damage_notation = f"{damage_dice}{damage_bonus:+d}" if damage_bonus != 0 else damage_dice
            damage_roll = self.roll(damage_notation)

            result['damage_roll'] = damage_roll
            result['total_damage'] = damage_roll.total

        return result

    def roll_skill_check(
        self,
        skill_modifier: int,
        dc: int,
        skill_name: str = "Skill Check"
    ) -> Dict[str, Any]:
        """
        Roll a skill check.

        Args:
            skill_modifier: Total skill modifier (ranks + ability + misc)
            dc: Difficulty Class
            skill_name: Name of the skill for display

        Returns:
            Dictionary with:
                - roll: DiceResult
                - success: bool
                - margin: int (how much over/under the DC)
                - skill_name: str

        Example:
            >>> result = roller.roll_skill_check(skill_modifier=7, dc=15, skill_name="Perception")
            >>> if result['success']:
            ...     print(f"Perception check succeeded by {result['margin']}!")
        """
        notation = f"1d20{skill_modifier:+d}" if skill_modifier != 0 else "1d20"
        roll_result = self.roll(notation)

        success = roll_result.total >= dc
        margin = roll_result.total - dc

        return {
            'roll': roll_result,
            'success': success,
            'margin': margin,
            'skill_name': skill_name,
            'dc': dc
        }

    def roll_saving_throw(
        self,
        save_bonus: int,
        dc: int,
        save_type: str = "Saving Throw"
    ) -> Dict[str, Any]:
        """
        Roll a saving throw (Fortitude, Reflex, or Will).

        Args:
            save_bonus: Total save bonus
            dc: Difficulty Class
            save_type: Type of save (Fortitude, Reflex, Will)

        Returns:
            Dictionary with:
                - roll: DiceResult
                - success: bool
                - margin: int
                - save_type: str

        Example:
            >>> result = roller.roll_saving_throw(save_bonus=5, dc=14, save_type="Reflex")
        """
        notation = f"1d20{save_bonus:+d}" if save_bonus != 0 else "1d20"
        roll_result = self.roll(notation)

        # In Pathfinder, natural 1 always fails, natural 20 always succeeds
        if roll_result.is_critical_failure:
            success = False
        elif roll_result.is_critical_success:
            success = True
        else:
            success = roll_result.total >= dc

        margin = roll_result.total - dc

        return {
            'roll': roll_result,
            'success': success,
            'margin': margin,
            'save_type': save_type,
            'dc': dc
        }

    def roll_initiative(self, dex_modifier: int) -> Dict[str, Any]:
        """
        Roll initiative for combat.

        Args:
            dex_modifier: Dexterity modifier + other initiative bonuses

        Returns:
            Dictionary with:
                - roll: DiceResult
                - initiative: int (final initiative value)

        Example:
            >>> result = roller.roll_initiative(dex_modifier=3)
            >>> print(f"Initiative: {result['initiative']}")
        """
        notation = f"1d20{dex_modifier:+d}" if dex_modifier != 0 else "1d20"
        roll_result = self.roll(notation)

        return {
            'roll': roll_result,
            'initiative': roll_result.total
        }

    def roll_damage(self, dice_notation: str, bonus: int = 0) -> Dict[str, Any]:
        """
        Roll damage.

        Args:
            dice_notation: Damage dice (e.g., "1d8", "2d6")
            bonus: Damage bonus (usually STR modifier for melee)

        Returns:
            Dictionary with:
                - roll: DiceResult
                - total_damage: int

        Example:
            >>> result = roller.roll_damage("1d8", bonus=3)
            >>> print(f"Damage: {result['total_damage']}")
        """
        # Parse and add bonus
        full_notation = f"{dice_notation}{bonus:+d}" if bonus != 0 else dice_notation
        roll_result = self.roll(full_notation)

        return {
            'roll': roll_result,
            'total_damage': roll_result.total
        }

    def save_roll(
        self,
        dice_result: DiceResult,
        roll_type: str,
        session_id: Optional[uuid.UUID] = None,
        player_id: Optional[uuid.UUID] = None,
        character_id: Optional[uuid.UUID] = None,
        target_dc: Optional[int] = None,
        success: Optional[bool] = None,
        visibility: str = 'public'
    ) -> Optional[DiceRoll]:
        """
        Save a roll to the database.

        Args:
            dice_result: The DiceResult to save
            roll_type: Type of roll (attack, skill_check, saving_throw, etc.)
            session_id: Campaign session ID
            player_id: Player who made the roll
            character_id: Character who made the roll
            target_dc: Difficulty Class or AC
            success: Whether the roll succeeded
            visibility: Roll visibility (public, dm_only, private)

        Returns:
            DiceRoll model instance if database session exists, None otherwise

        Note:
            The existing DiceRoll model stores raw_result (first die roll) rather than
            individual_rolls. For multi-dice rolls, raw_result is set to the sum before modifiers.
        """
        if not self.db:
            return None

        # Calculate raw result (sum of dice before modifier)
        raw_result = sum(dice_result.rolls) if dice_result.rolls else 0

        dice_roll = DiceRoll(
            session_id=session_id,
            player_id=player_id,
            character_id=character_id,
            roll_type=roll_type,
            dice=dice_result.dice,  # Note: field is 'dice' not 'dice_notation'
            modifier=dice_result.modifier,
            raw_result=raw_result,
            total_result=dice_result.total,
            target_dc=target_dc,
            success=success,
            visibility=visibility
        )

        self.db.add(dice_roll)
        self.db.commit()
        self.db.refresh(dice_roll)

        return dice_roll

    def roll_ability_scores(self, method: str = "4d6kh3") -> Dict[str, int]:
        """
        Roll ability scores for character creation.

        Args:
            method: Rolling method
                - "4d6kh3": Roll 4d6, keep highest 3 (default)
                - "3d6": Standard 3d6
                - "2d6+6": Heroic (2d6+6)

        Returns:
            Dictionary with six ability score values

        Example:
            >>> scores = roller.roll_ability_scores()
            >>> print(scores)  # {'str': 14, 'dex': 12, 'con': 16, 'int': 10, 'wis': 13, 'cha': 15}
        """
        abilities = ['str', 'dex', 'con', 'int', 'wis', 'cha']
        scores = {}

        for ability in abilities:
            roll_result = self.roll(method)
            scores[ability] = roll_result.total

        return scores


# Convenience function for quick rolls without database
def quick_roll(notation: str) -> DiceResult:
    """
    Quickly roll dice without database tracking.

    Args:
        notation: Dice notation

    Returns:
        DiceResult

    Example:
        >>> result = quick_roll("1d20+5")
        >>> print(result)
    """
    roller = DiceRoller()
    return roller.roll(notation)
