# Character Management API Examples

## Overview

The character management system supports both **Quick Start** mode (instant character creation with pre-built templates) and **Full Creation** mode (custom character with manual stat allocation).

**Key Features:**
- Max 2 characters per player
- 4 Quick Start archetypes: Fighter, Wizard, Rogue, Cleric
- Full CRUD operations with authorization
- Automatic level-up calculations
- Proper HTTP status codes (201, 404, 403)

---

## Endpoints

### 1. GET /api/characters
**Description:** List all characters for the authenticated player (max 2)

**Authentication:** Required (Bearer token)

**Response:**
```json
[
  {
    "id": "550e8400-e29b-41d4-a716-446655440000",
    "name": "Thorin Oakenshield",
    "race": "Dwarf",
    "class": "Fighter",
    "level": 1,
    "current_hp": 12,
    "max_hp": 12,
    "is_alive": true
  }
]
```

---

### 2. POST /api/characters (Quick Start Mode)
**Description:** Create a character using Quick Start template

**Authentication:** Required (Bearer token)

**Request Body:**
```json
{
  "archetype": "fighter",
  "name": "Bjorn Ironsides",
  "gender": "male"
}
```

**Available Archetypes:**
- `fighter`: STR 16, DEX 14, CON 14, INT 10, WIS 12, CHA 10, HP 12, AC 16
- `wizard`: STR 8, DEX 14, CON 12, INT 16, WIS 14, CHA 10, HP 6, AC 12
- `rogue`: STR 10, DEX 16, CON 12, INT 14, WIS 12, CHA 14, HP 8, AC 14
- `cleric`: STR 14, DEX 10, CON 14, INT 10, WIS 16, CHA 12, HP 10, AC 16

**Response (201 Created):**
```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "player_id": "660e8400-e29b-41d4-a716-446655440000",
  "name": "Bjorn Ironsides",
  "race": "Human",
  "class": "Fighter",
  "level": 1,
  "strength": 16,
  "dexterity": 14,
  "constitution": 14,
  "intelligence": 10,
  "wisdom": 12,
  "charisma": 10,
  "current_hp": 12,
  "max_hp": 12,
  "armor_class": 16,
  "background": null,
  "alignment": null,
  "experience": 0,
  "is_alive": true,
  "created_at": "2024-01-15T10:30:00Z",
  "updated_at": "2024-01-15T10:30:00Z"
}
```

---

### 3. POST /api/characters (Full Creation Mode)
**Description:** Create a character with custom stats

**Authentication:** Required (Bearer token)

**Request Body:**
```json
{
  "name": "Gandalf the Grey",
  "race": "Human",
  "class": "Wizard",
  "level": 1,
  "strength": 8,
  "dexterity": 14,
  "constitution": 12,
  "intelligence": 16,
  "wisdom": 14,
  "charisma": 10,
  "max_hp": 6,
  "armor_class": 12,
  "background": "A wise wanderer seeking ancient knowledge",
  "alignment": "Neutral Good"
}
```

**Response (201 Created):**
```json
{
  "id": "770e8400-e29b-41d4-a716-446655440000",
  "player_id": "660e8400-e29b-41d4-a716-446655440000",
  "name": "Gandalf the Grey",
  "race": "Human",
  "class": "Wizard",
  "level": 1,
  "strength": 8,
  "dexterity": 14,
  "constitution": 12,
  "intelligence": 16,
  "wisdom": 14,
  "charisma": 10,
  "current_hp": 6,
  "max_hp": 6,
  "armor_class": 12,
  "background": "A wise wanderer seeking ancient knowledge",
  "alignment": "Neutral Good",
  "experience": 0,
  "is_alive": true,
  "created_at": "2024-01-15T11:00:00Z",
  "updated_at": "2024-01-15T11:00:00Z"
}
```

**Error Response (400 - Max Characters Exceeded):**
```json
{
  "detail": "Maximum 2 characters per player. Delete an existing character first."
}
```

---

### 4. GET /api/characters/{character_id}
**Description:** Get detailed information about a specific character

**Authentication:** Required (Bearer token, must own the character)

**Response (200 OK):**
```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "player_id": "660e8400-e29b-41d4-a716-446655440000",
  "name": "Thorin Oakenshield",
  "race": "Dwarf",
  "class": "Fighter",
  "level": 2,
  "strength": 16,
  "dexterity": 14,
  "constitution": 14,
  "intelligence": 10,
  "wisdom": 12,
  "charisma": 10,
  "current_hp": 20,
  "max_hp": 20,
  "armor_class": 16,
  "background": null,
  "alignment": null,
  "experience": 1500,
  "is_alive": true,
  "created_at": "2024-01-15T10:30:00Z",
  "updated_at": "2024-01-15T14:00:00Z"
}
```

**Error Response (404 - Not Found):**
```json
{
  "detail": "Character not found"
}
```

**Error Response (403 - Forbidden):**
```json
{
  "detail": "Not authorized to view this character"
}
```

---

### 5. PUT /api/characters/{character_id}
**Description:** Update character data (owner only)

**Authentication:** Required (Bearer token, must own the character)

**Request Body (partial update):**
```json
{
  "current_hp": 15,
  "experience": 1200
}
```

