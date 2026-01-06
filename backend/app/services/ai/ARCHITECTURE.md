# DM Engine Architecture

## System Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                        Frontend (Mobile/Web)                     │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐          │
│  │ Game Screen  │  │ Chat/Actions │  │ Token Budget │          │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘          │
└─────────┼──────────────────┼──────────────────┼─────────────────┘
          │                  │                  │
          │ WebSocket/HTTP   │                  │
          ▼                  ▼                  ▼
┌─────────────────────────────────────────────────────────────────┐
│                         FastAPI Backend                          │
│  ┌───────────────────────────────────────────────────────────┐  │
│  │                    API Endpoints                           │  │
│  │  /api/dm/narrate   /api/dm/combat   /api/dm/scene        │  │
│  │  /api/dm/dialogue  /api/dm/budget                         │  │
│  └─────────────┬──────────────────────────────────────────────┘  │
│                │                                                  │
│                ▼                                                  │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │            DungeonMasterEngine                            │   │
│  │  ┌────────────────────────────────────────────────────┐  │   │
│  │  │  generate_narration()                              │  │   │
│  │  │  process_combat_action()                           │  │   │
│  │  │  describe_scene()                                  │  │   │
│  │  │  respond_to_dialogue()                             │  │   │
│  │  └───────────┬────────────────────────────────────────┘  │   │
│  │              │                                            │   │
│  │              ▼                                            │   │
│  │  ┌──────────────────┐        ┌──────────────────┐       │   │
│  │  │ System Prompt    │        │ History Manager  │       │   │
│  │  │ Builder          │        │ - Track context  │       │   │
│  │  │ - Campaign ctx   │        │ - Compress       │       │   │
│  │  │ - Game mode      │        │ - Clear          │       │   │
│  │  │ - Party info     │        └──────────────────┘       │   │
│  │  └──────────┬───────┘                                    │   │
│  └─────────────┼──────────────────────────────────────────┘    │
│                │                                                 │
│                ▼                                                 │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │            TokenBudgetManager                             │  │
│  │  ┌────────────────────────────────────────────────────┐  │  │
│  │  │  can_make_request()   - Pre-check budget           │  │  │
│  │  │  record_usage()       - Track actual usage         │  │  │
│  │  │  estimate_tokens()    - Count with tiktoken        │  │  │
│  │  └────────────┬───────────────────────────────────────┘  │  │
│  └───────────────┼──────────────────────────────────────────┘  │
└────────────────┼─────────────────────────────────────────────┘
                 │
                 ▼
┌─────────────────────────────────────────────────────────────────┐
│                      Database (SQLAlchemy)                       │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │ token_usage table                                         │  │
│  │  - date (PK)                                              │  │
│  │  - mini_tokens_used                                       │  │
│  │  - premium_tokens_used                                    │  │
│  │  - total_requests                                         │  │
│  └──────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
                 │
                 ▼
┌─────────────────────────────────────────────────────────────────┐
│                       OpenAI API                                 │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │ GPT-4o-mini                                               │  │
│  │  - Chat completion endpoint                              │  │
│  │  - Token usage tracking                                   │  │
│  │  - Error handling                                         │  │
│  └──────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
```

## Request Flow

### 1. Narration Generation Flow

```
Player Action
     │
     ▼
[1] FastAPI Endpoint receives request
     │
     ▼
[2] Query database for campaign context
     │  - Campaign details
     │  - Party composition
     │  - Recent events
     │  - Active quests
     ▼
[3] Build context dictionary
     │
     ▼
[4] Create/Get DM Engine instance
     │
     ▼
[5] Build system prompt with context
     │  - Campaign name & difficulty
     │  - Party members & levels
     │  - Current location & quest
     │  - Game mode guidelines
     │  - Pathfinder 1e rules
     ▼
[6] Build messages array
     │  - System prompt
     │  - Conversation history (last 10)
     │  - Current player action
     ▼
[7] Estimate token usage (tiktoken)
     │
     ▼
[8] Check token budget
     │
     ├─[NO]─> Return fallback narration
     │         + Error message
     │         + fallback_used: true
     │
     └─[YES]─> Continue
               ▼
          [9] Call OpenAI API
               │  - model: gpt-4o-mini
               │  - messages: built array
               │  - max_tokens: 800 (or 400 for combat)
               │  - temperature: 0.8
               ▼
          [10] Receive response
               │
               ├─[ERROR]─> Return fallback
               │
               └─[SUCCESS]─> Continue
                             ▼
                        [11] Extract narration
                             ▼
                        [12] Record actual token usage
                             ▼
                        [13] Update conversation history
                             ▼
                        [14] Return response
                             │  - narration text
                             │  - tokens_used
                             │  - success: true
                             ▼
                        [15] Send to frontend
                             ▼
                        [16] Display to players
```

### 2. Token Budget Check Flow

```
Request Received
     │
     ▼
Get today's date (UTC)
     │
     ▼
Query token_usage table for today
     │
     ├─[Not Found]─> Create new record
     │                - date: today
     │                - mini_tokens_used: 0
     │                - premium_tokens_used: 0
     │
     └─[Found]─> Get existing record
                  ▼
