"""
Dice Rolling Service - Usage Examples

This file demonstrates how to use the DiceRoller service for Pathfinder 1e gameplay.
"""

from app.services.game.dice import DiceRoller, DiceResult, quick_roll


def example_basic_rolls():
    """Basic dice rolling examples."""
    print("=" * 60)
    print("BASIC DICE ROLLS")
    print("=" * 60)

    roller = DiceRoller()

    # Simple d20 roll
    result = roller.roll("1d20")
    print(f"\n1. Simple d20: {result}")

    # d20 with modifier
    result = roller.roll("1d20+5")
    print(f"\n2. Attack roll (1d20+5): {result}")

    # Damage roll
    result = roller.roll("2d6+3")
    print(f"\n3. Damage roll (2d6+3): {result}")

    # Negative modifier
    result = roller.roll("1d8-1")
    print(f"\n4. Damage with penalty (1d8-1): {result}")


def example_critical_rolls():
    """Examples showing critical success and failure detection."""
    print("\n" + "=" * 60)
    print("CRITICAL SUCCESS/FAILURE DETECTION")
    print("=" * 60)

    roller = DiceRoller()

    print("\nRolling 1d20+5 multiple times to demonstrate criticals:")
    for i in range(5):
        result = roller.roll("1d20+5")
        print(f"\nRoll {i+1}: {result}")


def example_keep_highest():
    """Examples of keeping highest/lowest dice."""
    print("\n" + "=" * 60)
    print("KEEP HIGHEST/LOWEST (Character Creation)")
    print("=" * 60)

    roller = DiceRoller()

    # Standard ability score rolling
    result = roller.roll("4d6kh3")
    print(f"\n1. Ability score (4d6 keep highest 3): {result}")
    print(f"   All rolls: {result.rolls}")
    print(f"   Kept: {result.kept_rolls}")
    print(f"   Dropped: {result.dropped_rolls}")

    # Keep lowest (unusual but supported)
    result = roller.roll("4d6kl1")
    print(f"\n2. Keep lowest (4d6 keep lowest 1): {result}")
    print(f"   All rolls: {result.rolls}")
    print(f"   Kept: {result.kept_rolls}")


def example_attack_roll():
    """Example of a complete attack roll."""
    print("\n" + "=" * 60)
    print("ATTACK ROLL EXAMPLE")
    print("=" * 60)

    roller = DiceRoller()

    # Fighter with BAB +5, STR +3, +1 longsword attacking AC 17
    print("\nFighter attacks with +1 longsword:")
    print("  BAB: +5")
    print("  STR modifier: +3")
    print("  Weapon bonus: +1")
    print("  Target AC: 17")
    print("  Damage: 1d8+3 (longsword + STR)")

    result = roller.roll_attack(
        bab=5,
        ability_modifier=3,
        target_ac=17,
        weapon_bonus=1,
        damage_dice="1d8",
        damage_bonus=3
    )

    print(f"\nAttack Roll: {result['attack_roll']}")
    print(f"Hit: {result['hit']}")

    if result['critical_threat']:
        print("★ CRITICAL THREAT! Roll to confirm! ★")

    if result['hit']:
        print(f"Damage Roll: {result['damage_roll']}")
        print(f"Total Damage: {result['total_damage']} HP")
    else:
        print("Attack missed!")


def example_skill_check():
    """Example of skill checks."""
    print("\n" + "=" * 60)
    print("SKILL CHECK EXAMPLES")
    print("=" * 60)

    roller = DiceRoller()

    # Perception check
    print("\n1. Perception Check:")
    print("   Skill modifier: +7 (4 ranks + 3 WIS)")
    print("   DC: 15")

    result = roller.roll_skill_check(
        skill_modifier=7,
        dc=15,
        skill_name="Perception"
    )

    print(f"\n   Roll: {result['roll']}")
    print(f"   Success: {result['success']}")
    print(f"   Margin: {result['margin']:+d}")

    # Stealth check with penalty
    print("\n2. Stealth Check (in armor):")
    print("   Skill modifier: +3 (5 ranks - 2 armor penalty)")
    print("   DC: 20")

    result = roller.roll_skill_check(
        skill_modifier=3,
        dc=20,
        skill_name="Stealth"
    )

    print(f"\n   Roll: {result['roll']}")
    print(f"   Success: {result['success']}")
    print(f"   Margin: {result['margin']:+d}")


