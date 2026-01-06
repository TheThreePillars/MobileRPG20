# Token Budget Manager

Manages daily OpenAI API token budgets with automatic tracking and enforcement.

## Features

- **Daily Limits**: Separate limits for mini (2.5M) and premium (250K) models
- **Automatic Reset**: Resets at 00:00 UTC daily
- **Token Estimation**: Accurate token counting using tiktoken
- **Database Persistence**: SQLite/PostgreSQL storage
- **Usage Tracking**: Historical usage data and statistics

## Daily Limits

- **Mini Models** (gpt-4o-mini): 2,500,000 tokens/day
- **Premium Models** (gpt-4o): 250,000 tokens/day

## Quick Start

### 1. Basic Usage

```python
from app.db.database import get_db
from app.services.ai.token_budget import get_budget_manager

# Get database session
db = next(get_db())

# Create budget manager
manager = get_budget_manager(db)

# Estimate tokens for text
tokens = manager.estimate_tokens("Hello, adventurer!")
print(f"Tokens: {tokens}")  # Output: Tokens: 4
```

### 2. Check Budget Before API Call

```python
# Estimate request tokens
messages = [
    {"role": "system", "content": "You are a DM."},
    {"role": "user", "content": "I attack the goblin!"}
]

estimate = manager.estimate_request_tokens(
    messages=messages,
    max_completion_tokens=800,
    model='gpt-4o-mini'
)

# Check if request fits budget
can_proceed, message = manager.can_make_request(
    estimate['total'],
    model='gpt-4o-mini'
)

if can_proceed:
    # Make API call
    response = openai.chat.completions.create(...)

    # Record actual usage
    manager.record_usage(
        input_tokens=response.usage.prompt_tokens,
        output_tokens=response.usage.completion_tokens,
        model='gpt-4o-mini'
    )
else:
    print(f"Budget exceeded: {message}")
```

### 3. Get Usage Statistics

```python
stats = manager.get_usage_stats()

print(f"Date: {stats['date']}")
print(f"Mini model usage: {stats['mini_models']['percent_used']:.1f}%")
print(f"Remaining: {stats['mini_models']['remaining']:,} tokens")
```

## API Reference

### TokenBudgetManager

#### Methods

**estimate_tokens(text, model='gpt-4o-mini') -> int**
- Estimate tokens for a single text string
- Uses tiktoken for accurate counting

```python
tokens = manager.estimate_tokens("Hello world!", "gpt-4o-mini")
```

**estimate_messages_tokens(messages, model='gpt-4o-mini') -> int**
- Estimate tokens for chat messages
- Includes format overhead

```python
messages = [
    {"role": "system", "content": "You are helpful."},
    {"role": "user", "content": "Hello!"}
]
tokens = manager.estimate_messages_tokens(messages)
```

**estimate_request_tokens(messages, max_completion_tokens, model) -> dict**
- Estimate total tokens for complete API request
- Returns: `{'input': int, 'estimated_output': int, 'total': int}`

```python
estimate = manager.estimate_request_tokens(
    messages=messages,
    max_completion_tokens=800,
    model='gpt-4o-mini'
)
print(estimate['total'])
```

**can_make_request(estimated_tokens, model='gpt-4o-mini') -> (bool, str)**
- Check if request fits daily budget
- Returns: (can_proceed, message)

```python
can_proceed, message = manager.can_make_request(1000, 'gpt-4o-mini')
if not can_proceed:
    raise Exception(message)
```

**record_usage(input_tokens, output_tokens, model, request_metadata=None)**
- Record actual token usage from API response
- Updates database

```python
manager.record_usage(
    input_tokens=500,
    output_tokens=300,
    model='gpt-4o-mini',
    request_metadata={'session_id': '123'}
)
```

**get_remaining_tokens(model='gpt-4o-mini') -> int**
- Get remaining tokens for model type

```python
remaining = manager.get_remaining_tokens('gpt-4o-mini')
print(f"Remaining: {remaining:,}")
```

