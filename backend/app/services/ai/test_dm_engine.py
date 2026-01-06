"""
Tests for DungeonMasterEngine

Run with: pytest backend/app/services/ai/test_dm_engine.py -v
"""

import pytest
import asyncio
from datetime import date
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.database import Base
from app.services.ai.dm_engine import DungeonMasterEngine, create_dm_engine
from app.services.ai.token_budget import TokenBudgetManager


# Test database setup
@pytest.fixture
def test_db():
    """Create in-memory test database."""
    engine = create_engine('sqlite:///:memory:')
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine)
    db = SessionLocal()
    yield db
    db.close()


@pytest.fixture
def sample_context():
    """Sample campaign context for testing."""
    return {
        'campaign_name': 'The Lost Mines',
        'difficulty': 'normal',
        'party_level': 3,
        'characters': [
            {
                'name': 'Theron',
                'class': 'Fighter',
                'level': 3,
                'race': 'Human',
                'status': 'Healthy'
            },
            {
                'name': 'Lyra',
                'class': 'Wizard',
                'level': 3,
                'race': 'Elf',
                'status': 'Healthy'
            }
        ],
        'current_location': 'Ancient Dungeon Entrance',
        'active_quest': 'Find the lost artifact',
        'recent_events': [
            'Party defeated goblin scouts',
            'Discovered hidden entrance',
            'Lyra identified magical runes'
        ],
        'narration_style': 'normal',
        'game_mode': 'exploration'
    }


class TestDungeonMasterEngine:
    """Test suite for DungeonMasterEngine."""

    def test_initialization(self, test_db):
        """Test DM engine initialization."""
        # Should raise error without API key
        with pytest.raises(ValueError):
            DungeonMasterEngine(test_db, openai_api_key=None)

    def test_system_prompt_building(self, test_db, sample_context):
        """Test system prompt generation with context."""
        # Create with dummy API key for testing prompt building
        dm = DungeonMasterEngine(test_db, openai_api_key='test-key-123')

        system_prompt = dm._build_system_prompt(sample_context)

        # Check key elements are included
        assert 'The Lost Mines' in system_prompt
        assert 'PARTY LEVEL: 3' in system_prompt
        assert 'Theron' in system_prompt
        assert 'Lyra' in system_prompt
        assert 'Ancient Dungeon Entrance' in system_prompt
        assert 'Find the lost artifact' in system_prompt
        assert 'Pathfinder 1st Edition' in system_prompt
        assert 'NEVER act for player characters' in system_prompt

    def test_narration_styles(self, test_db, sample_context):
        """Test different narration style descriptions."""
        dm = DungeonMasterEngine(test_db, openai_api_key='test-key-123')

        # Test brief style
        sample_context['narration_style'] = 'brief'
        prompt = dm._build_system_prompt(sample_context)
        assert 'concise and action-focused' in prompt

        # Test detailed style
        sample_context['narration_style'] = 'detailed'
        prompt = dm._build_system_prompt(sample_context)
        assert 'vivid and atmospheric' in prompt

    def test_game_modes(self, test_db, sample_context):
        """Test game mode handling in prompts."""
        dm = DungeonMasterEngine(test_db, openai_api_key='test-key-123')

        # Test exploration mode
        sample_context['game_mode'] = 'exploration'
        prompt = dm._build_system_prompt(sample_context)
        assert 'EXPLORATION' in prompt

        # Test combat mode
        sample_context['game_mode'] = 'combat'
        prompt = dm._build_system_prompt(sample_context)
        assert 'COMBAT' in prompt

        # Test roleplay mode
        sample_context['game_mode'] = 'roleplay'
        prompt = dm._build_system_prompt(sample_context)
        assert 'ROLEPLAY' in prompt

    def test_message_building(self, test_db, sample_context):
        """Test message array construction."""
        dm = DungeonMasterEngine(test_db, openai_api_key='test-key-123')

        system_prompt = dm._build_system_prompt(sample_context)
        user_msg = "I search for traps"

        messages = dm._build_messages(system_prompt, user_msg, include_history=False)

        assert len(messages) == 2
        assert messages[0]['role'] == 'system'
        assert messages[1]['role'] == 'user'
        assert messages[1]['content'] == user_msg

    def test_conversation_history(self, test_db, sample_context):
        """Test conversation history management."""
        dm = DungeonMasterEngine(test_db, openai_api_key='test-key-123')

        # Add history
        dm.conversation_history.append({'role': 'user', 'content': 'I look around'})
        dm.conversation_history.append({'role': 'assistant', 'content': 'You see a room'})

        system_prompt = dm._build_system_prompt(sample_context)
        messages = dm._build_messages(system_prompt, "I move forward", include_history=True)

        # Should have system + 2 history + 1 new = 4 messages
        assert len(messages) == 4
        assert messages[1]['content'] == 'I look around'
        assert messages[2]['content'] == 'You see a room'

    def test_history_compression(self, test_db):
        """Test conversation history compression."""
        dm = DungeonMasterEngine(test_db, openai_api_key='test-key-123')

        # Add many messages
        for i in range(20):
            dm.conversation_history.append({'role': 'user', 'content': f'Message {i}'})

        assert len(dm.conversation_history) == 20

        # Compress to last 6
        dm.compress_history(keep_last_n=6)
        assert len(dm.conversation_history) == 6
        assert dm.conversation_history[0]['content'] == 'Message 14'

    def test_clear_history(self, test_db):
        """Test clearing conversation history."""
        dm = DungeonMasterEngine(test_db, openai_api_key='test-key-123')

        dm.conversation_history.append({'role': 'user', 'content': 'Test'})
        assert len(dm.conversation_history) == 1

        dm.clear_history()
        assert len(dm.conversation_history) == 0

    def test_fallback_narration(self, test_db, sample_context):
        """Test fallback narration generation."""
        dm = DungeonMasterEngine(test_db, openai_api_key='test-key-123')

        # Test exploration fallback
        sample_context['game_mode'] = 'exploration'
        fallback = dm._get_fallback_narration("I search", sample_context)
        assert 'proceed' in fallback.lower()
        assert 'unavailable' in fallback.lower()

        # Test combat fallback
        sample_context['game_mode'] = 'combat'
        fallback = dm._get_fallback_narration("I attack", sample_context)
        assert 'attack roll' in fallback.lower()

        # Test roleplay fallback
        sample_context['game_mode'] = 'roleplay'
        fallback = dm._get_fallback_narration("I talk", sample_context)
        assert 'npc' in fallback.lower()

    def test_token_estimation(self, test_db, sample_context):
        """Test token estimation for requests."""
        dm = DungeonMasterEngine(test_db, openai_api_key='test-key-123')

        system_prompt = dm._build_system_prompt(sample_context)
        messages = dm._build_messages(system_prompt, "I search for traps")

        estimate = dm.budget_manager.estimate_request_tokens(
            messages,
            800,
            dm.model
        )

        assert 'input' in estimate
        assert 'estimated_output' in estimate
        assert 'total' in estimate
        assert estimate['input'] > 0
        assert estimate['estimated_output'] == 800

    def test_create_dm_engine_function(self, test_db):
        """Test convenience function for creating DM engine."""
        dm = create_dm_engine(test_db, openai_api_key='test-key-123')

        assert isinstance(dm, DungeonMasterEngine)
        assert dm.model == DungeonMasterEngine.DEFAULT_MODEL


