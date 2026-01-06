# Authentication System Implementation

## Overview

The authentication system is now fully implemented with JWT token-based authentication. This document describes the implementation details and usage.

## Endpoints

### 1. POST /api/auth/register

Register a new player account.

**Request:**
```json
{
  "name": "Aragorn"
}
```

**Validation:**
- Name must be 2-30 characters
- Name is trimmed automatically
- Must contain at least one alphanumeric character

**Response (201 Created):**
```json
{
  "player": {
    "id": "550e8400-e29b-41d4-a716-446655440000",
    "name": "Aragorn",
    "created_at": "2024-01-15T10:30:00Z",
    "last_active": "2024-01-15T10:30:00Z"
  },
  "token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
}
```

**Errors:**
- `400 Bad Request`: Validation failed or database error

### 2. POST /api/auth/login

Login with existing player ID (MVP - no password required).

**Request:**
```json
{
  "player_id": "550e8400-e29b-41d4-a716-446655440000"
}
```

**Validation:**
- Must be valid UUID format (36 chars with 4 dashes)

**Response (200 OK):**
```json
{
  "player": {
    "id": "550e8400-e29b-41d4-a716-446655440000",
    "name": "Aragorn",
    "created_at": "2024-01-15T10:30:00Z",
    "last_active": "2024-01-15T14:45:00Z"
  },
  "token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
}
```

**Behavior:**
- Updates `last_active` timestamp
- Generates new JWT token

**Errors:**
- `400 Bad Request`: Invalid UUID format
- `404 Not Found`: Player doesn't exist

### 3. GET /api/auth/me

Get current authenticated player information (protected route).

**Headers:**
```
Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
```

**Response (200 OK):**
```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "name": "Aragorn",
  "created_at": "2024-01-15T10:30:00Z",
  "last_active": "2024-01-15T14:45:00Z"
}
```

**Behavior:**
- Updates `last_active` timestamp on each call

**Errors:**
- `401 Unauthorized`: Missing, invalid, or expired token
- `404 Not Found`: Player in token doesn't exist

## JWT Token Details

**Token Format:**
```
Header: {"alg": "HS256", "typ": "JWT"}
Payload: {"sub": "player_id", "exp": timestamp}
```

**Configuration (from app/core/config.py):**
- Algorithm: HS256
- Expiration: 7 days (configurable via `ACCESS_TOKEN_EXPIRE_MINUTES`)
- Secret Key: Set via `SECRET_KEY` environment variable

**Token Claims:**
- `sub`: Player ID (UUID as string)
- `exp`: Expiration timestamp (Unix epoch)

## Security Features

### JWT Token Security
- Tokens are signed with HS256 algorithm
- Secret key from environment variable
- Automatic expiration (7 days default)
- Token includes player ID as subject claim

### Input Validation
- Pydantic schemas validate all inputs
- Name sanitization (trim whitespace)
- UUID format validation
- Length constraints enforced

### Error Handling
- Database rollback on errors
- Proper HTTP status codes
- Descriptive error messages
- No sensitive information in errors

## Database Integration

**Player Model Fields:**
```python
id: UUID (primary key, auto-generated)
name: str (2-30 chars)
voice_preferences: dict (JSON)
settings: dict (JSON)
created_at: datetime (auto-set)
last_active: datetime (auto-updated)
```

**Automatic Timestamps:**
- `created_at`: Set on player creation
- `last_active`: Updated on login and /me calls

## Usage Examples

### Python Client Example

```python
import requests

# Register new player
response = requests.post(
    "http://localhost:8000/api/auth/register",
    json={"name": "Aragorn"}
)
data = response.json()
token = data["token"]
player_id = data["player"]["id"]

# Login with existing player
response = requests.post(
    "http://localhost:8000/api/auth/login",
    json={"player_id": player_id}
)
new_token = response.json()["token"]

# Get current player info
response = requests.get(
    "http://localhost:8000/api/auth/me",
    headers={"Authorization": f"Bearer {new_token}"}
)
player_info = response.json()
```

### cURL Examples

```bash
# Register
curl -X POST http://localhost:8000/api/auth/register \
  -H "Content-Type: application/json" \
  -d '{"name":"Aragorn"}'

# Login
curl -X POST http://localhost:8000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"player_id":"550e8400-e29b-41d4-a716-446655440000"}'

# Get current player
curl http://localhost:8000/api/auth/me \
  -H "Authorization: Bearer YOUR_TOKEN_HERE"
```

### JavaScript/React Example

