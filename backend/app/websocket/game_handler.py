"""
Game Message Handler

Handles incoming WebSocket messages and manages game state.
Processes player actions, dice rolls, and turn management.
Integrates with AI DM Engine for narration generation.
"""
import logging
from datetime import datetime
from typing import Dict, Optional, Any
from uuid import UUID

from sqlalchemy.orm import Session

from app.websocket.connection_manager import connection_manager
from app.db.models import Campaign, CampaignParticipant, Character, Player
from app.schemas.game import DiceRollRequest, DiceRollResponse
from app.services.ai.dm_engine import DungeonMasterEngine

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

    def __init__(self):
        # Structure: {campaign_id: game_state_dict}
        self.game_states: Dict[UUID, dict] = {}
        # Structure: {campaign_id: DungeonMasterEngine}
        self.dm_engines: Dict[UUID, DungeonMasterEngine] = {}

    def _get_game_state(self, campaign_id: UUID) -> dict:
        """
        Get or initialize game state for a campaign.

        Args:
            campaign_id: Campaign identifier

        Returns:
            Game state dictionary
        """
        if campaign_id not in self.game_states:
            self.game_states[campaign_id] = {
                "current_turn_player": None,
                "turn_number": 0,
                "in_combat": False,
                "ready_players": set(),
                "initiative_order": [],
                "last_action": None,
            }

        return self.game_states[campaign_id]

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
        Generate AI DM narration for a player action.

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

            characters = []
            for p in participants:
                if p.character_id:
                    char = db.query(Character).filter(Character.id == p.character_id).first()
                    if char:
                        characters.append(char)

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

        # Get player and character info
        participant = db.query(CampaignParticipant).filter(
            CampaignParticipant.campaign_id == campaign_id,
            CampaignParticipant.player_id == player_id
        ).first()

        if not participant or not participant.character_id:
            await self._send_error(campaign_id, player_id, "Character not found")
            return

        character = db.query(Character).filter(
            Character.id == participant.character_id
        ).first()

        if not character:
            await self._send_error(campaign_id, player_id, "Character not found")
            return

        # Update game state
        game_state = self._get_game_state(campaign_id)
        game_state["last_action"] = {
            "player_id": str(player_id),
            "character_name": character.name,
            "action": action_text,
            "timestamp": datetime.utcnow().isoformat()
        }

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

        # Generate AI DM narration response
        narration = await self._generate_dm_response(
            campaign_id,
            action_text,
            character.name,
            db
        )

        if narration:
            # Broadcast DM narration to all players
            await connection_manager.broadcast_to_campaign(
                campaign_id,
                {
                    "type": "dm_narration",
                    "data": {
                        "narration": narration,
                        "in_response_to": {
                            "player_id": str(player_id),
                            "character_name": character.name,
                            "action": action_text,
                        },
                    },
                    "timestamp": datetime.utcnow().isoformat()
                }
            )
            logger.info(f"DM narration broadcast for campaign {campaign_id}")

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

            # Get character info
            participant = db.query(CampaignParticipant).filter(
                CampaignParticipant.campaign_id == campaign_id,
                CampaignParticipant.player_id == player_id
            ).first()

            character_name = "Unknown"
            if participant and participant.character_id:
                character = db.query(Character).filter(
                    Character.id == participant.character_id
                ).first()
                if character:
                    character_name = character.name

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

        # Get player/character info
        participant = db.query(CampaignParticipant).filter(
            CampaignParticipant.campaign_id == campaign_id,
            CampaignParticipant.player_id == player_id
        ).first()

        sender_name = "Unknown"
        if participant and participant.character_id:
            character = db.query(Character).filter(
                Character.id == participant.character_id
            ).first()
            if character:
                sender_name = character.name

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
        # Get player and character info
        participant = db.query(CampaignParticipant).filter(
            CampaignParticipant.campaign_id == campaign_id,
            CampaignParticipant.player_id == player_id
        ).first()

        character_name = "Unknown"
        if participant and participant.character_id:
            character = db.query(Character).filter(
                Character.id == participant.character_id
            ).first()
            if character:
                character_name = character.name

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

        await connection_manager.send_to_player(
            campaign_id,
            player_id,
            {
                "type": "game_state",
                "data": {
                    "current_turn_player": game_state.get("current_turn_player"),
                    "turn_number": game_state.get("turn_number", 0),
                    "in_combat": game_state.get("in_combat", False),
                    "active_player_count": len(active_players),
                },
                "timestamp": datetime.utcnow().isoformat()
            }
        )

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
        # Get character name before they disconnect
        participant = db.query(CampaignParticipant).filter(
            CampaignParticipant.campaign_id == campaign_id,
            CampaignParticipant.player_id == player_id
        ).first()

        character_name = "Unknown"
        if participant and participant.character_id:
            character = db.query(Character).filter(
                Character.id == participant.character_id
            ).first()
            if character:
                character_name = character.name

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

        logger.info(f"Player {player_id} ({character_name}) left campaign {campaign_id}")


# Global game handler instance
game_handler = GameHandler()