class TestDMEngineIntegration:
    """Integration tests (requires valid OpenAI API key)."""

    @pytest.mark.skip(reason="Requires valid OpenAI API key and costs tokens")
    @pytest.mark.asyncio
    async def test_generate_narration_real(self, test_db, sample_context):
        """Test actual narration generation with OpenAI API."""
        import os

        api_key = os.getenv('OPENAI_API_KEY')
        if not api_key:
            pytest.skip("OPENAI_API_KEY not set")

        dm = create_dm_engine(test_db, openai_api_key=api_key)

        result = await dm.generate_narration(
            "The party cautiously enters the dungeon entrance.",
            sample_context
        )

        assert result['success']
        assert len(result['narration']) > 0
        assert result['tokens_used']['total'] > 0
        assert not result.get('fallback_used')

    @pytest.mark.skip(reason="Requires valid OpenAI API key")
    @pytest.mark.asyncio
    async def test_combat_action_real(self, test_db, sample_context):
        """Test combat action processing."""
        import os

        api_key = os.getenv('OPENAI_API_KEY')
        if not api_key:
            pytest.skip("OPENAI_API_KEY not set")

        dm = create_dm_engine(test_db, openai_api_key=api_key)

        result = await dm.process_combat_action(
            action="attack with longsword",
            attacker={'name': 'Theron', 'class': 'Fighter', 'level': 3},
            target={'name': 'Goblin Warrior'},
            context=sample_context
        )

        assert result['success']
        assert 'attack' in result['narration'].lower() or 'roll' in result['narration'].lower()

    @pytest.mark.skip(reason="Requires valid OpenAI API key")
    @pytest.mark.asyncio
    async def test_scene_description_real(self, test_db, sample_context):
        """Test scene description generation."""
        import os

        api_key = os.getenv('OPENAI_API_KEY')
        if not api_key:
            pytest.skip("OPENAI_API_KEY not set")

        dm = create_dm_engine(test_db, openai_api_key=api_key)

        result = await dm.describe_scene(
            location="A torch-lit treasure chamber",
            context=sample_context,
            focus="treasure"
        )

        assert result['success']
        assert len(result['narration']) > 0

    @pytest.mark.skip(reason="Requires valid OpenAI API key")
    @pytest.mark.asyncio
    async def test_npc_dialogue_real(self, test_db, sample_context):
        """Test NPC dialogue generation."""
        import os

        api_key = os.getenv('OPENAI_API_KEY')
        if not api_key:
            pytest.skip("OPENAI_API_KEY not set")

        dm = create_dm_engine(test_db, openai_api_key=api_key)

        result = await dm.respond_to_dialogue(
            npc={
                'name': 'Grimjaw',
                'role': 'Tavern keeper',
                'personality': 'Gruff but helpful'
            },
            player_message="Do you know anything about the lost mines?",
            context=sample_context
        )

        assert result['success']
        assert len(result['narration']) > 0


def test_usage_example():
    """
    Example usage of DM Engine (documentation).

    This test demonstrates typical usage patterns.
    """
    # This is a documentation test - shows how to use the engine

    example_code = '''
    from sqlalchemy.orm import Session
    from app.services.ai.dm_engine import create_dm_engine

    # Create DM engine
    dm = create_dm_engine(db_session, openai_api_key='your-key')

    # Build context
    context = {
        'campaign_name': 'My Campaign',
        'difficulty': 'normal',
        'party_level': 5,
        'characters': [
            {'name': 'Hero', 'class': 'Paladin', 'level': 5, 'race': 'Human'}
        ],
        'current_location': 'Dark Forest',
        'narration_style': 'detailed',
        'game_mode': 'exploration'
    }

    # Generate narration
    result = await dm.generate_narration(
        "The party investigates the strange sounds",
        context
    )

    if result['success']:
        print(result['narration'])
        print(f"Tokens used: {result['tokens_used']['total']}")
    else:
        print(f"Error: {result['error']}")
        print(f"Fallback: {result['narration']}")
    '''

    assert 'create_dm_engine' in example_code
    assert 'generate_narration' in example_code


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
