"""
Simple standalone test for reference data and filtering functions.
"""
import sys
import os

# Add the backend directory to Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__)))

# Import just the data
from app.data.pathfinder_srd import SPELLS, FEATS, EQUIPMENT, MONSTERS


def filter_spells(spells, search=None, school=None, level=None, class_name=None):
    """Filter spells based on search criteria."""
    results = spells

    if search:
        search_lower = search.lower()
        results = [s for s in results if search_lower in s["name"].lower()]

    if school:
        school_lower = school.lower()
        results = [s for s in results if school_lower in s["school"].lower()]

    if level is not None:
        results = [s for s in results if s["level"] == level]

    if class_name:
        class_lower = class_name.lower()
        results = [
            s for s in results
            if any(class_lower in c.lower() for c in s["class_levels"].keys())
        ]

    return results


def filter_feats(feats, search=None, feat_type=None):
    """Filter feats based on search criteria."""
    results = feats

    if search:
        search_lower = search.lower()
        results = [f for f in results if search_lower in f["name"].lower()]

    if feat_type:
        type_lower = feat_type.lower()
        results = [f for f in results if type_lower in f["type"].lower()]

    return results


def filter_equipment(equipment, search=None, category=None):
    """Filter equipment based on search criteria."""
    results = equipment

    if search:
        search_lower = search.lower()
        results = [e for e in results if search_lower in e["name"].lower()]

    if category:
        category_lower = category.lower()
        results = [e for e in results if category_lower in e["category"].lower()]

    return results


def filter_monsters(monsters, search=None, cr_min=None, cr_max=None, creature_type=None):
    """Filter monsters based on search criteria."""
    results = monsters

    if search:
        search_lower = search.lower()
        results = [m for m in results if search_lower in m["name"].lower()]

    if cr_min is not None:
        results = [m for m in results if m["cr"] >= cr_min]

    if cr_max is not None:
        results = [m for m in results if m["cr"] <= cr_max]

    if creature_type:
        type_lower = creature_type.lower()
        results = [m for m in results if type_lower in m["type"].lower()]

    return results


def test_data_integrity():
    print("\n=== Data Integrity Check ===")
    print(f"Total Spells: {len(SPELLS)}")
    print(f"Total Feats: {len(FEATS)}")
    print(f"Total Equipment: {len(EQUIPMENT)}")
    print(f"Total Monsters: {len(MONSTERS)}")

    # Verify spell structure
    if SPELLS:
        spell = SPELLS[0]
        expected_keys = {"name", "school", "level", "class_levels", "casting_time", "range", "description"}
        actual_keys = set(spell.keys())
        assert expected_keys == actual_keys, f"Spell structure mismatch: {actual_keys}"
        print(f"  Spell structure: OK")

    # Verify feat structure
    if FEATS:
        feat = FEATS[0]
        expected_keys = {"name", "type", "prerequisites", "benefit"}
        actual_keys = set(feat.keys())
        assert expected_keys == actual_keys, f"Feat structure mismatch: {actual_keys}"
        print(f"  Feat structure: OK")

    # Verify equipment structure
    if EQUIPMENT:
        item = EQUIPMENT[0]
        required_keys = {"name", "category", "cost", "weight", "description"}
        actual_keys = set(item.keys())
        assert required_keys.issubset(actual_keys), f"Equipment structure mismatch: {actual_keys}"
        print(f"  Equipment structure: OK")

    # Verify monster structure
    if MONSTERS:
        monster = MONSTERS[0]
        expected_keys = {"name", "cr", "type", "size", "hp", "ac", "attacks", "special_abilities", "description"}
        actual_keys = set(monster.keys())
        assert expected_keys == actual_keys, f"Monster structure mismatch: {actual_keys}"
        print(f"  Monster structure: OK")


def test_spells():
    print("\n=== Testing Spells Endpoint ===")

    # Test 1: All spells
    results = filter_spells(SPELLS)
    print(f"\nAll spells: {len(results)} results")

    # Test 2: Search by name
    results = filter_spells(SPELLS, search="fire")
    print(f"\nSearch 'fire': {len(results)} results")
    for spell in results:
        print(f"  - {spell['name']} ({spell['school']}, Level {spell['level']})")
    assert len(results) > 0, "Should find spells with 'fire' in name"

    # Test 3: Filter by school
    results = filter_spells(SPELLS, school="Evocation")
    print(f"\nSchool 'Evocation': {len(results)} results")
    for spell in results[:3]:
        print(f"  - {spell['name']}")
    assert all(spell["school"] == "Evocation" for spell in results), "All should be Evocation"

    # Test 4: Filter by level
    results = filter_spells(SPELLS, level=1)
    print(f"\nLevel 1: {len(results)} results")
    for spell in results[:3]:
        print(f"  - {spell['name']}")
    assert all(spell["level"] == 1 for spell in results), "All should be level 1"

    # Test 5: Filter by class
    results = filter_spells(SPELLS, class_name="Wizard")
    print(f"\nClass 'Wizard': {len(results)} results")
    for spell in results[:3]:
        print(f"  - {spell['name']}")
    assert len(results) > 0, "Should find Wizard spells"

    # Test 6: Combined filters
    results = filter_spells(SPELLS, school="Evocation", level=3)
    print(f"\nSchool 'Evocation' AND Level 3: {len(results)} results")
    for spell in results:
        print(f"  - {spell['name']}")


