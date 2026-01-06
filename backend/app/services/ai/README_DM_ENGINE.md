# Dungeon Master Engine

AI-powered narration engine using GPT-4o-mini for Pathfinder 1st Edition campaigns.

## Features

- Campaign-aware context management
- Multiple game modes (exploration, combat, roleplay)
- Token budget integration with graceful degradation
- Pathfinder 1e rule adherence
- Conversation history tracking
- Fallback narration when API unavailable

## Installation

Already included in requirements.txt:
```
openai==1.10.0
tiktoken==0.5.2
```

Set your OpenAI API key in `.env`:
```
OPENAI_API_KEY=your-key-here
```

## Quick Start

```python
from sqlalchemy.orm import Session
from app.services.ai.dm_engine import create_dm_engine

# Create DM engine instance
dm = create_dm_engine(db_session)

# Build campaign context
context = {
    'campaign_name': 'The Lost Mines',
    'difficulty': 'normal',  # easy, normal, hard, deadly
    'party_level': 3,
    'characters': [
        {
            'name': 'Theron',
            'class': 'Fighter',
            'level': 3,
            'race': 'Human',
            'status': 'Healthy'
        }
    ],
    'current_location': 'Ancient Dungeon',
    'active_quest': 'Find the artifact',
    'recent_events': [
        'Defeated goblin scouts',
        'Found hidden entrance'
    ],
    'narration_style': 'normal',  # brief, normal, detailed
    'game_mode': 'exploration'  # exploration, combat, roleplay
}

# Generate narration
result = await dm.generate_narration(
    "The party searches for traps",
    context
)

if result['success']:
    print(result['narration'])
else:
    print(f"Error: {result['error']}")
    print(f"Fallback: {result['narration']}")
```

## API Reference

### DungeonMasterEngine

Main class for AI-powered DM narration.

#### `__init__(db, openai_api_key=None, model='gpt-4o-mini')`

Initialize the DM engine.

**Parameters:**
- `db` (Session): SQLAlchemy database session
- `openai_api_key` (str, optional): OpenAI API key (uses settings.OPENAI_API_KEY if not provided)
- `model` (str): OpenAI model to use (default: 'gpt-4o-mini')

#### `async generate_narration(player_actions, context, max_tokens=None)`

Generate DM narration response to player actions.

**Parameters:**
- `player_actions` (str): Description of what players are doing
- `context` (dict): Campaign context (see Context Format below)
- `max_tokens` (int, optional): Override default max completion tokens (default: 800)

**Returns:**
```python
{
    'narration': str,  # Generated narration text
    'tokens_used': {
        'input': int,
        'output': int,
        'total': int
    },
    'success': bool,
    'error': str | None,
    'fallback_used': bool
}
```

#### `async process_combat_action(action, attacker, target, context)`

Process and narrate a combat action.

**Parameters:**
- `action` (str): Type of action (e.g., "attack", "cast spell")
- `attacker` (dict): Attacker info `{'name': str, 'class': str, 'level': int}`
- `target` (dict | None): Target info or None
- `context` (dict): Campaign context

**Returns:** Same format as `generate_narration()`

**Example:**
```python
result = await dm.process_combat_action(
    action="attack with longsword",
    attacker={'name': 'Theron', 'class': 'Fighter', 'level': 3},
    target={'name': 'Goblin Warrior'},
    context=context
)
```

#### `async describe_scene(location, context, focus=None)`

Generate detailed scene description.

**Parameters:**
- `location` (str): Location name/description
- `context` (dict): Campaign context
- `focus` (str, optional): Specific focus (e.g., "traps", "treasure", "NPCs")

**Example:**
```python
result = await dm.describe_scene(
    location="A torch-lit treasure chamber",
    context=context,
    focus="treasure"
)
```

#### `async respond_to_dialogue(npc, player_message, context)`

Generate NPC dialogue response.

**Parameters:**
- `npc` (dict): NPC info with 'name', 'role', 'personality'
- `player_message` (str): What player said to NPC
- `context` (dict): Campaign context

**Example:**
```python
result = await dm.respond_to_dialogue(
    npc={
        'name': 'Grimjaw',
        'role': 'Tavern keeper',
        'personality': 'Gruff but helpful'
    },
    player_message="What do you know about the lost mines?",
    context=context
)
```

#### `clear_history()`

Clear conversation history (useful for new sessions).

#### `compress_history(keep_last_n=6)`

Compress history by keeping only recent messages.

#### `get_history_summary()`

Get summary of conversation history with token estimates.

## Context Format

The context dictionary controls how the AI DM responds:

```python
context = {
    # Required fields
    'campaign_name': str,  # Campaign name
    'difficulty': str,     # easy, normal, hard, deadly
    'party_level': int,    # Average party level
    'characters': [        # Party members
        {
            'name': str,
            'class': str,
            'level': int,
            'race': str,
            'status': str  # e.g., "Healthy", "Wounded"
        }
    ],
    'current_location': str,    # Where party is now
    'narration_style': str,     # brief, normal, detailed
    'game_mode': str,           # exploration, combat, roleplay

    # Optional fields
    'active_quest': str,        # Current quest description
    'recent_events': [str],     # Last 5-10 events
}
```

### Game Modes

**Exploration Mode:**
- Focus on environment, discovery, atmosphere
- Longer, more descriptive narration
- Encourages investigation and interaction

**Combat Mode:**
- Tactical descriptions with clear positioning
- Requests specific rolls (attack, damage, saves)
- Faster, action-focused narration
- Reduced token limit (400 tokens) for speed

