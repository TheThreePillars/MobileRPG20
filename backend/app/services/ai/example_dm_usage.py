"""
Practical examples of using DungeonMasterEngine

Run with: python -m backend.app.services.ai.example_dm_usage
"""

import asyncio
import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.database import Base
from app.services.ai.dm_engine import create_dm_engine
from app.services.ai.token_budget import get_budget_manager


# Setup database (use in-memory for examples)
def get_example_db():
    """Create example database session."""
    engine = create_engine('sqlite:///:memory:')
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine)
    return SessionLocal()


# Example 1: Basic Exploration
async def example_exploration():
    """Example: Generate exploration narration."""
    print("\n" + "="*60)
    print("EXAMPLE 1: EXPLORATION NARRATION")
    print("="*60)

    db = get_example_db()
    api_key = os.getenv('OPENAI_API_KEY', 'test-key')

    dm = create_dm_engine(db, openai_api_key=api_key)

    context = {
        'campaign_name': 'Shadows of Absalom',
        'difficulty': 'normal',
        'party_level': 4,
        'characters': [
            {
                'name': 'Valeria',
                'class': 'Paladin',
                'level': 4,
                'race': 'Human',
                'status': 'Healthy'
            },
            {
                'name': 'Finn',
                'class': 'Rogue',
                'level': 4,
                'race': 'Halfling',
                'status': 'Healthy'
            }
        ],
        'current_location': 'Crumbling Temple Entrance',
        'active_quest': 'Investigate rumors of undead activity',
        'recent_events': [
            'Party traveled through foggy marshlands',
            'Encountered and defeated marsh zombies',
            'Found ancient temple partially submerged'
        ],
        'narration_style': 'detailed',
        'game_mode': 'exploration'
    }

    player_action = (
        "Valeria and Finn cautiously approach the temple entrance. "
        "Finn checks for traps while Valeria keeps watch."
    )

    print(f"\nPlayer Action: {player_action}")
    print("\nGenerating narration...")

    result = await dm.generate_narration(player_action, context)

    if result['success']:
        print(f"\n{result['narration']}")
        print(f"\nTokens used: {result['tokens_used']['total']}")
    else:
        print(f"\nError: {result['error']}")
        print(f"Fallback: {result['narration']}")


# Example 2: Combat Action
async def example_combat():
    """Example: Process combat action."""
    print("\n" + "="*60)
    print("EXAMPLE 2: COMBAT NARRATION")
    print("="*60)

    db = get_example_db()
    api_key = os.getenv('OPENAI_API_KEY', 'test-key')

    dm = create_dm_engine(db, openai_api_key=api_key)

    context = {
        'campaign_name': 'Shadows of Absalom',
        'difficulty': 'hard',
        'party_level': 4,
        'characters': [
            {
                'name': 'Valeria',
                'class': 'Paladin',
                'level': 4,
                'race': 'Human',
                'status': 'Wounded (20/35 HP)'
            }
        ],
        'current_location': 'Temple Inner Chamber',
        'active_quest': 'Defeat the necromancer',
        'recent_events': [
            'Battle started with skeleton warriors',
            'Valeria destroyed 2 skeletons with divine smite',
            'Necromancer revealed himself'
        ],
        'narration_style': 'brief',
        'game_mode': 'combat'
    }

    print("\nCombat Situation:")
    print("- Valeria (wounded) vs. Necromancer Kael")
    print("- Initiative: Valeria's turn")
    print("\nAction: Valeria charges the necromancer with her longsword")

    result = await dm.process_combat_action(
        action="charge and attack with longsword using Smite Evil",
        attacker={
            'name': 'Valeria',
            'class': 'Paladin',
            'level': 4
        },
        target={
            'name': 'Necromancer Kael',
            'type': 'Evil spellcaster'
        },
        context=context
    )

    if result['success']:
        print(f"\n{result['narration']}")
        print(f"\nTokens used: {result['tokens_used']['total']}")
    else:
        print(f"\nFallback: {result['narration']}")


