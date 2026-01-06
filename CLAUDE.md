# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

AI Dungeon Master for Pathfinder 1st Edition - a mobile-first PWA enabling tabletop RPG sessions with AI-powered narration, voice integration, and real-time multiplayer.

**Stack:** FastAPI (Python) backend + React/Vite frontend, SQLite/PostgreSQL, OpenAI GPT-4o-mini, Whisper STT, Chatterbox TTS

## Development Commands

### Backend (from `backend/`)
```bash
# Setup
python -m venv venv
venv\Scripts\activate          # Windows
pip install -r requirements.txt
cp .env.example .env           # Add OPENAI_API_KEY

# Run
python main.py                 # or: uvicorn main:app --reload --port 8000

# Test
pytest                         # all tests
pytest -v tests/test_auth.py   # specific file
pytest -k "test_login"         # specific test

# Lint
black . && isort . && flake8
```

### Frontend (from `frontend/`)
```bash
npm install
npm run dev      # dev server on port 3000
npm run build    # production build to dist/
npm run lint     # ESLint
```

## Architecture

```
Mobile Clients (React PWA :3000)
         │
         │ REST + WebSocket
         ↓
FastAPI Server (:8000)
    ├── /api/auth          → JWT authentication
    ├── /api/characters    → CRUD (max 2 per player)
    ├── /api/campaigns     → 4-letter code system
    ├── /api/sessions      → Game history
    ├── /api/reference     → Pathfinder SRD lookup
    ├── /api/voice         → STT/TTS processing
    ├── /api/budget        → Token usage tracking
    └── /ws/game/{id}      → Real-time gameplay
         │
         ↓
OpenAI API (GPT-4o-mini) + Local Voice Models
```

### Backend Structure
- `main.py` - FastAPI app entry, router registration, CORS setup
- `app/core/config.py` - Pydantic settings from `.env`
- `app/core/security.py` - JWT creation/validation, password hashing (bcrypt)
- `app/db/database.py` - SQLAlchemy engine, `get_db()` dependency
- `app/api/routes/` - Route handlers (all return TODOs, need implementation)

### Frontend Structure
- `src/App.jsx` - React Router v6 routes
- `src/store/` - Zustand stores: `authStore.js`, `characterStore.js`, `gameStore.js`
- `src/services/api.js` - Axios instance with Bearer token interceptor
- `src/services/websocket.js` - WebSocket manager with auto-reconnect
- `src/pages/` - Page components for each route
- Tailwind CSS with dark fantasy theme (`tailwind.config.js`)

### Key Patterns

**Backend route pattern:**
```python
@router.post("")
async def create_item(
    player_id: str = Depends(get_current_player_id),  # JWT auth
    db: Session = Depends(get_db)                      # DB session
):
    pass
```

**Frontend store pattern (Zustand):**
```javascript
const { data, isLoading, error, fetchData } = useMyStore();
// Actions return { success: boolean, error?: string }
```

**WebSocket messages:**
- Client→Server: `player_action`, `dice_roll`, `end_turn`, `ready_check`
- Server→Client: `dm_narration`, `turn_update`, `dice_result`, `character_update`

## Game Rules Context

- Max 2 characters per player
- 4-letter uppercase campaign codes
- Token budget: 2.5M/day (mini), 250k/day (premium), resets 00:00 UTC
- Death: 0 HP → disabled, -1 to -CON → dying, below -CON → dead
- Resurrection requires town priest (5000gp) or new character at party level -1

## Implementation Status

### Phase 1 MVP - COMPLETE (January 2026)

**Backend - Fully Implemented:**
- `app/db/models/` - Player, Character, Campaign, CampaignParticipant, Session, SessionEvent, DiceRoll, TokenUsage
- `app/schemas/` - All Pydantic schemas for auth, character, campaign, game
- `app/api/routes/auth.py` - Register, login, get current player (JWT)
- `app/api/routes/characters.py` - Full CRUD + Quick Start templates (Fighter, Wizard, Rogue, Cleric)
- `app/api/routes/campaigns.py` - Create (4-letter codes), join, leave, update
- `app/api/routes/reference.py` - Spells, feats, equipment, monsters (hardcoded SRD data)
- `app/api/routes/budget.py` - Token usage status and stats
- `app/websocket/` - ConnectionManager, GameHandler, WebSocket router
- `app/services/ai/token_budget.py` - TokenBudgetManager with daily limits
- `app/services/ai/dm_engine.py` - DungeonMasterEngine for GPT-4o-mini narration
- `app/services/game/dice.py` - DiceRoller with full Pathfinder support
- `app/data/pathfinder_srd.py` - 30 spells, 30 feats, 30 equipment, 20 monsters

**Frontend - Fully Integrated (January 2026):**
- `src/pages/GameSessionPage.jsx` - Full WebSocket integration with DM narration display
- `src/pages/CharacterCreatePage.jsx` - Quick Start character creation (4 archetypes)
- `src/pages/CampaignCreatePage.jsx` - Campaign creation with all settings
- `src/pages/CampaignJoinPage.jsx` - Campaign lookup and character selection
- `src/pages/HubPage.jsx` - Dashboard showing characters and campaigns
- `src/store/gameStore.js` - Game state management with narration history
- `src/services/websocket.js` - WebSocket service with event handling

**AI DM Integration:**
- `game_handler.py` now calls `DungeonMasterEngine.generate_narration()` on player actions
- Builds campaign context (party members, location, recent events)
- Broadcasts `dm_narration` messages to all connected players
- Graceful fallback narration when API unavailable

## Phase 1 Complete - Full User Flow

1. **Register** → POST /api/auth/register
2. **Create Character** → Quick Start templates (Fighter, Wizard, Rogue, Cleric)
3. **Create Campaign** → Get 4-letter code to share
4. **Join Campaign** → Enter code, select character
5. **Play Game** → WebSocket game session with AI DM narration

## Next Steps (Phase 2 - Voice Integration)

**Phase 2 Preview (Voice Integration):**
- Implement /api/voice/stt using Whisper
- Implement /api/voice/tts using Chatterbox
- Add voice recording UI to GameSessionPage

## Key Files for Next Session

| Purpose | File |
|---------|------|
| WebSocket game logic | `backend/app/websocket/game_handler.py` |
| AI DM engine | `backend/app/services/ai/dm_engine.py` |
| Frontend game page | `frontend/src/pages/GameSessionPage.jsx` |
| Frontend WebSocket | `frontend/src/services/websocket.js` |
| API client | `frontend/src/services/api.js` |

## Agent Roles (from README.md)

This project uses three specialized agent approaches:
1. **Full-Stack Developer** - Backend/frontend implementation
2. **AI Engineer** - GPT integration, voice processing, token management
3. **Pathfinder Rules Consultant** - Game mechanics validation

Reference `AI_DM_Project_Specification.md` for detailed requirements.