**Response (200 OK):**
```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "player_id": "660e8400-e29b-41d4-a716-446655440000",
  "name": "Thorin Oakenshield",
  "race": "Dwarf",
  "class": "Fighter",
  "level": 1,
  "current_hp": 15,
  "max_hp": 20,
  "experience": 1200,
  ...
}
```

**Updatable Fields:**
- `name` (string, 2-50 chars)
- `level` (int, 1-20)
- `current_hp` (int, >= 0)
- `max_hp` (int, >= 1)
- `armor_class` (int, >= 1)
- `experience` (int, >= 0)
- `background` (string, max 500 chars)
- `alignment` (string, max 30 chars)
- `is_alive` (boolean)

**Error Response (403 - Forbidden):**
```json
{
  "detail": "Not authorized to update this character"
}
```

---

### 6. DELETE /api/characters/{character_id}
**Description:** Delete a character (owner only)

**Authentication:** Required (Bearer token, must own the character)

**Response (204 No Content):** Empty response body

**Error Response (404 - Not Found):**
```json
{
  "detail": "Character not found"
}
```

**Error Response (403 - Forbidden):**
```json
{
  "detail": "Not authorized to delete this character"
}
```

---

### 7. POST /api/characters/{character_id}/level-up
**Description:** Level up a character (automatic stat recalculation)

**Authentication:** Required (Bearer token, must own the character)

**Request Body:** None

**Response (200 OK):**
```json
{
  "character_id": "550e8400-e29b-41d4-a716-446655440000",
  "old_level": 1,
  "new_level": 2,
  "hp_gained": 8,
  "new_hp_max": 20,
  "new_base_attack_bonus": 2,
  "message": "Thorin Oakenshield reached level 2!"
}
```

**Level-Up Calculations:**
- **HP Gain:** Based on class hit die (d10 for Fighter, d6 for Wizard, etc.)
  - Formula: `(hit_die / 2) + 1 + CON modifier` (minimum 1)
- **Base Attack Bonus:** Recalculated based on class progression
  - Full BAB (Fighter): BAB = Level
  - 3/4 BAB (Cleric, Rogue): BAB = Level × 3/4
  - 1/2 BAB (Wizard): BAB = Level / 2
- **Saving Throws:** Recalculated based on class and level
  - Good saves: 2 + (Level / 2) + ability modifier
  - Poor saves: 0 + (Level / 3) + ability modifier

**Error Response (400 - Max Level):**
```json
{
  "detail": "Character is already at maximum level (20)"
}
```

**Error Response (403 - Forbidden):**
```json
{
  "detail": "Not authorized to level up this character"
}
```

---

## Example Usage Flow

### 1. Create a Quick Start Fighter
```bash
curl -X POST http://localhost:8000/api/characters \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{
    "archetype": "fighter",
    "name": "Bjorn Ironsides",
    "gender": "male"
  }'
```

### 2. List Your Characters
```bash
curl -X GET http://localhost:8000/api/characters \
  -H "Authorization: Bearer <token>"
```

### 3. Get Character Details
```bash
curl -X GET http://localhost:8000/api/characters/<character_id> \
  -H "Authorization: Bearer <token>"
```

### 4. Update Character HP After Combat
```bash
curl -X PUT http://localhost:8000/api/characters/<character_id> \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{
    "current_hp": 8
  }'
```

### 5. Level Up Character
```bash
curl -X POST http://localhost:8000/api/characters/<character_id>/level-up \
  -H "Authorization: Bearer <token>"
```

### 6. Delete Character
```bash
curl -X DELETE http://localhost:8000/api/characters/<character_id> \
  -H "Authorization: Bearer <token>"
```

---

## Authorization Rules

- All endpoints require valid JWT Bearer token
- Players can only access their own characters
- Character limit: 2 per player (enforced on creation)
- 403 Forbidden returned when accessing other players' characters
- 404 Not Found returned when character doesn't exist

---

## Quick Start Archetype Details

### Fighter (Melee Tank)
- **Race:** Human
- **HP:** 12 (d10 hit die)
- **AC:** 16 (heavy armor)
- **Strengths:** High STR/CON, good Fortitude save
- **Role:** Front-line combatant

### Wizard (Spellcaster)
- **Race:** Human
- **HP:** 6 (d6 hit die)
- **AC:** 12 (light armor)
- **Strengths:** High INT/WIS, good Will save
- **Role:** Magical support and damage

### Rogue (Skill Specialist)
- **Race:** Halfling
- **HP:** 8 (d8 hit die)
- **AC:** 14 (light armor)
- **Strengths:** High DEX/INT, good Reflex save
- **Role:** Stealth, traps, sneak attacks

### Cleric (Divine Support)
- **Race:** Dwarf
- **HP:** 10 (d8 hit die)
- **AC:** 16 (medium armor + shield)
- **Strengths:** High WIS/CON, good Fort/Will saves
- **Role:** Healing and divine magic

---

## Implementation Notes

**Field Mappings:**
- Schema uses: `current_hp`, `max_hp`, `armor_class`
- Database model uses: `hp_current`, `hp_max`, `ac_total`
- The API handles conversion automatically

**Validation:**
- Character names: 2-100 characters, must contain alphanumeric
- Ability scores: 1-50 (1-20 recommended for balance)
- Level: 1-20 (Pathfinder standard)
- Max 2 characters per player enforced at application layer

**Error Handling:**
- All endpoints use try/except with proper logging
- Database rollback on errors
- HTTPException with appropriate status codes