# Example 3: Scene Description
async def example_scene():
    """Example: Describe a new scene."""
    print("\n" + "="*60)
    print("EXAMPLE 3: SCENE DESCRIPTION")
    print("="*60)

    db = get_example_db()
    api_key = os.getenv('OPENAI_API_KEY', 'test-key')

    dm = create_dm_engine(db, openai_api_key=api_key)

    context = {
        'campaign_name': 'Shadows of Absalom',
        'difficulty': 'normal',
        'party_level': 4,
        'characters': [
            {'name': 'Valeria', 'class': 'Paladin', 'level': 4, 'race': 'Human'},
            {'name': 'Finn', 'class': 'Rogue', 'level': 4, 'race': 'Halfling'}
        ],
        'current_location': 'Temple Treasure Room',
        'recent_events': [
            'Defeated the necromancer',
            'Found hidden door behind altar',
            'Entered secret chamber'
        ],
        'narration_style': 'detailed',
        'game_mode': 'exploration'
    }

    print("\nDescribing new location with focus on treasure...")

    result = await dm.describe_scene(
        location="A forgotten treasure vault filled with ancient relics",
        context=context,
        focus="treasure and magical items"
    )

    if result['success']:
        print(f"\n{result['narration']}")
        print(f"\nTokens used: {result['tokens_used']['total']}")


# Example 4: NPC Dialogue
async def example_dialogue():
    """Example: Generate NPC dialogue."""
    print("\n" + "="*60)
    print("EXAMPLE 4: NPC DIALOGUE")
    print("="*60)

    db = get_example_db()
    api_key = os.getenv('OPENAI_API_KEY', 'test-key')

    dm = create_dm_engine(db, openai_api_key=api_key)

    context = {
        'campaign_name': 'Shadows of Absalom',
        'difficulty': 'normal',
        'party_level': 4,
        'characters': [
            {'name': 'Finn', 'class': 'Rogue', 'level': 4, 'race': 'Halfling'}
        ],
        'current_location': 'The Rusty Anchor Tavern',
        'active_quest': 'Find information about the Temple of Shadows',
        'recent_events': [
            'Party returned to city',
            'Seeking information about next quest'
        ],
        'narration_style': 'normal',
        'game_mode': 'roleplay'
    }

    npc = {
        'name': 'Captain Marika Stormwind',
        'role': 'Retired ship captain, tavern regular',
        'personality': 'Weathered, suspicious of strangers, knows local legends'
    }

    player_message = (
        "Finn slides into the seat across from the captain and casually asks: "
        "'I hear you know these waters better than anyone. Ever heard tales "
        "of a place called the Temple of Shadows?'"
    )

    print(f"\nNPC: {npc['name']}")
    print(f"Role: {npc['role']}")
    print(f"Personality: {npc['personality']}")
    print(f"\nPlayer says: {player_message}")
    print("\nGenerating response...")

    result = await dm.respond_to_dialogue(
        npc=npc,
        player_message=player_message,
        context=context
    )

    if result['success']:
        print(f"\n{result['narration']}")
        print(f"\nTokens used: {result['tokens_used']['total']}")


# Example 5: Multi-turn Conversation
async def example_conversation():
    """Example: Multi-turn conversation with history."""
    print("\n" + "="*60)
    print("EXAMPLE 5: MULTI-TURN CONVERSATION")
    print("="*60)

    db = get_example_db()
    api_key = os.getenv('OPENAI_API_KEY', 'test-key')

    dm = create_dm_engine(db, openai_api_key=api_key)

    context = {
        'campaign_name': 'The Stolen Crown',
        'difficulty': 'normal',
        'party_level': 3,
        'characters': [
            {'name': 'Aldric', 'class': 'Wizard', 'level': 3, 'race': 'Human'}
        ],
        'current_location': 'Ancient Library',
        'active_quest': 'Decipher the prophecy',
        'recent_events': [],
        'narration_style': 'normal',
        'game_mode': 'exploration'
    }

    turns = [
        "Aldric examines the dusty bookshelves, looking for texts about ancient prophecies.",
        "I carefully take down the glowing tome and open it to the first page.",
        "Using my knowledge of Arcana, I attempt to read the strange runes."
    ]

    for i, action in enumerate(turns, 1):
        print(f"\n--- Turn {i} ---")
        print(f"Action: {action}")

        result = await dm.generate_narration(action, context)

        if result['success']:
            print(f"DM: {result['narration']}")
            print(f"Tokens: {result['tokens_used']['total']}")
            context['recent_events'].append(action)
        else:
            print(f"Error: {result['error']}")

        # Small delay between turns
        await asyncio.sleep(1)

    # Check conversation history
    summary = dm.get_history_summary()
    print(f"\n--- Conversation Summary ---")
    print(f"Messages: {summary['message_count']}")
    print(f"Estimated tokens in history: {summary['estimated_tokens']}")


