# AI Dungeon Master - Pathfinder 1e
## Comprehensive Development Specification

**Version:** 1.0  
**Date:** January 6, 2026  
**Project Type:** Mobile-First Web Application (PWA)  
**Target Platform:** Local Server + Mobile Clients

---

## Table of Contents

1. [Project Overview](#project-overview)
2. [Core Concept](#core-concept)
3. [Technical Architecture](#technical-architecture)
4. [User Flow](#user-flow)
5. [Feature Specifications](#feature-specifications)
6. [Database Schema](#database-schema)
7. [API Endpoints](#api-endpoints)
8. [AI Integration](#ai-integration)
9. [Token Budget Management](#token-budget-management)
10. [Voice System](#voice-system)
11. [UI/UX Specifications](#ui-ux-specifications)
12. [Game Rules & Logic](#game-rules-logic)
13. [Implementation Phases](#implementation-phases)
14. [Technical Requirements](#technical-requirements)

---

## Project Overview

### Mission Statement
Create a free, mobile-first, voice-enabled AI Dungeon Master application for Pathfinder 1e that allows players to experience tabletop RPG sessions with AI-powered narration, comprehensive rule enforcement, and seamless multiplayer coordination.

### Key Differentiators
- **Pathfinder 1e Focus**: Complete SRD implementation (not D&D 5e)
- **Local-First Architecture**: Self-hosted server with offline capabilities
- **Voice-First Design**: Natural speech interaction with AI DM
- **Free Forever**: No subscription model during development
- **Privacy-Respecting**: Local data storage and processing
- **Group Play Optimized**: Designed for 2-6 player parties

### Target Users
- Pathfinder 1e players who can't find consistent groups
- Solo players wanting campaign experiences
- Groups wanting AI-assisted DMing
- New players learning Pathfinder mechanics

---

## Core Concept

### Application Flow Summary

```
Mobile URL Entry
    ↓
Player Name Registration
    ↓
Optional Tutorial (60 seconds, skippable)
    ↓
Main Hub
    ├─ Character Management (0/2 slots)
    ├─ Campaign Creation/Joining
    └─ Reference Library
         ↓
    [Character Creation Required]
         ↓
Campaign Session
    ├─ AI DM Narration (voice/text)
    ├─ Turn-based Player Actions
    ├─ Dice Rolling System
    ├─ Character Sheet Access
    └─ Reference Library Integration
```

### Core Rules

1. **Character Limit**: Players can control up to 2 characters maximum
2. **Campaign Creation**: Requires at least 1 character created
3. **Campaign Access**: 4-letter join codes for multiplayer
4. **Turn Management**: AI waits for all players before next narration
5. **Character Death**: Resurrection available in towns with priests
6. **Campaign Persistence**: Campaigns last until completion (no auto-deletion)
7. **PVP**: Allowed but AI DM subtly discourages through narrative
8. **DM Authority**: GPT-4o-mini handles all rules and outcomes
9. **No Player Kicks**: Campaign creator cannot remove players
10. **Monetization**: Free during development phase

---

## Technical Architecture

### System Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    Mobile Clients (PWA)                 │
│                   React/Svelte + Vite                   │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐             │
│  │ Player 1 │  │ Player 2 │  │ Player N │             │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘             │
└───────┼─────────────┼─────────────┼────────────────────┘
        │             │             │
        └─────────────┴─────────────┘
                      │ WebSocket (Real-time)
                      ↓
┌─────────────────────────────────────────────────────────┐
│              Local Python Server (FastAPI)              │
│  ┌────────────────────────────────────────────────┐    │
│  │          WebSocket Manager & Game Logic        │    │
│  │  • Session Management                          │    │
│  │  • Turn Order Control                          │    │
│  │  • Dice Roll Processing                        │    │
│  │  • Rule Validation                             │    │
│  └────────────────────────────────────────────────┘    │
│                                                         │
│  ┌────────────────────────────────────────────────┐    │
│  │      Speech-to-Text (Whisper Large V3 Turbo)  │    │
│  │      • Real-time transcription                 │    │
│  │      • 216x RTF speed                          │    │
│  └────────────────────────────────────────────────┘    │
│                                                         │
│  ┌────────────────────────────────────────────────┐    │
│  │    Text-to-Speech (Chatterbox Turbo / XTTS)   │    │
│  │      • Zero-shot voice cloning                 │    │
│  │      • Emotion control                         │    │
│  └────────────────────────────────────────────────┘    │
│                                                         │
│  ┌────────────────────────────────────────────────┐    │
│  │         Token Budget Manager                   │    │
│  │      • Daily limit: 2.5M tokens (Tier 1-2)     │    │
│  │      • Pre-request validation                  │    │
│  │      • Usage tracking & reset (00:00 UTC)      │    │
│  └────────────────────────────────────────────────┘    │
│                                                         │
│  ┌────────────────────────────────────────────────┐    │
│  │     Database (SQLite/PostgreSQL)               │    │
│  │      • Players & Characters                    │    │
│  │      • Campaigns & Sessions                    │    │
│  │      • Pathfinder 1e SRD (local)               │    │
│  │        - Spells, Feats, Equipment              │    │
│  │        - Monsters, Rules, Classes              │    │
│  └────────────────────────────────────────────────┘    │
└───────────────────────┬─────────────────────────────────┘
                        │ HTTPS API Calls
                        ↓
┌─────────────────────────────────────────────────────────┐
│                 OpenAI GPT-4o-mini API                  │
│           (Cloud AI for DM Intelligence)                │
│  • Narrative generation                                 │
│  • Rule adjudication                                    │
│  • NPC dialogue                                         │
│  • Combat resolution                                    │
│  • Quest management                                     │
└─────────────────────────────────────────────────────────┘
```

### Technology Stack

#### Backend (Local Server)
- **Framework**: FastAPI (Python 3.10+)
- **WebSocket**: FastAPI WebSocket support
- **Database**: SQLite (development) / PostgreSQL (production)
- **ORM**: SQLAlchemy 2.0
- **Authentication**: JWT tokens
- **Session Management**: Redis (optional, for scaling)

#### AI & Voice Processing
- **STT**: Whisper Large V3 Turbo (OpenAI open-source)
- **TTS**: Chatterbox Turbo (Resemble AI, MIT license)
- **LLM**: GPT-4o-mini via OpenAI API
- **Token Counting**: tiktoken library

#### Frontend (Mobile PWA)
- **Framework**: React 18+ with Vite
- **State Management**: Zustand or Redux Toolkit
- **Styling**: Tailwind CSS
- **Audio**: Web Audio API + MediaRecorder API
- **Offline**: Service Workers + IndexedDB
- **Real-time**: WebSocket (native browser API)

---

## User Flow

### 1. Initial Access & Onboarding

```
STEP 1: URL Entry
├─ User opens mobile browser
├─ Navigates to: http://[local-ip]:8000
└─ Server checks for existing session token

STEP 2: Player Name Entry
├─ If no session: Show player name form
│   ├─ Input: Player name (required, 2-30 characters)
│   └─ Button: [Create Profile]
├─ Server creates player record
├─ Issues JWT token (stored in localStorage)
└─ Redirects to Tutorial or Main Hub

STEP 3: Optional Tutorial
├─ Modal: "Welcome [Name]! Want a quick tour?" 
│   ├─ Button: [Yes, show me! (60s)]
│   └─ Button: [Skip, I know what to do]
├─ If Yes: Interactive overlay tutorial
└─ Mark tutorial as completed

STEP 4: Main Hub
└─ [See Main Hub specification below]
```

### 2. Main Hub Interface

```
┌─────────────────────────────────────────────────────────┐
│  🏰 AI DUNGEON MASTER - PATHFINDER 1E                   │
│  Welcome back, Vince!                                   │
│  [👤 Profile] [⚙️ Settings] [❓ Help] [🔊 Voice: ON]   │
├─────────────────────────────────────────────────────────┤
│                                                         │
│  👥 MY CHARACTERS (0/2 slots used)                      │
│  ┌─────────────────┐  ┌─────────────────┐             │
│  │   ➕ CREATE     │  │   [EMPTY SLOT]  │             │
│  │   NEW CHARACTER │  │                 │             │
│  └─────────────────┘  └─────────────────┘             │
│                                                         │
│  🎲 CAMPAIGNS                                           │
│  ┌─────────────────┐  ┌─────────────────┐             │
│  │  🆕 CREATE NEW  │  │  🔗 JOIN WITH   │             │
│  │   CAMPAIGN      │  │     CODE        │             │
│  └─────────────────┘  └─────────────────┘             │
│                                                         │
│  [If has active campaigns:]                             │
│  📖 Active Campaigns                                    │
│  • "Tomb of Horrors" [CONTINUE →]                      │
│    Level 5 • 3 players • Active 2 hours ago            │
│                                                         │
│  📚 REFERENCE LIBRARY                                   │
│  ┌───────┐ ┌───────┐ ┌───────┐ ┌───────┐             │
│  │ 📜    │ │ ⚔️    │ │ 🎯    │ │ 🐉    │             │
│  │Spells │ │Items  │ │Feats  │ │Monster│             │
│  └───────┘ └───────┘ └───────┘ └───────┘             │
│                                                         │
└─────────────────────────────────────────────────────────┘
```

### 3. Character Creation Flow

```
CHARACTER CREATION WIZARD

STEP 1: Choose Creation Mode
┌─────────────────────────────────────────┐
│  How do you want to create your         │
│  character?                              │
│                                          │
│  ⚡ QUICK START (5 minutes)             │
│     • Pre-generated optimized builds    │
│     • Customize name & appearance       │
│     • Ready to play immediately         │
│     [SELECT →]                           │
│                                          │
│  🎨 CUSTOM BUILD (20-30 minutes)        │
│     • Full Pathfinder 1e creation       │
│     • Choose race, class, skills        │
│     • Allocate ability scores           │
│     [SELECT →]                           │
│                                          │
│  📥 IMPORT CHARACTER                    │
│     • Upload from Hero Lab (.por)       │
│     • Paste character sheet text        │
│     [SELECT →]                           │
└─────────────────────────────────────────┘

STEP 2a: Quick Start Path
├─ Select archetype: Fighter/Wizard/Rogue/Cleric
├─ Enter character name
├─ Choose gender & appearance description
└─ Confirm & create

STEP 2b: Custom Build Path
├─ Choose Race (Human, Elf, Dwarf, etc.)
├─ Choose Class (20 base classes available)
├─ Allocate Ability Scores (Point-buy or Standard Array)
├─ Select Skills (based on class + INT modifier)
├─ Choose Feats (1 at level 1)
├─ Select Equipment (Starting gold or standard package)
├─ Background & Appearance
└─ Review & Confirm
```

### 4. Campaign Creation & Joining

**Campaign Creation:**
```
STEP 1: Basic Information
- Campaign Name
- Description (optional)

STEP 2: Campaign Settings
- Starting Level: 1-20
- Difficulty: Easy/Normal/Hard/Brutal
- Maximum Players: 2-6
- House Rules (checkboxes)
- AI DM Voice selection
- Narration Length: Short/Medium/Long

STEP 3: Starting Scenario
- Pre-written Adventures
- Random Encounter (AI-generated)
- Custom Scenario (describe your own)

STEP 4: Campaign Created
- Displays 4-letter code (e.g., BXKR)
- Select character to join
- Start game or wait for players
```

**Join Campaign:**
```
STEP 1: Enter 4-letter code
STEP 2: Preview campaign details
- Name, difficulty, level range
- Current players
- Last activity
STEP 3: Select character to join with
STEP 4: Enter game session
```

### 5. In-Game Session Interface

```
┌─────────────────────────────────────────────────────────┐
│  🏰 TOMB OF HORRORS                         [⚙️ Menu]  │
│  Session #3 • 1h 23m • Players: 4/6 • 🎤 Voice: ON     │
├─────────────────────────────────────────────────────────┤
│                                                         │
│  🎭 DM NARRATION                        [🔊 Replay]    │
│  ┌───────────────────────────────────────────────┐     │
│  │  As you push open the heavy stone door, the  │     │
│  │  smell of decay fills your nostrils...       │     │
│  └───────────────────────────────────────────────┘     │
│                                                         │
│  👥 PARTY STATUS          Turn: Theron ⭐              │
│  ┌─────────┐ ┌─────────┐ ┌─────────┐                  │
│  │ THERON  │ │  LYRA   │ │ MARCUS  │                  │
│  │   ⭐    │ │   ⏳    │ │   ⏳    │                  │
│  │ HP: 24  │ │ HP: 16  │ │ HP: 31  │                  │
│  │ AC: 17  │ │ AC: 13  │ │ AC: 19  │                  │
│  └─────────┘ └─────────┘ └─────────┘                  │
│                                                         │
│  💬 YOUR ACTION                                         │
│  ┌───────────────────────────────────────────────┐     │
│  │ I carefully examine the symbols...            │     │
│  │  [Clear]                            [SEND →] │     │
│  └───────────────────────────────────────────────┘     │
│                                                         │
│  [🎤 HOLD TO SPEAK]  [⚔️ QUICK ACTIONS]                │
│                                                         │
│  🎲 DICE & ACTIONS                                      │
│  [Roll d20] [Skill Check] [Attack] [Cast Spell]       │
│  [Use Item] [Character Sheet] [END TURN]               │
│                                                         │
└─────────────────────────────────────────────────────────┘
```

---

## Feature Specifications

### 1. Turn Management System

```
TURN ORDER MODES:

📍 STRICT INITIATIVE (Combat)
   → Roll initiative
   → Fixed turn order
   → Timer per turn (optional)
   → Skip if no action in 60s

🗣️ FREEFORM (Exploration/RP)
   → Anyone can speak
   → DM responds to group
   → No strict order
   → "Ready?" button when done discussing

⚡ QUICK RESOLUTION
   → Everyone submits action simultaneously
   → DM resolves all at once
   → Faster for simple encounters
```

### 2. Dice Rolling System

**Roll Types:**
- Manual Rolls (select dice + modifier)
- Skill Checks (auto-calculate with modifiers)
- Attack Rolls (BAB + ability + weapon bonuses)
- Damage Rolls (weapon damage + STR/DEX)
- Saving Throws (Fort/Ref/Will + bonuses)
- Initiative (d20 + DEX mod)

**Roll Result Display:**
```
🎲 ROLL RESULT

Player: Theron
Action: Perception Check
Dice: d20 + 5

Result: [★ 15 ★] + 5 = 20

✓ SUCCESS vs DC 15

Visible to: Everyone
```

### 3. Character Death & Resurrection

```
WHEN CHARACTER REACHES 0 HP OR LESS:

At 0 HP: Disabled
- Can only take 1 move or standard action

At -1 to -CON score: Dying
- Unconscious
- Each round: roll d20 vs DC 10
- Success: Stabilize | Failure: Lose 1 HP

At negative CON score: Dead
- Character is dead
- Requires resurrection

RESURRECTION OPTIONS:

1. In-Town Resurrection (PREFERRED)
   - Party must reach town/city
   - Find temple or priest
   - Cost: 5,000 gp + spell components
   - Character returns at -1 HP
   - Gain 1 permanent negative level

2. Create New Character
   - New character joins at party level -1
   - AI DM narrates introduction
```

### 4. PVP (Player vs Player)

**Design Philosophy:**
- PVP is mechanically allowed
- AI DM subtly discourages through narrative
- No hard restrictions (player agency preserved)

**AI DM Response Strategy:**
```
SCENARIO: Player attacks another player

1. Confirmation prompt: "Are you sure?"
2. Process as normal combat
3. AI DM narrative consequences:
   - Immediate: Neutral description
   - Short-term: NPCs react with horror
   - Long-term: Narrative consequences
     • Guards intervene
     • Reputation suffers
     • Quest-givers refuse cooperation
4. AI introduces reunification opportunities:
   - Common threat requiring cooperation
   - NPC mediator offers help
   - Revelation of external manipulation
```

---

## Database Schema

### Core Tables

```sql
-- PLAYERS
CREATE TABLE players (
    id UUID PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    voice_preferences JSONB,
    settings JSONB,
    created_at TIMESTAMP,
    last_active TIMESTAMP
);

-- CHARACTERS (Max 2 per player)
CREATE TABLE characters (
    id UUID PRIMARY KEY,
    player_id UUID REFERENCES players(id),
    name VARCHAR(100) NOT NULL,
    race VARCHAR(50),
    class VARCHAR(50),
    level INTEGER DEFAULT 1,
    experience INTEGER DEFAULT 0,
    
    -- Ability Scores
    strength INTEGER,
    dexterity INTEGER,
    constitution INTEGER,
    intelligence INTEGER,
    wisdom INTEGER,
    charisma INTEGER,
    
    -- Combat Stats
    hp_current INTEGER,
    hp_max INTEGER,
    ac_total INTEGER,
    fortitude_save INTEGER,
    reflex_save INTEGER,
    will_save INTEGER,
    base_attack_bonus INTEGER,
    
    -- JSON Data
    skills JSONB,
    feats JSONB,
    equipment JSONB,
    spells_prepared JSONB,
    conditions JSONB,
    
    background TEXT,
    appearance TEXT,
    
    created_at TIMESTAMP,
    updated_at TIMESTAMP
);

-- CAMPAIGNS
CREATE TABLE campaigns (
    id UUID PRIMARY KEY,
    code VARCHAR(4) UNIQUE NOT NULL,
    name VARCHAR(100) NOT NULL,
    description TEXT,
    creator_id UUID REFERENCES players(id),
    
    settings JSONB,
    status VARCHAR(20), -- active, paused, completed
    current_session_id UUID,
    game_state JSONB,
    
    created_at TIMESTAMP,
    last_active TIMESTAMP
);

-- CAMPAIGN_PARTICIPANTS
CREATE TABLE campaign_participants (
    id UUID PRIMARY KEY,
    campaign_id UUID REFERENCES campaigns(id),
    player_id UUID REFERENCES players(id),
    character_id UUID REFERENCES characters(id),
    is_creator BOOLEAN DEFAULT false,
    joined_at TIMESTAMP
);

-- SESSIONS
CREATE TABLE sessions (
    id UUID PRIMARY KEY,
    campaign_id UUID REFERENCES campaigns(id),
    session_number INTEGER,
    started_at TIMESTAMP,
    ended_at TIMESTAMP,
    duration_minutes INTEGER,
    statistics JSONB
);

-- SESSION_EVENTS
CREATE TABLE session_events (
    id UUID PRIMARY KEY,
    session_id UUID REFERENCES sessions(id),
    timestamp TIMESTAMP,
    event_type VARCHAR(50), -- narration, player_action, dice_roll
    speaker VARCHAR(20), -- dm, player, system
    player_id UUID,
    character_id UUID,
    content TEXT NOT NULL,
    audio_url TEXT,
    metadata JSONB
);

-- DICE_ROLLS
CREATE TABLE dice_rolls (
    id UUID PRIMARY KEY,
    session_id UUID REFERENCES sessions(id),
    player_id UUID REFERENCES players(id),
    character_id UUID REFERENCES characters(id),
    roll_type VARCHAR(50),
    dice VARCHAR(20),
    modifier INTEGER,
    raw_result INTEGER,
    total_result INTEGER,
    target_dc INTEGER,
    success BOOLEAN,
    visibility VARCHAR(20), -- public, dm_only, private
    timestamp TIMESTAMP
);

-- PATHFINDER SRD REFERENCE TABLES
CREATE TABLE pf_spells (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100),
    school VARCHAR(50),
    level JSONB, -- {"Sor/Wiz": 1}
    casting_time VARCHAR(100),
    components VARCHAR(50),
    range VARCHAR(100),
    description TEXT,
    source VARCHAR(50)
);

CREATE TABLE pf_feats (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100),
    type VARCHAR(50),
    prerequisites TEXT,
    benefit TEXT,
    source VARCHAR(50)
);

CREATE TABLE pf_equipment (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100),
    category VARCHAR(50),
    cost_cp INTEGER,
    weight DECIMAL(10,2),
    description TEXT,
    source VARCHAR(50)
);

CREATE TABLE pf_monsters (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100),
    cr DECIMAL(3,1),
    type VARCHAR(50),
    size VARCHAR(20),
    stats JSONB,
    attacks JSONB,
    special_abilities JSONB,
    description TEXT,
    source VARCHAR(50)
);

-- TOKEN USAGE TRACKING
CREATE TABLE token_usage (
    id UUID PRIMARY KEY,
    date DATE UNIQUE NOT NULL,
    mini_tokens_used INTEGER DEFAULT 0,
    premium_tokens_used INTEGER DEFAULT 0,
    mini_limit INTEGER DEFAULT 2500000,
    premium_limit INTEGER DEFAULT 250000,
    total_requests INTEGER DEFAULT 0,
    requests JSONB
);
```

---

## API Endpoints

### REST API

```python
# Authentication & Players
POST   /api/auth/register
POST   /api/auth/login
GET    /api/players/me
PUT    /api/players/me
DELETE /api/players/me

# Characters
GET    /api/characters
POST   /api/characters
GET    /api/characters/{id}
PUT    /api/characters/{id}
DELETE /api/characters/{id}
POST   /api/characters/{id}/level-up

# Campaigns
GET    /api/campaigns
POST   /api/campaigns
GET    /api/campaigns/{code}
PUT    /api/campaigns/{id}
POST   /api/campaigns/{code}/join
POST   /api/campaigns/{id}/leave

# Sessions
GET    /api/campaigns/{id}/sessions
GET    /api/sessions/{id}
GET    /api/sessions/{id}/events
GET    /api/sessions/{id}/transcript

# Reference Library
GET    /api/reference/spells
GET    /api/reference/feats
GET    /api/reference/equipment
GET    /api/reference/monsters

# Voice Processing
POST   /api/voice/stt
POST   /api/voice/tts
POST   /api/voice/clone

# Token Budget
GET    /api/budget/status
GET    /api/budget/stats
```

### WebSocket API

```
WS /ws/game/{campaign_id}

Client → Server Messages:
- join_session
- player_action
- dice_roll
- end_turn
- ready_check
- chat_message

Server → Client Messages:
- dm_narration
- turn_update
- player_joined/left
- dice_result
- combat_started/ended
- character_update
- error
- system_message
```

---

## AI Integration

### GPT-4o-mini System Prompt

```
You are an expert Dungeon Master for Pathfinder 1st Edition. 

CAMPAIGN: {campaign_name}
DIFFICULTY: {difficulty}
PARTY LEVEL: {party_level}
HOUSE RULES: {house_rules}

PARTY:
{character_summaries}

CURRENT SITUATION:
- Location: {current_location}
- Quest: {active_quest}
- Recent Events: {recent_events}

GUIDELINES:
1. Stay true to Pathfinder 1e rules
2. Be {narration_length} in descriptions
3. Challenge party for {difficulty} difficulty
4. Never act for player characters
5. If PVP occurs, describe neutrally but introduce consequences

TONE: {dm_voice_tone}

Wait for all players before continuing.
```

### Token Budget Manager

```python
class TokenBudgetManager:
    def __init__(self, mini_limit=2_500_000, premium_limit=250_000):
        self.mini_limit = mini_limit
        self.premium_limit = premium_limit
        self.usage_data = self._load_usage()
    
    def can_make_request(self, estimated_tokens, model='gpt-4o-mini'):
        # Check if request would exceed daily limit
        # Returns: (can_proceed, message)
        pass
    
    def record_usage(self, input_tokens, output_tokens, model):
        # Record actual token usage after API call
        pass
    
    def get_usage_stats(self):
        # Return current usage statistics
        pass
    
    def _check_new_day(self):
        # Reset at 00:00 UTC
        pass
```

---

## Voice System

### Speech-to-Text (Whisper)

```python
import whisper

model = whisper.load_model("large-v3-turbo")

async def transcribe_audio(audio_file_path):
    result = model.transcribe(audio_file_path)
    return result["text"]
```

### Text-to-Speech (Chatterbox)

```python
from TTS.api import TTS

tts = TTS(model_name="resemble-ai/chatterbox-turbo")

async def generate_speech(text, voice='wise_elder', emotion='neutral'):
    output_path = f"/tmp/tts_{uuid.uuid4()}.wav"
    tts.tts_to_file(
        text=text,
        speaker_wav=voice_samples[voice],
        file_path=output_path,
        emotion=emotion
    )
    return output_path
```

---

## Implementation Phases

### Phase 1: MVP (4-6 weeks)
- [ ] Player registration
- [ ] Basic character creation (Quick Start only)
- [ ] Campaign creation with 4-letter codes
- [ ] Text-based gameplay (no voice yet)
- [ ] Basic dice rolling
- [ ] Simple reference library
- [ ] AI DM narration (text only)
- [ ] Token budget tracking
- [ ] WebSocket real-time updates

**Deliverable:** Functional text-based game

### Phase 2: Enhanced Features (4-6 weeks)
- [ ] Voice input (Whisper STT)
- [ ] Voice output (TTS narration)
- [ ] Full character creation wizard
- [ ] Turn management system
- [ ] Combat tracker
- [ ] Advanced dice system
- [ ] Full character sheets
- [ ] Session history

**Deliverable:** Voice-enabled gameplay

### Phase 3: Polish (3-4 weeks)
- [ ] Offline mode
- [ ] Character leveling
- [ ] Inventory management
- [ ] Death & resurrection
- [ ] Session statistics
- [ ] Character import/export
- [ ] Performance optimization

**Deliverable:** Production-ready app

### Phase 4: Advanced (4-6 weeks)
- [ ] Voice cloning
- [ ] AI character portraits
- [ ] Map visualization
- [ ] Sound effects
- [ ] Multiple DM voices
- [ ] Tutorial system
- [ ] Achievement system

**Deliverable:** Fully-featured platform

---

## Technical Requirements

### Server Requirements

**Minimum:**
- CPU: 4 cores
- RAM: 8 GB
- Storage: 50 GB SSD
- Network: 10 Mbps upload
- OS: Ubuntu 22.04 LTS

**Recommended:**
- CPU: 8 cores
- RAM: 16 GB
- Storage: 100 GB SSD
- GPU: NVIDIA 8GB VRAM (for TTS/STT)
- Network: 50 Mbps upload

### Software Dependencies

**Python:**
```txt
fastapi==0.104.1
uvicorn[standard]==0.24.0
sqlalchemy==2.0.23
pydantic==2.5.0
python-jose[cryptography]==3.3.0
websockets==12.0
tiktoken==0.5.1
openai==1.3.0
whisper==1.1.10
TTS==0.20.0
```

**Node (Frontend):**
```json
{
  "dependencies": {
    "react": "^18.2.0",
    "react-router-dom": "^6.20.0",
    "zustand": "^4.4.7",
    "axios": "^1.6.2",
    "tailwindcss": "^3.3.5"
  }
}
```

### Environment Variables

```bash
DATABASE_URL=postgresql://user:password@localhost/aidm
SECRET_KEY=your-secret-key-here
OPENAI_API_KEY=sk-...
REDIS_URL=redis://localhost:6379

# Token Limits (Tier 1-2)
MINI_MODEL_DAILY_LIMIT=2500000
PREMIUM_MODEL_DAILY_LIMIT=250000

# Voice Settings
WHISPER_MODEL=large-v3-turbo
TTS_MODEL=resemble-ai/chatterbox-turbo

# Feature Flags
ENABLE_VOICE=true
ENABLE_OFFLINE_MODE=true
```

---

## Security Considerations

- JWT authentication with expiration
- Bcrypt password hashing
- Rate limiting on all endpoints
- HTTPS required for production
- Input validation and sanitization
- SQL injection prevention (ORM)
- XSS prevention
- WebSocket authentication
- GDPR compliance

---

## Monitoring & Logging

```python
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/app.log'),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger(__name__)
```

**Metrics to Track:**
- Active players per day
- Characters/campaigns created
- Average session duration
- Token usage per day
- API response times
- Error rates
- WebSocket connections

---

## Future Enhancements

- Native iOS/Android apps
- Community features (share campaigns)
- Marketplace (premium voices, adventures)
- Integration with Roll20, Fantasy Grounds
- Streaming (watch campaigns)
- AI image generation for scenes
- Multiple game systems (D&D 5e, Starfinder)
- Video chat integration
- 3D dice animations
- Dynamic background music

---

## Conclusion

This specification provides a comprehensive blueprint for developing an AI-powered Dungeon Master for Pathfinder 1e. 

**Key Success Metrics:**
- Create character and start campaign < 5 minutes
- Voice interaction feels natural
- AI DM provides engaging narration
- Token budget prevents cost overruns
- 95%+ uptime for active campaigns

**Next Steps:**
1. Set up development environment
2. Initialize FastAPI project
3. Create database schema
4. Implement Phase 1 MVP
5. Test with beta users
6. Iterate based on feedback

---

## Appendix

### Resources
- Pathfinder 1e SRD: https://www.d20pfsrd.com/
- Pathfinder Parser: https://github.com/devonjones/PSRD-Parser
- OpenAI API: https://platform.openai.com/docs
- Whisper: https://github.com/openai/whisper
- Chatterbox: https://github.com/resemble-ai/chatterbox
- FastAPI: https://fastapi.tiangolo.com/

---

**Document Version:** 1.0  
**Last Updated:** January 6, 2026  
**Status:** Ready for Development

---

END OF SPECIFICATION
