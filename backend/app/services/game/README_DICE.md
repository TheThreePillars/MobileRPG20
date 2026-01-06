# Dice Rolling Service for Pathfinder 1e

Comprehensive dice rolling service that handles all dice-related operations for Pathfinder 1e gameplay.

## Features

### 1. Dice Notation Parsing
Supports standard and advanced dice notation:

- **Simple rolls**: `1d20`, `2d6`, `4d4`
- **Modifiers**: `1d20+5`, `2d6+3`, `1d8-1`
- **Keep highest**: `4d6kh3` (roll 4d6, keep highest 3)
- **Keep lowest**: `4d6kl1` (roll 4d6, keep lowest 1)
- **Combined**: `3d6kh2+4` (roll 3d6, keep highest 2, add 4)

### 2. Critical Detection
Automatically detects critical success and failure:

- **Critical Success**: Natural 20 on d20 rolls
- **Critical Failure**: Natural 1 on d20 rolls
- Only applies to single d20 rolls (not multiple dice or keep highest/lowest)

### 3. Pathfinder-Specific Roll Types

#### Attack Rolls
```python
result = roller.roll_attack(
    bab=5,                    # Base Attack Bonus
    ability_modifier=3,       # STR or DEX modifier
    target_ac=17,            # Target's Armor Class
    weapon_bonus=1,          # +1 weapon enhancement
    damage_dice="1d8",       # Weapon damage
    damage_bonus=3           # STR modifier for damage
)

if result['hit']:
    print(f"Hit for {result['total_damage']} damage!")
    if result['critical_threat']:
        print("Critical threat! Roll to confirm!")
```

#### Skill Checks
```python
result = roller.roll_skill_check(
    skill_modifier=7,        # Total skill modifier
    dc=15,                   # Difficulty Class
    skill_name="Perception"
)

if result['success']:
    print(f"Perception check succeeded by {result['margin']}!")
```

#### Saving Throws
```python
result = roller.roll_saving_throw(
    save_bonus=5,
    dc=14,
    save_type="Fortitude"
)
```

#### Initiative
```python
result = roller.roll_initiative(dex_modifier=3)
print(f"Initiative: {result['initiative']}")
```

#### Damage
```python
result = roller.roll_damage("2d6", bonus=4)
print(f"Damage: {result['total_damage']} HP")
```

### 4. Database Integration

The service can optionally save rolls to the database for history tracking:

```python
from sqlalchemy.orm import Session
from app.services.game.dice import DiceRoller

# With database session
roller = DiceRoller(db=db_session)

# Roll and save
result = roller.roll("1d20+5")
saved_roll = roller.save_roll(
    dice_result=result,
    roll_type="skill_check",
    character_id=character_id,
    session_id=session_id,
    target_dc=15,
    success=True,
    metadata={"skill_name": "Perception"}
)
```

### 5. Character Creation

Roll ability scores using different methods:

```python
# Standard method (4d6, keep highest 3)
scores = roller.roll_ability_scores(method="4d6kh3")
# Returns: {'str': 14, 'dex': 12, 'con': 16, 'int': 10, 'wis': 13, 'cha': 15}

# Classic method (3d6)
scores = roller.roll_ability_scores(method="3d6")

# Heroic method (2d6+6)
scores = roller.roll_ability_scores(method="2d6+6")
```

## Usage Examples

### Basic Usage

```python
from app.services.game.dice import DiceRoller, quick_roll

# Create roller instance
roller = DiceRoller()

# Simple roll
result = roller.roll("1d20+5")
print(result)  # "1d20+5 → [15] +5 = 20"

# Quick roll (no database)
result = quick_roll("2d6+3")
```

### Complete Combat Round

```python
from app.services.game.dice import DiceRoller

roller = DiceRoller()

# Fighter attacks goblin
attack = roller.roll_attack(
    bab=5,
    ability_modifier=3,      # STR +3
    target_ac=15,            # Goblin AC
    weapon_bonus=0,          # Non-magical longsword
    damage_dice="1d8",
    damage_bonus=3           # STR bonus to damage
)

print(f"Attack: {attack['attack_roll']}")

if attack['hit']:
    print(f"Hit! Damage: {attack['total_damage']} HP")

    if attack['critical_threat']:
        # Roll to confirm critical
        confirm = roller.roll_attack(
            bab=5,
            ability_modifier=3,
            target_ac=15,
            weapon_bonus=0
        )

        if confirm['hit']:
            # Critical hit! Double damage
            crit_damage = roller.roll_damage("1d8", bonus=3)
            total_crit = attack['total_damage'] + crit_damage['total_damage']
            print(f"CRITICAL HIT! Total damage: {total_crit} HP")
else:
    print("Miss!")
```

### Skill Challenge