def example_saving_throw():
    """Example of saving throws."""
    print("\n" + "=" * 60)
    print("SAVING THROW EXAMPLES")
    print("=" * 60)

    roller = DiceRoller()

    saves = [
        ("Fortitude", 8, 16, "Poison"),
        ("Reflex", 5, 14, "Fireball"),
        ("Will", 3, 18, "Charm Person")
    ]

    for save_type, bonus, dc, threat in saves:
        print(f"\n{save_type} save vs {threat} (DC {dc}):")
        print(f"  Save bonus: +{bonus}")

        result = roller.roll_saving_throw(
            save_bonus=bonus,
            dc=dc,
            save_type=save_type
        )

        print(f"  Roll: {result['roll']}")
        print(f"  Success: {result['success']}")
        print(f"  Margin: {result['margin']:+d}")


def example_initiative():
    """Example of initiative rolls."""
    print("\n" + "=" * 60)
    print("INITIATIVE ROLLS")
    print("=" * 60)

    roller = DiceRoller()

    party = [
        ("Fighter", 1),
        ("Rogue", 4),
        ("Wizard", 2),
        ("Cleric", 0)
    ]

    print("\nCombat begins! Rolling initiative:")

    initiatives = []
    for name, dex_mod in party:
        result = roller.roll_initiative(dex_modifier=dex_mod)
        initiatives.append((name, result['initiative'], result['roll']))
        print(f"  {name} (DEX {dex_mod:+d}): {result['roll']}")

    # Sort by initiative
    initiatives.sort(key=lambda x: x[1], reverse=True)

    print("\nInitiative Order:")
    for i, (name, init, _) in enumerate(initiatives, 1):
        print(f"  {i}. {name} ({init})")


def example_damage_rolls():
    """Example of various damage rolls."""
    print("\n" + "=" * 60)
    print("DAMAGE ROLL EXAMPLES")
    print("=" * 60)

    roller = DiceRoller()

    weapons = [
        ("Dagger", "1d4", 2),
        ("Longsword", "1d8", 4),
        ("Greatsword", "2d6", 6),
        ("Fireball", "8d6", 0),
    ]

    for weapon, dice, bonus in weapons:
        result = roller.roll_damage(dice_notation=dice, bonus=bonus)
        bonus_str = f"+{bonus}" if bonus > 0 else ""
        print(f"\n{weapon} ({dice}{bonus_str}): {result['roll']}")
        print(f"  Total Damage: {result['total_damage']} HP")


def example_ability_scores():
    """Example of rolling ability scores for character creation."""
    print("\n" + "=" * 60)
    print("CHARACTER CREATION - ABILITY SCORES")
    print("=" * 60)

    roller = DiceRoller()

    methods = [
        ("Standard (4d6 keep highest 3)", "4d6kh3"),
        ("Classic (3d6)", "3d6"),
        ("Heroic (2d6+6)", "2d6+6")
    ]

    for method_name, notation in methods:
        print(f"\n{method_name}:")
        scores = roller.roll_ability_scores(method=notation)

        # Calculate point buy equivalent
        total = sum(scores.values())
        average = total / 6

        print(f"  STR: {scores['str']}")
        print(f"  DEX: {scores['dex']}")
        print(f"  CON: {scores['con']}")
        print(f"  INT: {scores['int']}")
        print(f"  WIS: {scores['wis']}")
        print(f"  CHA: {scores['cha']}")
        print(f"  Total: {total} (Average: {average:.1f})")


def example_multiple_rolls():
    """Example of rolling multiple dice at once."""
    print("\n" + "=" * 60)
    print("MULTIPLE ROLLS AT ONCE")
    print("=" * 60)

    roller = DiceRoller()

    notations = ["1d20+5", "1d8+3", "2d6", "1d4+1"]

    print("\nRolling attack, damage, and iterative attacks:")
    results = roller.roll_multiple(notations)

    labels = ["Primary attack", "Primary damage", "Off-hand attack", "Off-hand damage"]

    for label, result in zip(labels, results):
        print(f"  {label}: {result}")


def example_quick_roll():
    """Example of quick rolls without database tracking."""
    print("\n" + "=" * 60)
    print("QUICK ROLLS (No Database)")
    print("=" * 60)

    print("\nUsing quick_roll() for one-off rolls:")

    result = quick_roll("1d20+5")
    print(f"  Quick attack: {result}")

    result = quick_roll("2d6+3")
    print(f"  Quick damage: {result}")


def run_all_examples():
    """Run all examples."""
    example_basic_rolls()
    example_critical_rolls()
    example_keep_highest()
    example_attack_roll()
    example_skill_check()
    example_saving_throw()
    example_initiative()
    example_damage_rolls()
    example_ability_scores()
    example_multiple_rolls()
    example_quick_roll()

    print("\n" + "=" * 60)
    print("EXAMPLES COMPLETE")
    print("=" * 60)


if __name__ == "__main__":
    run_all_examples()
