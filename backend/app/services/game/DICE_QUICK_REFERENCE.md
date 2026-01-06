# Dice Roller Quick Reference

## Import
```python
from app.services.game.dice import DiceRoller, quick_roll
```

## Quick Start
```python
# Without database
result = quick_roll("1d20+5")
print(result.total)  # 23

# With database
roller = DiceRoller(db=db_session)
result = roller.roll("1d20+5")
```

## Dice Notation

| Notation | Description |
|----------|-------------|
| `1d20` | Roll 1 twenty-sided die |
| `2d6` | Roll 2 six-sided dice |
| `1d20+5` | Roll 1d20, add 5 |
| `2d6-2` | Roll 2d6, subtract 2 |
| `4d6kh3` | Roll 4d6, keep highest 3 |
| `4d6kl1` | Roll 4d6, keep lowest 1 |
| `3d6kh2+4` | Roll 3d6, keep highest 2, add 4 |

## Common Rolls

### Attack Roll
```python
result = roller.roll_attack(
    bab=5,                    # Base Attack Bonus
    ability_modifier=3,       # STR or DEX
    target_ac=17,            # Target AC
    weapon_bonus=1,          # +1 weapon
    damage_dice="1d8",       # Weapon damage
    damage_bonus=3           # STR to damage
)

if result['hit']:
    print(f"Hit! {result['total_damage']} damage")
    if result['critical_threat']:
        print("Critical threat! Confirm!")
```

### Skill Check
```python
result = roller.roll_skill_check(
    skill_modifier=7,        # Total modifier
    dc=15,                   # Difficulty
    skill_name="Perception"
)

print(f"{result['skill_name']}: {result['roll'].total}")
print(f"Success: {result['success']}, Margin: {result['margin']:+d}")
```

### Saving Throw
```python
result = roller.roll_saving_throw(
    save_bonus=5,
    dc=14,
    save_type="Fortitude"
)

print(f"Save: {result['success']}")
```

### Initiative
```python
result = roller.roll_initiative(dex_modifier=3)
print(f"Initiative: {result['initiative']}")
```

### Damage
```python
result = roller.roll_damage("2d6", bonus=4)
print(f"Damage: {result['total_damage']}")
```

### Ability Scores
```python
scores = roller.roll_ability_scores(method="4d6kh3")
# Returns: {'str': 14, 'dex': 12, 'con': 16, ...}
```

## DiceResult Properties

```python
result = roller.roll("1d20+5")

result.dice                 # "1d20+5"
result.rolls               # [15]
result.modifier            # 5
result.total               # 20
result.is_critical_success # False
result.is_critical_failure # False
result.kept_rolls          # None (or list for keep highest/lowest)
result.dropped_rolls       # None (or list for keep highest/lowest)
```

## Save to Database
```python
roller = DiceRoller(db=db_session)
result = roller.roll("1d20+5")

saved = roller.save_roll(
    dice_result=result,
    roll_type="skill_check",
    session_id=session_id,
    player_id=player_id,
    character_id=character_id,
    target_dc=15,
    success=True,
    visibility="public",
    metadata={"skill_name": "Perception"}
)
```

## Multiple Rolls
```python
results = roller.roll_multiple([
    "1d20+11",  # Primary attack
    "1d20+6",   # Iterative 1
    "1d20+1"    # Iterative 2
])

for i, r in enumerate(results, 1):
    print(f"Attack {i}: {r.total}")
```

## Complete Combat Example
```python
# Attack
attack = roller.roll_attack(
    bab=5, ability_modifier=3, target_ac=15,
    damage_dice="1d8", damage_bonus=3
)

if attack['hit']:
    print(f"Hit! {attack['total_damage']} damage")

    # Check for critical
    if attack['critical_threat']:
        confirm = roller.roll_attack(
            bab=5, ability_modifier=3, target_ac=15
        )

        if confirm['hit']:
            # Roll additional damage
            extra = roller.roll_damage("1d8", bonus=3)
            total = attack['total_damage'] + extra['total_damage']
            print(f"CRITICAL! {total} total damage!")
```

## Pathfinder Rules

### Critical Hits
- Natural 20 on attack roll = critical threat
- Roll to confirm vs target AC
- If confirm hits, double damage dice (not modifiers)

### Natural 1 and 20 on Saves
- Natural 1 always fails
- Natural 20 always succeeds

### Keep Highest (4d6kh3)
- Used for ability score generation
- Roll 4d6, keep highest 3
- Standard Pathfinder character creation

## Error Handling
```python
try:
    result = roller.roll("1d20+5")
except ValueError as e:
    print(f"Invalid notation: {e}")
```

## Roll Types
- `"attack"` - Attack rolls
- `"skill_check"` - Skill checks
- `"saving_throw"` - Fortitude/Reflex/Will
- `"initiative"` - Initiative rolls
- `"damage"` - Damage rolls
- `"generic"` - Other rolls

## Visibility Options
- `"public"` - Everyone sees (default)
- `"dm_only"` - Only DM sees
- `"private"` - Only player sees

## Common Patterns

### Full Attack Sequence
```python
attacks = ["1d20+11", "1d20+6", "1d20+1"]
attack_rolls = roller.roll_multiple(attacks)

for i, attack_roll in enumerate(attack_rolls, 1):
    if attack_roll.total >= target_ac:
        damage = roller.roll_damage("1d8", bonus=3)
        print(f"Attack {i} hits for {damage['total_damage']} damage")
```

### Skill Challenge
```python
skills = [
    ("Perception", 7, 15),
    ("Stealth", 5, 18),
    ("Climb", 4, 12)
]

for skill, mod, dc in skills:
    result = roller.roll_skill_check(mod, dc, skill)
    status = "✓" if result['success'] else "✗"
    print(f"{status} {skill}: {result['roll'].total} vs DC {dc}")
```

### Initiative Order
```python
party = [
    ("Fighter", 1),
    ("Rogue", 4),
    ("Wizard", 2)
]

initiatives = []
for name, dex_mod in party:
    result = roller.roll_initiative(dex_modifier=dex_mod)
    initiatives.append((name, result['initiative']))

# Sort by initiative (highest first)
initiatives.sort(key=lambda x: x[1], reverse=True)

print("Initiative order:")
for name, init in initiatives:
    print(f"  {name}: {init}")
```

## Tips

1. Always use `DiceRoller` for game rolls (don't use Python's random directly)
2. Save important rolls to database for transparency
3. Use specific roll methods (`roll_attack`, `roll_skill_check`) for better context
4. Include metadata for better roll history
5. Check for critical threats on attack rolls
6. Natural 1 and 20 have special meaning on saves