Check model type (mini vs premium)
     │
     ├─[Mini Model]─> Check mini_tokens_used
     │                 - Limit: 2,500,000
     │
     └─[Premium]─> Check premium_tokens_used
                   - Limit: 250,000
                   ▼
Calculate: used + estimated > limit?
     │
     ├─[YES]─> Return (False, "Budget exceeded")
     │
     └─[NO]──> Return (True, "Budget OK")
```

### 3. History Management Flow

```
Conversation Start
     │
     ▼
Initialize empty history []
     │
     ▼
[For each turn]
     │
     ▼
Add user message to history
     │
     ▼
Generate narration
     │
     ▼
Add assistant response to history
     │
     ▼
Check history length
     │
     ├─[> 20 messages]─> Compress
     │                    Keep last 6
     │
     └─[<= 20]─> Continue
                  ▼
Include last 10 in next request
```

## Component Details

### DungeonMasterEngine

**Responsibilities:**
- Generate contextual narration
- Manage conversation history
- Coordinate with token budget
- Handle API errors gracefully
- Provide fallback narration

**State:**
- `db`: Database session
- `client`: OpenAI client
- `model`: Model name
- `budget_manager`: Token budget manager
- `conversation_history`: List of messages

**Key Methods:**
```python
async generate_narration(
    player_actions: str,
    context: dict,
    max_tokens: int = 800
) -> dict

async process_combat_action(
    action: str,
    attacker: dict,
    target: dict | None,
    context: dict
) -> dict

async describe_scene(
    location: str,
    context: dict,
    focus: str = None
) -> dict

async respond_to_dialogue(
    npc: dict,
    player_message: str,
    context: dict
) -> dict
```

### TokenBudgetManager

**Responsibilities:**
- Track daily token usage
- Enforce budget limits
- Estimate token counts
- Prevent budget overruns

**State:**
- `db`: Database session
- `_encoders`: Cached tiktoken encoders

**Key Methods:**
```python
can_make_request(
    estimated_tokens: int,
    model: str
) -> tuple[bool, str]

record_usage(
    input_tokens: int,
    output_tokens: int,
    model: str,
    metadata: dict = None
) -> None

estimate_tokens(
    text: str,
    model: str
) -> int

get_usage_stats() -> dict
```

## Context Structure

```python
context = {
    # Campaign info
    'campaign_name': str,
    'difficulty': 'easy' | 'normal' | 'hard' | 'deadly',
    'party_level': int,

    # Party composition
    'characters': [
        {
            'name': str,
            'class': str,      # Fighter, Wizard, etc.
            'level': int,
            'race': str,       # Human, Elf, etc.
            'status': str      # "Healthy", "Wounded (20/35 HP)"
        }
    ],

    # Current state
    'current_location': str,
    'active_quest': str | None,
    'recent_events': [str],  # Last 5-10 events

    # Narration settings
    'narration_style': 'brief' | 'normal' | 'detailed',
    'game_mode': 'exploration' | 'combat' | 'roleplay'
}
```

## Data Flow Examples

### Example 1: Successful Narration

```
Input:
  campaign_id: 123
  player_actions: "I search for traps"
  game_mode: "exploration"

Processing:
  1. Query campaign → "The Lost Mines"
  2. Query characters → [Theron, Lyra]
  3. Build context → Full context dict
  4. Build prompt → ~400 tokens
  5. Estimate total → ~1200 tokens
  6. Check budget → 1,500,000 remaining ✓
  7. Call OpenAI → Success
  8. Receive → "As you carefully examine..."
  9. Record usage → 450 input + 620 output

Output:
  {
    "success": true,
    "narration": "As you carefully examine the stone corridor...",
    "tokens_used": {
      "input": 450,
      "output": 620,
      "total": 1070
    },
    "fallback_used": false
  }
```

### Example 2: Budget Exceeded

```
Input:
  campaign_id: 123
  player_actions: "I attack the dragon"

Processing:
  1. Build context → Full context
  2. Estimate → 1300 tokens
  3. Check budget → 500 remaining ✗
  4. Skip API call
  5. Generate fallback

Output:
  {
    "success": false,
    "narration": "Your combat action is noted. Make your attack roll...",
    "tokens_used": {"input": 0, "output": 0, "total": 0},
    "error": "Token budget exceeded for mini models. Used: 2,499,500/2,500,000...",
    "fallback_used": true
  }
```

### Example 3: API Error

```
Input:
  campaign_id: 123
  player_actions: "I open the door"

Processing:
  1. Build context
  2. Check budget ✓
  3. Call OpenAI → Network error
  4. Catch exception
  5. Generate fallback

Output:
  {
    "success": false,
    "narration": "You proceed with your action. The DM will continue...",
    "tokens_used": {"input": 0, "output": 0, "total": 0},
    "error": "OpenAI API error: Connection timeout",
    "fallback_used": true
  }