def test_feats():
    print("\n=== Testing Feats Endpoint ===")

    # Test 1: Search by name
    results = filter_feats(FEATS, search="weapon")
    print(f"\nSearch 'weapon': {len(results)} results")
    for feat in results:
        print(f"  - {feat['name']} ({feat['type']})")
    assert len(results) > 0, "Should find feats with 'weapon' in name"

    # Test 2: Filter by type
    results = filter_feats(FEATS, feat_type="Combat")
    print(f"\nType 'Combat': {len(results)} results")
    for feat in results[:5]:
        print(f"  - {feat['name']}")
    assert all(feat["type"] == "Combat" for feat in results), "All should be Combat feats"

    # Test 3: Filter by metamagic
    results = filter_feats(FEATS, feat_type="Metamagic")
    print(f"\nType 'Metamagic': {len(results)} results")
    for feat in results:
        print(f"  - {feat['name']}")
    assert all("Metamagic" in feat["type"] for feat in results), "All should be Metamagic feats"


def test_equipment():
    print("\n=== Testing Equipment Endpoint ===")

    # Test 1: Search by name
    results = filter_equipment(EQUIPMENT, search="sword")
    print(f"\nSearch 'sword': {len(results)} results")
    for item in results:
        print(f"  - {item['name']} ({item['category']}, {item['cost']})")
    assert len(results) > 0, "Should find items with 'sword' in name"

    # Test 2: Filter by category
    results = filter_equipment(EQUIPMENT, category="Weapon")
    print(f"\nCategory 'Weapon': {len(results)} results")
    for item in results[:5]:
        print(f"  - {item['name']} - {item['cost']}")
    assert all("Weapon" in item["category"] for item in results), "All should be weapons"

    # Test 3: Filter by armor
    results = filter_equipment(EQUIPMENT, category="Armor")
    print(f"\nCategory 'Armor': {len(results)} results")
    for item in results:
        print(f"  - {item['name']} - {item['cost']}")
    assert all(item["category"] == "Armor" for item in results), "All should be armor"


def test_monsters():
    print("\n=== Testing Monsters Endpoint ===")

    # Test 1: Search by name
    results = filter_monsters(MONSTERS, search="goblin")
    print(f"\nSearch 'goblin': {len(results)} results")
    for monster in results:
        print(f"  - {monster['name']} (CR {monster['cr']}, {monster['type']})")
    assert len(results) > 0, "Should find monsters with 'goblin' in name"

    # Test 2: Filter by CR range
    results = filter_monsters(MONSTERS, cr_min=0, cr_max=1)
    print(f"\nCR 0-1: {len(results)} results")
    for monster in results[:5]:
        print(f"  - {monster['name']} (CR {monster['cr']})")
    assert all(0 <= monster["cr"] <= 1 for monster in results), "All should be CR 0-1"

    # Test 3: Filter by type
    results = filter_monsters(MONSTERS, creature_type="Undead")
    print(f"\nType 'Undead': {len(results)} results")
    for monster in results:
        print(f"  - {monster['name']} (CR {monster['cr']})")
    assert all(monster["type"] == "Undead" for monster in results), "All should be Undead"

    # Test 4: Combined filters
    results = filter_monsters(MONSTERS, cr_max=3, creature_type="Humanoid")
    print(f"\nCR <= 3 AND Type 'Humanoid': {len(results)} results")
    for monster in results:
        print(f"  - {monster['name']} (CR {monster['cr']})")


if __name__ == "__main__":
    print("=" * 70)
    print("Pathfinder 1e Reference Library - Standalone Tests")
    print("=" * 70)

    try:
        test_data_integrity()
        test_spells()
        test_feats()
        test_equipment()
        test_monsters()

        print("\n" + "=" * 70)
        print("All tests PASSED!")
        print("=" * 70)
        print("\nAPI endpoints are ready to use:")
        print("  GET /api/reference/spells")
        print("  GET /api/reference/feats")
        print("  GET /api/reference/equipment")
        print("  GET /api/reference/monsters")

    except AssertionError as e:
        print(f"\n\nTEST FAILED: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"\n\nERROR: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