**Roleplay Mode:**
- Character interactions and emotions
- NPC personality and dialogue
- Social skill checks when appropriate

### Narration Styles

**Brief:**
- Concise, action-focused
- ~200-400 tokens
- Faster responses

**Normal:**
- Descriptive with moderate detail
- ~400-600 tokens
- Balanced pacing

**Detailed:**
- Vivid, atmospheric descriptions
- ~600-800 tokens
- Rich, immersive narration

### Difficulty Settings

**Easy:**
- Encounters below party level
- Generous resource availability
- Hints and guidance provided

**Normal:**
- Encounters at party level
- Balanced challenges
- Standard resource management

**Hard:**
- Encounters above party level
- Resource management critical
- Tactical thinking required

**Deadly:**
- Multiple tough encounters
- High-stakes situations
- Punishing consequences

## Token Budget Integration

The DM engine automatically manages token budgets:

```python
# Budget is checked before each API call
result = await dm.generate_narration(action, context)

if result['fallback_used']:
    # Budget exceeded or API error
    print(f"Using fallback: {result['error']}")

# View token usage
print(f"Tokens used: {result['tokens_used']['total']}")

# Check remaining budget
from app.services.ai.token_budget import get_budget_manager
budget_mgr = get_budget_manager(db)
stats = budget_mgr.get_usage_stats()
print(f"Remaining: {stats['mini_models']['remaining']:,} tokens")
```

### Graceful Degradation

When token budget is exceeded:
1. API call is prevented
2. Fallback narration is returned
3. Error message explains the issue
4. `fallback_used` flag is set to `True`

Fallback narration provides basic continuation so gameplay isn't interrupted.

## Best Practices

### 1. Context Management

```python
# Update context as game progresses
context['current_location'] = "Deep Cave"
context['recent_events'].append("Found mysterious artifact")

# Clear old events (keep last 5)
context['recent_events'] = context['recent_events'][-5:]
```

### 2. History Management

```python
# Clear history at session start
dm.clear_history()

# Compress periodically (every 10-15 interactions)
if len(dm.conversation_history) > 20:
    dm.compress_history(keep_last_n=6)

# Check history size
summary = dm.get_history_summary()
print(f"History: {summary['message_count']} messages, "
      f"{summary['estimated_tokens']} tokens")
```

### 3. Error Handling

```python
result = await dm.generate_narration(action, context)

if not result['success']:
    # Log error for debugging
    logger.error(f"DM narration failed: {result['error']}")

    # Use fallback narration
    narration = result['narration']

    # Optionally notify players
    if 'budget exceeded' in result['error'].lower():
        notify_players("AI DM is temporarily limited. Using simplified narration.")
else:
    narration = result['narration']

# Continue with narration regardless
send_to_players(narration)
```

### 4. Mode-Specific Usage

```python
# Exploration - detailed descriptions
context['game_mode'] = 'exploration'
context['narration_style'] = 'detailed'
result = await dm.describe_scene("Abandoned Temple", context)

# Combat - fast tactical narration
context['game_mode'] = 'combat'
context['narration_style'] = 'brief'
result = await dm.process_combat_action(...)

# Roleplay - character interactions
context['game_mode'] = 'roleplay'
context['narration_style'] = 'normal'
result = await dm.respond_to_dialogue(...)
```

## Testing

Run unit tests:
```bash
pytest backend/app/services/ai/test_dm_engine.py -v
```

Run integration tests (requires API key):
```bash
export OPENAI_API_KEY=your-key
pytest backend/app/services/ai/test_dm_engine.py -v --skip-skip
```

## Troubleshooting

### "OpenAI API key not provided"
**Solution:** Set `OPENAI_API_KEY` in `.env` or pass to constructor:
```python
dm = create_dm_engine(db, openai_api_key='your-key')
```

### Token budget exceeded frequently
**Solutions:**
1. Reduce `max_tokens` parameter (800 → 600)
2. Use 'brief' narration style
3. Compress history more frequently
4. Upgrade to higher tier OpenAI plan

### Responses don't follow Pathfinder rules
**Solutions:**
1. Include more specific rule context in `recent_events`
2. Add rule clarifications to character info
3. Use clearer action descriptions
4. Lower temperature (modify `TEMPERATURE` constant)

### Slow response times
**Solutions:**
1. Reduce `max_tokens`
2. Use 'brief' narration style
3. Clear history more often
4. Use combat mode for faster tactical responses

## Examples

See `example_integration.py` for complete working examples including:
- Campaign setup
- Session management
- Multi-turn conversations
- Error handling
- Token tracking

## Architecture

```
DungeonMasterEngine
├── TokenBudgetManager (token tracking)
├── OpenAI Client (API calls)
└── Conversation History (context)

Request Flow:
1. Build system prompt with context
2. Add conversation history
3. Estimate token usage
4. Check token budget
5. Make API call (if budget allows)
6. Record actual usage
7. Update conversation history
8. Return result or fallback
```

## Performance

**Typical Response Times:**
- Exploration: 2-4 seconds (800 tokens)
- Combat: 1-2 seconds (400 tokens)
- Dialogue: 1-2 seconds (400 tokens)

**Token Usage:**
- System prompt: ~300-500 tokens
- User message: ~20-100 tokens
- Response: ~200-800 tokens
- **Total per request: ~500-1400 tokens**

**Daily Limits (Tier 1-2):**
- Mini models: 2,500,000 tokens/day
- Estimated requests: ~2,000-5,000/day
- Typical session: ~50-200 requests

## License

Part of AI Dungeon Master - Pathfinder 1e project.
