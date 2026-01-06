# Pathfinder 1e Reference Library API

## Overview

The Reference Library API provides access to Pathfinder 1e SRD data including spells, feats, equipment, and monsters. This MVP version uses hardcoded data that will later be replaced with database lookups.

## Endpoints

### Spells

**GET** `/api/reference/spells`

Search and filter Pathfinder spells.

**Query Parameters:**
- `search` (optional): Search by spell name (case-insensitive)
- `school` (optional): Filter by school (Evocation, Conjuration, Abjuration, etc.)
- `level` (optional): Filter by spell level (0-9)
- `class_name` (optional): Filter by class (Wizard, Cleric, Sorcerer, etc.)

**Examples:**

```bash
# Get all spells
GET /api/reference/spells

# Search for spells with "fire" in the name
GET /api/reference/spells?search=fire

# Get all Evocation spells
GET /api/reference/spells?school=Evocation

# Get all 1st level spells
GET /api/reference/spells?level=1

# Get all Wizard spells
GET /api/reference/spells?class_name=Wizard

# Get 3rd level Evocation spells
GET /api/reference/spells?school=Evocation&level=3
```

**Response:**
```json
{
  "spells": [
    {
      "name": "Fireball",
      "school": "Evocation",
      "level": 3,
      "class_levels": {"Sorcerer": 3, "Wizard": 3},
      "casting_time": "1 standard action",
      "range": "Long (400 ft. + 40 ft./level)",
      "description": "Explodes dealing 1d6 fire damage per caster level..."
    }
  ],
  "count": 1
}
```

### Feats

**GET** `/api/reference/feats`

Search and filter Pathfinder feats.

**Query Parameters:**
- `search` (optional): Search by feat name (case-insensitive)
- `type` (optional): Filter by feat type (Combat, Metamagic, General, etc.)

**Examples:**

```bash
# Get all feats
GET /api/reference/feats

# Search for feats with "weapon" in the name
GET /api/reference/feats?search=weapon

# Get all Combat feats
GET /api/reference/feats?type=Combat

# Get all Metamagic feats
GET /api/reference/feats?type=Metamagic
```

**Response:**
```json
{
  "feats": [
    {
      "name": "Power Attack",
      "type": "Combat",
      "prerequisites": "Str 13, BAB +1",
      "benefit": "Take -1 penalty on melee attack rolls to gain +2 bonus on melee damage rolls..."
    }
  ],
  "count": 1
}
```

### Equipment

**GET** `/api/reference/equipment`

Search and filter Pathfinder equipment.

**Query Parameters:**
- `search` (optional): Search by item name (case-insensitive)
- `category` (optional): Filter by category (Weapon, Armor, Shield, Gear, etc.)

**Examples:**

```bash
# Get all equipment
GET /api/reference/equipment

# Search for items with "sword" in the name
GET /api/reference/equipment?search=sword

# Get all weapons
GET /api/reference/equipment?category=Weapon

# Get all armor
GET /api/reference/equipment?category=Armor

# Get adventuring gear
GET /api/reference/equipment?category=Gear
```

**Response:**
```json
{
  "equipment": [
    {
      "name": "Longsword",
      "category": "Weapon",
      "subcategory": "Martial Melee",
      "cost": "15 gp",
      "weight": "4 lbs",
      "description": "Damage: 1d8 (slashing). Critical: 19-20/x2. One-handed weapon."
    }
  ],
  "count": 1
}
```

### Monsters

**GET** `/api/reference/monsters`

Search and filter Pathfinder monsters.

**Query Parameters:**
- `search` (optional): Search by monster name (case-insensitive)
- `cr_min` (optional): Minimum Challenge Rating (0+)
- `cr_max` (optional): Maximum Challenge Rating (0+)
- `type` (optional): Filter by creature type (Humanoid, Undead, Animal, etc.)

**Examples:**

```bash
# Get all monsters
GET /api/reference/monsters

# Search for monsters with "goblin" in the name
GET /api/reference/monsters?search=goblin

# Get low-CR monsters (CR 0-1)
GET /api/reference/monsters?cr_min=0&cr_max=1

# Get all Undead creatures
GET /api/reference/monsters?type=Undead

# Get medium-challenge Humanoid creatures
GET /api/reference/monsters?cr_max=3&type=Humanoid
```

**Response:**
```json
{
  "monsters": [
    {
      "name": "Goblin",
      "cr": 0.33,
      "type": "Humanoid",
      "size": "Small",
      "hp": 6,
      "ac": 16,
      "attacks": "Shortsword +2 (1d4/19-20)",
      "special_abilities": "Darkvision 60 ft., +4 Stealth",
      "description": "Small, cruel humanoids that live in dark places."
    }
  ],
  "count": 1
}
```

## Data Statistics

Current MVP dataset includes:
- **30 Spells** - Common spells from levels 0-6
- **30 Feats** - Popular Combat, General, and Metamagic feats
- **30 Equipment items** - Weapons, armor, and adventuring gear
- **20 Monsters** - Low to medium CR creatures (CR 0.25 to 5)

## Frontend Integration

Use these endpoints in your frontend to provide reference lookups:

```javascript
// Search for spells
const searchSpells = async (searchTerm) => {
  const response = await fetch(
    `/api/reference/spells?search=${encodeURIComponent(searchTerm)}`
  );
  const data = await response.json();
  return data.spells;
};

// Get low-CR monsters for encounter planning
const getLowCRMonsters = async () => {
  const response = await fetch('/api/reference/monsters?cr_max=2');
  const data = await response.json();
  return data.monsters;
};

// Get Combat feats for character building
const getCombatFeats = async () => {
  const response = await fetch('/api/reference/feats?type=Combat');
  const data = await response.json();
  return data.feats;
};
```

## Future Enhancements

In future versions, this API will be enhanced with:
- Full SRD database with thousands of entries
- Advanced search (fuzzy matching, partial matches)
- Pagination for large result sets
- Sorting options (alphabetical, by level/CR, etc.)
- Detailed filtering (damage type, spell components, etc.)
- Bookmarking/favorites system
- Custom content support

## Testing

Run the test suite to verify functionality:

```bash
cd backend
python test_reference_simple.py
```

All tests should pass, confirming:
- Data integrity (30 spells, 30 feats, 30 equipment, 20 monsters)
- Search functionality (case-insensitive name search)
- Filtering functionality (all query parameters work correctly)
- Combined filters (multiple filters work together)

## API Documentation

The full API documentation with interactive testing is available at:
- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

These provide interactive API explorers where you can test endpoints directly.
