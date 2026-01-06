# Getting Started with AI Dungeon Master Backend

## Quick Start

### 1. Install Dependencies

```bash
cd backend
pip install -r requirements.txt
```

### 2. Initialize Database

```bash
python init_database.py
```

This will create the SQLite database and all required tables.

### 3. Start the Server

```bash
uvicorn main:app --reload
```

The server will start at `http://localhost:8000`

### 4. Test the API

Open your browser and go to:
- **API Documentation**: http://localhost:8000/docs (Interactive Swagger UI)
- **Alternative Docs**: http://localhost:8000/redoc
- **Health Check**: http://localhost:8000/health

### 5. Test Authentication

Run the test script:
```bash
python test_auth.py
```

## Authentication Flow

### Register a New Player

```bash
curl -X POST http://localhost:8000/api/auth/register \
  -H "Content-Type: application/json" \
  -d '{"name":"Gandalf"}'
```

Response:
```json
{
  "player": {
    "id": "123e4567-e89b-12d3-a456-426614174000",
    "name": "Gandalf",
    "created_at": "2024-01-15T10:30:00Z",
    "last_active": "2024-01-15T10:30:00Z"
  },
  "token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
}
```

### Login with Existing Player

```bash
curl -X POST http://localhost:8000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"player_id":"123e4567-e89b-12d3-a456-426614174000"}'
```

### Get Current Player Info

```bash
curl http://localhost:8000/api/auth/me \
  -H "Authorization: Bearer YOUR_TOKEN_HERE"
```

## Available Endpoints

### Authentication
- `POST /api/auth/register` - Register new player
- `POST /api/auth/login` - Login and get JWT token
- `GET /api/auth/me` - Get current player info (protected)

### Characters
- `GET /api/characters` - List player's characters
- `POST /api/characters` - Create new character
- `GET /api/characters/{id}` - Get character details
- `PUT /api/characters/{id}` - Update character
- `DELETE /api/characters/{id}` - Delete character

### Campaigns
- `GET /api/campaigns` - List campaigns
- `POST /api/campaigns` - Create campaign
- `GET /api/campaigns/{id}` - Get campaign details
- `POST /api/campaigns/join` - Join campaign via code

### Sessions
- `GET /api/sessions` - List game sessions
- `POST /api/sessions` - Create session
- WebSocket endpoint for real-time game play

### Reference
- `GET /api/reference/classes` - Get character classes
- `GET /api/reference/races` - Get character races
- `GET /api/reference/spells` - Search spells

### Voice
- `POST /api/voice/transcribe` - Convert speech to text
- `POST /api/voice/synthesize` - Convert text to speech

### Budget
- `GET /api/budget/status` - Check token usage

## Environment Variables

Create a `.env` file in the backend directory:

```bash
# Application
APP_NAME="AI Dungeon Master - Pathfinder 1e"
DEBUG=true

# Database
DATABASE_URL="sqlite:///./data/aidm.db"

# Security
SECRET_KEY="change-this-secret-key-in-production"
ACCESS_TOKEN_EXPIRE_MINUTES=10080  # 7 days

# OpenAI (optional for MVP)
OPENAI_API_KEY="your-openai-api-key"

# Token Budgets
MINI_MODEL_DAILY_LIMIT=2500000
PREMIUM_MODEL_DAILY_LIMIT=250000
```

## Project Structure

```
backend/
├── app/
│   ├── api/
│   │   └── routes/          # API endpoint definitions
│   │       ├── auth.py      # Authentication routes ✅
│   │       ├── characters.py
│   │       ├── campaigns.py
│   │       ├── sessions.py
│   │       ├── voice.py
│   │       ├── reference.py
│   │       └── budget.py
│   ├── core/
│   │   ├── config.py        # Application settings
│   │   └── security.py      # JWT utilities
│   ├── db/
│   │   ├── database.py      # Database connection
│   │   └── models/          # SQLAlchemy models
│   │       ├── player.py
│   │       ├── character.py
│   │       ├── campaign.py
│   │       ├── session.py
│   │       ├── dice_roll.py
│   │       └── token_usage.py
│   └── schemas/             # Pydantic schemas
│       ├── auth.py
│       ├── player.py
│       ├── character.py
│       ├── campaign.py
│       └── game.py
├── data/                    # Database files
│   └── aidm.db             # SQLite database (created after init)
├── logs/                    # Application logs
├── main.py                 # FastAPI application entry point
├── init_database.py        # Database initialization script
├── test_auth.py           # Authentication test script
└── requirements.txt        # Python dependencies
```

## Next Steps

1. **Test Authentication**: Run `python test_auth.py` to verify auth works
2. **Explore API**: Visit http://localhost:8000/docs to test endpoints
3. **Create Characters**: Use the characters endpoints to create test data
4. **Setup Campaign**: Create a campaign and generate a join code
5. **Test WebSocket**: Connect to real-time game session

## Development Workflow

### Making Changes

1. Edit code files
2. Server auto-reloads (if started with `--reload`)
3. Test changes at http://localhost:8000/docs
4. Check logs for errors

### Database Changes

If you modify models:
```bash
# Drop and recreate database (WARNING: loses all data)
rm data/aidm.db
python init_database.py
```

For production, use database migrations (Alembic).

### Testing

```bash
# Test authentication
python test_auth.py

# Test specific endpoint
curl http://localhost:8000/api/auth/register \
  -H "Content-Type: application/json" \
  -d '{"name":"TestPlayer"}'
```

## Common Issues

### Issue: "ModuleNotFoundError"
```bash
# Make sure you're in the backend directory
cd backend

# Install dependencies
pip install -r requirements.txt
```

### Issue: "Database locked"
```bash
# Stop the server (Ctrl+C)
# Wait a moment
# Restart
uvicorn main:app --reload
```

### Issue: "Port already in use"
```bash
# Use different port
uvicorn main:app --reload --port 8001
```

## Documentation

- **AUTH_IMPLEMENTATION.md** - Detailed authentication documentation
- **API Docs** - http://localhost:8000/docs (when server running)
- **ReDoc** - http://localhost:8000/redoc (alternative docs)

## Support

For issues or questions:
1. Check the API documentation at /docs
2. Review AUTH_IMPLEMENTATION.md
3. Check server logs in logs/app.log
4. Enable DEBUG mode in .env for verbose logging
