"""
Inventory and Encumbrance Management for Pathfinder 1st Edition.

Handles item management, weight calculations, carrying capacity,
encumbrance penalties, and currency conversions.
"""
from typing import Dict, List, Optional, Tuple
from sqlalchemy.orm import Session
from app.db.models.character import Character
import logging

logger = logging.getLogger(__name__)


class InventoryManager:
    """Manages character inventory, encumbrance, and currency."""

    # Carrying capacity by Strength score (light_load, medium_load, heavy_load) in lbs
    CARRYING_CAPACITY = {
        1: (3, 6, 10),
        2: (6, 13, 20),
        3: (10, 20, 30),
        4: (13, 26, 40),
        5: (16, 33, 50),
        6: (20, 40, 60),
        7: (23, 46, 70),
        8: (26, 53, 80),
        9: (30, 60, 90),
        10: (33, 66, 100),
        11: (38, 76, 115),
        12: (43, 86, 130),
        13: (50, 100, 150),
        14: (58, 116, 175),
        15: (66, 133, 200),
        16: (76, 153, 230),
        17: (86, 173, 260),
        18: (100, 200, 300),
        19: (116, 233, 350),
        20: (133, 266, 400),
        21: (153, 306, 460),
        22: (173, 346, 520),
        23: (200, 400, 600),
        24: (233, 466, 700),
        25: (266, 533, 800),
        26: (306, 613, 920),
        27: (346, 693, 1040),
        28: (400, 800, 1200),
        29: (466, 933, 1400),
        30: (533, 1066, 1600),
    }

    # Encumbrance penalties by load level
    ENCUMBRANCE_PENALTIES = {
        'unencumbered': {
            'max_dex': None,
            'check_penalty': 0,
            'speed_reduction': 0,
            'run_multiplier': 4
        },
        'light': {
            'max_dex': None,
            'check_penalty': 0,
            'speed_reduction': 0,
            'run_multiplier': 4
        },
        'medium': {
            'max_dex': 3,
            'check_penalty': -3,
            'speed_reduction': 10,
            'run_multiplier': 4
        },
        'heavy': {
            'max_dex': 1,
            'check_penalty': -6,
            'speed_reduction': 20,
            'run_multiplier': 3
        },
        'overloaded': {
            'max_dex': 0,
            'check_penalty': -6,
            'speed_reduction': None,  # Cannot move
            'run_multiplier': 0
        }
    }

    # Common item weights in lbs
    ITEM_WEIGHTS = {
        # Weapons - One-Handed Melee
        'Longsword': 4,
        'Shortsword': 2,
        'Dagger': 1,
        'Rapier': 2,
        'Scimitar': 4,
        'Battleaxe': 6,
        'Warhammer': 5,
        'Morningstar': 6,
        'Flail': 5,
        'Mace (heavy)': 8,
        'Mace (light)': 4,

        # Weapons - Two-Handed Melee
        'Greatsword': 8,
        'Greataxe': 12,
        'Greathammer': 12,
        'Spear': 6,
        'Longspear': 9,
        'Quarterstaff': 4,

        # Weapons - Ranged
        'Longbow': 3,
        'Shortbow': 2,
        'Crossbow (heavy)': 8,
        'Crossbow (light)': 4,
        'Sling': 0,

        # Ammunition
        'Arrows (20)': 3,
        'Bolts (20)': 2,
        'Bullets (10)': 5,

        # Armor
        'Padded armor': 10,
        'Leather armor': 15,
        'Studded leather': 20,
        'Chain shirt': 25,
        'Hide armor': 25,
        'Scale mail': 30,
        'Chainmail': 40,
        'Breastplate': 30,
        'Splint mail': 45,
        'Banded mail': 35,
        'Half-plate': 50,
        'Full plate': 50,

        # Shields
        'Buckler': 5,
        'Shield (light wooden)': 5,
        'Shield (light steel)': 6,
        'Shield (heavy wooden)': 10,
        'Shield (heavy steel)': 15,
        'Shield (tower)': 45,

        # Adventuring Gear
        'Backpack': 2,
        'Bedroll': 5,
        'Blanket': 3,
        'Rope (50 ft)': 10,
        'Chain (10 ft)': 2,
        'Crowbar': 5,
        'Grappling hook': 4,
        'Hammer': 2,
        'Piton': 0.5,
        'Torch': 1,
        'Lantern (hooded)': 2,
        'Oil (1 pint)': 1,
        'Rations (1 day)': 1,
        'Waterskin': 4,
        'Wineskin': 1.5,
        'Tent': 20,
        'Tent (pavilion)': 50,

        # Potions and Consumables
        'Potion': 0.1,
        'Scroll': 0.01,
        'Wand': 0.1,
        'Holy water': 1,
        'Acid': 1,
        'Alchemist fire': 1,
        'Antitoxin': 0.1,

        # Misc
        'Book': 3,
        'Spellbook': 3,
        'Musical instrument': 3,
        'Thieves tools': 1,
        'Healer kit': 1,
        'Spell component pouch': 2,
    }

    # Currency conversion rates
    CURRENCY_VALUES = {
        'pp': 10,  # 1 platinum = 10 gold
        'gp': 1,   # base currency
        'sp': 0.1, # 1 silver = 0.1 gold
        'cp': 0.01 # 1 copper = 0.01 gold
    }

    # 50 coins = 1 lb
    COINS_PER_POUND = 50

    @classmethod
    def get_item_weight(cls, item_name: str, quantity: int = 1) -> float:
        """
        Get the weight of an item.

        Args:
            item_name: Name of the item
            quantity: Number of items

        Returns:
            Total weight in pounds
        """
        base_weight = cls.ITEM_WEIGHTS.get(item_name, 1.0)  # Default 1 lb if not found
        return base_weight * quantity

    @classmethod
    def get_currency_weight(cls, currency: Dict[str, int]) -> float:
        """
        Calculate the weight of carried coins.

        Args:
            currency: Dictionary with coin counts {'pp': 0, 'gp': 0, 'sp': 0, 'cp': 0}

        Returns:
            Total weight in pounds
        """
        total_coins = sum(currency.values())
        return total_coins / cls.COINS_PER_POUND

    @classmethod
    def get_total_weight(cls, character: Character) -> float:
        """
        Calculate the total weight carried by a character.

        Args:
            character: Character model instance

        Returns:
            Total weight in pounds
        """
        total_weight = 0.0

        # Add inventory items
        if character.equipment:
            for item in character.equipment:
                # Handle both string format and dict format
                if isinstance(item, str):
                    # Simple string format - look up weight
                    total_weight += cls.get_item_weight(item, 1)
                else:
                    # Dict format
                    item_name = item.get('name', 'Unknown')
                    quantity = item.get('quantity', 1)
                    weight = item.get('weight')

                    # Use stored weight or look up from table
                    if weight is not None:
                        total_weight += weight * quantity
                    else:
                        total_weight += cls.get_item_weight(item_name, quantity)

        # Add currency weight
        currency = getattr(character, 'currency', None)
        if currency:
            total_weight += cls.get_currency_weight(currency)

        return round(total_weight, 2)

    @classmethod
    def get_carrying_capacity(cls, strength: int) -> Tuple[float, float, float]:
        """
        Get carrying capacity thresholds for a given Strength score.

        Args:
            strength: Character's Strength score

        Returns:
            Tuple of (light_load, medium_load, heavy_load) in pounds
        """
        # Clamp strength to valid range
        strength = max(1, min(30, strength))
        return cls.CARRYING_CAPACITY.get(strength, (33, 66, 100))

    @classmethod
    def get_encumbrance_level(cls, character: Character) -> str:
        """
        Determine the character's current encumbrance level.

        Args:
            character: Character model instance

        Returns:
            Encumbrance level: 'unencumbered', 'light', 'medium', 'heavy', or 'overloaded'
        """
        total_weight = cls.get_total_weight(character)
        strength = character.strength or 10
        light_load, medium_load, heavy_load = cls.get_carrying_capacity(strength)

        if total_weight == 0:
            return 'unencumbered'
        elif total_weight <= light_load:
            return 'light'
        elif total_weight <= medium_load:
            return 'medium'
        elif total_weight <= heavy_load:
            return 'heavy'
        else:
            return 'overloaded'

    @classmethod
    def get_encumbrance_penalties(cls, character: Character) -> Dict:
        """
        Get the encumbrance penalties for a character.

        Args:
            character: Character model instance

        Returns:
            Dictionary with penalty information
        """
        encumbrance_level = cls.get_encumbrance_level(character)
        penalties = cls.ENCUMBRANCE_PENALTIES[encumbrance_level].copy()

        # Add current stats for reference
        total_weight = cls.get_total_weight(character)
        strength = character.strength or 10
        light_load, medium_load, heavy_load = cls.get_carrying_capacity(strength)

        penalties.update({
            'encumbrance_level': encumbrance_level,
            'total_weight': total_weight,
            'light_load': light_load,
            'medium_load': medium_load,
            'heavy_load': heavy_load,
            'weight_remaining': heavy_load - total_weight
        })

        return penalties

    @classmethod
    def add_item(
        cls,
        character_id: str,
        item_name: str,
        quantity: int = 1,
        weight: Optional[float] = None,
        db: Session = None
    ) -> Dict:
        """
        Add an item to a character's inventory.

        Args:
            character_id: Character UUID
            item_name: Name of the item
            quantity: Number to add
            weight: Custom weight (optional, will lookup if not provided)
            db: Database session

        Returns:
            Dictionary with success status and optional error message
        """
        character = db.query(Character).filter(Character.id == character_id).first()
        if not character:
            return {'success': False, 'error': 'Character not found'}

        # Initialize equipment if needed
        if not character.equipment:
            character.equipment = []

        # Determine weight
        if weight is None:
            weight = cls.ITEM_WEIGHTS.get(item_name, 1.0)

        # Check if item already exists in inventory
        existing_item = None
        for item in character.equipment:
            if item.get('name') == item_name:
                existing_item = item
                break

        if existing_item:
            # Update quantity
            existing_item['quantity'] = existing_item.get('quantity', 1) + quantity
        else:
            # Add new item
            character.equipment.append({
                'name': item_name,
                'quantity': quantity,
                'weight': weight,
                'equipped': False
            })

        # Force SQLAlchemy to detect the change
        character.equipment = list(character.equipment)

        db.commit()
        db.refresh(character)

        logger.info(f"Added {quantity}x {item_name} to character {character_id}")
        return {
            'success': True,
            'encumbrance': cls.get_encumbrance_penalties(character)
        }

    @classmethod
    def remove_item(
        cls,
        character_id: str,
        item_name: str,
        quantity: int = 1,
        db: Session = None
    ) -> Dict:
        """
        Remove an item from a character's inventory.

        Args:
            character_id: Character UUID
            item_name: Name of the item
            quantity: Number to remove
            db: Database session

        Returns:
            Dictionary with success status and optional error message
        """
        character = db.query(Character).filter(Character.id == character_id).first()
        if not character:
            return {'success': False, 'error': 'Character not found'}

        if not character.equipment:
            return {'success': False, 'error': 'Item not found in inventory'}

        # Find the item
        for i, item in enumerate(character.equipment):
            if item.get('name') == item_name:
                current_quantity = item.get('quantity', 1)

                if current_quantity < quantity:
                    return {
                        'success': False,
                        'error': f'Not enough {item_name} (have {current_quantity}, need {quantity})'
                    }

                if current_quantity == quantity:
                    # Remove item entirely
                    character.equipment.pop(i)
                else:
                    # Reduce quantity
                    item['quantity'] = current_quantity - quantity

                # Force SQLAlchemy to detect the change
                character.equipment = list(character.equipment)

                db.commit()
                db.refresh(character)

                logger.info(f"Removed {quantity}x {item_name} from character {character_id}")
                return {
                    'success': True,
                    'encumbrance': cls.get_encumbrance_penalties(character)
                }

        return {'success': False, 'error': 'Item not found in inventory'}

    @classmethod
    def use_item(
        cls,
        character_id: str,
        item_name: str,
        db: Session = None
    ) -> Dict:
        """
        Use a consumable item (potion, scroll, etc.).

        Args:
            character_id: Character UUID
            item_name: Name of the item to use
            db: Database session

        Returns:
            Dictionary with success status and item effect description
        """
        # First, try to remove one of the item
        result = cls.remove_item(character_id, item_name, 1, db)

        if not result['success']:
            return result

        # Item effects (simplified - extend as needed)
        effects = {
            'Potion': 'Used a potion. Effect depends on potion type.',
            'Rations (1 day)': 'Consumed rations. Sustenance for one day.',
            'Holy water': 'Threw holy water. Deals 2d4 damage to undead.',
            'Acid': 'Threw acid. Deals 1d6 acid damage.',
            'Alchemist fire': 'Threw alchemist fire. Deals 1d6 fire damage and may ignite target.',
            'Antitoxin': 'Drank antitoxin. Gain +5 bonus to saves vs poison for 1 hour.',
            'Scroll': 'Used a scroll. Spell effect depends on scroll type.',
        }

        effect = effects.get(item_name, f'Used {item_name}.')

        logger.info(f"Character {character_id} used {item_name}")
        return {
            'success': True,
            'effect': effect,
            'encumbrance': result.get('encumbrance')
        }

    # Item types that can be equipped
    EQUIPABLE_TYPES = {'weapon', 'armor', 'shield', 'ring', 'amulet', 'cloak', 'belt', 'boots', 'gloves', 'helm', 'accessory'}

    # Keywords to identify weapons by name
    WEAPON_KEYWORDS = {'sword', 'axe', 'bow', 'dagger', 'mace', 'staff', 'spear', 'hammer', 'crossbow', 'flail', 'club', 'sling', 'rapier', 'scimitar', 'longsword', 'shortsword', 'greatsword', 'battleaxe', 'greataxe', 'warhammer', 'morningstar', 'halberd', 'glaive', 'trident', 'lance', 'whip', 'kukri', 'falchion', 'bastard', 'katana', 'wakizashi', 'nunchaku', 'sai', 'kama', 'siangham', 'shortbow', 'longbow', 'javelin', 'dart', 'shuriken'}

    # Keywords to identify armor/accessories by name
    ARMOR_KEYWORDS = {'armor', 'mail', 'plate', 'leather', 'shield', 'helm', 'helmet', 'boots', 'gloves', 'gauntlet', 'cloak', 'ring', 'amulet', 'bracers', 'bracer', 'buckler', 'breastplate', 'chainmail', 'chain', 'scale', 'banded', 'splint', 'half-plate', 'padded', 'studded', 'hide'}

    # Slot limits - how many of each type can be equipped
    # Weapons allow 2 for dual-wielding (main hand + off hand)
    EQUIP_LIMITS = {
        'weapon': 2,  # Main hand + off hand for dual wielding
        'armor': 1,   # Body armor only (not boots/gloves/helm)
        'shield': 1,
        'ring': 2,
        'amulet': 1,
        'cloak': 1,
        'belt': 1,
        'boots': 1,
        'gloves': 1,
        'helm': 1,
    }

    @classmethod
    def _get_item_equip_type(cls, item: Dict) -> str:
        """
        Determine the equip type of an item based on type field or name keywords.

        Returns the equip type ('weapon', 'armor', 'shield', etc.) or empty string if not equipable.
        """
        # First check if item has an explicit type
        item_type = item.get('type', '').lower()
        if item_type and item_type in cls.EQUIPABLE_TYPES:
            return item_type

        # Otherwise, detect from name
        name_lower = item.get('name', '').lower()

        # Check weapon keywords
        for keyword in cls.WEAPON_KEYWORDS:
            if keyword in name_lower:
                return 'weapon'

        # Check armor keywords - be more specific to avoid false positives
        if 'shield' in name_lower or 'buckler' in name_lower:
            return 'shield'
        # Body armor detection - includes 'leather' for "Leather Armor", "Studded Leather", etc.
        if any(k in name_lower for k in ['armor', 'mail', 'plate', 'breastplate', 'chainmail', 'scale', 'banded', 'splint', 'half-plate', 'padded', 'studded', 'hide', 'leather']):
            return 'armor'
        if 'helm' in name_lower or 'helmet' in name_lower:
            return 'helm'
        if 'boot' in name_lower:
            return 'boots'
        if 'glove' in name_lower or 'gauntlet' in name_lower:
            return 'gloves'
        if 'cloak' in name_lower:
            return 'cloak'
        if 'ring' in name_lower:
            return 'ring'
        if 'amulet' in name_lower:
            return 'amulet'
        if 'bracer' in name_lower:
            return 'accessory'
        if 'belt' in name_lower:
            return 'belt'

        return ''

    @classmethod
    def toggle_equip(
        cls,
        character_id: str,
        item_name: str,
        equip: bool = None,
        db: Session = None
    ) -> Dict:
        """
        Toggle or set the equipped state of an item.

        Args:
            character_id: Character UUID
            item_name: Name of the item to equip/unequip
            equip: True to equip, False to unequip, None to toggle
            db: Database session

        Returns:
            Dictionary with success status and updated equipment
        """
        character = db.query(Character).filter(Character.id == character_id).first()
        if not character:
            return {'success': False, 'error': 'Character not found'}

        if not character.equipment:
            return {'success': False, 'error': 'Character has no equipment'}

        # Find the item by name
        item_index = None
        target_item = None
        for i, item in enumerate(character.equipment):
            if isinstance(item, dict) and item.get('name') == item_name:
                item_index = i
                target_item = item
                break

        if target_item is None:
            return {'success': False, 'error': f'Item "{item_name}" not found in inventory'}

        # Determine new equipped state
        current_equipped = target_item.get('equipped', False)
        new_equipped = not current_equipped if equip is None else equip

        if new_equipped == current_equipped:
            state_text = "already equipped" if current_equipped else "already unequipped"
            return {'success': True, 'message': f'{item_name} is {state_text}', 'equipped': current_equipped}

        # Get the item's equip type (from type field or detected from name)
        item_type = cls._get_item_equip_type(target_item)

        # If we can't determine the type and trying to equip, still allow it
        # (user explicitly chose to equip, so trust them)
        if not item_type and new_equipped:
            logger.info(f"Allowing equip of untyped item: {item_name}")

        # If equipping, check slot limits (only for types that have limits)
        if new_equipped and item_type and item_type in cls.EQUIP_LIMITS:
            limit = cls.EQUIP_LIMITS[item_type]
            currently_equipped = sum(
                1 for item in character.equipment
                if isinstance(item, dict) and cls._get_item_equip_type(item) == item_type and item.get('equipped', False)
            )
            if currently_equipped >= limit:
                # Find what's currently equipped to give a better error message
                equipped_items = [
                    item.get('name', 'Unknown')
                    for item in character.equipment
                    if isinstance(item, dict) and cls._get_item_equip_type(item) == item_type and item.get('equipped', False)
                ]
                equipped_list = ', '.join(equipped_items[:3])  # Show up to 3 items
                return {
                    'success': False,
                    'error': f'Cannot equip more than {limit} {item_type}(s). Currently equipped: {equipped_list}. Unequip one first.'
                }

        # Update the equipped state
        character.equipment[item_index]['equipped'] = new_equipped

        # Force SQLAlchemy to detect the change
        character.equipment = list(character.equipment)

        db.commit()
        db.refresh(character)

        action = "equipped" if new_equipped else "unequipped"
        logger.info(f"Character {character_id} {action} {item_name}")

        return {
            'success': True,
            'item_name': item_name,
            'equipped': new_equipped,
            'message': f'{item_name} {action}',
            'encumbrance': cls.calculate_encumbrance(character)
        }

    @classmethod
    def transfer_item(
        cls,
        from_character_id: str,
        to_character_id: str,
        item_name: str,
        quantity: int = 1,
        db: Session = None
    ) -> Dict:
        """
        Transfer items between characters.

        Args:
            from_character_id: Source character UUID
            to_character_id: Destination character UUID
            item_name: Name of the item
            quantity: Number to transfer
            db: Database session

        Returns:
            Dictionary with success status
        """
        # Get weight from source character's item BEFORE removing
        from_char = db.query(Character).filter(Character.id == from_character_id).first()
        if not from_char:
            return {'success': False, 'error': 'Source character not found'}

        weight = None
        if from_char.equipment:
            for item in from_char.equipment:
                if isinstance(item, dict) and item.get('name') == item_name:
                    weight = item.get('weight')
                    break

        # If no weight found in equipment, try default lookup
        if weight is None:
            weight = cls.ITEM_WEIGHTS.get(item_name, 1.0)

        # Remove from source
        remove_result = cls.remove_item(from_character_id, item_name, quantity, db)
        if not remove_result['success']:
            return remove_result

        # Add to destination
        add_result = cls.add_item(to_character_id, item_name, quantity, weight, db)

        if not add_result['success']:
            # Rollback - add item back to source
            cls.add_item(from_character_id, item_name, quantity, weight, db)
            return add_result

        logger.info(f"Transferred {quantity}x {item_name} from {from_character_id} to {to_character_id}")
        return {'success': True}

    @classmethod
    def convert_currency_to_gp(cls, currency: Dict[str, int]) -> float:
        """
        Convert all currency to gold piece value.

        Args:
            currency: Dictionary with coin counts

        Returns:
            Total value in gold pieces
        """
        total_gp = 0.0
        for coin_type, amount in currency.items():
            total_gp += amount * cls.CURRENCY_VALUES.get(coin_type, 0)
        return round(total_gp, 2)

    @classmethod
    def get_total_wealth_gp(cls, character: Character) -> float:
        """
        Get total character wealth in gold pieces.

        Args:
            character: Character model instance

        Returns:
            Total wealth in gold pieces
        """
        currency = getattr(character, 'currency', None)
        if not currency:
            return 0.0
        return cls.convert_currency_to_gp(currency)

    @classmethod
    def add_currency(
        cls,
        character_id: str,
        currency_type: str,
        amount: int,
        db: Session = None
    ) -> Dict:
        """
        Add currency to a character.

        Args:
            character_id: Character UUID
            currency_type: 'pp', 'gp', 'sp', or 'cp'
            amount: Amount to add
            db: Database session

        Returns:
            Dictionary with success status
        """
        if currency_type not in cls.CURRENCY_VALUES:
            return {'success': False, 'error': f'Invalid currency type: {currency_type}'}

        character = db.query(Character).filter(Character.id == character_id).first()
        if not character:
            return {'success': False, 'error': 'Character not found'}

        # Initialize currency if needed
        if not hasattr(character, 'currency') or character.currency is None:
            character.currency = {'pp': 0, 'gp': 0, 'sp': 0, 'cp': 0}

        # Add currency
        current = character.currency.get(currency_type, 0)
        character.currency[currency_type] = current + amount

        # Force SQLAlchemy to detect the change
        character.currency = dict(character.currency)

        db.commit()
        db.refresh(character)

        logger.info(f"Added {amount} {currency_type} to character {character_id}")
        return {
            'success': True,
            'currency': character.currency,
            'total_wealth_gp': cls.get_total_wealth_gp(character)
        }

    @classmethod
    def spend_currency(
        cls,
        character_id: str,
        cost_gp: float,
        db: Session = None
    ) -> Dict:
        """
        Spend currency, automatically converting from highest to lowest denomination.

        Args:
            character_id: Character UUID
            cost_gp: Cost in gold pieces
            db: Database session

        Returns:
            Dictionary with success status
        """
        character = db.query(Character).filter(Character.id == character_id).first()
        if not character:
            return {'success': False, 'error': 'Character not found'}

        # Initialize currency if needed
        if not hasattr(character, 'currency') or character.currency is None:
            character.currency = {'pp': 0, 'gp': 0, 'sp': 0, 'cp': 0}

        # Check if character has enough wealth
        total_wealth = cls.get_total_wealth_gp(character)
        if total_wealth < cost_gp:
            return {
                'success': False,
                'error': f'Insufficient funds. Need {cost_gp} gp, have {total_wealth} gp'
            }

        # Convert cost to copper pieces for precision
        cost_cp = int(cost_gp * 100)

        # Deduct from currency (highest to lowest: pp -> gp -> sp -> cp)
        remaining = cost_cp
        currency = character.currency.copy()

        # Try platinum first (1 pp = 1000 cp)
        if remaining > 0 and currency.get('pp', 0) > 0:
            pp_available_cp = currency['pp'] * 1000
            if pp_available_cp >= remaining:
                # Can pay entirely with platinum
                pp_needed = (remaining + 999) // 1000  # Round up
                to_spend = min(currency['pp'], pp_needed)
                currency['pp'] -= to_spend
                remaining -= to_spend * 1000
            else:
                # Use all available platinum
                currency['pp'] = 0
                remaining -= pp_available_cp

        # Try gold (1 gp = 100 cp)
        if remaining > 0 and currency.get('gp', 0) > 0:
            gp_available_cp = currency['gp'] * 100
            if gp_available_cp >= remaining:
                gp_needed = (remaining + 99) // 100  # Round up
                to_spend = min(currency['gp'], gp_needed)
                currency['gp'] -= to_spend
                remaining -= to_spend * 100
            else:
                currency['gp'] = 0
                remaining -= gp_available_cp

        # Try silver (1 sp = 10 cp)
        if remaining > 0 and currency.get('sp', 0) > 0:
            sp_available_cp = currency['sp'] * 10
            if sp_available_cp >= remaining:
                sp_needed = (remaining + 9) // 10  # Round up
                to_spend = min(currency['sp'], sp_needed)
                currency['sp'] -= to_spend
                remaining -= to_spend * 10
            else:
                currency['sp'] = 0
                remaining -= sp_available_cp

        # Try copper last
        if remaining > 0 and currency.get('cp', 0) > 0:
            to_spend = min(currency['cp'], remaining)
            currency['cp'] -= to_spend
            remaining -= to_spend

        # Give change if overpaid
        if remaining < 0:
            change = abs(remaining)
            # Convert change to appropriate denominations
            if change >= 1000:
                currency['pp'] = currency.get('pp', 0) + change // 1000
                change %= 1000
            if change >= 100:
                currency['gp'] = currency.get('gp', 0) + change // 100
                change %= 100
            if change >= 10:
                currency['sp'] = currency.get('sp', 0) + change // 10
                change %= 10
            if change > 0:
                currency['cp'] = currency.get('cp', 0) + change

        character.currency = currency

        db.commit()
        db.refresh(character)

        logger.info(f"Character {character_id} spent {cost_gp} gp")
        return {
            'success': True,
            'currency': character.currency,
            'total_wealth_gp': cls.get_total_wealth_gp(character)
        }