```python
# Rogue tries to pick a lock
pick_lock = roller.roll_skill_check(
    skill_modifier=12,  # 5 ranks + 3 DEX + 2 tools + 2 class
    dc=25,
    skill_name="Disable Device"
)

if pick_lock['success']:
    print(f"Lock picked! (Beat DC by {pick_lock['margin']})")
else:
    print(f"Failed to pick lock (Missed by {abs(pick_lock['margin'])})")
```

### Multiple Attacks (Full Attack)

```python
# Fighter with BAB +11 gets 3 attacks: +11/+6/+1
attacks = roller.roll_multiple([
    "1d20+11",  # Primary attack
    "1d20+6",   # Iterative attack #1
    "1d20+1"    # Iterative attack #2
])

for i, attack_roll in enumerate(attacks, 1):
    print(f"Attack {i}: {attack_roll}")
```

## DiceResult Object

The `DiceResult` dataclass contains:

```python
@dataclass
class DiceResult:
    dice: str                          # Original notation: "1d20+5"
    rolls: List[int]                   # Individual die results: [15]
    modifier: int                      # Modifier applied: 5
    total: int                         # Final total: 20
    is_critical_success: bool          # Natural 20 on d20
    is_critical_failure: bool          # Natural 1 on d20
    kept_rolls: Optional[List[int]]    # For keep highest/lowest
    dropped_rolls: Optional[List[int]] # For keep highest/lowest
```

## Database Schema

Rolls are stored in the `dice_rolls` table:

```sql
CREATE TABLE dice_rolls (
    id UUID PRIMARY KEY,
    session_id UUID,           -- Campaign session
    player_id UUID,            -- Player who rolled
    character_id UUID,         -- Character who rolled
    roll_type VARCHAR(50),     -- Type: attack, skill_check, etc.
    dice_notation VARCHAR(100),-- Original notation
    individual_rolls JSONB,    -- List of die results
    modifier INTEGER,          -- Modifier applied
    total_result INTEGER,      -- Final total
    target_dc INTEGER,         -- DC or AC target
    success BOOLEAN,           -- Did it succeed?
    is_critical_success BOOLEAN,
    is_critical_failure BOOLEAN,
    visibility VARCHAR(20),    -- public, dm_only, private
    metadata JSONB,            -- Additional context
    rolled_at TIMESTAMP
);
```

## Running Examples

```bash
# Run the examples file to see all features in action
cd backend
python -m app.services.game.dice_examples
```

## Running Tests

```bash
# Run unit tests
cd backend
pytest tests/test_dice_roller.py -v
```

## Integration with Game Session

```python
from sqlalchemy.orm import Session
from app.services.game.dice import DiceRoller

async def handle_player_action(
    db: Session,
    session_id: UUID,
    player_id: UUID,
    character_id: UUID,
    action: str
):
    roller = DiceRoller(db=db)

    # Player declares attack
    if action.startswith("attack"):
        # Get character stats from database
        character = db.query(Character).filter_by(id=character_id).first()

        # Roll attack
        result = roller.roll_attack(
            bab=character.base_attack_bonus,
            ability_modifier=character.strength_modifier,
            target_ac=target.ac,
            damage_dice=character.weapon_damage,
            damage_bonus=character.strength_modifier
        )

        # Save roll to history
        roller.save_roll(
            dice_result=result['attack_roll'],
            roll_type="attack",
            session_id=session_id,
            player_id=player_id,
            character_id=character_id,
            target_dc=target.ac,
            success=result['hit'],
            metadata={
                "target_name": target.name,
                "weapon": character.equipped_weapon
            }
        )

        # Broadcast result to all players via WebSocket
        await broadcast_roll_result(session_id, result)
```

## Best Practices

1. **Always use DiceRoller for game rolls** - Don't use Python's `random.randint()` directly
2. **Save important rolls to database** - Provides transparency and history
3. **Use specific roll types** - `roll_attack()`, `roll_skill_check()`, etc. for better context
4. **Include metadata** - Store skill names, weapon types, etc. for better logs
5. **Check for criticals** - Always handle critical threats in combat
6. **Respect visibility** - Some rolls should be DM-only (secret checks)

## Validation

The service validates:
- Dice count: 1-100
- Dice sides: 2-1000
- Keep highest/lowest: Must be less than total dice count
- Notation format: Must match regex pattern

Invalid input raises `ValueError` with descriptive error messages.

## Thread Safety

The `DiceRoller` class uses Python's `random` module which is thread-safe after seeding. Each instance seeds on initialization for better randomness.

## Performance

- Parsing: O(1) - regex match
- Rolling: O(n) where n is number of dice
- Keep highest/lowest: O(n log n) due to sorting
- Database save: O(1) database insert

Typical roll + save operation: < 10ms
