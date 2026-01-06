"""
Quick test script for reference API endpoints.
"""
import sys
sys.path.insert(0, "C:\\MobileRPG20\\backend")

from app.data.pathfinder_srd import SPELLS, FEATS, EQUIPMENT, MONSTERS
from app.api.routes.reference import filter_spells, filter_feats, filter_equipment, filter_monsters


def test_spells():
    print("\n=== Testing Spells ===")

    # Test 1: Search by name
    results = filter_spells(SPELLS, search="fire")
    print(f"\nSearch 'fire': {len(results)} results")
    for spell in results:
        print(f"  - {spell['name']} ({spell['school']}, Level {spell['level']})")

    # Test 2: Filter by school
    results = filter_spells(SPELLS, school="Evocation")
    print(f"\nSchool 'Evocation': {len(results)} results")
    for spell in results[:5]:
        print(f"  - {spell['name']}")

    # Test 3: Filter by level
    results = filter_spells(SPELLS, level=1)
    print(f"\nLevel 1: {len(results)} results")
    for spell in results[:5]:
        print(f"  - {spell['name']}")

    # Test 4: Filter by class
    results = filter_spells(SPELLS, class_name="Wizard")
    print(f"\nClass 'Wizard': {len(results)} results")
    for spell in results[:5]:
        print(f"  - {spell['name']}")


def test_feats():
    print("\n=== Testing Feats ===")

    # Test 1: Search by name
    results = filter_feats(FEATS, search="weapon")
    print(f"\nSearch 'weapon': {len(results)} results")
    for feat in results:
        print(f"  - {feat['name']} ({feat['type']})")

    # Test 2: Filter by type
    results = filter_feats(FEATS, feat_type="Combat")
    print(f"\nType 'Combat': {len(results)} results")
    for feat in results[:5]:
        print(f"  - {feat['name']}")

    # Test 3: Filter by metamagic
    results = filter_feats(FEATS, feat_type="Metamagic")
    print(f"\nType 'Metamagic': {len(results)} results")
    for feat in results:
        print(f"  - {feat['name']}")


def test_equipment():
    print("\n=== Testing Equipment ===")

    # Test 1: Search by name
    results = filter_equipment(EQUIPMENT, search="sword")
    print(f"\nSearch 'sword': {len(results)} results")
    for item in results:
        print(f"  - {item['name']} ({item['category']}, {item['cost']})")

    # Test 2: Filter by category
    results = filter_equipment(EQUIPMENT, category="Weapon")
    print(f"\nCategory 'Weapon': {len(results)} results")
    for item in results[:5]:
        print(f"  - {item['name']} - {item['cost']}")

    # Test 3: Filter by armor
    results = filter_equipment(EQUIPMENT, category="Armor")
    print(f"\nCategory 'Armor': {len(results)} results")
    for item in results:
        print(f"  - {item['name']} - {item['cost']}")


def test_monsters():
    print("\n=== Testing Monsters ===")

    # Test 1: Search by name
    results = filter_monsters(MONSTERS, search="goblin")
    print(f"\nSearch 'goblin': {len(results)} results")
    for monster in results:
        print(f"  - {monster['name']} (CR {monster['cr']}, {monster['type']})")

    # Test 2: Filter by CR range
    results = filter_monsters(MONSTERS, cr_min=0, cr_max=1)
    print(f"\nCR 0-1: {len(results)} results")
    for monster in results[:5]:
        print(f"  - {monster['name']} (CR {monster['cr']})")

    # Test 3: Filter by type
    results = filter_monsters(MONSTERS, creature_type="Undead")
    print(f"\nType 'Undead': {len(results)} results")
    for monster in results:
        print(f"  - {monster['name']} (CR {monster['cr']})")

    # Test 4: Combined filters
    results = filter_monsters(MONSTERS, cr_max=3, creature_type="Humanoid")
    print(f"\nCR <= 3 and Type 'Humanoid': {len(results)} results")
    for monster in results:
        print(f"  - {monster['name']} (CR {monster['cr']})")


def test_data_integrity():
    print("\n=== Testing Data Integrity ===")
    print(f"Total Spells: {len(SPELLS)}")
    print(f"Total Feats: {len(FEATS)}")
    print(f"Total Equipment: {len(EQUIPMENT)}")
    print(f"Total Monsters: {len(MONSTERS)}")

    # Check spell structure
    if SPELLS:
        spell = SPELLS[0]
        print(f"\nSample Spell Structure:")
        print(f"  Keys: {list(spell.keys())}")

    # Check feat structure
    if FEATS:
        feat = FEATS[0]
        print(f"\nSample Feat Structure:")
        print(f"  Keys: {list(feat.keys())}")

    # Check equipment structure
    if EQUIPMENT:
        item = EQUIPMENT[0]
        print(f"\nSample Equipment Structure:")
        print(f"  Keys: {list(item.keys())}")

    # Check monster structure
    if MONSTERS:
        monster = MONSTERS[0]
        print(f"\nSample Monster Structure:")
        print(f"  Keys: {list(monster.keys())}")


if __name__ == "__main__":
    print("=" * 60)
    print("Pathfinder 1e Reference Library API Tests")
    print("=" * 60)

    test_data_integrity()
    test_spells()
    test_feats()
    test_equipment()
    test_monsters()

    print("\n" + "=" * 60)
    print("All tests completed successfully!")
    print("=" * 60)