```

## Game Mode Behavior

### Exploration Mode

**Focus:** Environment, discovery, atmosphere

**System Prompt Additions:**
- "Focus on environment, discovery, and atmosphere"
- "Provide detailed sensory descriptions"
- "Encourage investigation and interaction"

**Response Style:**
- Longer narration (600-800 tokens)
- Rich descriptions
- Multiple interaction points
- Questions to players

### Combat Mode

**Focus:** Tactical, clear, fast

**System Prompt Additions:**
- "Tactical descriptions with clear positioning"
- "Request specific rolls (attack, damage, saves)"
- "Dramatic action narration"

**Response Style:**
- Shorter narration (300-400 tokens)
- Action-focused
- Specific roll requests
- Clear outcomes

### Roleplay Mode

**Focus:** Characters, emotions, dialogue

**System Prompt Additions:**
- "Character interactions and emotional moments"
- "NPC personality and dialogue"
- "Social skill checks when appropriate"

**Response Style:**
- Medium narration (400-600 tokens)
- Character voice
- Emotional beats
- Relationship dynamics

## Error Handling Strategy

```
┌─────────────────┐
│ Request Starts  │
└────────┬────────┘
         │
         ▼
    ┌─────────┐
    │  Try    │
    └────┬────┘
         │
         ├─> Build context
         │
         ├─> Check budget
         │   │
         │   ├─[FAIL]─> Return fallback
         │   │
         │   └─[OK]─> Continue
         │
         ├─> Call OpenAI
         │   │
         │   ├─[OpenAIError]─> Catch → Fallback
         │   │
         │   ├─[NetworkError]─> Catch → Fallback
         │   │
         │   └─[Success]─> Continue
         │
         └─> Return result
              │
              ▼
    ┌──────────────────┐
    │ Frontend         │
    │ - Always has text│
    │ - Shows fallback │
    │   indicator      │
    │ - Game continues │
    └──────────────────┘
```

## Performance Optimization

### 1. Token Reduction Strategies

```
Long narration (800 tokens):
  System prompt: 500
  User message: 100
  Response: 800
  Total: 1,400 tokens

Optimized (400 tokens):
  System prompt: 300 (compressed)
  User message: 50 (brief)
  Response: 400
  Total: 750 tokens

Savings: 46% reduction
```

### 2. History Compression

```
Before compression (20 messages):
  Estimated tokens: 8,000

After compression (6 messages):
  Estimated tokens: 2,400

Savings: 70% reduction
```

### 3. Mode-Specific Tokens

```
Exploration: 800 max tokens (immersive)
Combat: 400 max tokens (fast)
Roleplay: 400 max tokens (focused)

Average weighted by frequency:
  50% exploration × 800 = 400
  30% combat × 400 = 120
  20% roleplay × 400 = 80
  Average: 600 tokens/request
```

## Scalability Considerations

### Single Campaign

```
Typical Session:
  - Duration: 2-4 hours
  - Turns: 50-100
  - Tokens per turn: 600 avg
  - Total: 30,000-60,000 tokens
  - Budget impact: 1.2-2.4%
```

### Multiple Campaigns

```
Daily Capacity:
  - Budget: 2,500,000 tokens
  - Avg per turn: 600 tokens
  - Max turns: ~4,100/day
  - Concurrent campaigns: 20-40

Recommended limits:
  - 10 active campaigns
  - 200 turns each/day
  - Total: 2,000 turns
  - Usage: ~1,200,000 tokens (48%)
```

## Security & Privacy

### API Key Protection
- Stored in environment variables
- Never exposed to frontend
- Backend-only access

### Input Validation
- Campaign context validated
- Player actions sanitized
- Character limits enforced

### Rate Limiting
- Token budget as natural rate limit
- Optional per-user rate limiting
- DDoS protection via budget

## Monitoring & Logging

### What to Log

```python
logger.info(f"DM narration requested", extra={
    'campaign_id': campaign_id,
    'game_mode': context['game_mode'],
    'estimated_tokens': estimate['total']
})

logger.info(f"DM narration generated", extra={
    'campaign_id': campaign_id,
    'actual_tokens': result['tokens_used']['total'],
    'success': result['success'],
    'fallback_used': result.get('fallback_used', False)
})

if not result['success']:
    logger.error(f"DM narration failed", extra={
        'error': result['error'],
        'campaign_id': campaign_id
    })
```

### Metrics to Track

- Total tokens used per day
- Average tokens per request
- Success/failure rate
- Fallback usage frequency
- Response times by mode
- Budget utilization percentage

## Future Enhancements

### 1. Response Streaming
```python
async def generate_narration_stream(...)
    # Stream tokens as they arrive
    # Better UX for long narrations
```

### 2. Context Summarization
```python
async def summarize_session(...)
    # Compress long histories
    # Maintain key plot points
```

### 3. Multi-model Support
```python
# Use different models for different needs
exploration: gpt-4o (premium quality)
combat: gpt-4o-mini (speed)
dialogue: gpt-4o-mini (cost effective)
```

### 4. Caching
```python
# Cache common responses
# Scene descriptions
# Generic combat narrations
# NPC personalities
```

### 5. Fine-tuning
```python
# Train custom model on Pathfinder rules
# Better rule adherence
# More consistent style
```