# Example 6: Token Budget Management
async def example_budget_management():
    """Example: Monitor and manage token budget."""
    print("\n" + "="*60)
    print("EXAMPLE 6: TOKEN BUDGET MANAGEMENT")
    print("="*60)

    db = get_example_db()
    api_key = os.getenv('OPENAI_API_KEY', 'test-key')

    dm = create_dm_engine(db, openai_api_key=api_key)
    budget_mgr = get_budget_manager(db)

    # Check current usage
    stats = budget_mgr.get_usage_stats()
    print("\nCurrent Token Budget:")
    print(f"Date: {stats['date']}")
    print(f"Mini Models:")
    print(f"  Used: {stats['mini_models']['used']:,}")
    print(f"  Limit: {stats['mini_models']['limit']:,}")
    print(f"  Remaining: {stats['mini_models']['remaining']:,}")
    print(f"  Percent Used: {stats['mini_models']['percent_used']:.1f}%")
    print(f"Total Requests Today: {stats['total_requests']}")

    # Estimate a request
    context = {
        'campaign_name': 'Test',
        'difficulty': 'normal',
        'party_level': 1,
        'characters': [{'name': 'Test', 'class': 'Fighter', 'level': 1, 'race': 'Human'}],
        'current_location': 'Test',
        'narration_style': 'brief',
        'game_mode': 'exploration'
    }

    system_prompt = dm._build_system_prompt(context)
    messages = dm._build_messages(system_prompt, "Test action")

    estimate = budget_mgr.estimate_request_tokens(
        messages,
        800,
        dm.model
    )

    print(f"\nEstimated Request:")
    print(f"  Input tokens: {estimate['input']:,}")
    print(f"  Output tokens: {estimate['estimated_output']:,}")
    print(f"  Total: {estimate['total']:,}")

    can_proceed, msg = budget_mgr.can_make_request(estimate['total'], dm.model)
    print(f"\nCan make request: {can_proceed}")
    print(f"Message: {msg}")


# Example 7: Error Handling
async def example_error_handling():
    """Example: Proper error handling."""
    print("\n" + "="*60)
    print("EXAMPLE 7: ERROR HANDLING")
    print("="*60)

    db = get_example_db()

    # Test with invalid API key
    dm = create_dm_engine(db, openai_api_key='invalid-key-12345')

    context = {
        'campaign_name': 'Test',
        'difficulty': 'normal',
        'party_level': 1,
        'characters': [{'name': 'Hero', 'class': 'Fighter', 'level': 1, 'race': 'Human'}],
        'current_location': 'Test Location',
        'narration_style': 'brief',
        'game_mode': 'exploration'
    }

    print("\nAttempting narration with invalid API key...")

    result = await dm.generate_narration(
        "Test action",
        context
    )

    print(f"\nSuccess: {result['success']}")
    print(f"Fallback used: {result.get('fallback_used', False)}")

    if not result['success']:
        print(f"Error: {result['error']}")
        print(f"\nFallback narration provided:")
        print(f"'{result['narration']}'")
        print("\nGame can continue with fallback text!")


# Main runner
async def main():
    """Run all examples."""
    print("\n" + "="*60)
    print("DUNGEON MASTER ENGINE - USAGE EXAMPLES")
    print("="*60)
    print("\nNote: Examples 1-5 require a valid OPENAI_API_KEY")
    print("      Example 6-7 work without API key (demonstration only)")

    api_key = os.getenv('OPENAI_API_KEY')

    if api_key and api_key != 'test-key':
        print("\nAPI key found! Running all examples...\n")

        try:
            await example_exploration()
            await asyncio.sleep(2)

            await example_combat()
            await asyncio.sleep(2)

            await example_scene()
            await asyncio.sleep(2)

            await example_dialogue()
            await asyncio.sleep(2)

            await example_conversation()
            await asyncio.sleep(2)
        except Exception as e:
            print(f"\nError running API examples: {e}")
    else:
        print("\nNo API key found. Skipping API examples.")
        print("Set OPENAI_API_KEY environment variable to run full examples.\n")

    # These examples work without API key
    await example_budget_management()
    await asyncio.sleep(1)

    await example_error_handling()

    print("\n" + "="*60)
    print("EXAMPLES COMPLETE")
    print("="*60)


if __name__ == '__main__':
    asyncio.run(main())
