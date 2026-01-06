#!/usr/bin/env python
"""
Quick validation script for character creation templates.
Run this to verify Quick Start templates are correctly structured.
"""

from app.api.routes.characters import QUICK_START_TEMPLATES


def validate_template(archetype: str, template: dict) -> bool:
    """Validate a Quick Start template has all required fields."""
    required_fields = [
        "race", "class_", "strength", "dexterity", "constitution",
        "intelligence", "wisdom", "charisma", "hp_max", "ac_total",
        "base_attack_bonus", "fortitude_save", "reflex_save", "will_save"
    ]

    for field in required_fields:
        if field not in template:
            print(f"[FAIL] {archetype}: Missing field '{field}'")
            return False

    # Validate ability scores are in reasonable range
    abilities = ["strength", "dexterity", "constitution", "intelligence", "wisdom", "charisma"]
    for ability in abilities:
        score = template[ability]
        if score < 1 or score > 20:
            print(f"[FAIL] {archetype}: {ability} score {score} out of range (1-20)")
            return False

    # Validate HP is positive
    if template["hp_max"] < 1:
        print(f"[FAIL] {archetype}: hp_max must be positive")
        return False

    # Validate AC is positive
    if template["ac_total"] < 1:
        print(f"[FAIL] {archetype}: ac_total must be positive")
        return False

    # Calculate total point buy (rough check)
    total_points = sum(template[ability] for ability in abilities)
    expected_total = 72  # 6 abilities * 12 average
    if abs(total_points - expected_total) > 10:
        print(f"[WARN] {archetype}: Total ability score {total_points} (expected ~{expected_total})")

    print(f"[PASS] {archetype}: Template valid")
    print(f"   Race: {template['race']}, Class: {template['class_']}")
    print(f"   HP: {template['hp_max']}, AC: {template['ac_total']}, BAB: {template['base_attack_bonus']}")
    print(f"   Saves: Fort +{template['fortitude_save']}, Ref +{template['reflex_save']}, Will +{template['will_save']}")
    print(f"   Stats: STR {template['strength']}, DEX {template['dexterity']}, CON {template['constitution']}, INT {template['intelligence']}, WIS {template['wisdom']}, CHA {template['charisma']}")
    print()

    return True


def main():
    """Validate all Quick Start templates."""
    print("=" * 60)
    print("CHARACTER CREATION TEMPLATE VALIDATION")
    print("=" * 60)
    print()

    all_valid = True
    for archetype, template in QUICK_START_TEMPLATES.items():
        if not validate_template(archetype, template):
            all_valid = False

    print("=" * 60)
    if all_valid:
        print("[SUCCESS] ALL TEMPLATES VALID")
    else:
        print("[ERROR] SOME TEMPLATES HAVE ERRORS")
    print("=" * 60)
    print()

    # Print summary
    print("ARCHETYPE SUMMARY:")
    print("-" * 60)
    for archetype in QUICK_START_TEMPLATES:
        template = QUICK_START_TEMPLATES[archetype]
        print(f"{archetype.upper():8} | {template['race']:8} {template['class_']:8} | HP:{template['hp_max']:2} AC:{template['ac_total']:2} | Stats: {template['strength']:2}/{template['dexterity']:2}/{template['constitution']:2}/{template['intelligence']:2}/{template['wisdom']:2}/{template['charisma']:2}")
    print("-" * 60)


if __name__ == "__main__":
    main()
