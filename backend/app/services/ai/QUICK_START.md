# DM Engine - Quick Start Guide

## Installation

```bash
# Dependencies already in requirements.txt
pip install -r requirements.txt
```

## Setup

1. Add OpenAI API key to `.env`:
```bash
OPENAI_API_KEY=your-key-here
```

2. Import and initialize:
```python
from app.services.ai.dm_engine import create_dm_engine

dm = create_dm_engine(db_session)
```

## Basic Usage

### 1. Generate Narration

```python
context = {
    'campaign_name': 'My Campaign',
    'difficulty': 'normal',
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
    'current_location': 'Dark Forest',
    'active_quest': 'Find the artifact',
    'recent_events': ['Defeated bandits', 'Found map'],
    'narration_style': 'normal',  # brief, normal, detailed
    'game_mode': 'exploration'     # exploration, combat, roleplay
}

result = await dm.generate_narration(
    "The party searches for tracks",
    context
)

print(result['narration'])
```

### 2. Combat Action

```python
context['game_mode'] = 'combat'

result = await dm.process_combat_action(
    action="attack with sword",
    attacker={'name': 'Theron', 'class': 'Fighter', 'level': 3},
    target={'name': 'Goblin'},
    context=context
)
```

### 3. Scene Description

```python
result = await dm.describe_scene(
    location="Ancient Temple",
    context=context,
    focus="traps"  # Optional focus
)
```

### 4. NPC Dialogue

```python
result = await dm.respond_to_dialogue(
    npc={
        'name': 'Merchant',
        'role': 'Shop owner',
        'personality': 'Friendly and talkative'
    },
    player_message="What do you know about the temple?",
    context=context
)
```

## Error Handling

```python
result = await dm.generate_narration(action, context)

if result['success']:
    # API call succeeded
    narration = result['narration']
    tokens = result['tokens_used']['total']
else:
    # API error or budget exceeded
    error = result['error']
    fallback_narration = result['narration']  # Still usable!
```

## Token Budget

```python
from app.services.ai.token_budget import get_budget_manager

budget = get_budget_manager(db)
stats = budget.get_usage_stats()

print(f"Used: {stats['mini_models']['used']:,}")
print(f"Remaining: {stats['mini_models']['remaining']:,}")
```

## History Management

```python
# Clear at session start
dm.clear_history()

# Compress periodically
dm.compress_history(keep_last_n=6)

# Check history size
summary = dm.get_history_summary()
print(f"Messages: {summary['message_count']}")
```

## Common Patterns

### Session Start
```python
dm = create_dm_engine(db)
dm.clear_history()
context = build_initial_context()
```

### Turn Processing
```python
# Update context with recent events
context['recent_events'].append(last_action)
context['recent_events'] = context['recent_events'][-5:]

# Generate response
result = await dm.generate_narration(player_action, context)

# Send to players
if result['success']:
    send_narration(result['narration'])
```

### Mode Switching
```python
# Enter combat
context['game_mode'] = 'combat'
context['narration_style'] = 'brief'

# Exit combat
context['game_mode'] = 'exploration'
context['narration_style'] = 'normal'
```

## Configuration

Edit constants in `dm_engine.py`:

```python
DEFAULT_MODEL = 'gpt-4o-mini'
MAX_COMPLETION_TOKENS = 800
TEMPERATURE = 0.8
```

## Testing

```bash
# Run unit tests
pytest app/services/ai/test_dm_engine.py -v

# Run examples (needs API key)
export OPENAI_API_KEY=your-key
python -m app.services.ai.example_dm_usage
```

## Tips

1. Use `brief` narration for combat (faster, cheaper)
2. Use `detailed` for exploration (immersive)
3. Clear history at session start
4. Compress history every 10-15 turns
5. Monitor token usage with budget manager
6. Update `recent_events` to maintain context
7. Handle errors gracefully with fallback narration

## Full Example

```python
from app.services.ai.dm_engine import create_dm_engine
from app.services.ai.token_budget import get_budget_manager

# Setup
dm = create_dm_engine(db)
dm.clear_history()

context = {
    'campaign_name': 'Test Campaign',
    'difficulty': 'normal',
    'party_level': 1,
    'characters': [
        {'name': 'Hero', 'class': 'Fighter', 'level': 1, 'race': 'Human'}
    ],
    'current_location': 'Village',
    'narration_style': 'normal',
    'game_mode': 'exploration'
}

# Game loop
while True:
    action = get_player_action()

    result = await dm.generate_narration(action, context)

    if result['success']:
        send_to_players(result['narration'])
        context['recent_events'].append(action)
    else:
        log_error(result['error'])
        send_to_players(result['narration'])  # Fallback

    # Compress history periodically
    if len(dm.conversation_history) > 20:
        dm.compress_history(keep_last_n=6)
```

## Troubleshooting

**"OpenAI API key not provided"**
- Set `OPENAI_API_KEY` in `.env`

**Token budget exceeded**
- Check usage: `budget.get_usage_stats()`
- Reduce `max_tokens` or use `brief` style
- Wait for daily reset at 00:00 UTC

**Slow responses**
- Use `brief` narration style
- Reduce `MAX_COMPLETION_TOKENS`
- Use combat mode for faster responses

**Not following rules**
- Add more context to `recent_events`
- Be more specific in action descriptions
- Lower `TEMPERATURE` for consistency

## See Also

- `README_DM_ENGINE.md` - Full documentation
- `example_dm_usage.py` - Complete examples
- `test_dm_engine.py` - Test suite