**get_usage_stats() -> dict**
- Get current day usage statistics
- Includes mini and premium model stats

```python
stats = manager.get_usage_stats()
print(stats['mini_models']['percent_used'])
```

**get_historical_usage(days=7) -> list**
- Get historical usage for last N days

```python
history = manager.get_historical_usage(days=7)
for record in history:
    print(f"{record['date']}: {record['mini_tokens']:,} tokens")
```

## Database Model

### TokenUsage

Tracks daily token usage:

```python
class TokenUsage:
    id: int
    date: date  # Unique per day
    mini_tokens_used: int
    premium_tokens_used: int
    total_requests: int
    created_at: datetime
    updated_at: datetime
```

## Integration Examples

### FastAPI Endpoint

```python
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.db.database import get_db
from app.services.ai.token_budget import get_budget_manager

router = APIRouter()

@router.post('/api/dm/narrate')
async def narrate_action(
    request: NarrateRequest,
    db: Session = Depends(get_db)
):
    manager = get_budget_manager(db)

    # Build messages
    messages = build_messages(request)

    # Estimate tokens
    estimate = manager.estimate_request_tokens(
        messages=messages,
        max_completion_tokens=800,
        model='gpt-4o-mini'
    )

    # Check budget
    can_proceed, message = manager.can_make_request(
        estimate['total'],
        'gpt-4o-mini'
    )

    if not can_proceed:
        raise HTTPException(status_code=429, detail=message)

    # Make API call
    response = await openai.chat.completions.create(
        model='gpt-4o-mini',
        messages=messages,
        max_tokens=800
    )

    # Record usage
    manager.record_usage(
        input_tokens=response.usage.prompt_tokens,
        output_tokens=response.usage.completion_tokens,
        model='gpt-4o-mini',
        request_metadata={'session_id': request.session_id}
    )

    return {'narration': response.choices[0].message.content}
```

### WebSocket Integration

```python
async def handle_narration_request(websocket, message, db):
    manager = get_budget_manager(db)

    # Check budget
    estimate = manager.estimate_request_tokens(
        messages=message['messages'],
        max_completion_tokens=800,
        model='gpt-4o-mini'
    )

    can_proceed, budget_message = manager.can_make_request(
        estimate['total'],
        'gpt-4o-mini'
    )

    if not can_proceed:
        await websocket.send_json({
            'type': 'error',
            'error': budget_message
        })
        return

    # Process request...
```

## Testing

Run the test suite:

```bash
cd backend
python -m app.services.ai.test_token_budget
```

## Monitoring

Check current usage:

```python
stats = manager.get_usage_stats()

if stats['mini_models']['percent_used'] > 90:
    print("WARNING: Approaching daily token limit!")
```

## Best Practices

1. **Always estimate before API calls**
   - Prevents budget overruns
   - Allows graceful degradation

2. **Record actual usage immediately**
   - Use response.usage from OpenAI API
   - Include metadata for debugging

3. **Monitor usage patterns**
   - Check stats regularly
   - Adjust max_completion_tokens if needed

4. **Handle budget exceeded gracefully**
   - Return friendly error messages
   - Suggest when budget resets

5. **Use appropriate models**
   - Mini for narration (cheaper, higher limit)
   - Premium for complex decisions (expensive, lower limit)

## Troubleshooting

### Budget exceeded too often

- Reduce max_completion_tokens (800 → 600)
- Shorten system prompts
- Use event summarization
- Cache common responses

### Token estimation inaccurate

- Use `estimate_messages_tokens()` for chat format
- tiktoken is more accurate than simple counting
- Add 10% safety margin for estimates

### Historical data missing

- Check database migrations ran
- Verify init_db() called on startup
- Check date format (UTC dates)

## Future Enhancements

- Per-user token budgets
- Cost tracking ($$ not just tokens)
- Budget alerts/notifications
- Dynamic budget adjustment
- Token usage analytics dashboard
