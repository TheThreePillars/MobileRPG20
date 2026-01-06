"""
Dungeon Master Engine for AI-powered narration using GPT-4o-mini.

Handles campaign-aware narration, combat resolution, scene descriptions,
and NPC interactions for Pathfinder 1st Edition campaigns.
"""

from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, timezone
import json

from openai import OpenAI, OpenAIError
from sqlalchemy.orm import Session

from app.services.ai.token_budget import TokenBudgetManager
from app.core.config import settings


class DungeonMasterEngine:
    """
    AI Dungeon Master for generating Pathfinder 1e campaign narration.

    Features:
    - Campaign-aware context management
    - Multiple game modes (exploration, combat, roleplay)
    - Token budget integration
    - Graceful degradation on budget limits
    - Pathfinder 1e rule adherence
    """

    # Model configuration
    DEFAULT_MODEL = 'gpt-4o-mini'
    MAX_COMPLETION_TOKENS = 800
    TEMPERATURE = 0.8  # Higher for creative narration

    # Narration styles
    NARRATION_STYLES = {
        'brief': 'concise and action-focused',
        'normal': 'descriptive with moderate detail',
        'detailed': 'vivid and atmospheric with rich descriptions'
    }

    def __init__(
        self,
        db: Session,
        openai_api_key: Optional[str] = None,
        model: str = DEFAULT_MODEL
    ):
        """
        Initialize Dungeon Master Engine.

        Args:
            db: Database session for token tracking
            openai_api_key: OpenAI API key (uses settings if not provided)
            model: OpenAI model to use
        """
        self.db = db
        self.model = model
        self.client = None
        self.api_available = False

        # Initialize OpenAI client if API key is available
        api_key = openai_api_key or settings.OPENAI_API_KEY
        if api_key:
            try:
                self.client = OpenAI(api_key=api_key)
                self.api_available = True
            except Exception as e:
                print(f"Warning: Could not initialize OpenAI client: {e}")

        # Initialize token budget manager
        self.budget_manager = TokenBudgetManager(db)

        # Conversation history for context
        self.conversation_history: List[Dict[str, str]] = []

    def _build_system_prompt(self, context: Dict[str, Any]) -> str:
        """
        Build system prompt with campaign context.

        Args:
            context: Campaign context dict with:
                - campaign_name: str
                - difficulty: str (easy, normal, hard, deadly)
                - party_level: int
                - characters: List[Dict] with name, class, level, race
                - current_location: str
                - active_quest: str (optional)
                - recent_events: List[str] (optional)
                - narration_style: str (brief, normal, detailed)
                - game_mode: str (exploration, combat, roleplay)

        Returns:
            System prompt string
        """
        # Extract context
        campaign_name = context.get('campaign_name', 'Untitled Campaign')
        difficulty = context.get('difficulty', 'normal')
        party_level = context.get('party_level', 1)
        characters = context.get('characters', [])
        current_location = context.get('current_location', 'Unknown location')
        active_quest = context.get('active_quest')
        recent_events = context.get('recent_events', [])
        narration_style = context.get('narration_style', 'normal')
        game_mode = context.get('game_mode', 'exploration')

        # Build character summaries
        char_summaries = []
        for char in characters:
            summary = (
                f"- {char['name']}: Level {char['level']} "
                f"{char['race']} {char['class']}"
            )
            if char.get('status'):
                summary += f" [{char['status']}]"
            char_summaries.append(summary)

        party_summary = "\n".join(char_summaries) if char_summaries else "- No active characters"

        # Build recent events
        events_text = ""
        if recent_events:
            events_text = "\n- " + "\n- ".join(recent_events[-5:])  # Last 5 events
        else:
            events_text = "\n- Campaign just started"

        # Quest text
        quest_text = active_quest if active_quest else "No active quest"

        # Narration length description
        narration_desc = self.NARRATION_STYLES.get(narration_style, 'descriptive')

        # Build system prompt
        system_prompt = f"""You are an expert Dungeon Master for Pathfinder 1st Edition.

CAMPAIGN: {campaign_name}
DIFFICULTY: {difficulty.upper()}
PARTY LEVEL: {party_level}
CURRENT MODE: {game_mode.upper()}

PARTY:
{party_summary}

CURRENT SITUATION:
- Location: {current_location}
- Quest: {quest_text}
- Recent Events:{events_text}

CORE GUIDELINES:
1. Stay true to Pathfinder 1st Edition rules and mechanics
2. Be {narration_desc} in your descriptions
3. Challenge the party appropriately for {difficulty} difficulty
4. NEVER act for player characters - only describe outcomes of their actions
5. If players attempt PVP, describe it neutrally but introduce narrative consequences
6. Request dice rolls when needed (e.g., "Make a DC 15 Perception check")
7. Provide tactical options in combat without deciding for players
8. Keep party composition and capabilities in mind

DIFFICULTY GUIDELINES:
- Easy: Encounters below party level, generous resources
- Normal: Encounters at party level, balanced challenges
- Hard: Encounters above party level, resource management important
- Deadly: Multiple tough encounters, high-stakes situations

GAME MODE BEHAVIOR:
- Exploration: Focus on environment, discovery, and atmosphere
- Combat: Tactical descriptions, clear positioning, dramatic action
- Roleplay: Character interactions, emotional moments, dialogue

IMPORTANT RULES:
- Wait for ALL players to declare actions before major events
- Never auto-resolve player decisions
- Ask clarifying questions if player intent is unclear
- Describe consequences of failed checks, not just success
- Keep narration flowing - avoid info dumps

Respond naturally as a DM would, engaging players in the story."""

        return system_prompt

    def _build_messages(
        self,
        system_prompt: str,
        user_message: str,
        include_history: bool = True
    ) -> List[Dict[str, str]]:
        """
        Build messages array for API call.

        Args:
            system_prompt: System prompt with context
            user_message: Current user message
            include_history: Include conversation history

        Returns:
            List of message dicts
        """
        messages = [{'role': 'system', 'content': system_prompt}]

        # Add conversation history (keep last 10 messages)
        if include_history and self.conversation_history:
            messages.extend(self.conversation_history[-10:])

        # Add current user message
        messages.append({'role': 'user', 'content': user_message})

        return messages

    def _check_budget_and_warn(self, estimated_tokens: int) -> Tuple[bool, Optional[str]]:
        """
        Check token budget and return status.

        Args:
            estimated_tokens: Estimated total tokens

        Returns:
            Tuple of (can_proceed: bool, warning_message: Optional[str])
        """
        can_proceed, message = self.budget_manager.can_make_request(
            estimated_tokens,
            self.model
        )

        if not can_proceed:
            return False, message

        return True, None

    async def generate_narration(
        self,
        player_actions: str,
        context: Dict[str, Any],
        max_tokens: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Generate DM narration response to player actions.

        Args:
            player_actions: Description of what players are doing
            context: Campaign context dict
            max_tokens: Override default max completion tokens

        Returns:
            Dict with:
                - narration: str - Generated narration
                - tokens_used: Dict[str, int] - Token usage stats
                - success: bool
                - error: Optional[str] - Error message if failed
        """
        try:
            # Check if API is available
            if not self.api_available or not self.client:
                return {
                    'narration': self._get_fallback_narration(player_actions, context),
                    'tokens_used': {'input': 0, 'output': 0, 'total': 0},
                    'success': True,
                    'error': None,
                    'fallback_used': True
                }

            # Build prompt
            system_prompt = self._build_system_prompt(context)
            messages = self._build_messages(system_prompt, player_actions)

            # Estimate tokens
            completion_tokens = max_tokens or self.MAX_COMPLETION_TOKENS
            token_estimate = self.budget_manager.estimate_request_tokens(
                messages,
                completion_tokens,
                self.model
            )

            # Check budget
            can_proceed, warning = self._check_budget_and_warn(token_estimate['total'])
            if not can_proceed:
                return {
                    'narration': self._get_fallback_narration(player_actions, context),
                    'tokens_used': {'input': 0, 'output': 0, 'total': 0},
                    'success': False,
                    'error': warning,
                    'fallback_used': True
                }

            # Make API call
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                max_tokens=completion_tokens,
                temperature=self.TEMPERATURE,
                presence_penalty=0.1,  # Slight penalty for repetition
                frequency_penalty=0.1
            )

            # Extract narration
            narration = response.choices[0].message.content.strip()

            # Track token usage
            input_tokens = response.usage.prompt_tokens
            output_tokens = response.usage.completion_tokens

            self.budget_manager.record_usage(
                input_tokens,
                output_tokens,
                self.model,
                {'type': 'narration', 'mode': context.get('game_mode', 'exploration')}
            )

            # Update conversation history
            self.conversation_history.append({'role': 'user', 'content': player_actions})
            self.conversation_history.append({'role': 'assistant', 'content': narration})

            return {
                'narration': narration,
                'tokens_used': {
                    'input': input_tokens,
                    'output': output_tokens,
                    'total': input_tokens + output_tokens
                },
                'success': True,
                'error': None,
                'fallback_used': False
            }

        except OpenAIError as e:
            error_msg = f"OpenAI API error: {str(e)}"
            return {
                'narration': self._get_fallback_narration(player_actions, context),
                'tokens_used': {'input': 0, 'output': 0, 'total': 0},
                'success': False,
                'error': error_msg,
                'fallback_used': True
            }
        except Exception as e:
            error_msg = f"Unexpected error: {str(e)}"
            return {
                'narration': self._get_fallback_narration(player_actions, context),
                'tokens_used': {'input': 0, 'output': 0, 'total': 0},
                'success': False,
                'error': error_msg,
                'fallback_used': True
            }

    async def process_combat_action(
        self,
        action: str,
        attacker: Dict[str, Any],
        target: Optional[Dict[str, Any]],
        context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Process and narrate a combat action.

        Args:
            action: Type of action (attack, spell, move, etc.)
            attacker: Dict with attacker info (name, class, level)
            target: Optional dict with target info
            context: Campaign context including combat state

        Returns:
            Dict with narration and any required rolls/checks
        """
        # Build combat-specific prompt
        target_text = f"against {target['name']}" if target else ""

        player_action = (
            f"{attacker['name']} attempts to {action} {target_text}. "
            f"Provide a brief, tactical narration and request any necessary rolls "
            f"(attack roll, damage, saving throws, etc.)."
        )

        # Set combat mode
        context['game_mode'] = 'combat'

        # Generate with reduced token limit for faster responses
        return await self.generate_narration(
            player_action,
            context,
            max_tokens=400  # Shorter for combat
        )

    async def describe_scene(
        self,
        location: str,
        context: Dict[str, Any],
        focus: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Generate detailed scene description.

        Args:
            location: Location name/description
            context: Campaign context
            focus: Optional focus (e.g., "traps", "treasure", "NPCs")

        Returns:
            Dict with scene description
        """
        focus_text = f" Pay special attention to {focus}." if focus else ""

        prompt = (
            f"The party arrives at {location}. Provide an atmospheric description "
            f"of what they see, hear, and sense.{focus_text} Set the mood and "
            f"present any immediate details they would notice."
        )

        context['game_mode'] = 'exploration'
        context['current_location'] = location

        return await self.generate_narration(prompt, context)

    async def respond_to_dialogue(
        self,
        npc: Dict[str, Any],
        player_message: str,
        context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Generate NPC dialogue response.

        Args:
            npc: NPC info dict (name, personality, role, knowledge)
            player_message: What player said to NPC
            context: Campaign context

        Returns:
            Dict with NPC's response
        """
        npc_desc = (
            f"NPC: {npc['name']}"
            + (f" ({npc['role']})" if npc.get('role') else "")
            + (f" - Personality: {npc['personality']}" if npc.get('personality') else "")
        )

        prompt = (
            f"{npc_desc}\n\n"
            f"A player says to {npc['name']}: \"{player_message}\"\n\n"
            f"Respond in character as {npc['name']}, considering their personality "
            f"and what they would know. Include body language and tone."
        )

        context['game_mode'] = 'roleplay'

        return await self.generate_narration(
            prompt,
            context,
            max_tokens=400  # Shorter for dialogue
        )

    def _get_fallback_narration(
        self,
        player_actions: str,
        context: Dict[str, Any]
    ) -> str:
        """
        Generate simple fallback narration when API is unavailable.

        Args:
            player_actions: What players attempted
            context: Campaign context

        Returns:
            Basic narration string
        """
        game_mode = context.get('game_mode', 'exploration')

        fallbacks = {
            'exploration': (
                f"You proceed with your action. "
                f"The DM will continue the story shortly. "
                f"(AI temporarily unavailable)"
            ),
            'combat': (
                f"Your combat action is noted. Make your attack roll and "
                f"the DM will describe the outcome. "
                f"(AI temporarily unavailable)"
            ),
            'roleplay': (
                f"Your words are heard. The NPC considers their response. "
                f"(AI temporarily unavailable)"
            )
        }

        return fallbacks.get(game_mode, fallbacks['exploration'])

    def clear_history(self):
        """Clear conversation history (useful for new sessions)."""
        self.conversation_history = []

    def get_history_summary(self) -> Dict[str, Any]:
        """
        Get summary of conversation history.

        Returns:
            Dict with history stats
        """
        return {
            'message_count': len(self.conversation_history),
            'estimated_tokens': self.budget_manager.estimate_messages_tokens(
                self.conversation_history,
                self.model
            )
        }

    def compress_history(self, keep_last_n: int = 6):
        """
        Compress history by keeping only recent messages.

        Args:
            keep_last_n: Number of recent messages to keep
        """
        if len(self.conversation_history) > keep_last_n:
            self.conversation_history = self.conversation_history[-keep_last_n:]


# Convenience function for creating DM engine instances
def create_dm_engine(
    db: Session,
    openai_api_key: Optional[str] = None,
    model: str = DungeonMasterEngine.DEFAULT_MODEL
) -> DungeonMasterEngine:
    """
    Create a DungeonMasterEngine instance.

    Args:
        db: Database session
        openai_api_key: Optional OpenAI API key override
        model: Model to use

    Returns:
        DungeonMasterEngine instance
    """
    return DungeonMasterEngine(db, openai_api_key, model)
