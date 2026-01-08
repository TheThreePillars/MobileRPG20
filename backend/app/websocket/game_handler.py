"""
Game Message Handler

Handles incoming WebSocket messages and manages game state.
Processes player actions, dice rolls, and turn management.
Integrates with Mobile DM Engine for narration generation.
"""
import logging
import time
from collections import deque
from datetime import datetime
from typing import Dict, Optional, Any
from uuid import UUID

from sqlalchemy.orm import Session

from app.websocket.connection_manager import connection_manager
from app.db.models import Campaign, CampaignParticipant, Character, Player
from app.schemas.game import DiceRollRequest, DiceRollResponse
from app.schemas.combat import (
    CombatState, Combatant, StartCombatRequest,
    DamageApplication, HealingApplication, DelayTurnRequest, ReadyActionRequest
)
from app.services.ai.dm_engine import DungeonMasterEngine
from app.core.config import settings
from app.services.game.session_persistence import session_manager
from app.services.game.combat_tracker import CombatTracker
from app.services.game.advancement import CharacterAdvancement
from app.services.game.spell_slots import SpellSlotManager
from app.services.game.inventory import InventoryManager
from app.services.game.dice import DiceRoller
from app.services.game.achievements import AchievementService

logger = logging.getLogger(__name__)


class GameHandler:
    """
    Handles game logic and WebSocket message processing.

    Features:
    - Process player actions and dice rolls
    - Manage turn order and ready states
    - Broadcast game events to all players
    - Track game state per campaign
    """

    # TTL for inactive campaign cleanup (1 hour)
    CAMPAIGN_INACTIVE_TTL_SECONDS = 3600

    def __init__(self):
        # Structure: {campaign_id: game_state_dict}
        self.game_states: Dict[UUID, dict] = {}
        # Structure: {campaign_id: DungeonMasterEngine}
        self.dm_engines: Dict[UUID, DungeonMasterEngine] = {}
        # Structure: {campaign_id: CombatTracker}
        self.combat_trackers: Dict[UUID, CombatTracker] = {}
        # Track last activity for cleanup
        self._last_activity: Dict[UUID, datetime] = {}
        # Track pending async tasks for proper error handling
        self._pending_tasks: Dict[UUID, list] = {}

    def cleanup_inactive_campaigns(self) -> int:
        """
        Remove cached data for inactive campaigns to prevent memory leaks.
        Should be called periodically (e.g., every 15 minutes).

        Returns:
            Number of campaigns cleaned up
        """
        now = datetime.utcnow()
        cleaned = 0
        campaigns_to_clean = []

        for campaign_id, last_active in list(self._last_activity.items()):
            if (now - last_active).total_seconds() > self.CAMPAIGN_INACTIVE_TTL_SECONDS:
                campaigns_to_clean.append(campaign_id)

        for campaign_id in campaigns_to_clean:
            self._cleanup_campaign(campaign_id)
            cleaned += 1

        if cleaned > 0:
            logger.info(f"Cleaned up {cleaned} inactive campaign(s) from memory")

        return cleaned

    def _cleanup_campaign(self, campaign_id: UUID):
        """Remove all cached data for a specific campaign."""
        self.game_states.pop(campaign_id, None)
        self.dm_engines.pop(campaign_id, None)
        self.combat_trackers.pop(campaign_id, None)
        self._last_activity.pop(campaign_id, None)
        # Cancel and remove pending tasks
        if campaign_id in self._pending_tasks:
            for task in self._pending_tasks[campaign_id]:
                if not task.done():
                    task.cancel()
            self._pending_tasks.pop(campaign_id, None)
        logger.debug(f"Cleaned up campaign {campaign_id} from memory cache")

    def _touch_campaign(self, campaign_id: UUID):
        """Update last activity timestamp for a campaign."""
        self._last_activity[campaign_id] = datetime.utcnow()

    def get_memory_stats(self) -> dict:
        """Get memory usage statistics for monitoring."""
        return {
            "active_campaigns": len(self.game_states),
            "dm_engines": len(self.dm_engines),
            "combat_trackers": len(self.combat_trackers),
            "campaigns": list(str(cid) for cid in self.game_states.keys())
        }

    def _get_game_state(self, campaign_id: UUID) -> dict:
        """
        Get or initialize game state for a campaign.

        Args:
            campaign_id: Campaign identifier

        Returns:
            Game state dictionary
        """
        # Track activity for cleanup
        self._touch_campaign(campaign_id)

        if campaign_id not in self.game_states:
            self.game_states[campaign_id] = {
                "current_turn_player": None,
                "turn_number": 0,
                "in_combat": False,
                "ready_players": set(),
                "initiative_order": [],
                "last_action": None,
                # Conflict resolution fields
                "state_version": 0,
                "action_queue": deque(),
                "processing_action": False,
                "last_action_time": None,
            }

        return self.game_states[campaign_id]

    def _get_combat_state_for_save(self, campaign_id: UUID) -> Optional[dict]:
        """
        Get serialized combat state for saving.

        Args:
            campaign_id: Campaign identifier

        Returns:
            Combat state dictionary or None if not in combat
        """
        combat_tracker = self.combat_trackers.get(campaign_id)
        if not combat_tracker or not combat_tracker.combat_state:
            return None

        # Serialize combat state using Pydantic model
        combat_state = combat_tracker.combat_state
        return {
            "in_combat": combat_state.in_combat,
            "round_number": combat_state.round_number,
            "current_turn_index": combat_state.current_turn_index,
            "surprise_round": combat_state.surprise_round,
            "initiative_order": [
                {
                    "id": str(c.id),
                    "name": c.name,
                    "initiative": c.initiative,
                    "initiative_bonus": c.initiative_bonus,
                    "hp_current": c.hp_current,
                    "hp_max": c.hp_max,
                    "hp_nonlethal": c.hp_nonlethal,
                    "conditions": c.conditions,
                    "is_player": c.is_player,
                    "is_flat_footed": c.is_flat_footed,
                }
                for c in combat_state.initiative_order
            ],
            "combatants_acted_this_round": [str(c) for c in combat_state.combatants_acted_this_round],
        }

    def _increment_state_version(self, game_state: dict) -> int:
        """
        Increment and return state version for conflict detection.
        """
        game_state["state_version"] += 1
        game_state["last_action_time"] = datetime.utcnow().isoformat()
        return game_state["state_version"]

    async def _queue_action(
        self,
        campaign_id: UUID,
        player_id: str,
        action_type: str,
        action_data: dict,
        db: Session
    ) -> dict:
        """
        Queue an action for processing with conflict detection.

        Args:
            campaign_id: Campaign ID
            player_id: Player submitting the action
            action_type: Type of action
            action_data: Action payload
            db: Database session

        Returns:
            Result dict with queued position or immediate result
        """
        game_state = self._get_game_state(campaign_id)

        action = {
            "id": f"{player_id}_{datetime.utcnow().timestamp()}",
            "player_id": player_id,
            "action_type": action_type,
            "action_data": action_data,
            "submitted_at": datetime.utcnow().isoformat(),
            "state_version": game_state["state_version"],
        }

        # If no action is being processed, process immediately
        if not game_state["processing_action"]:
            return await self._process_queued_action(campaign_id, action, db)

        # Otherwise, queue for later processing
        game_state["action_queue"].append(action)

        logger.info(f"Action queued for campaign {campaign_id}, queue size: {len(game_state['action_queue'])}")

        return {
            "status": "queued",
            "position": len(game_state["action_queue"]),
            "action_id": action["id"],
        }

    async def _process_queued_action(
        self,
        campaign_id: UUID,
        action: dict,
        db: Session
    ) -> dict:
        """
        Process a queued action with conflict resolution.
        """
        game_state = self._get_game_state(campaign_id)
        game_state["processing_action"] = True

        start_time = time.perf_counter()
        try:
            # Check for stale state (action was based on old state)
            if action["state_version"] < game_state["state_version"]:
                # Notify player of state change
                await connection_manager.send_to_player(
                    campaign_id,
                    action["player_id"],
                    {
                        "type": "state_conflict",
                        "message": "Game state changed since your action was submitted",
                        "current_version": game_state["state_version"],
                        "action_version": action["state_version"],
                    }
                )
                # Still process but mark as potentially stale
                logger.warning(
                    f"Processing stale action (v{action['state_version']} vs current v{game_state['state_version']})"
                )

            # Process the action based on type
            result = await self._execute_action(
                campaign_id,
                action["player_id"],
                action["action_type"],
                action["action_data"],
                db
            )

            # Increment state version after successful action
            new_version = self._increment_state_version(game_state)

            # Broadcast state update to all players
            await connection_manager.broadcast_to_campaign(
                campaign_id,
                {
                    "type": "state_update",
                    "version": new_version,
                    "last_action": {
                        "player_id": action["player_id"],
                        "action_type": action["action_type"],
                        "timestamp": action["submitted_at"],
                    }
                }
            )

            return {
                "status": "processed",
                "version": new_version,
                "result": result,
            }

        finally:
            game_state["processing_action"] = False

            # Process next queued action if any
            if game_state["action_queue"]:
                next_action = game_state["action_queue"].popleft()
                # Schedule async processing with error handling
                import asyncio
                task = asyncio.create_task(
                    self._process_queued_action_safe(campaign_id, next_action, db)
                )
                # Track the task for cleanup
                if campaign_id not in self._pending_tasks:
                    self._pending_tasks[campaign_id] = []
                self._pending_tasks[campaign_id].append(task)
                # Clean up completed tasks
                self._pending_tasks[campaign_id] = [
                    t for t in self._pending_tasks[campaign_id] if not t.done()
                ]

    async def _process_queued_action_safe(
        self,
        campaign_id: UUID,
        action: dict,
        db: Session
    ) -> dict:
        """
        Wrapper for _process_queued_action with error handling.
        Prevents unhandled exceptions from crashing background tasks.
        """
        try:
            return await self._process_queued_action(campaign_id, action, db)
        except Exception as e:
            logger.error(
                f"Error processing queued action for campaign {campaign_id}: {e}",
                exc_info=True
            )
            # Notify the player that their action failed
            try:
                await connection_manager.send_to_player(
                    campaign_id,
                    action["player_id"],
                    {
                        "type": "error",
                        "data": {"message": "Failed to process your action. Please try again."},
                        "timestamp": datetime.utcnow().isoformat()
                    }
                )
            except Exception:
                pass  # Best effort notification
            return {"status": "error", "error": str(e)}

    async def _execute_action(
        self,
        campaign_id: UUID,
        player_id: str,
        action_type: str,
        action_data: dict,
        db: Session
    ) -> dict:
        """
        Execute a validated action. Override in subclass or extend for specific actions.
        """
        start_time = time.perf_counter()
        # Default implementation - just log and return success
        logger.info(f"Executing action {action_type} for player {player_id}")
        result = {"executed": True, "action_type": action_type}
        if settings.PERF_LOGGING:
            elapsed_ms = (time.perf_counter() - start_time) * 1000
            logger.info(
                "Action executed in %.1fms type=%s",
                elapsed_ms,
                action_type
            )
        return result

    def _get_dm_engine(self, campaign_id: UUID, db: Session) -> DungeonMasterEngine:
        """
        Get or create DM engine for a campaign.

        Args:
            campaign_id: Campaign identifier
            db: Database session

        Returns:
            DungeonMasterEngine instance
        """
        if campaign_id not in self.dm_engines:
            self.dm_engines[campaign_id] = DungeonMasterEngine(db)
            if self.dm_engines[campaign_id].api_available:
                logger.info(f"Created DM engine for campaign {campaign_id} with OpenAI API")
            else:
                logger.info(f"Created DM engine for campaign {campaign_id} (fallback mode - no API key)")

        return self.dm_engines[campaign_id]

    def _get_combat_tracker(self, campaign_id: UUID, db: Session) -> CombatTracker:
        """
        Get or create combat tracker for a campaign.

        Args:
            campaign_id: Campaign identifier
            db: Database session

        Returns:
            CombatTracker instance
        """
        if campaign_id not in self.combat_trackers:
            self.combat_trackers[campaign_id] = CombatTracker(db)
            logger.info(f"Created combat tracker for campaign {campaign_id}")

        return self.combat_trackers[campaign_id]

    def _get_active_character_for_player(
        self,
        campaign_id: UUID,
        player_id: UUID,
        db: Session,
        specified_character_id: UUID = None
    ) -> Optional[Character]:
        """
        Get the active character for a player based on initiative/turn order.

        Priority:
        1. If specified_character_id is provided and belongs to player, use it
        2. If it's one of the player's characters' turn, use that character
        3. If not in turn-based mode, use first character from character_ids

        Args:
            campaign_id: Campaign identifier
            player_id: Player ID
            db: Database session
            specified_character_id: Optional specific character ID from request

        Returns:
            Character instance or None
        """
        # Get participant
        participant = db.query(CampaignParticipant).filter(
            CampaignParticipant.campaign_id == campaign_id,
            CampaignParticipant.player_id == player_id
        ).first()

        if not participant:
            logger.warning(f"No participant found for player {player_id} in campaign {campaign_id}")
            return None

        # Get player's character IDs
        character_ids = participant.get_character_uuids() if participant.character_ids else []

        if not character_ids:
            logger.warning(f"Player {player_id} has no characters in campaign {campaign_id}")
            return None

        # If specific character specified, validate and use it
        if specified_character_id:
            if specified_character_id in character_ids:
                character = db.query(Character).filter(Character.id == specified_character_id).first()
                if character:
                    return character
            logger.warning(f"Specified character {specified_character_id} not found or not owned by player")

        # Check combat tracker for turn-based resolution
        combat_tracker = self.combat_trackers.get(campaign_id)
        if combat_tracker and combat_tracker.combat_state:
            current = combat_tracker.get_current_combatant()
            if current and current.is_player:
                # Check if current turn's character belongs to this player
                if current.id in character_ids:
                    character = db.query(Character).filter(Character.id == current.id).first()
                    if character:
                        return character

        # Fallback: return first character
        first_char_id = character_ids[0]
        return db.query(Character).filter(Character.id == first_char_id).first()

    def _get_player_characters_in_campaign(
        self,
        campaign_id: UUID,
        player_id: UUID,
        db: Session
    ) -> list:
        """
        Get all characters for a player in a campaign.

        Args:
            campaign_id: Campaign identifier
            player_id: Player ID
            db: Database session

        Returns:
            List of Character instances
        """
        participant = db.query(CampaignParticipant).filter(
            CampaignParticipant.campaign_id == campaign_id,
            CampaignParticipant.player_id == player_id
        ).first()

        if not participant or not participant.character_ids:
            return []

        character_ids = participant.get_character_uuids()
        characters = db.query(Character).filter(Character.id.in_(character_ids)).all()
        return list(characters)

    def _is_players_turn(
        self,
        campaign_id: UUID,
        player_id: UUID,
        db: Session
    ) -> bool:
        """
        Check if it's this player's turn (any of their characters).

        Args:
            campaign_id: Campaign identifier
            player_id: Player ID
            db: Database session

        Returns:
            True if one of the player's characters' turn
        """
        combat_tracker = self.combat_trackers.get(campaign_id)
        if not combat_tracker or not combat_tracker.combat_state:
            # No turn tracking active, allow action
            return True

        current = combat_tracker.get_current_combatant()
        if not current or not current.is_player:
            return False

        # Check if current character belongs to player
        participant = db.query(CampaignParticipant).filter(
            CampaignParticipant.campaign_id == campaign_id,
            CampaignParticipant.player_id == player_id
        ).first()

        if not participant or not participant.character_ids:
            return False

        character_ids = participant.get_character_uuids()
        return current.id in character_ids

    def _build_dm_context(
        self,
        campaign: Campaign,
        characters: list,
        game_state: dict
    ) -> Dict[str, Any]:
        """
        Build context dictionary for DM engine.

        Args:
            campaign: Campaign model instance
            characters: List of Character model instances
            game_state: Current game state dict

        Returns:
            Context dict for DM engine
        """
        # Extract settings from campaign
        settings = campaign.settings or {}
        campaign_game_state = campaign.game_state or {}

        # Build character summaries
        char_list = []
        for char in characters:
            if char:
                # Determine character status based on HP
                status = None
                if char.hp_current is not None and char.hp_max is not None:
                    hp_percent = char.hp_current / char.hp_max if char.hp_max > 0 else 0
                    if char.hp_current <= 0:
                        status = "unconscious"
                    elif hp_percent < 0.25:
                        status = "badly wounded"
                    elif hp_percent < 0.5:
                        status = "wounded"

                char_list.append({
                    'name': char.name,
                    'class': char.class_ or 'Unknown',
                    'level': char.level,
                    'race': char.race or 'Unknown',
                    'status': status
                })

        # Calculate average party level
        party_level = 1
        if char_list:
            party_level = sum(c['level'] for c in char_list) // len(char_list)

        # Get recent events from game state
        recent_events = campaign_game_state.get('recent_events', [])

        return {
            'campaign_name': campaign.name,
            'campaign_description': campaign.description,
            'difficulty': settings.get('difficulty', 'normal'),
            'party_level': party_level,
            'characters': char_list,
            'current_location': campaign_game_state.get('current_location', 'Unknown location'),
            'active_quest': campaign_game_state.get('active_quest'),
            'recent_events': recent_events,
            'narration_style': settings.get('narration_style', 'normal'),
            'game_mode': 'combat' if game_state.get('in_combat') else 'exploration'
        }

    async def _generate_dm_response(
        self,
        campaign_id: UUID,
        player_action: str,
        character_name: str,
        db: Session
    ) -> Optional[str]:
        """
        Generate Mobile DM narration for a player action.

        Args:
            campaign_id: Campaign identifier
            player_action: Text of player's action
            character_name: Name of the acting character
            db: Database session

        Returns:
            Narration string or None if failed
        """
        try:
            # Get campaign data
            campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
            if not campaign:
                logger.error(f"Campaign {campaign_id} not found for DM response")
                return None

            # Get all characters in the campaign
            participants = db.query(CampaignParticipant).filter(
                CampaignParticipant.campaign_id == campaign_id
            ).all()

            character_ids = []
            for p in participants:
                if not p.character_ids:
                    continue
                character_ids.extend(p.get_character_uuids())

            characters = []
            if character_ids:
                characters = db.query(Character).filter(
                    Character.id.in_(character_ids)
                ).all()

            # Get game state and build context
            game_state = self._get_game_state(campaign_id)
            context = self._build_dm_context(campaign, characters, game_state)

            # Get DM engine and generate narration
            dm_engine = self._get_dm_engine(campaign_id, db)

            # Format action with character name
            formatted_action = f"{character_name} declares: {player_action}"

            # Generate narration
            result = await dm_engine.generate_narration(formatted_action, context)

            if result['success']:
                logger.info(
                    f"DM narration generated for campaign {campaign_id}, "
                    f"tokens used: {result['tokens_used']['total']}"
                )

                # Update recent events in campaign game state
                if campaign.game_state is None:
                    campaign.game_state = {}
                recent = campaign.game_state.get('recent_events', [])
                recent.append(f"{character_name}: {player_action}")
                # Keep last 10 events
                campaign.game_state['recent_events'] = recent[-10:]
                db.commit()

                return result['narration']
            else:
                logger.warning(
                    f"DM narration failed for campaign {campaign_id}: {result['error']}"
                )
                if result.get('fallback_used'):
                    return result['narration']
                return None

        except Exception as e:
            logger.error(f"Error generating DM response: {e}", exc_info=True)
            return None

    async def handle_message(
        self,
        campaign_id: UUID,
        player_id: UUID,
        message: dict,
        db: Session
    ) -> None:
        """
        Route incoming message to appropriate handler.

        Args:
            campaign_id: Campaign identifier
            player_id: Player who sent the message
            message: Message dictionary with 'type' and 'data'
            db: Database session
        """
        start_time = time.perf_counter()
        message_type = message.get("type")
        data = message.get("data", {})

        logger.info(f"Handling message type '{message_type}' from player {player_id}")

        try:
            if message_type == "player_action":
                await self._handle_player_action(campaign_id, player_id, data, db)
            elif message_type == "dice_roll":
                await self._handle_dice_roll(campaign_id, player_id, data, db)
            elif message_type == "end_turn":
                await self._handle_end_turn(campaign_id, player_id, data, db)
            elif message_type == "ready_check":
                await self._handle_ready_check(campaign_id, player_id, data, db)
            elif message_type == "chat_message":
                await self._handle_chat_message(campaign_id, player_id, data, db)
            elif message_type == "start_combat":
                await self._handle_start_combat(campaign_id, player_id, data, db)
            elif message_type == "end_combat":
                await self._handle_end_combat(campaign_id, player_id, data, db)
            elif message_type == "roll_initiative":
                await self._handle_roll_initiative(campaign_id, player_id, data, db)
            elif message_type == "next_combat_turn":
                await self._handle_next_combat_turn(campaign_id, player_id, data, db)
            elif message_type == "apply_damage":
                await self._handle_apply_damage(campaign_id, player_id, data, db)
            elif message_type == "apply_healing":
                await self._handle_apply_healing(campaign_id, player_id, data, db)
            elif message_type == "delay_turn":
                await self._handle_delay_turn(campaign_id, player_id, data, db)
            elif message_type == "ready_action":
                await self._handle_ready_action(campaign_id, player_id, data, db)
            elif message_type == "stabilization_check":
                await self._handle_stabilization_check(campaign_id, player_id, data, db)
            elif message_type == "cast_spell":
                await self._handle_cast_spell(campaign_id, player_id, data, db)
            elif message_type == "rest":
                await self._handle_rest(campaign_id, player_id, data, db)
            elif message_type == "loot_item":
                await self._handle_loot_item(campaign_id, player_id, data, db)
            elif message_type == "transfer_item":
                await self._handle_transfer_item(campaign_id, player_id, data, db)
            elif message_type == "use_item":
                await self._handle_use_item(campaign_id, player_id, data, db)
            elif message_type == "toggle_equip":
                await self._handle_toggle_equip(campaign_id, player_id, data, db)
            elif message_type == "dm_heal":
                await self._handle_dm_heal(campaign_id, player_id, data, db)
            elif message_type == "dm_damage":
                await self._handle_dm_damage(campaign_id, player_id, data, db)
            elif message_type == "dm_add_currency":
                await self._handle_dm_add_currency(campaign_id, player_id, data, db)
            elif message_type == "dm_spend_currency":
                await self._handle_dm_spend_currency(campaign_id, player_id, data, db)
            elif message_type == "attack_roll":
                await self._handle_attack_roll(campaign_id, player_id, data, db)
            elif message_type == "saving_throw":
                await self._handle_saving_throw(campaign_id, player_id, data, db)
            elif message_type == "skill_check":
                await self._handle_skill_check(campaign_id, player_id, data, db)
            elif message_type == "ability_check":
                await self._handle_ability_check(campaign_id, player_id, data, db)
            elif message_type == "request_roll":
                await self._handle_request_roll(campaign_id, player_id, data, db)
            elif message_type == "ping":
                # Respond with pong for keep-alive
                await connection_manager.send_to_player(
                    campaign_id,
                    player_id,
                    {"type": "pong", "data": {}, "timestamp": datetime.utcnow().isoformat()}
                )
            else:
                logger.warning(f"Unknown message type: {message_type}")
                await self._send_error(
                    campaign_id,
                    player_id,
                    f"Unknown message type: {message_type}"
                )

        except Exception as e:
            logger.error(f"Error handling message: {e}", exc_info=True)
            await self._send_error(campaign_id, player_id, "Failed to process message")
        finally:
            if settings.PERF_LOGGING:
                elapsed_ms = (time.perf_counter() - start_time) * 1000
                logger.info(
                    "WebSocket message handled in %.1fms type=%s",
                    elapsed_ms,
                    message_type
                )

    async def _handle_player_action(
        self,
        campaign_id: UUID,
        player_id: UUID,
        data: dict,
        db: Session
    ) -> None:
        """
        Handle a player action submission.

        Args:
            campaign_id: Campaign identifier
            player_id: Player taking the action
            data: Action data with 'action' text
            db: Database session
        """
        action_text = data.get("action", "").strip()

        if not action_text:
            await self._send_error(campaign_id, player_id, "Action text is required")
            return

        # Get character_id from request (optional - allows specifying which character acts)
        specified_char_id = None
        if data.get("character_id"):
            try:
                specified_char_id = UUID(data["character_id"])
            except (ValueError, TypeError):
                pass

        # Get active character using turn-based system
        character = self._get_active_character_for_player(
            campaign_id, player_id, db, specified_char_id
        )

        if not character:
            await self._send_error(campaign_id, player_id, "No character found for this action")
            return

        # Update game state
        game_state = self._get_game_state(campaign_id)
        game_state["last_action"] = {
            "player_id": str(player_id),
            "character_name": character.name,
            "action": action_text,
            "timestamp": datetime.utcnow().isoformat()
        }

        # Record event to session
        session_manager.record_event(
            campaign_id=campaign_id,
            event_type="player_action",
            speaker="player",
            content=action_text,
            player_id=player_id,
            character_id=character.id,
            metadata={"character_name": character.name},
            db=db
        )

        # Broadcast action to all players
        await connection_manager.broadcast_to_campaign(
            campaign_id,
            {
                "type": "player_action",
                "data": {
                    "player_id": str(player_id),
                    "character_name": character.name,
                    "character_id": str(character.id),
                    "action": action_text,
                },
                "timestamp": datetime.utcnow().isoformat()
            }
        )

        logger.info(f"Player action: {character.name} - {action_text}")

        # Generate Mobile DM narration response
        narration = await self._generate_dm_response(
            campaign_id,
            action_text,
            character.name,
            db
        )

        if narration:
            # Parse narration for sound effects, voice hints, and location
            dm_engine = self.dm_engines.get(campaign_id)
            parsed = dm_engine.parse_narration_tags(narration) if dm_engine else {
                'clean_narration': narration,
                'sound_effects': [],
                'voice_segments': [],
                'location': None
            }

            # Record narration event (with clean text)
            session_manager.record_event(
                campaign_id=campaign_id,
                event_type="narration",
                speaker="dm",
                content=parsed['clean_narration'],
                metadata={
                    "in_response_to": {
                        "player_id": str(player_id),
                        "character_name": character.name,
                        "action": action_text,
                    },
                    "sound_effects": parsed['sound_effects'],
                    "location": parsed['location']
                },
                db=db
            )

            # Get campaign voice profile
            from app.services.voice.voice_profiles import get_voice_profile_manager
            voice_manager = get_voice_profile_manager()
            voice_profile_id = voice_manager.get_campaign_voice(str(campaign_id), db)

            # Broadcast DM narration to all players with voice profile and parsed data
            await connection_manager.broadcast_to_campaign(
                campaign_id,
                {
                    "type": "dm_narration",
                    "data": {
                        "narration": parsed['clean_narration'],
                        "voice_profile_id": voice_profile_id,
                        "sound_effects": parsed['sound_effects'],
                        "voice_segments": parsed['voice_segments'],
                        "location": parsed['location'],
                        "in_response_to": {
                            "player_id": str(player_id),
                            "character_name": character.name,
                            "action": action_text,
                        },
                    },
                    "timestamp": datetime.utcnow().isoformat()
                }
            )
            logger.info(f"DM narration broadcast for campaign {campaign_id} with voice '{voice_profile_id}', {len(parsed['sound_effects'])} sounds")

            # Check for storyteller/role_player achievements
            storyteller = AchievementService.check_and_unlock(
                player_id, "storyteller", db, increment=1, character_id=character.id, campaign_id=campaign_id
            )
            if storyteller:
                await self._broadcast_achievement_unlock(campaign_id, player_id, storyteller)

            role_player = AchievementService.check_and_unlock(
                player_id, "role_player", db, increment=1, character_id=character.id, campaign_id=campaign_id
            )
            if role_player:
                await self._broadcast_achievement_unlock(campaign_id, player_id, role_player)

            # Trigger auto-save after significant events
            # Include combat state if in combat
            save_state = dict(game_state)
            combat_state = self._get_combat_state_for_save(campaign_id)
            if combat_state:
                save_state["combat_tracker"] = combat_state
            await session_manager.auto_save(campaign_id, save_state, db)

    async def _handle_dice_roll(
        self,
        campaign_id: UUID,
        player_id: UUID,
        data: dict,
        db: Session
    ) -> None:
        """
        Handle a dice roll request.

        Args:
            campaign_id: Campaign identifier
            player_id: Player rolling dice
            data: Dice roll data (dice notation, modifier, type)
            db: Database session
        """
        try:
            # Parse dice roll request
            dice_notation = data.get("dice", "1d20")
            modifier = data.get("modifier", 0)
            roll_type = data.get("roll_type", "generic")

            # Perform the roll
            result = self._roll_dice(dice_notation, modifier)

            # Get character_id from request (optional)
            specified_char_id = None
            if data.get("character_id"):
                try:
                    specified_char_id = UUID(data["character_id"])
                except (ValueError, TypeError):
                    pass

            # Get active character
            character = self._get_active_character_for_player(
                campaign_id, player_id, db, specified_char_id
            )
            character_name = character.name if character else "Unknown"
            character_id = character.id if character else None

            # Record dice roll event
            roll_description = (
                f"{character_name} rolled {dice_notation}: "
                f"{result['raw_result']} + {modifier} = {result['total']}"
            )
            session_manager.record_event(
                campaign_id=campaign_id,
                event_type="dice_roll",
                speaker="system",
                content=roll_description,
                player_id=player_id,
                character_id=character_id,
                metadata={
                    "dice": dice_notation,
                    "raw_result": result["raw_result"],
                    "modifier": modifier,
                    "total": result["total"],
                    "roll_type": roll_type,
                    "critical": result.get("critical", False)
                },
                db=db
            )

            # Broadcast dice result to all players
            await connection_manager.broadcast_to_campaign(
                campaign_id,
                {
                    "type": "dice_result",
                    "data": {
                        "player_id": str(player_id),
                        "character_name": character_name,
                        "dice": dice_notation,
                        "raw_result": result["raw_result"],
                        "modifier": modifier,
                        "total": result["total"],
                        "roll_type": roll_type,
                        "critical": result.get("critical", False),
                    },
                    "timestamp": datetime.utcnow().isoformat()
                }
            )

            logger.info(
                f"Dice roll: {character_name} rolled {dice_notation} "
                f"for {result['total']} (raw: {result['raw_result']}, mod: {modifier})"
            )

            # Check for dice achievements
            dice_master = AchievementService.check_and_unlock(
                player_id, "dice_master", db, increment=1, character_id=character_id, campaign_id=campaign_id
            )
            if dice_master:
                await self._broadcast_achievement_unlock(campaign_id, player_id, dice_master)

            # Check for natural 20 or 1 (critical)
            if dice_notation == "1d20" and len(result["raw_result"]) == 1:
                if result["raw_result"][0] == 20:
                    lucky = AchievementService.check_and_unlock(
                        player_id, "lucky", db, character_id=character_id, campaign_id=campaign_id
                    )
                    if lucky:
                        await self._broadcast_achievement_unlock(campaign_id, player_id, lucky)
                elif result["raw_result"][0] == 1:
                    unlucky = AchievementService.check_and_unlock(
                        player_id, "unlucky", db, character_id=character_id, campaign_id=campaign_id
                    )
                    if unlucky:
                        await self._broadcast_achievement_unlock(campaign_id, player_id, unlucky)

        except Exception as e:
            logger.error(f"Error handling dice roll: {e}", exc_info=True)
            await self._send_error(campaign_id, player_id, "Failed to process dice roll")

    def _roll_dice(self, dice_notation: str, modifier: int = 0) -> dict:
        """
        Roll dice based on notation (e.g., '1d20', '2d6+3').

        Args:
            dice_notation: Dice notation string
            modifier: Additional modifier to add

        Returns:
            Dictionary with roll results
        """
        import re
        import random

        # Parse dice notation
        match = re.match(r'(\d+)d(\d+)([+-]\d+)?', dice_notation.lower())
        if not match:
            raise ValueError(f"Invalid dice notation: {dice_notation}")

        num_dice = int(match.group(1))
        die_size = int(match.group(2))
        notation_modifier = int(match.group(3)) if match.group(3) else 0

        # Roll dice
        raw_result = [random.randint(1, die_size) for _ in range(num_dice)]
        total = sum(raw_result) + notation_modifier + modifier

        # Check for critical (natural 20 or 1 on d20)
        critical = False
        if die_size == 20 and num_dice == 1:
            if raw_result[0] == 20:
                critical = True
            elif raw_result[0] == 1:
                critical = True

        return {
            "raw_result": raw_result,
            "total": total,
            "critical": critical,
        }

    async def _handle_end_turn(
        self,
        campaign_id: UUID,
        player_id: UUID,
        data: dict,
        db: Session
    ) -> None:
        """
        Handle turn end and advance to next player.

        Args:
            campaign_id: Campaign identifier
            player_id: Player ending their turn
            data: Optional data
            db: Database session
        """
        game_state = self._get_game_state(campaign_id)

        # Verify it's this player's turn
        current_turn = game_state.get("current_turn_player")
        if current_turn and UUID(current_turn) != player_id:
            await self._send_error(
                campaign_id,
                player_id,
                "It's not your turn"
            )
            return

        # Get all active players in campaign
        active_players = connection_manager.get_active_players(campaign_id)

        if not active_players:
            logger.warning(f"No active players in campaign {campaign_id}")
            return

        # Determine next player (simple round-robin)
        player_list = sorted(list(active_players))
        if current_turn:
            try:
                current_index = player_list.index(UUID(current_turn))
                next_index = (current_index + 1) % len(player_list)
            except ValueError:
                next_index = 0
        else:
            next_index = 0

        next_player = player_list[next_index]

        # Update game state
        game_state["current_turn_player"] = str(next_player)
        game_state["turn_number"] = game_state.get("turn_number", 0) + 1

        # Broadcast turn update
        await connection_manager.broadcast_to_campaign(
            campaign_id,
            {
                "type": "turn_update",
                "data": {
                    "current_turn_player": str(next_player),
                    "turn_number": game_state["turn_number"],
                },
                "timestamp": datetime.utcnow().isoformat()
            }
        )

        logger.info(
            f"Turn advanced in campaign {campaign_id}: "
            f"turn {game_state['turn_number']}, player {next_player}"
        )

    async def _handle_ready_check(
        self,
        campaign_id: UUID,
        player_id: UUID,
        data: dict,
        db: Session
    ) -> None:
        """
        Handle ready status updates.

        Args:
            campaign_id: Campaign identifier
            player_id: Player updating ready status
            data: Data with 'ready' boolean
            db: Database session
        """
        is_ready = data.get("ready", False)

        game_state = self._get_game_state(campaign_id)
        ready_players = game_state.get("ready_players", set())

        if is_ready:
            ready_players.add(player_id)
        else:
            ready_players.discard(player_id)

        game_state["ready_players"] = ready_players

        # Get all active players
        active_players = connection_manager.get_active_players(campaign_id)

        # Broadcast ready status
        await connection_manager.broadcast_to_campaign(
            campaign_id,
            {
                "type": "ready_status",
                "data": {
                    "player_id": str(player_id),
                    "ready": is_ready,
                    "ready_count": len(ready_players),
                    "total_players": len(active_players),
                },
                "timestamp": datetime.utcnow().isoformat()
            }
        )

    async def _handle_chat_message(
        self,
        campaign_id: UUID,
        player_id: UUID,
        data: dict,
        db: Session
    ) -> None:
        """
        Handle chat messages between players.

        Args:
            campaign_id: Campaign identifier
            player_id: Player sending message
            data: Message data with 'message' text
            db: Database session
        """
        message_text = data.get("message", "").strip()

        if not message_text:
            return

        # Get player/character info - use active character for sender name
        character = self._get_active_character_for_player(campaign_id, player_id, db)
        sender_name = character.name if character else "Unknown"

        # Broadcast chat message
        await connection_manager.broadcast_to_campaign(
            campaign_id,
            {
                "type": "chat_message",
                "data": {
                    "player_id": str(player_id),
                    "sender_name": sender_name,
                    "message": message_text,
                },
                "timestamp": datetime.utcnow().isoformat()
            }
        )

    async def _send_error(
        self,
        campaign_id: UUID,
        player_id: UUID,
        error_message: str
    ) -> None:
        """
        Send error message to a specific player.

        Args:
            campaign_id: Campaign identifier
            player_id: Player to send error to
            error_message: Error message text
        """
        await connection_manager.send_to_player(
            campaign_id,
            player_id,
            {
                "type": "error",
                "data": {"message": error_message},
                "timestamp": datetime.utcnow().isoformat()
            }
        )

    async def _broadcast_achievement_unlock(
        self,
        campaign_id: UUID,
        player_id: UUID,
        achievement: dict
    ) -> None:
        """
        Broadcast achievement unlock to all players in campaign.

        Args:
            campaign_id: Campaign identifier
            player_id: Player who unlocked the achievement
            achievement: Achievement data dictionary
        """
        await connection_manager.broadcast_to_campaign(
            campaign_id,
            {
                "type": "achievement_unlocked",
                "data": {
                    "player_id": str(player_id),
                    "achievement": achievement
                },
                "timestamp": datetime.utcnow().isoformat()
            }
        )
        logger.info(f"Player {player_id} unlocked achievement: {achievement['name']}")

    async def _broadcast_party_state(
        self,
        campaign_id: UUID,
        db: Session
    ) -> None:
        """
        Broadcast complete party state to all connected players.

        Args:
            campaign_id: Campaign identifier
            db: Database session
        """
        try:
            # Get all participants
            participants = db.query(CampaignParticipant).filter(
                CampaignParticipant.campaign_id == campaign_id
            ).all()

            # Get active players
            active_players = connection_manager.get_active_players(campaign_id)

            # Build party members list
            members = []
            for participant in participants:
                character_ids = participant.get_character_uuids() if participant.character_ids else []

                if character_ids:
                    characters = db.query(Character).filter(Character.id.in_(character_ids)).all()
                    for char in characters:
                        members.append({
                            "character_id": str(char.id),
                            "character_name": char.name,
                            "class": char.class_ or "Unknown",
                            "level": char.level,
                            "race": char.race or "Unknown",
                            "hp_current": char.hp_current,
                            "hp_max": char.hp_max,
                            "player_id": str(participant.player_id),
                            "is_connected": participant.player_id in active_players
                        })

            # Broadcast party state
            await connection_manager.broadcast_to_campaign(
                campaign_id,
                {
                    "type": "party_state_update",
                    "data": {
                        "members": members,
                        "total_players": len(participants),
                        "connected_players": len(active_players)
                    },
                    "timestamp": datetime.utcnow().isoformat()
                }
            )

            logger.info(f"Party state broadcast for campaign {campaign_id}: {len(members)} members")

        except Exception as e:
            logger.error(f"Error broadcasting party state: {e}", exc_info=True)

    async def handle_player_joined(
        self,
        campaign_id: UUID,
        player_id: UUID,
        db: Session
    ) -> None:
        """
        Handle player joining campaign (connecting).

        Args:
            campaign_id: Campaign identifier
            player_id: Player who joined
            db: Database session
        """
        # Get player's characters in this campaign
        characters = self._get_player_characters_in_campaign(campaign_id, player_id, db)
        character_names = [c.name for c in characters] if characters else ["Unknown"]
        character_name = ", ".join(character_names)

        # Broadcast player joined
        await connection_manager.broadcast_to_campaign(
            campaign_id,
            {
                "type": "player_joined",
                "data": {
                    "player_id": str(player_id),
                    "character_name": character_name,
                },
                "timestamp": datetime.utcnow().isoformat()
            },
            exclude_player=player_id  # Don't send to the player who just joined
        )

        # Send current game state to the joining player
        game_state = self._get_game_state(campaign_id)
        active_players = connection_manager.get_active_players(campaign_id)

        # Check if combat tracker has current turn info
        combat_tracker = self.combat_trackers.get(campaign_id)
        current_character_id = None
        if combat_tracker and combat_tracker.combat_state:
            current = combat_tracker.get_current_combatant()
            if current:
                current_character_id = str(current.id)

        # Get saved session state if available
        saved_state = session_manager.get_session_state(campaign_id, db)

        await connection_manager.send_to_player(
            campaign_id,
            player_id,
            {
                "type": "game_state",
                "data": {
                    "current_turn_player": game_state.get("current_turn_player"),
                    "current_character_id": current_character_id,
                    "turn_number": game_state.get("turn_number", 0),
                    "in_combat": game_state.get("in_combat", False),
                    "active_player_count": len(active_players),
                    # Include saved state for restoration
                    "saved_state": saved_state,
                },
                "timestamp": datetime.utcnow().isoformat()
            }
        )

        # Send narration history to the joining player
        recent_events = session_manager.get_recent_events(campaign_id, db, limit=50)
        if recent_events:
            await connection_manager.send_to_player(
                campaign_id,
                player_id,
                {
                    "type": "session_history",
                    "data": {
                        "events": recent_events,
                        "is_restore": True
                    },
                    "timestamp": datetime.utcnow().isoformat()
                }
            )

        # Generate DM welcome if this is the first player
        if len(active_players) == 1:
            try:
                campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
                if campaign:
                    dm_engine = self._get_dm_engine(campaign_id, db)
                    if dm_engine.api_available:
                        # Build context for welcome
                        context = self._build_dm_context(campaign, characters, game_state)

                        # Generate welcome narration
                        result = await dm_engine.generate_narration(
                            "The party gathers at the start of their adventure",
                            context
                        )
                        welcome_narration = result.get('narration') if result.get('success') else None

                        if welcome_narration:
                            # Parse narration for sound/voice/location tags
                            parsed = dm_engine.parse_narration_tags(welcome_narration)

                            # Get campaign voice profile
                            from app.services.voice.voice_profiles import get_voice_profile_manager
                            voice_manager = get_voice_profile_manager()
                            voice_profile_id = voice_manager.get_campaign_voice(str(campaign_id), db)

                            # Broadcast DM welcome with parsed data
                            await connection_manager.broadcast_to_campaign(
                                campaign_id,
                                {
                                    "type": "dm_narration",
                                    "data": {
                                        "narration": parsed['clean_narration'],
                                        "voice_profile_id": voice_profile_id,
                                        "sound_effects": parsed['sound_effects'],
                                        "voice_segments": parsed['voice_segments'],
                                        "location": parsed['location'],
                                        "is_welcome": True
                                    },
                                    "timestamp": datetime.utcnow().isoformat()
                                }
                            )

                            # Record welcome event
                            session_manager.record_event(
                                campaign_id=campaign_id,
                                event_type="dm_narration",
                                speaker="dm",
                                content=parsed['clean_narration'],
                                metadata={
                                    "is_welcome": True,
                                    "sound_effects": parsed['sound_effects'],
                                    "location": parsed['location']
                                },
                                db=db
                            )

                            logger.info(f"DM welcome narration generated for campaign {campaign_id}")
            except Exception as e:
                logger.warning(f"Failed to generate DM welcome: {e}")

        # Broadcast updated party state
        await self._broadcast_party_state(campaign_id, db)

        logger.info(f"Player {player_id} ({character_name}) joined campaign {campaign_id}")

    async def handle_player_left(
        self,
        campaign_id: UUID,
        player_id: UUID,
        db: Session
    ) -> None:
        """
        Handle player leaving campaign (disconnecting).

        Args:
            campaign_id: Campaign identifier
            player_id: Player who left
            db: Database session
        """
        # Get character names before they disconnect
        characters = self._get_player_characters_in_campaign(campaign_id, player_id, db)
        character_names = [c.name for c in characters] if characters else ["Unknown"]
        character_name = ", ".join(character_names)

        # Broadcast player left
        await connection_manager.broadcast_to_campaign(
            campaign_id,
            {
                "type": "player_left",
                "data": {
                    "player_id": str(player_id),
                    "character_name": character_name,
                },
                "timestamp": datetime.utcnow().isoformat()
            }
        )

        # Clean up game state for disconnected player
        game_state = self._get_game_state(campaign_id)
        ready_players = game_state.get("ready_players", set())
        ready_players.discard(player_id)

        # If it was their turn, advance turn
        if game_state.get("current_turn_player") == str(player_id):
            active_players = connection_manager.get_active_players(campaign_id)
            if active_players:
                # Advance to next player
                player_list = sorted(list(active_players))
                if player_list:
                    next_player = player_list[0]
                    game_state["current_turn_player"] = str(next_player)

                    await connection_manager.broadcast_to_campaign(
                        campaign_id,
                        {
                            "type": "turn_update",
                            "data": {
                                "current_turn_player": str(next_player),
                                "turn_number": game_state.get("turn_number", 0),
                                "reason": "Previous player disconnected",
                            },
                            "timestamp": datetime.utcnow().isoformat()
                        }
                    )

        # Broadcast updated party state
        await self._broadcast_party_state(campaign_id, db)

        logger.info(f"Player {player_id} ({character_name}) left campaign {campaign_id}")

    async def _handle_start_combat(
        self,
        campaign_id: UUID,
        player_id: UUID,
        data: dict,
        db: Session
    ) -> None:
        """
        Handle starting combat encounter.

        Args:
            campaign_id: Campaign identifier
            player_id: Player initiating combat (usually DM)
            data: Combat start data (enemies, surprise_round, etc.)
            db: Database session
        """
        try:
            combat_tracker = self._get_combat_tracker(campaign_id, db)

            # Parse enemies and settings
            enemies = data.get("enemies", [])
            surprise_round = data.get("surprise_round", False)
            surprised_character_ids = [UUID(id_str) for id_str in data.get("surprised_character_ids", [])]

            # Start combat
            combat_state = combat_tracker.start_combat(
                surprise_round=surprise_round,
                surprised_character_ids=surprised_character_ids
            )

            # Add player characters to combat
            participants = db.query(CampaignParticipant).filter(
                CampaignParticipant.campaign_id == campaign_id
            ).all()

            for participant in participants:
                # Get all characters for this participant
                character_ids = participant.get_character_uuids() if participant.character_ids else []
                for char_id in character_ids:
                    character = db.query(Character).filter(Character.id == char_id).first()

                    if character:
                        # Calculate initiative bonus (DEX modifier + any feat bonuses)
                        dex_mod = character.get_ability_modifier('dexterity')
                        initiative_bonus = dex_mod

                        # Check for Improved Initiative feat (+4)
                        if character.feats:
                            for feat in character.feats:
                                if isinstance(feat, dict) and feat.get('name') == 'Improved Initiative':
                                    initiative_bonus += 4
                                    break

                        # Add combatant
                        combatant = combat_tracker.add_combatant(
                            character_id=character.id,
                            name=character.name,
                            initiative_bonus=initiative_bonus,
                            hp_current=character.hp_current or character.hp_max or 1,
                            hp_max=character.hp_max or 1,
                            constitution=character.constitution or 10,
                            is_player=True,
                            conditions=character.conditions or []
                        )

            # Add enemy combatants
            from uuid import uuid4
            for enemy_data in enemies:
                enemy_id = uuid4()
                enemy_name = enemy_data.get('name', 'Enemy')
                enemy_hp = enemy_data.get('hp_max', 10)
                enemy_init_bonus = enemy_data.get('initiative_bonus', 0)
                enemy_con = enemy_data.get('constitution', 10)

                combat_tracker.add_combatant(
                    character_id=enemy_id,
                    name=enemy_name,
                    initiative_bonus=enemy_init_bonus,
                    hp_current=enemy_hp,
                    hp_max=enemy_hp,
                    constitution=enemy_con,
                    is_player=False
                )

            # Update game state
            game_state = self._get_game_state(campaign_id)
            game_state["in_combat"] = True

            # Broadcast combat started
            await connection_manager.broadcast_to_campaign(
                campaign_id,
                {
                    "type": "combat_started",
                    "data": {
                        "message": "Roll for initiative!",
                        "surprise_round": surprise_round,
                        "enemy_count": len(enemies)
                    },
                    "timestamp": datetime.utcnow().isoformat()
                }
            )

            # Broadcast updated party state
            await self._broadcast_party_state(campaign_id, db)

            logger.info(f"Combat started in campaign {campaign_id}")

        except Exception as e:
            logger.error(f"Error starting combat: {e}", exc_info=True)
            await self._send_error(campaign_id, player_id, "Failed to start combat")

    async def _handle_end_combat(
        self,
        campaign_id: UUID,
        player_id: UUID,
        data: dict,
        db: Session
    ) -> None:
        """
        Handle ending combat encounter.

        Args:
            campaign_id: Campaign identifier
            player_id: Player ending combat (usually DM)
            data: Optional data with:
                - defeated_enemies: List[Dict] with CR and name of defeated enemies
            db: Database session
        """
        try:
            combat_tracker = self._get_combat_tracker(campaign_id, db)

            # Get defeated enemies info for XP calculation
            defeated_enemies = data.get("defeated_enemies", [])

            combat_tracker.end_combat()

            # Update game state
            game_state = self._get_game_state(campaign_id)
            game_state["in_combat"] = False

            # Award XP if enemies were defeated
            xp_results = None
            if defeated_enemies:
                # Get all player characters in the campaign
                participants = db.query(CampaignParticipant).filter(
                    CampaignParticipant.campaign_id == campaign_id
                ).all()

                character_ids = [str(p.character_id) for p in participants if p.character_id]

                if character_ids:
                    # Calculate total XP based on defeated enemies
                    total_cr = sum(enemy.get("cr", 1) for enemy in defeated_enemies)
                    avg_cr = total_cr / len(defeated_enemies) if defeated_enemies else 1

                    # Get DM engine to award XP
                    dm_engine = self._get_dm_engine(campaign_id, db)
                    xp_results = await dm_engine.award_combat_xp(
                        character_ids=character_ids,
                        enemy_cr=avg_cr,
                        enemy_name=", ".join(e.get("name", "enemy") for e in defeated_enemies),
                        num_enemies=len(defeated_enemies)
                    )

                    if xp_results.get("success"):
                        # Broadcast XP awards
                        await connection_manager.broadcast_to_campaign(
                            campaign_id,
                            {
                                "type": "xp_awarded",
                                "data": {
                                    "xp_amount": xp_results["xp_awarded"],
                                    "enemies_defeated": xp_results["enemy_name"],
                                    "characters_leveled": xp_results.get("characters_leveled", []),
                                    "results": xp_results.get("results", [])
                                },
                                "timestamp": datetime.utcnow().isoformat()
                            }
                        )

            # Broadcast combat ended
            await connection_manager.broadcast_to_campaign(
                campaign_id,
                {
                    "type": "combat_ended",
                    "data": {
                        "message": "Combat has ended",
                        "xp_awarded": xp_results.get("xp_awarded") if xp_results else 0
                    },
                    "timestamp": datetime.utcnow().isoformat()
                }
            )

            # Broadcast updated party state
            await self._broadcast_party_state(campaign_id, db)

            logger.info(f"Combat ended in campaign {campaign_id}")

        except Exception as e:
            logger.error(f"Error ending combat: {e}", exc_info=True)
            await self._send_error(campaign_id, player_id, "Failed to end combat")

    async def _handle_roll_initiative(
        self,
        campaign_id: UUID,
        player_id: UUID,
        data: dict,
        db: Session
    ) -> None:
        """
        Handle initiative roll for ALL of a player's characters in combat.
        Each character in the party gets their own initiative roll.

        Args:
            campaign_id: Campaign identifier
            player_id: Player rolling initiative
            data: Data with optional character_id (if specified, rolls only that character)
            db: Database session
        """
        start_time = time.perf_counter()
        try:
            combat_tracker = self._get_combat_tracker(campaign_id, db)

            if not combat_tracker.combat_state:
                await self._send_error(campaign_id, player_id, "Combat not active")
                return

            # Check if specific character was requested
            specified_char_id = None
            if data.get("character_id"):
                try:
                    specified_char_id = UUID(data["character_id"])
                except (ValueError, TypeError):
                    pass

            # Get all characters for this player in combat
            characters_to_roll = []

            if specified_char_id:
                # Roll for specific character only
                character = self._get_active_character_for_player(
                    campaign_id, player_id, db, specified_char_id
                )
                if character:
                    characters_to_roll.append(character)
            else:
                # Roll for ALL of the player's characters in combat
                all_player_chars = self._get_player_characters_in_campaign(campaign_id, player_id, db)
                # Filter to only those that are in combat
                for char in all_player_chars:
                    combatant = combat_tracker.get_combatant_by_id(char.id)
                    if combatant:
                        characters_to_roll.append(char)

            if not characters_to_roll:
                await self._send_error(campaign_id, player_id, "No characters found in combat")
                return

            # Roll initiative for each character
            rolled_initiatives = []
            for character in characters_to_roll:
                # Find combatant in combat tracker
                combatant = combat_tracker.get_combatant_by_id(character.id)
                if not combatant:
                    continue

                # Roll initiative
                init_roll = combat_tracker.roll_initiative(combatant)

                # Add to initiative order
                combat_tracker.add_to_initiative_order(combatant)

                rolled_initiatives.append({
                    "character_id": str(character.id),
                    "character_name": combatant.name,
                    "roll": init_roll.roll,
                    "bonus": init_roll.bonus,
                    "total": init_roll.total
                })

                # Broadcast initiative roll for this character
                await connection_manager.broadcast_to_campaign(
                    campaign_id,
                    {
                        "type": "initiative_rolled",
                        "data": {
                            "character_id": str(character.id),
                            "character_name": combatant.name,
                            "roll": init_roll.roll,
                            "bonus": init_roll.bonus,
                            "total": init_roll.total
                        },
                        "timestamp": datetime.utcnow().isoformat()
                    }
                )

                logger.info(
                    f"Initiative rolled for {combatant.name}: {init_roll.total}"
                )

            # Broadcast updated combat state
            await self._broadcast_combat_state(campaign_id, combat_tracker)

            logger.info(
                f"Initiative rolled for {len(rolled_initiatives)} character(s) "
                f"from player {player_id}"
            )
            if settings.PERF_LOGGING:
                elapsed_ms = (time.perf_counter() - start_time) * 1000
                logger.info("Initiative roll handled in %.1fms", elapsed_ms)

        except Exception as e:
            logger.error(f"Error rolling initiative: {e}", exc_info=True)
            await self._send_error(campaign_id, player_id, "Failed to roll initiative")

    async def _handle_next_combat_turn(
        self,
        campaign_id: UUID,
        player_id: UUID,
        data: dict,
        db: Session
    ) -> None:
        """
        Handle advancing to next turn in combat.

        Args:
            campaign_id: Campaign identifier
            player_id: Player advancing turn
            data: Optional data
            db: Database session
        """
        try:
            combat_tracker = self._get_combat_tracker(campaign_id, db)

            if not combat_tracker.combat_state:
                await self._send_error(campaign_id, player_id, "Combat not active")
                return

            # Get current combatant before advancing
            current = combat_tracker.get_current_combatant()

            # Advance turn
            next_combatant, new_round = combat_tracker.next_turn()

            # Broadcast new round if applicable
            if new_round:
                await connection_manager.broadcast_to_campaign(
                    campaign_id,
                    {
                        "type": "round_started",
                        "data": {
                            "round_number": combat_tracker.combat_state.round_number
                        },
                        "timestamp": datetime.utcnow().isoformat()
                    }
                )

            # Broadcast turn change
            await connection_manager.broadcast_to_campaign(
                campaign_id,
                {
                    "type": "turn_changed",
                    "data": {
                        "previous_combatant": {
                            "id": str(current.id),
                            "name": current.name
                        } if current else None,
                        "current_combatant": {
                            "id": str(next_combatant.id),
                            "name": next_combatant.name
                        } if next_combatant else None,
                        "round_number": combat_tracker.combat_state.round_number
                    },
                    "timestamp": datetime.utcnow().isoformat()
                }
            )

            # Broadcast updated combat state
            await self._broadcast_combat_state(campaign_id, combat_tracker)

            logger.info(
                f"Turn advanced to {next_combatant.name if next_combatant else 'end'}"
            )
            if settings.PERF_LOGGING:
                elapsed_ms = (time.perf_counter() - start_time) * 1000
                logger.info("Combat next_turn handled in %.1fms", elapsed_ms)

        except Exception as e:
            logger.error(f"Error advancing turn: {e}", exc_info=True)
            await self._send_error(campaign_id, player_id, "Failed to advance turn")

    async def _handle_apply_damage(
        self,
        campaign_id: UUID,
        player_id: UUID,
        data: dict,
        db: Session
    ) -> None:
        """
        Handle applying damage to a combatant.

        Args:
            campaign_id: Campaign identifier
            player_id: Player applying damage
            data: Damage data
            db: Database session
        """
        start_time = time.perf_counter()
        try:
            combat_tracker = self._get_combat_tracker(campaign_id, db)

            if not combat_tracker.combat_state:
                await self._send_error(campaign_id, player_id, "Combat not active")
                return

            # Parse damage data
            target_id = UUID(data.get("target_id"))
            damage = data.get("damage", 0)
            is_nonlethal = data.get("is_nonlethal", False)
            source = data.get("source_description", "")

            # Apply damage
            state_message, hp_state = combat_tracker.apply_damage(
                target_id=target_id,
                damage=damage,
                is_nonlethal=is_nonlethal,
                source_description=source
            )

            # Get combatant
            combatant = combat_tracker.get_combatant_by_id(target_id)
            if not combatant:
                return

            # Broadcast damage event
            await connection_manager.broadcast_to_campaign(
                campaign_id,
                {
                    "type": "damage_dealt",
                    "data": {
                        "target_id": str(target_id),
                        "target_name": combatant.name,
                        "damage": damage,
                        "is_nonlethal": is_nonlethal,
                        "hp_current": combatant.hp_current,
                        "hp_max": combatant.hp_max,
                        "hp_state": hp_state.state if hp_state else "unknown",
                        "state_message": state_message,
                        "source": source
                    },
                    "timestamp": datetime.utcnow().isoformat()
                }
            )

            # Broadcast specific death/dying events
            if hp_state and hp_state.state == "dying":
                await connection_manager.broadcast_to_campaign(
                    campaign_id,
                    {
                        "type": "character_dying",
                        "data": {
                            "character_id": str(target_id),
                            "character_name": combatant.name,
                            "hp_current": combatant.hp_current,
                            "message": f"{combatant.name} is dying and unconscious!"
                        },
                        "timestamp": datetime.utcnow().isoformat()
                    }
                )
            elif hp_state and hp_state.state == "dead":
                await connection_manager.broadcast_to_campaign(
                    campaign_id,
                    {
                        "type": "character_dead",
                        "data": {
                            "character_id": str(target_id),
                            "character_name": combatant.name,
                            "message": f"{combatant.name} has died!",
                            "is_player": combatant.is_player
                        },
                        "timestamp": datetime.utcnow().isoformat()
                    }
                )

            # Broadcast updated combat state
            await self._broadcast_combat_state(campaign_id, combat_tracker)

            logger.info(
                f"Damage applied: {combatant.name} took {damage} damage "
                f"(HP: {combatant.hp_current}/{combatant.hp_max})"
            )
            if settings.PERF_LOGGING:
                elapsed_ms = (time.perf_counter() - start_time) * 1000
                logger.info("Apply damage handled in %.1fms", elapsed_ms)

        except Exception as e:
            logger.error(f"Error applying damage: {e}", exc_info=True)
            await self._send_error(campaign_id, player_id, "Failed to apply damage")

    async def _handle_apply_healing(
        self,
        campaign_id: UUID,
        player_id: UUID,
        data: dict,
        db: Session
    ) -> None:
        """
        Handle applying healing to a combatant.

        Args:
            campaign_id: Campaign identifier
            player_id: Player applying healing
            data: Healing data
            db: Database session
        """
        start_time = time.perf_counter()
        try:
            combat_tracker = self._get_combat_tracker(campaign_id, db)

            if not combat_tracker.combat_state:
                await self._send_error(campaign_id, player_id, "Combat not active")
                return

            # Parse healing data
            target_id = UUID(data.get("target_id"))
            amount = data.get("amount", 0)
            source = data.get("source_description", "")

            # Apply healing
            state_message, hp_state = combat_tracker.apply_healing(
                target_id=target_id,
                amount=amount,
                source_description=source
            )

            # Get combatant
            combatant = combat_tracker.get_combatant_by_id(target_id)
            if not combatant:
                return

            # Broadcast healing event
            await connection_manager.broadcast_to_campaign(
                campaign_id,
                {
                    "type": "healing_applied",
                    "data": {
                        "target_id": str(target_id),
                        "target_name": combatant.name,
                        "amount": amount,
                        "hp_current": combatant.hp_current,
                        "hp_max": combatant.hp_max,
                        "hp_state": hp_state.state if hp_state else "unknown",
                        "state_message": state_message,
                        "source": source
                    },
                    "timestamp": datetime.utcnow().isoformat()
                }
            )

            # Broadcast updated combat state
            await self._broadcast_combat_state(campaign_id, combat_tracker)

            logger.info(
                f"Healing applied: {combatant.name} healed for {amount} "
                f"(HP: {combatant.hp_current}/{combatant.hp_max})"
            )
            if settings.PERF_LOGGING:
                elapsed_ms = (time.perf_counter() - start_time) * 1000
                logger.info("Apply healing handled in %.1fms", elapsed_ms)

        except Exception as e:
            logger.error(f"Error applying healing: {e}", exc_info=True)
            await self._send_error(campaign_id, player_id, "Failed to apply healing")

    async def _handle_delay_turn(
        self,
        campaign_id: UUID,
        player_id: UUID,
        data: dict,
        db: Session
    ) -> None:
        """
        Handle delaying a turn.

        Args:
            campaign_id: Campaign identifier
            player_id: Player delaying turn
            data: Delay data
            db: Database session
        """
        try:
            combat_tracker = self._get_combat_tracker(campaign_id, db)

            if not combat_tracker.combat_state:
                await self._send_error(campaign_id, player_id, "Combat not active")
                return

            # Parse delay data
            character_id = UUID(data.get("character_id"))
            new_initiative = data.get("new_initiative")

            # Delay turn
            success = combat_tracker.delay_turn(character_id, new_initiative)

            if not success:
                await self._send_error(campaign_id, player_id, "Failed to delay turn")
                return

            # Get combatant
            combatant = combat_tracker.get_combatant_by_id(character_id)
            if not combatant:
                return

            # Broadcast delay event
            await connection_manager.broadcast_to_campaign(
                campaign_id,
                {
                    "type": "turn_delayed",
                    "data": {
                        "character_id": str(character_id),
                        "character_name": combatant.name,
                        "new_initiative": new_initiative,
                        "delayed_from": combatant.delayed_from
                    },
                    "timestamp": datetime.utcnow().isoformat()
                }
            )

            # Broadcast updated combat state
            await self._broadcast_combat_state(campaign_id, combat_tracker)

            logger.info(f"{combatant.name} delayed turn to {new_initiative}")

        except Exception as e:
            logger.error(f"Error delaying turn: {e}", exc_info=True)
            await self._send_error(campaign_id, player_id, "Failed to delay turn")

    async def _handle_ready_action(
        self,
        campaign_id: UUID,
        player_id: UUID,
        data: dict,
        db: Session
    ) -> None:
        """
        Handle readying an action.

        Args:
            campaign_id: Campaign identifier
            player_id: Player readying action
            data: Ready action data
            db: Database session
        """
        try:
            combat_tracker = self._get_combat_tracker(campaign_id, db)

            if not combat_tracker.combat_state:
                await self._send_error(campaign_id, player_id, "Combat not active")
                return

            # Parse ready action data
            character_id = UUID(data.get("character_id"))
            trigger = data.get("trigger", "")
            action_type = data.get("action_type", "standard")
            action_description = data.get("action_description", "")

            # Ready action
            success = combat_tracker.ready_action(
                character_id=character_id,
                trigger=trigger,
                action_type=action_type,
                action_description=action_description
            )

            if not success:
                await self._send_error(campaign_id, player_id, "Failed to ready action")
                return

            # Get combatant
            combatant = combat_tracker.get_combatant_by_id(character_id)
            if not combatant:
                return

            # Broadcast ready action event
            await connection_manager.broadcast_to_campaign(
                campaign_id,
                {
                    "type": "action_readied",
                    "data": {
                        "character_id": str(character_id),
                        "character_name": combatant.name,
                        "trigger": trigger,
                        "action_type": action_type,
                        "action_description": action_description
                    },
                    "timestamp": datetime.utcnow().isoformat()
                }
            )

            # Broadcast updated combat state
            await self._broadcast_combat_state(campaign_id, combat_tracker)

            logger.info(
                f"{combatant.name} readied {action_type} action: "
                f"{action_description} (trigger: {trigger})"
            )

        except Exception as e:
            logger.error(f"Error readying action: {e}", exc_info=True)
            await self._send_error(campaign_id, player_id, "Failed to ready action")

    async def _handle_stabilization_check(
        self,
        campaign_id: UUID,
        player_id: UUID,
        data: dict,
        db: Session
    ) -> None:
        """
        Handle manual stabilization check request (e.g., from ally's Heal check).

        Args:
            campaign_id: Campaign identifier
            player_id: Player requesting check
            data: Data with character_id
            db: Database session
        """
        start_time = time.perf_counter()
        try:
            combat_tracker = self._get_combat_tracker(campaign_id, db)

            if not combat_tracker.combat_state:
                await self._send_error(campaign_id, player_id, "Combat not active")
                return

            # Parse stabilization data
            character_id = UUID(data.get("character_id"))

            # Get combatant
            combatant = combat_tracker.get_combatant_by_id(character_id)
            if not combatant:
                await self._send_error(campaign_id, player_id, "Character not found in combat")
                return

            # Perform stabilization check
            success, roll, message = combat_tracker.stabilization_check(character_id)

            # Broadcast stabilization result
            await connection_manager.broadcast_to_campaign(
                campaign_id,
                {
                    "type": "stabilization_check_result",
                    "data": {
                        "character_id": str(character_id),
                        "character_name": combatant.name,
                        "success": success,
                        "roll": roll,
                        "message": message
                    },
                    "timestamp": datetime.utcnow().isoformat()
                }
            )

            # If character stabilized, broadcast specific event
            if success:
                await connection_manager.broadcast_to_campaign(
                    campaign_id,
                    {
                        "type": "character_stabilized",
                        "data": {
                            "character_id": str(character_id),
                            "character_name": combatant.name,
                            "message": f"{combatant.name} has stabilized!"
                        },
                        "timestamp": datetime.utcnow().isoformat()
                    }
                )

            # Broadcast updated combat state
            await self._broadcast_combat_state(campaign_id, combat_tracker)

            logger.info(f"Stabilization check for {combatant.name}: {message}")
            if settings.PERF_LOGGING:
                elapsed_ms = (time.perf_counter() - start_time) * 1000
                logger.info(
                    "Stabilization check handled in %.1fms",
                    elapsed_ms
                )

        except Exception as e:
            logger.error(f"Error handling stabilization check: {e}", exc_info=True)
            await self._send_error(campaign_id, player_id, "Failed to perform stabilization check")

    async def _broadcast_combat_state(
        self,
        campaign_id: UUID,
        combat_tracker: CombatTracker
    ) -> None:
        """
        Broadcast current combat state to all players.

        Args:
            campaign_id: Campaign identifier
            combat_tracker: CombatTracker instance
        """
        combat_state = combat_tracker.get_combat_state()
        if not combat_state:
            return

        # Convert to serializable format
        initiative_order = []
        for combatant in combat_state.initiative_order:
            initiative_order.append({
                "id": str(combatant.id),
                "name": combatant.name,
                "initiative": combatant.initiative,
                "hp_current": combatant.hp_current,
                "hp_max": combatant.hp_max,
                "hp_nonlethal": combatant.hp_nonlethal,
                "conditions": combatant.conditions,
                "is_player": combatant.is_player,
                "is_flat_footed": combatant.is_flat_footed
            })

        current_combatant = combat_tracker.get_current_combatant()

        await connection_manager.broadcast_to_campaign(
            campaign_id,
            {
                "type": "combat_state_update",
                "data": {
                    "in_combat": combat_state.in_combat,
                    "round_number": combat_state.round_number,
                    "initiative_order": initiative_order,
                    "current_turn_index": combat_state.current_turn_index,
                    "current_combatant": {
                        "id": str(current_combatant.id),
                        "name": current_combatant.name
                    } if current_combatant else None,
                    "surprise_round": combat_state.surprise_round
                },
                "timestamp": datetime.utcnow().isoformat()
            }
        )

    async def _handle_cast_spell(
        self,
        campaign_id: UUID,
        player_id: UUID,
        data: dict,
        db: Session
    ) -> None:
        """
        Handle spell casting and slot consumption.

        Args:
            campaign_id: Campaign identifier
            player_id: Player casting spell
            data: Spell cast data with spell_level and spell_name
            db: Database session
        """
        try:
            # Get character_id from request (optional)
            specified_char_id = None
            if data.get("character_id"):
                try:
                    specified_char_id = UUID(data["character_id"])
                except (ValueError, TypeError):
                    pass

            # Get active character
            character = self._get_active_character_for_player(
                campaign_id, player_id, db, specified_char_id
            )

            if not character:
                await self._send_error(campaign_id, player_id, "Character not found")
                return

            # Validate spellcaster
            if not SpellSlotManager.is_spellcaster(character):
                await self._send_error(
                    campaign_id,
                    player_id,
                    f"{character.class_} is not a spellcasting class"
                )
                return

            spell_level = data.get("spell_level", 0)
            spell_name = data.get("spell_name", "Unknown Spell")

            # Use spell slot
            result = SpellSlotManager.use_spell_slot(
                character_id=character.id,
                spell_level=spell_level,
                db=db
            )

            if not result["success"]:
                await self._send_error(campaign_id, player_id, result["error"])
                return

            # Record spell cast event
            session_manager.record_event(
                campaign_id=campaign_id,
                event_type="spell_cast",
                speaker="player",
                content=f"{character.name} casts {spell_name} (level {spell_level})",
                player_id=player_id,
                character_id=character.id,
                metadata={
                    "character_name": character.name,
                    "spell_name": spell_name,
                    "spell_level": spell_level,
                    "remaining_slots": result["remaining_slots"]
                },
                db=db
            )

            # Broadcast spell cast to all players
            await connection_manager.broadcast_to_campaign(
                campaign_id,
                {
                    "type": "spell_cast",
                    "data": {
                        "player_id": str(player_id),
                        "character_id": str(character.id),
                        "character_name": character.name,
                        "spell_name": spell_name,
                        "spell_level": spell_level,
                        "remaining_slots": {str(k): v for k, v in result["remaining_slots"].items()},
                        "used_slots": result["used_slots"]
                    },
                    "timestamp": datetime.utcnow().isoformat()
                }
            )

            logger.info(
                f"{character.name} cast {spell_name} (level {spell_level}), "
                f"slots remaining: {result['remaining_slots']}"
            )

            # Check for spell achievements
            first_spell = AchievementService.check_and_unlock(
                player_id, "first_spell", db, character_id=character.id, campaign_id=campaign_id
            )
            if first_spell:
                await self._broadcast_achievement_unlock(campaign_id, player_id, first_spell)

            spell_slinger = AchievementService.check_and_unlock(
                player_id, "spell_slinger", db, increment=1, character_id=character.id, campaign_id=campaign_id
            )
            if spell_slinger:
                await self._broadcast_achievement_unlock(campaign_id, player_id, spell_slinger)

            spell_master = AchievementService.check_and_unlock(
                player_id, "spell_master", db, increment=1, character_id=character.id, campaign_id=campaign_id
            )
            if spell_master:
                await self._broadcast_achievement_unlock(campaign_id, player_id, spell_master)

            # Generate DM narration for the spell effect
            dm_engine = self._get_dm_engine(campaign_id, db)
            if dm_engine.api_available:
                try:
                    campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
                    if campaign:
                        context = self._build_dm_context(
                            campaign,
                            [character],
                            self._get_game_state(campaign_id)
                        )
                        spell_result = await dm_engine.generate_narration(
                            f"{character.name} casts {spell_name}",
                            context
                        )
                        spell_narration = spell_result.get('narration') if spell_result.get('success') else None

                        if spell_narration:
                            # Parse narration for sound/voice/location tags
                            parsed = dm_engine.parse_narration_tags(spell_narration)

                            # Get campaign voice profile
                            from app.services.voice.voice_profiles import get_voice_profile_manager
                            voice_manager = get_voice_profile_manager()
                            voice_profile_id = voice_manager.get_campaign_voice(str(campaign_id), db)

                            # Record DM narration
                            session_manager.record_event(
                                campaign_id=campaign_id,
                                event_type="dm_narration",
                                speaker="dm",
                                content=parsed['clean_narration'],
                                player_id=None,
                                character_id=None,
                                metadata={
                                    "trigger": "spell_cast",
                                    "spell_name": spell_name,
                                    "sound_effects": parsed['sound_effects'],
                                    "location": parsed['location']
                                },
                                db=db
                            )

                            # Broadcast DM narration with parsed data
                            await connection_manager.broadcast_to_campaign(
                                campaign_id,
                                {
                                    "type": "dm_narration",
                                    "data": {
                                        "narration": parsed['clean_narration'],
                                        "voice_profile_id": voice_profile_id,
                                        "sound_effects": parsed['sound_effects'],
                                        "voice_segments": parsed['voice_segments'],
                                        "location": parsed['location'],
                                        "trigger": "spell_cast",
                                        "spell_name": spell_name
                                    },
                                    "timestamp": datetime.utcnow().isoformat()
                                }
                            )
                except Exception as e:
                    logger.warning(f"Failed to generate spell narration: {e}")

        except Exception as e:
            logger.error(f"Error handling spell cast: {e}", exc_info=True)
            await self._send_error(campaign_id, player_id, "Failed to cast spell")

    async def _handle_rest(
        self,
        campaign_id: UUID,
        player_id: UUID,
        data: dict,
        db: Session
    ) -> None:
        """
        Handle character rest, HP recovery, and spell slot recovery.

        Args:
            campaign_id: Campaign identifier
            player_id: Player resting
            data: Rest data (optional character_id)
            db: Database session
        """
        try:
            # Get character_id from request (optional)
            specified_char_id = None
            if data.get("character_id"):
                try:
                    specified_char_id = UUID(data["character_id"])
                except (ValueError, TypeError):
                    pass

            # Get active character
            character = self._get_active_character_for_player(
                campaign_id, player_id, db, specified_char_id
            )

            if not character:
                await self._send_error(campaign_id, player_id, "Character not found")
                return

            # Heal HP to max
            hp_healed = 0
            if character.hp_max and character.hp_current is not None:
                hp_before = character.hp_current
                character.hp_current = character.hp_max
                hp_healed = character.hp_max - hp_before
                db.commit()
                db.refresh(character)

            # Check if character is a spellcaster
            is_spellcaster = SpellSlotManager.is_spellcaster(character)
            spell_slots_result = None

            if is_spellcaster:
                # Recover spell slots
                spell_slots_result = SpellSlotManager.recover_spell_slots(
                    character_id=character.id,
                    db=db
                )

                if not spell_slots_result["success"]:
                    await self._send_error(campaign_id, player_id, spell_slots_result["error"])
                    return

            # Generate DM narration for the rest
            dm_engine = self._get_dm_engine(campaign_id, db)
            rest_narration = None
            if dm_engine.api_available:
                try:
                    campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
                    if campaign:
                        context = self._build_dm_context(campaign, [character], self._get_game_state(campaign_id))
                        rest_result = await dm_engine.generate_narration(
                            f"{character.name} rests for 8 hours",
                            context
                        )
                        rest_narration = rest_result.get('narration') if rest_result.get('success') else None
                except Exception as e:
                    logger.warning(f"Failed to generate rest narration: {e}")

            # Record rest event
            rest_message = f"{character.name} rested for 8 hours and recovered {hp_healed} HP"
            if is_spellcaster:
                rest_message += " and all spell slots"

            session_manager.record_event(
                campaign_id=campaign_id,
                event_type="rest",
                speaker="system",
                content=rest_message,
                player_id=player_id,
                character_id=character.id,
                metadata={
                    "character_name": character.name,
                    "hp_healed": hp_healed,
                    "hp_current": character.hp_current,
                    "hp_max": character.hp_max,
                    "max_slots": spell_slots_result["max_slots"] if spell_slots_result else {},
                    "rest_time": spell_slots_result["rest_time"] if spell_slots_result else datetime.utcnow().isoformat()
                },
                db=db
            )

            # Broadcast DM narration if available
            if rest_narration:
                # Parse narration for sound/voice/location tags
                dm_engine = self._get_dm_engine(campaign_id, db)
                parsed = dm_engine.parse_narration_tags(rest_narration) if dm_engine else {
                    'clean_narration': rest_narration,
                    'sound_effects': [],
                    'voice_segments': [],
                    'location': None
                }

                # Get campaign voice profile
                from app.services.voice.voice_profiles import get_voice_profile_manager
                voice_manager = get_voice_profile_manager()
                voice_profile_id = voice_manager.get_campaign_voice(str(campaign_id), db)

                await connection_manager.broadcast_to_campaign(
                    campaign_id,
                    {
                        "type": "dm_narration",
                        "data": {
                            "narration": parsed['clean_narration'],
                            "voice_profile_id": voice_profile_id,
                            "sound_effects": parsed['sound_effects'],
                            "voice_segments": parsed['voice_segments'],
                            "location": parsed['location'],
                            "trigger": "rest"
                        },
                        "timestamp": datetime.utcnow().isoformat()
                    }
                )

            # Broadcast rest completion to all players
            rest_data = {
                "player_id": str(player_id),
                "character_id": str(character.id),
                "character_name": character.name,
                "message": rest_message,
                "hp_healed": hp_healed,
                "hp_current": character.hp_current,
                "hp_max": character.hp_max,
                "spell_slots_recovered": is_spellcaster
            }

            if is_spellcaster and spell_slots_result:
                rest_data["max_slots"] = {str(k): v for k, v in spell_slots_result["max_slots"].items()}
                rest_data["rest_time"] = spell_slots_result["rest_time"]

            await connection_manager.broadcast_to_campaign(
                campaign_id,
                {
                    "type": "rest_completed",
                    "data": rest_data,
                    "timestamp": datetime.utcnow().isoformat()
                }
            )

            # Broadcast character update
            await connection_manager.broadcast_to_campaign(
                campaign_id,
                {
                    "type": "character_update",
                    "data": {
                        "character_id": str(character.id),
                        "hp_current": character.hp_current,
                        "hp_max": character.hp_max
                    },
                    "timestamp": datetime.utcnow().isoformat()
                }
            )

            logger.info(f"{character.name} rested: healed {hp_healed} HP" +
                       (" and recovered all spell slots" if is_spellcaster else ""))

        except Exception as e:
            logger.error(f"Error handling rest: {e}", exc_info=True)
            await self._send_error(campaign_id, player_id, "Failed to rest")

    async def _handle_loot_item(
        self,
        campaign_id: UUID,
        player_id: UUID,
        data: dict,
        db: Session
    ) -> None:
        """
        Handle looting an item (adding to inventory).

        Args:
            campaign_id: Campaign identifier
            player_id: Player looting
            data: Loot data with item_name, quantity, optional weight
            db: Database session
        """
        try:
            # Get character_id from request (optional)
            specified_char_id = None
            if data.get("character_id"):
                try:
                    specified_char_id = UUID(data["character_id"])
                except (ValueError, TypeError):
                    pass

            # Get active character
            character = self._get_active_character_for_player(
                campaign_id, player_id, db, specified_char_id
            )

            if not character:
                await self._send_error(campaign_id, player_id, "Character not found")
                return

            item_name = data.get("item_name", "").strip()
            quantity = data.get("quantity", 1)
            weight = data.get("weight")

            if not item_name:
                await self._send_error(campaign_id, player_id, "Item name required")
                return

            # Add item to inventory
            result = InventoryManager.add_item(
                character_id=str(character.id),
                item_name=item_name,
                quantity=quantity,
                weight=weight,
                db=db
            )

            if not result["success"]:
                await self._send_error(campaign_id, player_id, result.get("error", "Failed to loot item"))
                return

            # Check encumbrance warning
            encumbrance = result.get("encumbrance", {})
            encumbrance_level = encumbrance.get("encumbrance_level", "light")

            warning = None
            if encumbrance_level == "overloaded":
                warning = f"{character.name} is now overloaded and cannot move!"
            elif encumbrance_level == "heavy":
                warning = f"{character.name} is heavily encumbered (max DEX +1, -6 to checks, -20 ft speed)"
            elif encumbrance_level == "medium":
                warning = f"{character.name} is moderately encumbered (max DEX +3, -3 to checks, -10 ft speed)"

            # Record loot event
            session_manager.record_event(
                campaign_id=campaign_id,
                event_type="loot",
                speaker="player",
                content=f"{character.name} looted {quantity}x {item_name}",
                player_id=player_id,
                character_id=character.id,
                metadata={
                    "character_name": character.name,
                    "item_name": item_name,
                    "quantity": quantity,
                    "encumbrance_level": encumbrance_level
                },
                db=db
            )

            # Broadcast loot to all players
            await connection_manager.broadcast_to_campaign(
                campaign_id,
                {
                    "type": "item_looted",
                    "data": {
                        "player_id": str(player_id),
                        "character_id": str(character.id),
                        "character_name": character.name,
                        "item_name": item_name,
                        "quantity": quantity,
                        "encumbrance_level": encumbrance_level,
                        "warning": warning
                    },
                    "timestamp": datetime.utcnow().isoformat()
                }
            )

            logger.info(f"{character.name} looted {quantity}x {item_name}")

        except Exception as e:
            logger.error(f"Error handling loot: {e}", exc_info=True)
            await self._send_error(campaign_id, player_id, "Failed to loot item")

    async def _handle_transfer_item(
        self,
        campaign_id: UUID,
        player_id: UUID,
        data: dict,
        db: Session
    ) -> None:
        """
        Handle transferring an item between characters.

        Args:
            campaign_id: Campaign identifier
            player_id: Player transferring item
            data: Transfer data with to_character_id, item_name, quantity
            db: Database session
        """
        try:
            # Get character_id from request (optional - source character)
            specified_char_id = None
            if data.get("from_character_id"):
                try:
                    specified_char_id = UUID(data["from_character_id"])
                except (ValueError, TypeError):
                    pass

            # Get active character (source)
            source_character = self._get_active_character_for_player(
                campaign_id, player_id, db, specified_char_id
            )

            if not source_character:
                await self._send_error(campaign_id, player_id, "Source character not found")
                return

            to_character_id = UUID(data.get("to_character_id"))
            item_name = data.get("item_name", "").strip()
            quantity = data.get("quantity", 1)

            if not item_name:
                await self._send_error(campaign_id, player_id, "Item name required")
                return

            # Verify target character exists and is in same campaign
            # Check if to_character_id belongs to any participant in this campaign
            target_in_campaign = False
            participants = db.query(CampaignParticipant).filter(
                CampaignParticipant.campaign_id == campaign_id
            ).all()
            for p in participants:
                if p.character_ids and str(to_character_id) in p.character_ids:
                    target_in_campaign = True
                    break

            if not target_in_campaign:
                await self._send_error(campaign_id, player_id, "Target character not in campaign")
                return

            target_character = db.query(Character).filter(
                Character.id == to_character_id
            ).first()

            if not target_character:
                await self._send_error(campaign_id, player_id, "Target character not found")
                return

            # Transfer item
            result = InventoryManager.transfer_item(
                from_character_id=str(source_character.id),
                to_character_id=str(to_character_id),
                item_name=item_name,
                quantity=quantity,
                db=db
            )

            if not result["success"]:
                await self._send_error(campaign_id, player_id, result.get("error", "Failed to transfer item"))
                return

            # Record transfer event
            session_manager.record_event(
                campaign_id=campaign_id,
                event_type="item_transfer",
                speaker="system",
                content=f"{source_character.name} gave {quantity}x {item_name} to {target_character.name}",
                player_id=player_id,
                character_id=source_character.id,
                metadata={
                    "from_character": source_character.name,
                    "to_character": target_character.name,
                    "item_name": item_name,
                    "quantity": quantity
                },
                db=db
            )

            # Broadcast transfer to all players
            await connection_manager.broadcast_to_campaign(
                campaign_id,
                {
                    "type": "item_transferred",
                    "data": {
                        "from_player_id": str(player_id),
                        "from_character_id": str(source_character.id),
                        "from_character_name": source_character.name,
                        "to_character_id": str(to_character_id),
                        "to_character_name": target_character.name,
                        "item_name": item_name,
                        "quantity": quantity
                    },
                    "timestamp": datetime.utcnow().isoformat()
                }
            )

            logger.info(f"{source_character.name} transferred {quantity}x {item_name} to {target_character.name}")

        except Exception as e:
            logger.error(f"Error handling item transfer: {e}", exc_info=True)
            await self._send_error(campaign_id, player_id, "Failed to transfer item")

    async def _handle_use_item(
        self,
        campaign_id: UUID,
        player_id: UUID,
        data: dict,
        db: Session
    ) -> None:
        """
        Handle using a consumable item.

        Args:
            campaign_id: Campaign identifier
            player_id: Player using item
            data: Use data with item_name
            db: Database session
        """
        try:
            # Get character_id from request (optional)
            specified_char_id = None
            if data.get("character_id"):
                try:
                    specified_char_id = UUID(data["character_id"])
                except (ValueError, TypeError):
                    pass

            # Get active character
            character = self._get_active_character_for_player(
                campaign_id, player_id, db, specified_char_id
            )

            if not character:
                await self._send_error(campaign_id, player_id, "Character not found")
                return

            item_name = data.get("item_name", "").strip()

            if not item_name:
                await self._send_error(campaign_id, player_id, "Item name required")
                return

            # Use item
            result = InventoryManager.use_item(
                character_id=str(character.id),
                item_name=item_name,
                db=db
            )

            if not result["success"]:
                await self._send_error(campaign_id, player_id, result.get("error", "Failed to use item"))
                return

            effect = result.get("effect", f"Used {item_name}")

            # Record use event
            session_manager.record_event(
                campaign_id=campaign_id,
                event_type="item_used",
                speaker="player",
                content=f"{character.name} used {item_name}: {effect}",
                player_id=player_id,
                character_id=character.id,
                metadata={
                    "character_name": character.name,
                    "item_name": item_name,
                    "effect": effect
                },
                db=db
            )

            # Broadcast item use to all players
            await connection_manager.broadcast_to_campaign(
                campaign_id,
                {
                    "type": "item_used",
                    "data": {
                        "player_id": str(player_id),
                        "character_id": str(character.id),
                        "character_name": character.name,
                        "item_name": item_name,
                        "effect": effect
                    },
                    "timestamp": datetime.utcnow().isoformat()
                }
            )

            logger.info(f"{character.name} used {item_name}: {effect}")

        except Exception as e:
            logger.error(f"Error handling item use: {e}", exc_info=True)
            await self._send_error(campaign_id, player_id, "Failed to use item")

    async def _handle_toggle_equip(
        self,
        campaign_id: UUID,
        player_id: UUID,
        data: dict,
        db: Session
    ) -> None:
        """
        Handle equipping or unequipping an item.

        Args:
            campaign_id: Campaign identifier
            player_id: Player toggling equip
            data: Equip data with item_name and optional equip bool
            db: Database session
        """
        try:
            # Get character_id from request (optional)
            specified_char_id = None
            if data.get("character_id"):
                try:
                    specified_char_id = UUID(data["character_id"])
                except (ValueError, TypeError):
                    pass

            # Get active character
            character = self._get_active_character_for_player(
                campaign_id, player_id, db, specified_char_id
            )

            if not character:
                await self._send_error(campaign_id, player_id, "Character not found")
                return

            item_name = data.get("item_name", "").strip()

            if not item_name:
                await self._send_error(campaign_id, player_id, "Item name required")
                return

            # Get equip state (None means toggle)
            equip = data.get("equip")

            # Toggle equip state
            result = InventoryManager.toggle_equip(
                character_id=str(character.id),
                item_name=item_name,
                equip=equip,
                db=db
            )

            if not result["success"]:
                await self._send_error(campaign_id, player_id, result.get("error", "Failed to toggle equip"))
                return

            new_equipped = result.get("equipped", False)
            action = "equipped" if new_equipped else "unequipped"

            # Record equip event
            session_manager.record_event(
                campaign_id=campaign_id,
                event_type="equip_change",
                speaker="player",
                content=f"{character.name} {action} {item_name}",
                player_id=player_id,
                character_id=character.id,
                metadata={
                    "character_name": character.name,
                    "item_name": item_name,
                    "equipped": new_equipped
                },
                db=db
            )

            # Broadcast equip change to all players
            await connection_manager.broadcast_to_campaign(
                campaign_id,
                {
                    "type": "item_equipped" if new_equipped else "item_unequipped",
                    "data": {
                        "player_id": str(player_id),
                        "character_id": str(character.id),
                        "character_name": character.name,
                        "item_name": item_name,
                        "equipped": new_equipped
                    },
                    "timestamp": datetime.utcnow().isoformat()
                }
            )

            logger.info(f"{character.name} {action} {item_name}")

        except Exception as e:
            logger.error(f"Error handling equip toggle: {e}", exc_info=True)
            await self._send_error(campaign_id, player_id, "Failed to toggle equip")

    async def _verify_dm(self, campaign_id: UUID, player_id: UUID, db: Session) -> bool:
        """Verify that the player is the DM (campaign creator)."""
        campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
        if not campaign:
            return False
        return campaign.creator_id == player_id

    async def _handle_dm_heal(
        self,
        campaign_id: UUID,
        player_id: UUID,
        data: dict,
        db: Session
    ) -> None:
        """
        Handle DM-initiated healing (works outside combat).

        Args:
            campaign_id: Campaign identifier
            player_id: Player (should be DM)
            data: Healing data with target_character_id and amount
            db: Database session
        """
        try:
            # Verify DM
            if not await self._verify_dm(campaign_id, player_id, db):
                await self._send_error(campaign_id, player_id, "Only the DM can use this command")
                return

            target_id = data.get("target_character_id")
            amount = data.get("amount", 0)
            reason = data.get("reason", "DM healing")

            if not target_id:
                await self._send_error(campaign_id, player_id, "Target character required")
                return

            if amount <= 0:
                await self._send_error(campaign_id, player_id, "Healing amount must be positive")
                return

            # Get target character
            character = db.query(Character).filter(Character.id == target_id).first()
            if not character:
                await self._send_error(campaign_id, player_id, "Target character not found")
                return

            # Apply healing
            old_hp = character.hp_current or 0
            max_hp = character.hp_max or 0
            character.hp_current = min(old_hp + amount, max_hp)
            actual_healed = character.hp_current - old_hp

            db.commit()
            db.refresh(character)

            # Record event
            session_manager.record_event(
                campaign_id=campaign_id,
                event_type="dm_heal",
                speaker="dm",
                content=f"DM healed {character.name} for {actual_healed} HP ({reason})",
                player_id=player_id,
                character_id=character.id,
                metadata={
                    "character_name": character.name,
                    "amount": actual_healed,
                    "hp_current": character.hp_current,
                    "hp_max": max_hp,
                    "reason": reason
                },
                db=db
            )

            # Broadcast healing
            await connection_manager.broadcast_to_campaign(
                campaign_id,
                {
                    "type": "healing_applied",
                    "data": {
                        "target_id": str(target_id),
                        "target_name": character.name,
                        "amount": actual_healed,
                        "hp_current": character.hp_current,
                        "hp_max": max_hp,
                        "reason": reason,
                        "source": "dm"
                    },
                    "timestamp": datetime.utcnow().isoformat()
                }
            )

            logger.info(f"DM healed {character.name} for {actual_healed} HP")

        except Exception as e:
            logger.error(f"Error handling DM heal: {e}", exc_info=True)
            await self._send_error(campaign_id, player_id, "Failed to apply healing")

    async def _handle_dm_damage(
        self,
        campaign_id: UUID,
        player_id: UUID,
        data: dict,
        db: Session
    ) -> None:
        """
        Handle DM-initiated damage (works outside combat).

        Args:
            campaign_id: Campaign identifier
            player_id: Player (should be DM)
            data: Damage data with target_character_id and amount
            db: Database session
        """
        try:
            # Verify DM
            if not await self._verify_dm(campaign_id, player_id, db):
                await self._send_error(campaign_id, player_id, "Only the DM can use this command")
                return

            target_id = data.get("target_character_id")
            amount = data.get("amount", 0)
            damage_type = data.get("damage_type", "untyped")
            reason = data.get("reason", "DM damage")

            if not target_id:
                await self._send_error(campaign_id, player_id, "Target character required")
                return

            if amount <= 0:
                await self._send_error(campaign_id, player_id, "Damage amount must be positive")
                return

            # Get target character
            character = db.query(Character).filter(Character.id == target_id).first()
            if not character:
                await self._send_error(campaign_id, player_id, "Target character not found")
                return

            # Apply damage
            old_hp = character.hp_current or 0
            character.hp_current = max(old_hp - amount, -100)  # Allow negative HP for death threshold
            actual_damage = old_hp - character.hp_current

            # Check death threshold
            state_message = ""
            if character.hp_current <= 0:
                if character.hp_current <= -(character.constitution or 10):
                    character.is_dead = True
                    character.death_time = datetime.utcnow()
                    state_message = f"{character.name} has died!"
                elif character.hp_current < 0:
                    state_message = f"{character.name} is dying!"
                else:
                    state_message = f"{character.name} is disabled!"

            db.commit()
            db.refresh(character)

            # Record event
            session_manager.record_event(
                campaign_id=campaign_id,
                event_type="dm_damage",
                speaker="dm",
                content=f"DM dealt {actual_damage} {damage_type} damage to {character.name} ({reason})",
                player_id=player_id,
                character_id=character.id,
                metadata={
                    "character_name": character.name,
                    "amount": actual_damage,
                    "damage_type": damage_type,
                    "hp_current": character.hp_current,
                    "hp_max": character.hp_max,
                    "reason": reason,
                    "is_dead": character.is_dead
                },
                db=db
            )

            # Broadcast damage
            await connection_manager.broadcast_to_campaign(
                campaign_id,
                {
                    "type": "damage_dealt",
                    "data": {
                        "target_id": str(target_id),
                        "target_name": character.name,
                        "amount": actual_damage,
                        "damage_type": damage_type,
                        "hp_current": character.hp_current,
                        "hp_max": character.hp_max,
                        "state_message": state_message,
                        "is_dead": character.is_dead,
                        "source": "dm"
                    },
                    "timestamp": datetime.utcnow().isoformat()
                }
            )

            logger.info(f"DM dealt {actual_damage} damage to {character.name}")

        except Exception as e:
            logger.error(f"Error handling DM damage: {e}", exc_info=True)
            await self._send_error(campaign_id, player_id, "Failed to apply damage")

    async def _handle_dm_add_currency(
        self,
        campaign_id: UUID,
        player_id: UUID,
        data: dict,
        db: Session
    ) -> None:
        """
        Handle DM adding currency to a character.

        Args:
            campaign_id: Campaign identifier
            player_id: Player (should be DM)
            data: Currency data with target_character_id, currency_type, and amount
            db: Database session
        """
        try:
            # Verify DM
            if not await self._verify_dm(campaign_id, player_id, db):
                await self._send_error(campaign_id, player_id, "Only the DM can use this command")
                return

            target_id = data.get("target_character_id")
            currency_type = data.get("currency_type", "gp")
            amount = data.get("amount", 0)
            reason = data.get("reason", "DM grant")

            if not target_id:
                await self._send_error(campaign_id, player_id, "Target character required")
                return

            if amount <= 0:
                await self._send_error(campaign_id, player_id, "Amount must be positive")
                return

            # Use inventory manager
            result = InventoryManager.add_currency(
                character_id=str(target_id),
                currency_type=currency_type,
                amount=amount,
                db=db
            )

            if not result["success"]:
                await self._send_error(campaign_id, player_id, result.get("error", "Failed to add currency"))
                return

            # Get character name
            character = db.query(Character).filter(Character.id == target_id).first()
            char_name = character.name if character else "Unknown"

            # Record event
            session_manager.record_event(
                campaign_id=campaign_id,
                event_type="dm_currency",
                speaker="dm",
                content=f"DM gave {amount} {currency_type} to {char_name} ({reason})",
                player_id=player_id,
                character_id=UUID(str(target_id)) if target_id else None,
                metadata={
                    "character_name": char_name,
                    "currency_type": currency_type,
                    "amount": amount,
                    "reason": reason,
                    "action": "add"
                },
                db=db
            )

            # Broadcast
            await connection_manager.broadcast_to_campaign(
                campaign_id,
                {
                    "type": "currency_changed",
                    "data": {
                        "target_id": str(target_id),
                        "target_name": char_name,
                        "currency_type": currency_type,
                        "amount": amount,
                        "action": "add",
                        "currency": result.get("currency"),
                        "total_wealth_gp": result.get("total_wealth_gp"),
                        "reason": reason,
                        "source": "dm"
                    },
                    "timestamp": datetime.utcnow().isoformat()
                }
            )

            logger.info(f"DM gave {amount} {currency_type} to {char_name}")

        except Exception as e:
            logger.error(f"Error handling DM add currency: {e}", exc_info=True)
            await self._send_error(campaign_id, player_id, "Failed to add currency")

    async def _handle_dm_spend_currency(
        self,
        campaign_id: UUID,
        player_id: UUID,
        data: dict,
        db: Session
    ) -> None:
        """
        Handle DM spending currency from a character.

        Args:
            campaign_id: Campaign identifier
            player_id: Player (should be DM)
            data: Currency data with target_character_id and cost_gp
            db: Database session
        """
        try:
            # Verify DM
            if not await self._verify_dm(campaign_id, player_id, db):
                await self._send_error(campaign_id, player_id, "Only the DM can use this command")
                return

            target_id = data.get("target_character_id")
            cost_gp = data.get("cost_gp", 0)
            reason = data.get("reason", "DM deduction")

            if not target_id:
                await self._send_error(campaign_id, player_id, "Target character required")
                return

            if cost_gp <= 0:
                await self._send_error(campaign_id, player_id, "Cost must be positive")
                return

            # Use inventory manager
            result = InventoryManager.spend_currency(
                character_id=str(target_id),
                cost_gp=cost_gp,
                db=db
            )

            if not result["success"]:
                await self._send_error(campaign_id, player_id, result.get("error", "Failed to spend currency"))
                return

            # Get character name
            character = db.query(Character).filter(Character.id == target_id).first()
            char_name = character.name if character else "Unknown"

            # Record event
            session_manager.record_event(
                campaign_id=campaign_id,
                event_type="dm_currency",
                speaker="dm",
                content=f"DM deducted {cost_gp} gp from {char_name} ({reason})",
                player_id=player_id,
                character_id=UUID(str(target_id)) if target_id else None,
                metadata={
                    "character_name": char_name,
                    "cost_gp": cost_gp,
                    "reason": reason,
                    "action": "spend"
                },
                db=db
            )

            # Broadcast
            await connection_manager.broadcast_to_campaign(
                campaign_id,
                {
                    "type": "currency_changed",
                    "data": {
                        "target_id": str(target_id),
                        "target_name": char_name,
                        "cost_gp": cost_gp,
                        "action": "spend",
                        "currency": result.get("currency"),
                        "total_wealth_gp": result.get("total_wealth_gp"),
                        "reason": reason,
                        "source": "dm"
                    },
                    "timestamp": datetime.utcnow().isoformat()
                }
            )

            logger.info(f"DM deducted {cost_gp} gp from {char_name}")

        except Exception as e:
            logger.error(f"Error handling DM spend currency: {e}", exc_info=True)
            await self._send_error(campaign_id, player_id, "Failed to spend currency")

    async def _handle_attack_roll(
        self,
        campaign_id: UUID,
        player_id: UUID,
        data: dict,
        db: Session
    ) -> None:
        """
        Handle attack roll with hit/miss determination.

        Args:
            campaign_id: Campaign identifier
            player_id: Player making the attack
            data: Attack data with target_id, weapon_name (optional), other_bonuses (optional)
            db: Database session
        """
        try:
            # Get character_id from request (optional)
            specified_char_id = None
            if data.get("character_id"):
                try:
                    specified_char_id = UUID(data["character_id"])
                except (ValueError, TypeError):
                    pass

            # Get active character (attacker)
            attacker = self._get_active_character_for_player(
                campaign_id, player_id, db, specified_char_id
            )

            if not attacker:
                await self._send_error(campaign_id, player_id, "Character not found")
                return

            # Get target info
            target_id_str = data.get("target_id")
            target_name = data.get("target_name", "Enemy")
            target_ac = data.get("target_ac", 10)  # Default AC if not provided

            # If target_id provided, look up their AC
            if target_id_str:
                target_id = UUID(target_id_str)
                # Check if target is a player character
                target_char = db.query(Character).filter(Character.id == target_id).first()
                if target_char:
                    target_ac = target_char.ac_total or 10
                    target_name = target_char.name
                else:
                    # Check combat tracker for enemy AC
                    combat_tracker = self._get_combat_tracker(campaign_id, db)
                    if combat_tracker.combat_state:
                        combatant = combat_tracker.get_combatant_by_id(target_id)
                        if combatant:
                            target_name = combatant.name

            # Get weapon info from equipped weapon
            weapon_name = data.get("weapon_name")
            weapon = None
            damage_dice = "1d4"  # Unarmed default
            damage_bonus = 0
            weapon_bonus = 0
            critical_range = 20
            critical_multiplier = 2
            is_ranged = False

            if attacker.equipment:
                # Find equipped weapon (or specified weapon)
                for item in attacker.equipment:
                    if isinstance(item, dict) and item.get("equipped") and item.get("type") == "weapon":
                        if weapon_name is None or item.get("name", "").lower() == weapon_name.lower():
                            weapon = item
                            break

            if weapon:
                weapon_name = weapon.get("name", "Weapon")
                damage_dice = weapon.get("damage", "1d4")
                weapon_bonus = weapon.get("enhancement", 0)  # Magic weapon bonus
                is_ranged = weapon.get("is_ranged", False)

                # Parse critical info (e.g., "19-20/x2")
                critical_str = weapon.get("critical", "20/x2")
                if "/" in critical_str:
                    range_part, mult_part = critical_str.split("/")
                    if "-" in range_part:
                        critical_range = int(range_part.split("-")[0])
                    else:
                        critical_range = int(range_part)
                    critical_multiplier = int(mult_part.replace("x", ""))
            else:
                weapon_name = weapon_name or "Unarmed Strike"

            # Calculate attack modifiers
            bab = attacker.base_attack_bonus or 0

            # Use STR for melee, DEX for ranged
            if is_ranged:
                ability_modifier = attacker.get_ability_modifier("dexterity")
            else:
                ability_modifier = attacker.get_ability_modifier("strength")

            # Check for Weapon Focus feat
            feat_bonus = 0
            if attacker.feats:
                for feat in attacker.feats:
                    if isinstance(feat, dict):
                        feat_name = feat.get("name", "").lower()
                        if "weapon focus" in feat_name:
                            # Check if it's for this weapon
                            if weapon_name.lower() in feat_name or weapon_name.lower() == "longsword":
                                feat_bonus += 1
                                break

            other_bonuses = data.get("other_bonuses", 0) + feat_bonus

            # Roll attack using DiceRoller
            dice_roller = DiceRoller(db)

            # Calculate damage bonus (STR for melee, 0 for ranged unless composite bow)
            if is_ranged:
                damage_bonus = 0  # Ranged doesn't add STR (simplified)
            else:
                damage_bonus = attacker.get_ability_modifier("strength")

            attack_result = dice_roller.roll_attack(
                bab=bab,
                ability_modifier=ability_modifier,
                target_ac=target_ac,
                weapon_bonus=weapon_bonus,
                other_bonuses=other_bonuses,
                damage_dice=damage_dice,
                damage_bonus=damage_bonus
            )

            # Check for critical hit confirmation
            is_critical = False
            critical_damage = 0
            if attack_result["attack_roll"].is_critical_success or attack_result["attack_roll"].rolls[0] >= critical_range:
                # Roll confirmation
                confirm_roll = dice_roller.roll_attack(
                    bab=bab,
                    ability_modifier=ability_modifier,
                    target_ac=target_ac,
                    weapon_bonus=weapon_bonus,
                    other_bonuses=other_bonuses
                )
                if confirm_roll["hit"]:
                    is_critical = True
                    # Roll additional damage for critical
                    base_damage = attack_result["total_damage"] or 0
                    critical_damage = base_damage * (critical_multiplier - 1)  # Extra damage

            # Build attack description
            attack_roll = attack_result["attack_roll"]
            total_damage = 0
            damage_description = ""

            if attack_result["hit"]:
                total_damage = (attack_result["total_damage"] or 0) + critical_damage
                if is_critical:
                    damage_description = f"CRITICAL HIT! {total_damage} damage ({critical_multiplier}x)"
                else:
                    damage_description = f"Hit for {total_damage} damage"
            else:
                damage_description = "Miss!"

            # Record attack event
            session_manager.record_event(
                campaign_id=campaign_id,
                event_type="attack_roll",
                speaker="player",
                content=(
                    f"{attacker.name} attacks {target_name} with {weapon_name}: "
                    f"rolled {attack_roll.rolls[0]} + {attack_roll.modifier} = {attack_roll.total} vs AC {target_ac}. "
                    f"{damage_description}"
                ),
                player_id=player_id,
                character_id=attacker.id,
                metadata={
                    "attacker_name": attacker.name,
                    "target_name": target_name,
                    "target_ac": target_ac,
                    "weapon_name": weapon_name,
                    "attack_roll": attack_roll.rolls[0],
                    "attack_modifier": attack_roll.modifier,
                    "attack_total": attack_roll.total,
                    "hit": attack_result["hit"],
                    "damage": total_damage,
                    "is_critical": is_critical
                },
                db=db
            )

            # Broadcast attack result to all players
            await connection_manager.broadcast_to_campaign(
                campaign_id,
                {
                    "type": "attack_result",
                    "data": {
                        "attacker_id": str(attacker.id),
                        "attacker_name": attacker.name,
                        "target_id": target_id_str,
                        "target_name": target_name,
                        "target_ac": target_ac,
                        "weapon_name": weapon_name,
                        "attack_roll": attack_roll.rolls[0],
                        "attack_modifier": attack_roll.modifier,
                        "attack_total": attack_roll.total,
                        "hit": attack_result["hit"],
                        "is_critical": is_critical,
                        "damage": total_damage,
                        "damage_dice": damage_dice,
                        "critical_multiplier": critical_multiplier if is_critical else None,
                        "description": damage_description
                    },
                    "timestamp": datetime.utcnow().isoformat()
                }
            )

            # If we're in combat and hit, apply damage to target
            if attack_result["hit"] and target_id_str:
                combat_tracker = self._get_combat_tracker(campaign_id, db)
                if combat_tracker.combat_state:
                    try:
                        target_uuid = UUID(target_id_str)
                        combatant = combat_tracker.get_combatant_by_id(target_uuid)
                        if combatant:
                            # Apply damage through combat tracker
                            state_message, hp_state = combat_tracker.apply_damage(
                                target_id=target_uuid,
                                damage=total_damage,
                                is_nonlethal=False,
                                source_description=f"{attacker.name}'s {weapon_name}"
                            )

                            # Broadcast damage applied
                            await connection_manager.broadcast_to_campaign(
                                campaign_id,
                                {
                                    "type": "damage_dealt",
                                    "data": {
                                        "target_id": target_id_str,
                                        "target_name": combatant.name,
                                        "damage": total_damage,
                                        "hp_current": combatant.hp_current,
                                        "hp_max": combatant.hp_max,
                                        "hp_state": hp_state.state if hp_state else "unknown",
                                        "state_message": state_message,
                                        "source": f"{attacker.name}'s {weapon_name}"
                                    },
                                    "timestamp": datetime.utcnow().isoformat()
                                }
                            )

                            # Check for death/dying
                            if hp_state and hp_state.state == "dying":
                                await connection_manager.broadcast_to_campaign(
                                    campaign_id,
                                    {
                                        "type": "character_dying",
                                        "data": {
                                            "character_id": target_id_str,
                                            "character_name": combatant.name,
                                            "hp_current": combatant.hp_current,
                                            "message": f"{combatant.name} is dying!"
                                        },
                                        "timestamp": datetime.utcnow().isoformat()
                                    }
                                )
                            elif hp_state and hp_state.state == "dead":
                                await connection_manager.broadcast_to_campaign(
                                    campaign_id,
                                    {
                                        "type": "character_dead",
                                        "data": {
                                            "character_id": target_id_str,
                                            "character_name": combatant.name,
                                            "message": f"{combatant.name} has been slain!",
                                            "is_player": combatant.is_player
                                        },
                                        "timestamp": datetime.utcnow().isoformat()
                                    }
                                )

                            # Broadcast updated combat state
                            await self._broadcast_combat_state(campaign_id, combat_tracker)
                    except ValueError:
                        pass  # Invalid UUID, skip damage application

            logger.info(
                f"Attack: {attacker.name} attacks {target_name} with {weapon_name} - "
                f"Roll: {attack_roll.total} vs AC {target_ac} - {'HIT' if attack_result['hit'] else 'MISS'}"
                f"{f' (CRITICAL! {total_damage} dmg)' if is_critical else f' ({total_damage} dmg)' if attack_result['hit'] else ''}"
            )

        except Exception as e:
            logger.error(f"Error handling attack roll: {e}", exc_info=True)
            await self._send_error(campaign_id, player_id, "Failed to process attack roll")

    async def _handle_saving_throw(
        self,
        campaign_id: UUID,
        player_id: UUID,
        data: dict,
        db: Session
    ) -> None:
        """
        Handle saving throw rolls (Fortitude, Reflex, Will).

        Args:
            campaign_id: Campaign identifier
            player_id: Player making the save
            data: Save data with save_type and optional dc
            db: Database session
        """
        try:
            # Get character_id from request (optional)
            specified_char_id = None
            if data.get("character_id"):
                try:
                    specified_char_id = UUID(data["character_id"])
                except (ValueError, TypeError):
                    pass

            # Get active character
            character = self._get_active_character_for_player(
                campaign_id, player_id, db, specified_char_id
            )

            if not character:
                await self._send_error(campaign_id, player_id, "Character not found")
                return

            save_type = data.get("save_type", "").lower()
            dc = data.get("dc")
            reason = data.get("reason", "")

            # Map save type to character's save bonus
            save_mapping = {
                "fortitude": ("fortitude_save", "constitution"),
                "fort": ("fortitude_save", "constitution"),
                "reflex": ("reflex_save", "dexterity"),
                "ref": ("reflex_save", "dexterity"),
                "will": ("will_save", "wisdom"),
            }

            if save_type not in save_mapping:
                await self._send_error(
                    campaign_id,
                    player_id,
                    f"Invalid save type: {save_type}. Use 'fortitude', 'reflex', or 'will'."
                )
                return

            save_attr, ability_name = save_mapping[save_type]
            save_type_display = save_type.capitalize()
            if save_type in ["fort", "ref"]:
                save_type_display = "Fortitude" if save_type == "fort" else "Reflex"

            # Get save bonus - use stored save if available, otherwise calculate from ability
            save_bonus = getattr(character, save_attr, None)
            if save_bonus is None:
                # Fall back to ability modifier
                save_bonus = character.get_ability_modifier(ability_name)

            # Roll the save
            dice_roller = DiceRoller(db)
            result = dice_roller.roll_saving_throw(
                save_bonus=save_bonus,
                dc=dc if dc else 0,
                save_type=save_type_display
            )

            # Build result message
            roll_value = result["roll"].rolls[0]
            total = result["roll"].total

            if dc:
                outcome = "SUCCESS" if result["success"] else "FAILURE"
                margin_text = f" (by {abs(result['margin'])})" if result["margin"] != 0 else ""
                result_text = f"{outcome}{margin_text}"
            else:
                result_text = f"Total: {total}"

            # Check for natural 1/20
            nat_text = ""
            if result["roll"].is_critical_success:
                nat_text = " - Natural 20!"
            elif result["roll"].is_critical_failure:
                nat_text = " - Natural 1!"

            description = (
                f"{character.name} rolls {save_type_display} Save: "
                f"{roll_value} + {save_bonus} = {total}"
                f"{f' vs DC {dc}' if dc else ''} - {result_text}{nat_text}"
            )

            if reason:
                description = f"{description} ({reason})"

            # Record event
            session_manager.record_event(
                campaign_id=campaign_id,
                event_type="saving_throw",
                speaker="player",
                content=description,
                player_id=player_id,
                character_id=character.id,
                metadata={
                    "character_name": character.name,
                    "save_type": save_type_display,
                    "roll": roll_value,
                    "modifier": save_bonus,
                    "total": total,
                    "dc": dc,
                    "success": result["success"] if dc else None,
                    "reason": reason
                },
                db=db
            )

            # Broadcast result
            await connection_manager.broadcast_to_campaign(
                campaign_id,
                {
                    "type": "saving_throw_result",
                    "data": {
                        "player_id": str(player_id),
                        "character_id": str(character.id),
                        "character_name": character.name,
                        "save_type": save_type_display,
                        "roll": roll_value,
                        "modifier": save_bonus,
                        "total": total,
                        "dc": dc,
                        "success": result["success"] if dc else None,
                        "margin": result["margin"] if dc else None,
                        "natural_20": result["roll"].is_critical_success,
                        "natural_1": result["roll"].is_critical_failure,
                        "reason": reason,
                        "description": description
                    },
                    "timestamp": datetime.utcnow().isoformat()
                }
            )

            logger.info(f"Saving throw: {description}")

        except Exception as e:
            logger.error(f"Error handling saving throw: {e}", exc_info=True)
            await self._send_error(campaign_id, player_id, "Failed to process saving throw")

    async def _handle_skill_check(
        self,
        campaign_id: UUID,
        player_id: UUID,
        data: dict,
        db: Session
    ) -> None:
        """
        Handle skill check rolls.

        Args:
            campaign_id: Campaign identifier
            player_id: Player making the check
            data: Check data with skill_name and optional dc
            db: Database session
        """
        try:
            # Get character_id from request (optional)
            specified_char_id = None
            if data.get("character_id"):
                try:
                    specified_char_id = UUID(data["character_id"])
                except (ValueError, TypeError):
                    pass

            # Get active character
            character = self._get_active_character_for_player(
                campaign_id, player_id, db, specified_char_id
            )

            if not character:
                await self._send_error(campaign_id, player_id, "Character not found")
                return

            skill_name = data.get("skill_name", "")
            dc = data.get("dc")
            reason = data.get("reason", "")

            if not skill_name:
                await self._send_error(campaign_id, player_id, "Skill name required")
                return

            # Complete skill to ability mapping (Pathfinder 1e)
            # Includes all core skills plus common variations
            skill_abilities = {
                # STR-based
                "climb": "strength",
                "swim": "strength",
                # DEX-based
                "acrobatics": "dexterity",
                "disable device": "dexterity",
                "escape artist": "dexterity",
                "fly": "dexterity",
                "ride": "dexterity",
                "sleight of hand": "dexterity",
                "stealth": "dexterity",
                # CON-based (none in Pathfinder 1e)
                # INT-based
                "appraise": "intelligence",
                "craft": "intelligence",
                "craft (alchemy)": "intelligence",
                "craft (armor)": "intelligence",
                "craft (baskets)": "intelligence",
                "craft (books)": "intelligence",
                "craft (bows)": "intelligence",
                "craft (calligraphy)": "intelligence",
                "craft (carpentry)": "intelligence",
                "craft (cloth)": "intelligence",
                "craft (clothing)": "intelligence",
                "craft (glass)": "intelligence",
                "craft (jewelry)": "intelligence",
                "craft (leather)": "intelligence",
                "craft (locks)": "intelligence",
                "craft (paintings)": "intelligence",
                "craft (pottery)": "intelligence",
                "craft (sculptures)": "intelligence",
                "craft (ships)": "intelligence",
                "craft (shoes)": "intelligence",
                "craft (stonemasonry)": "intelligence",
                "craft (traps)": "intelligence",
                "craft (weapons)": "intelligence",
                "knowledge": "intelligence",
                "knowledge (arcana)": "intelligence",
                "knowledge (dungeoneering)": "intelligence",
                "knowledge (engineering)": "intelligence",
                "knowledge (geography)": "intelligence",
                "knowledge (history)": "intelligence",
                "knowledge (local)": "intelligence",
                "knowledge (nature)": "intelligence",
                "knowledge (nobility)": "intelligence",
                "knowledge (planes)": "intelligence",
                "knowledge (religion)": "intelligence",
                "linguistics": "intelligence",
                "spellcraft": "intelligence",
                # WIS-based
                "heal": "wisdom",
                "perception": "wisdom",
                "profession": "wisdom",
                "profession (architect)": "wisdom",
                "profession (baker)": "wisdom",
                "profession (barrister)": "wisdom",
                "profession (brewer)": "wisdom",
                "profession (butcher)": "wisdom",
                "profession (clerk)": "wisdom",
                "profession (cook)": "wisdom",
                "profession (courtesan)": "wisdom",
                "profession (driver)": "wisdom",
                "profession (engineer)": "wisdom",
                "profession (farmer)": "wisdom",
                "profession (fisherman)": "wisdom",
                "profession (gambler)": "wisdom",
                "profession (gardener)": "wisdom",
                "profession (herbalist)": "wisdom",
                "profession (innkeeper)": "wisdom",
                "profession (librarian)": "wisdom",
                "profession (merchant)": "wisdom",
                "profession (midwife)": "wisdom",
                "profession (miller)": "wisdom",
                "profession (miner)": "wisdom",
                "profession (porter)": "wisdom",
                "profession (sailor)": "wisdom",
                "profession (scribe)": "wisdom",
                "profession (shepherd)": "wisdom",
                "profession (soldier)": "wisdom",
                "profession (stable master)": "wisdom",
                "profession (tanner)": "wisdom",
                "profession (trapper)": "wisdom",
                "profession (woodcutter)": "wisdom",
                "sense motive": "wisdom",
                "survival": "wisdom",
                # CHA-based
                "bluff": "charisma",
                "diplomacy": "charisma",
                "disguise": "charisma",
                "handle animal": "charisma",
                "intimidate": "charisma",
                "perform": "charisma",
                "perform (act)": "charisma",
                "perform (comedy)": "charisma",
                "perform (dance)": "charisma",
                "perform (keyboard instruments)": "charisma",
                "perform (oratory)": "charisma",
                "perform (percussion instruments)": "charisma",
                "perform (sing)": "charisma",
                "perform (string instruments)": "charisma",
                "perform (wind instruments)": "charisma",
                "use magic device": "charisma",
            }

            # Skills that require training (can't use untrained)
            trained_only_skills = {
                "disable device", "handle animal", "knowledge", "knowledge (arcana)",
                "knowledge (dungeoneering)", "knowledge (engineering)", "knowledge (geography)",
                "knowledge (history)", "knowledge (local)", "knowledge (nature)",
                "knowledge (nobility)", "knowledge (planes)", "knowledge (religion)",
                "linguistics", "profession", "sleight of hand", "spellcraft", "use magic device"
            }
            # Add profession and perform variations
            for skill in list(skill_abilities.keys()):
                if skill.startswith("profession") or skill.startswith("craft"):
                    trained_only_skills.add(skill)

            skill_name_lower = skill_name.lower().strip()

            # Normalize skill name - try multiple formats
            def normalize_skill_name(name):
                """Normalize skill name for lookup."""
                normalized = name.lower().strip()
                # Handle common variations
                variations = [
                    normalized,
                    normalized.replace("_", " "),
                    normalized.replace("-", " "),
                ]
                # Handle "Knowledge Arcana" -> "knowledge (arcana)"
                for prefix in ["knowledge", "craft", "perform", "profession"]:
                    if normalized.startswith(prefix) and "(" not in normalized:
                        parts = normalized.split(" ", 1)
                        if len(parts) == 2:
                            variations.append(f"{prefix} ({parts[1]})")
                return variations

            # Get the ability for this skill
            ability = None
            matched_skill = None
            for variant in normalize_skill_name(skill_name_lower):
                if variant in skill_abilities:
                    ability = skill_abilities[variant]
                    matched_skill = variant
                    break

            # If no exact match, try partial matching for Knowledge/Craft/Perform/Profession
            if not ability:
                for prefix, default_ability in [("knowledge", "intelligence"), ("craft", "intelligence"),
                                                  ("perform", "charisma"), ("profession", "wisdom")]:
                    if skill_name_lower.startswith(prefix):
                        ability = default_ability
                        matched_skill = skill_name_lower
                        break

            # Default to intelligence if skill not found
            if not ability:
                ability = "intelligence"
                matched_skill = skill_name_lower

            # Calculate ability modifier
            ability_modifier = character.get_ability_modifier(ability)

            # Get skill modifier from character's skills dictionary
            skill_bonus = 0
            is_trained = False

            if character.skills:
                # Try to find the skill in character's skills with various name formats
                for variant in normalize_skill_name(skill_name_lower):
                    if variant in character.skills:
                        skill_bonus = character.skills[variant]
                        is_trained = True
                        break
                    # Also try original case
                    if skill_name in character.skills:
                        skill_bonus = character.skills[skill_name]
                        is_trained = True
                        break

            # Calculate total modifier
            # If skill_bonus is stored as total modifier (includes ability), use it directly
            # If skill_bonus appears to be just ranks (small value), add ability modifier
            # Heuristic: if skill_bonus > 20, it's likely already the total modifier
            # Otherwise, add ability modifier to the skill bonus (ranks + class skill + misc)
            if is_trained:
                # Character templates store total modifier, so use directly
                skill_modifier = skill_bonus
            else:
                # Not trained - check if skill can be used untrained
                is_trained_only = any(matched_skill.startswith(s) for s in trained_only_skills) if matched_skill else False
                if is_trained_only:
                    # Can't use this skill untrained - but we'll still roll, just note it
                    skill_modifier = ability_modifier
                    # Note: In strict rules, should return error, but for gameplay we allow it
                    logger.info(f"Untrained roll for trained-only skill: {skill_name}")
                else:
                    skill_modifier = ability_modifier

            # Roll the check
            dice_roller = DiceRoller(db)
            result = dice_roller.roll_skill_check(
                skill_modifier=skill_modifier,
                dc=dc if dc else 0,
                skill_name=skill_name
            )

            # Build result message
            roll_value = result["roll"].rolls[0]
            total = result["roll"].total

            if dc:
                outcome = "SUCCESS" if result["success"] else "FAILURE"
                margin_text = f" (by {abs(result['margin'])})" if result["margin"] != 0 else ""
                result_text = f"{outcome}{margin_text}"
            else:
                result_text = f"Total: {total}"

            # Build detailed modifier breakdown
            modifier_detail = f"+{skill_modifier}" if skill_modifier >= 0 else str(skill_modifier)

            description = (
                f"{character.name} rolls {skill_name}: "
                f"{roll_value} {modifier_detail} = {total}"
                f"{f' vs DC {dc}' if dc else ''} - {result_text}"
            )

            if reason:
                description = f"{description} ({reason})"

            # Record event
            session_manager.record_event(
                campaign_id=campaign_id,
                event_type="skill_check",
                speaker="player",
                content=description,
                player_id=player_id,
                character_id=character.id,
                metadata={
                    "character_name": character.name,
                    "skill_name": skill_name,
                    "roll": roll_value,
                    "modifier": skill_modifier,
                    "ability": ability,
                    "ability_modifier": ability_modifier,
                    "is_trained": is_trained,
                    "total": total,
                    "dc": dc,
                    "success": result["success"] if dc else None,
                    "reason": reason
                },
                db=db
            )

            # Broadcast result
            await connection_manager.broadcast_to_campaign(
                campaign_id,
                {
                    "type": "skill_check_result",
                    "data": {
                        "player_id": str(player_id),
                        "character_id": str(character.id),
                        "character_name": character.name,
                        "skill_name": skill_name,
                        "roll": roll_value,
                        "modifier": skill_modifier,
                        "ability": ability,
                        "ability_modifier": ability_modifier,
                        "is_trained": is_trained,
                        "total": total,
                        "dc": dc,
                        "success": result["success"] if dc else None,
                        "margin": result["margin"] if dc else None,
                        "reason": reason,
                        "description": description
                    },
                    "timestamp": datetime.utcnow().isoformat()
                }
            )

            logger.info(f"Skill check: {description}")

        except Exception as e:
            logger.error(f"Error handling skill check: {e}", exc_info=True)
            await self._send_error(campaign_id, player_id, "Failed to process skill check")

    async def _handle_ability_check(
        self,
        campaign_id: UUID,
        player_id: UUID,
        data: dict,
        db: Session
    ) -> None:
        """
        Handle ability check rolls (raw STR, DEX, CON, INT, WIS, CHA checks).

        Args:
            campaign_id: Campaign identifier
            player_id: Player making the check
            data: Check data with ability_name and optional dc
            db: Database session
        """
        try:
            # Get character_id from request (optional)
            specified_char_id = None
            if data.get("character_id"):
                try:
                    specified_char_id = UUID(data["character_id"])
                except (ValueError, TypeError):
                    pass

            # Get active character
            character = self._get_active_character_for_player(
                campaign_id, player_id, db, specified_char_id
            )

            if not character:
                await self._send_error(campaign_id, player_id, "Character not found")
                return

            ability_name = data.get("ability_name", "").lower()
            dc = data.get("dc")
            reason = data.get("reason", "")

            # Map ability names
            ability_mapping = {
                "str": "strength",
                "strength": "strength",
                "dex": "dexterity",
                "dexterity": "dexterity",
                "con": "constitution",
                "constitution": "constitution",
                "int": "intelligence",
                "intelligence": "intelligence",
                "wis": "wisdom",
                "wisdom": "wisdom",
                "cha": "charisma",
                "charisma": "charisma",
            }

            if ability_name not in ability_mapping:
                await self._send_error(
                    campaign_id,
                    player_id,
                    f"Invalid ability: {ability_name}. Use STR, DEX, CON, INT, WIS, or CHA."
                )
                return

            full_ability = ability_mapping[ability_name]
            ability_display = full_ability.capitalize()

            # Get ability modifier
            ability_modifier = character.get_ability_modifier(full_ability)

            # Roll the check
            dice_roller = DiceRoller(db)
            notation = f"1d20{ability_modifier:+d}" if ability_modifier != 0 else "1d20"
            roll_result = dice_roller.roll(notation)

            roll_value = roll_result.rolls[0]
            total = roll_result.total

            if dc:
                success = total >= dc
                margin = total - dc
                outcome = "SUCCESS" if success else "FAILURE"
                margin_text = f" (by {abs(margin)})" if margin != 0 else ""
                result_text = f"{outcome}{margin_text}"
            else:
                success = None
                margin = None
                result_text = f"Total: {total}"

            description = (
                f"{character.name} rolls {ability_display} Check: "
                f"{roll_value} + {ability_modifier} = {total}"
                f"{f' vs DC {dc}' if dc else ''} - {result_text}"
            )

            if reason:
                description = f"{description} ({reason})"

            # Record event
            session_manager.record_event(
                campaign_id=campaign_id,
                event_type="ability_check",
                speaker="player",
                content=description,
                player_id=player_id,
                character_id=character.id,
                metadata={
                    "character_name": character.name,
                    "ability_name": ability_display,
                    "roll": roll_value,
                    "modifier": ability_modifier,
                    "total": total,
                    "dc": dc,
                    "success": success,
                    "reason": reason
                },
                db=db
            )

            # Broadcast result
            await connection_manager.broadcast_to_campaign(
                campaign_id,
                {
                    "type": "ability_check_result",
                    "data": {
                        "player_id": str(player_id),
                        "character_id": str(character.id),
                        "character_name": character.name,
                        "ability_name": ability_display,
                        "roll": roll_value,
                        "modifier": ability_modifier,
                        "total": total,
                        "dc": dc,
                        "success": success,
                        "margin": margin,
                        "reason": reason,
                        "description": description
                    },
                    "timestamp": datetime.utcnow().isoformat()
                }
            )

            logger.info(f"Ability check: {description}")

        except Exception as e:
            logger.error(f"Error handling ability check: {e}", exc_info=True)
            await self._send_error(campaign_id, player_id, "Failed to process ability check")

    async def _handle_request_roll(
        self,
        campaign_id: UUID,
        player_id: UUID,
        data: dict,
        db: Session
    ) -> None:
        """
        Handle DM request for players to make specific rolls.
        Broadcasts the roll request to all players.

        Args:
            campaign_id: Campaign identifier
            player_id: Player requesting the roll (typically DM/creator)
            data: Roll request data with roll_type, skill, ability, save_type, dc, reason
            db: Database session
        """
        try:
            # Verify requester is campaign creator
            campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
            if not campaign:
                await self._send_error(campaign_id, player_id, "Campaign not found")
                return

            player_uuid = UUID(str(player_id))
            if campaign.creator_id != player_uuid:
                await self._send_error(
                    campaign_id,
                    player_id,
                    "Only the DM can request rolls from players"
                )
                return

            # Parse roll request data
            roll_type = data.get("roll_type", "skill_check")  # skill_check, ability_check, saving_throw
            skill = data.get("skill")  # e.g., "Perception", "Stealth"
            ability = data.get("ability")  # e.g., "Wisdom", "Dexterity"
            save_type = data.get("save_type")  # e.g., "Will", "Fortitude", "Reflex"
            dc = data.get("dc")
            reason = data.get("reason", "The DM has requested a roll")

            # Validate roll type
            valid_roll_types = ["skill_check", "ability_check", "saving_throw"]
            if roll_type not in valid_roll_types:
                await self._send_error(
                    campaign_id,
                    player_id,
                    f"Invalid roll_type. Must be one of: {', '.join(valid_roll_types)}"
                )
                return

            # Build roll request message
            roll_request_data = {
                "roll_type": roll_type,
                "skill": skill,
                "ability": ability,
                "save_type": save_type,
                "dc": dc,
                "reason": reason,
                "requested_by": "dm"
            }

            # Broadcast roll request to all players
            await connection_manager.broadcast_to_campaign(
                campaign_id,
                {
                    "type": "roll_request",
                    "data": roll_request_data,
                    "timestamp": datetime.utcnow().isoformat()
                }
            )

            # Record event
            roll_description = f"DM requests {roll_type}"
            if skill:
                roll_description += f" ({skill})"
            elif ability:
                roll_description += f" ({ability})"
            elif save_type:
                roll_description += f" ({save_type})"
            if dc:
                roll_description += f" vs DC {dc}"
            if reason:
                roll_description += f": {reason}"

            session_manager.record_event(
                campaign_id=campaign_id,
                event_type="roll_request",
                speaker="dm",
                content=roll_description,
                metadata=roll_request_data,
                db=db
            )

            logger.info(f"DM roll request broadcast: {roll_description}")

        except Exception as e:
            logger.error(f"Error handling roll request: {e}", exc_info=True)
            await self._send_error(campaign_id, player_id, "Failed to process roll request")


# Global game handler instance
game_handler = GameHandler()