```javascript
// Register
const registerResponse = await fetch('http://localhost:8000/api/auth/register', {
  method: 'POST',
  headers: {'Content-Type': 'application/json'},
  body: JSON.stringify({name: 'Aragorn'})
});
const {player, token} = await registerResponse.json();

// Store token
localStorage.setItem('auth_token', token);
localStorage.setItem('player_id', player.id);

// Login
const loginResponse = await fetch('http://localhost:8000/api/auth/login', {
  method: 'POST',
  headers: {'Content-Type': 'application/json'},
  body: JSON.stringify({player_id: player.id})
});
const {token: newToken} = await loginResponse.json();

// Get current player
const meResponse = await fetch('http://localhost:8000/api/auth/me', {
  headers: {'Authorization': `Bearer ${newToken}`}
});
const currentPlayer = await meResponse.json();
```

## Testing

### Run Test Script

```bash
# Start the server
cd backend
uvicorn main:app --reload

# In another terminal, run tests
python test_auth.py
```

### Manual Testing with FastAPI Docs

1. Start server: `uvicorn main:app --reload`
2. Open browser: `http://localhost:8000/docs`
3. Test endpoints interactively:
   - POST /api/auth/register
   - POST /api/auth/login
   - GET /api/auth/me (use "Authorize" button with token)

## Integration with Other Routes

### Protecting Routes

Use the `get_current_player_id` dependency to protect routes:

```python
from fastapi import APIRouter, Depends
from app.core.security import get_current_player_id

router = APIRouter()

@router.get("/protected")
async def protected_route(
    player_id: str = Depends(get_current_player_id)
):
    # player_id is automatically extracted from JWT token
    return {"player_id": player_id}
```

### Getting Full Player Object

```python
from app.db.models import Player
from sqlalchemy.orm import Session
from uuid import UUID

@router.get("/my-data")
async def get_my_data(
    player_id: str = Depends(get_current_player_id),
    db: Session = Depends(get_db)
):
    player = db.query(Player).filter(
        Player.id == UUID(player_id)
    ).first()

    if not player:
        raise HTTPException(status_code=404, detail="Player not found")

    return {"player": player}
```

## Future Enhancements

### Planned Features
- [ ] Password-based authentication
- [ ] Email verification
- [ ] Password reset flow
- [ ] Refresh tokens
- [ ] Multiple device sessions
- [ ] OAuth integration (Google, Discord)
- [ ] Rate limiting
- [ ] Account recovery

### Security Improvements
- [ ] Rotate secret keys
- [ ] Token blacklisting
- [ ] IP-based restrictions
- [ ] 2FA support
- [ ] Audit logging

## Configuration

### Environment Variables

```bash
# .env file
SECRET_KEY="your-secret-key-here"  # Change in production!
ACCESS_TOKEN_EXPIRE_MINUTES=10080  # 7 days
DATABASE_URL="sqlite:///./data/aidm.db"
```

### Production Considerations

1. **Secret Key**: Generate strong random key
   ```bash
   openssl rand -hex 32
   ```

2. **Database**: Use PostgreSQL instead of SQLite
   ```bash
   DATABASE_URL="postgresql://user:pass@localhost/aidm"
   ```

3. **HTTPS**: Always use HTTPS in production

4. **Token Expiration**: Consider shorter expiration for sensitive operations

## File Structure

```
backend/
├── app/
│   ├── api/
│   │   └── routes/
│   │       ├── __init__.py          # Exports all routers
│   │       └── auth.py              # Auth endpoints implementation
│   ├── core/
│   │   ├── config.py                # Settings
│   │   └── security.py              # JWT utilities
│   ├── db/
│   │   ├── database.py              # DB connection
│   │   └── models/
│   │       └── player.py            # Player model
│   └── schemas/
│       ├── auth.py                  # Auth request/response schemas
│       └── player.py                # Player schemas
├── main.py                          # FastAPI app entry point
└── test_auth.py                     # Authentication tests
```

## Troubleshooting

### Common Issues

**Issue: "Could not validate credentials"**
- Check token is being sent in `Authorization: Bearer <token>` header
- Verify token hasn't expired
- Ensure SECRET_KEY matches between token creation and validation

**Issue: "Player not found"**
- Verify player_id exists in database
- Check database connection
- Ensure UUID format is correct

**Issue: "Invalid player ID format"**
- Ensure player_id is a valid UUID
- Check for extra whitespace
- Verify UUID has correct format (8-4-4-4-12 hex digits)

### Debug Mode

Enable debug logging in `config.py`:
```python
DEBUG = True
LOG_LEVEL = "DEBUG"
```

This will show SQL queries and detailed error information.
