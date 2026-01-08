"""
Session Persistence Service

Handles automatic saving of game sessions during gameplay.
Tracks game state and periodically saves to database.
"""
import logging
import time
from datetime import datetime, timedelta
from typing import Dict, Optional
from uuid import UUID

from sqlalchemy.orm import Session as DBSession

from app.db.models import (
    Session as GameSession,
    SessionEvent,
    Campaign,
    CampaignParticipant,
    Character,
)

logger = logging.getLogger(__name__)
from app.core.config import settings


class SessionPersistenceManager:
    """
    Manages session persistence and auto-save functionality.

    Features:
    - Auto-save game state at regular intervals
    - Track session events for audit trail
    - Build game state snapshots from current game state
    """

    def __init__(self, auto_save_interval: int = 300):
        """
        Initialize session persistence manager.

        Args:
            auto_save_interval: Seconds between auto-saves (default 5 minutes)
        """
        self.auto_save_interval = auto_save_interval
        # Structure: {campaign_id: last_save_time}
        self.last_save_times: Dict[UUID, datetime] = {}
        # Structure: {campaign_id: session_id}
        self.active_sessions: Dict[UUID, UUID] = {}

    def should_auto_save(self, campaign_id: UUID) -> bool:
        """
        Check if auto-save should be triggered for a campaign.

        Args:
            campaign_id: Campaign identifier

        Returns:
            True if auto-save should occur
        """
        last_save = self.last_save_times.get(campaign_id)
        if not last_save:
            return True

        elapsed = (datetime.utcnow() - last_save).total_seconds()
        return elapsed >= self.auto_save_interval

    def get_or_create_session(
        self,
        campaign_id: UUID,
        db: DBSession
    ) -> GameSession:
        """
        Get active session or create new one.

        Args:
            campaign_id: Campaign identifier
            db: Database session

        Returns:
            Active GameSession instance
        """
        # Check if we have a cached session ID
        cached_session_id = self.active_sessions.get(campaign_id)
        if cached_session_id:
            session = db.query(GameSession).filter(
                GameSession.id == cached_session_id
            ).first()
            if session and session.is_active():
                return session

        # Find active session in database
        active_session = db.query(GameSession).filter(
            GameSession.campaign_id == campaign_id,
            GameSession.ended_at.is_(None)
        ).first()

        if active_session:
            self.active_sessions[campaign_id] = active_session.id
            return active_session

        # Create new session
        last_session = db.query(GameSession).filter(
            GameSession.campaign_id == campaign_id
        ).order_by(GameSession.session_number.desc()).first()

        session_number = 1 if not last_session else last_session.session_number + 1

        new_session = GameSession(
            campaign_id=campaign_id,
            session_number=session_number,
            started_at=datetime.utcnow()
        )
        db.add(new_session)
        db.flush()  # Get the ID

        self.active_sessions[campaign_id] = new_session.id

        logger.info(f"Created new session {new_session.id} for campaign {campaign_id}")

        return new_session

    def build_game_state_snapshot(
        self,
        campaign_id: UUID,
        game_state: dict,
        db: DBSession
    ) -> dict:
        """
        Build a comprehensive game state snapshot.

        Args:
            campaign_id: Campaign identifier
            game_state: Current game state from GameHandler
            db: Database session

        Returns:
            Game state snapshot dictionary
        """
        # Get all characters in the campaign
        participants = db.query(CampaignParticipant).filter(
            CampaignParticipant.campaign_id == campaign_id
        ).all()

        party_members = []
        character_ids = []
        for participant in participants:
            if not participant.character_ids:
                continue
            character_ids.extend(participant.get_character_uuids())

        if character_ids:
            characters = db.query(Character).filter(
                Character.id.in_(character_ids)
            ).all()

            for character in characters:
                party_members.append({
                    'character_id': str(character.id),
                    'character_name': character.name,
                    'hp_current': character.hp_current or character.hp_max or 0,
                    'hp_max': character.hp_max or 0,
                    'conditions': [],  # Could be enhanced to track conditions
                    'temporary_effects': []
                })

        # Get campaign state
        campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
        campaign_state = campaign.game_state or {} if campaign else {}

        # Build combat state - use detailed tracker if available, otherwise basic state
        combat_tracker = game_state.get('combat_tracker')
        if combat_tracker:
            combat_state = {
                'in_combat': combat_tracker.get('in_combat', False),
                'round_number': combat_tracker.get('round_number', 0),
                'initiative_order': combat_tracker.get('initiative_order', []),
                'current_turn_index': combat_tracker.get('current_turn_index', 0),
                'surprise_round': combat_tracker.get('surprise_round', False),
                'combatants_acted_this_round': combat_tracker.get('combatants_acted_this_round', []),
            }
        else:
            combat_state = {
                'in_combat': game_state.get('in_combat', False),
                'round_number': 0,
                'initiative_order': game_state.get('initiative_order', []),
                'current_turn_index': 0
            }

        # Build complete snapshot
        snapshot = {
            'party_members': party_members,
            'combat': combat_state,
            'current_location': campaign_state.get('current_location', 'Unknown location'),
            'active_quest': campaign_state.get('active_quest'),
            'quest_flags': campaign_state.get('quest_flags', {}),
            'current_turn_player_id': game_state.get('current_turn_player'),
            'turn_number': game_state.get('turn_number', 0),
            'recent_narration': [],  # Could be populated from recent events
            'custom_data': {
                'last_action': game_state.get('last_action'),
                'ready_players': list(game_state.get('ready_players', set()))
            }
        }

        return snapshot

    async def auto_save(
        self,
        campaign_id: UUID,
        game_state: dict,
        db: DBSession
    ) -> Optional[UUID]:
        """
        Perform auto-save if interval has elapsed.

        Args:
            campaign_id: Campaign identifier
            game_state: Current game state
            db: Database session

        Returns:
            Session ID if saved, None otherwise
        """
        if not self.should_auto_save(campaign_id):
            return None

        try:
            # Get or create session
            session = self.get_or_create_session(campaign_id, db)

            # Build game state snapshot
            snapshot = self.build_game_state_snapshot(campaign_id, game_state, db)

            # Save to session
            session.save_state(snapshot, description="Auto-save")

            # Update campaign's current session
            campaign = db.query(Campaign).filter(Campaign.id == campaign_id).first()
            if campaign:
                campaign.current_session_id = session.id

            db.commit()

            # Update last save time
            self.last_save_times[campaign_id] = datetime.utcnow()

            logger.info(f"Auto-saved session {session.id} for campaign {campaign_id}")

            return session.id

        except Exception as e:
            logger.error(f"Error during auto-save: {e}", exc_info=True)
            db.rollback()
            return None

    def record_event(
        self,
        campaign_id: UUID,
        event_type: str,
        speaker: str,
        content: str,
        player_id: Optional[UUID] = None,
        character_id: Optional[UUID] = None,
        metadata: Optional[dict] = None,
        db: DBSession = None
    ) -> Optional[SessionEvent]:
        """
        Record an event to the current session.

        Args:
            campaign_id: Campaign identifier
            event_type: Type of event (narration, player_action, dice_roll, system)
            speaker: Speaker (dm, player, system)
            content: Event content text
            player_id: Optional player ID
            character_id: Optional character ID
            metadata: Optional metadata dictionary
            db: Database session

        Returns:
            Created SessionEvent or None if failed
        """
        start_time = time.perf_counter()

        # Map detailed event types to base storage types
        # This allows business logic to use specific types while storage uses categories
        event_type_mapping = {
            # Narration types
            'narration': 'narration',
            'dm_narration': 'narration',
            # Player action types
            'player_action': 'player_action',
            'spell_cast': 'player_action',
            'rest': 'player_action',
            'loot': 'player_action',
            'item_transfer': 'player_action',
            'item_used': 'player_action',
            # Dice roll types
            'dice_roll': 'dice_roll',
            'attack_roll': 'dice_roll',
            'saving_throw': 'dice_roll',
            'skill_check': 'dice_roll',
            'ability_check': 'dice_roll',
            'roll_request': 'dice_roll',
            # System types
            'system': 'system',
        }

        # Get base type, store original in metadata
        original_event_type = event_type
        base_event_type = event_type_mapping.get(event_type, 'system')

        # Include original event type in metadata for detailed logging
        if metadata is None:
            metadata = {}
        if original_event_type != base_event_type:
            metadata['original_event_type'] = original_event_type

        try:
            # Get or create session
            session = self.get_or_create_session(campaign_id, db)

            # Create event
            event = SessionEvent(
                session_id=session.id,
                player_id=player_id,
                character_id=character_id,
                timestamp=datetime.utcnow(),
                event_type=base_event_type,
                speaker=speaker,
                content=content,
                event_metadata=metadata
            )

            db.add(event)
            db.commit()

            logger.debug(f"Recorded {event_type} event for session {session.id}")

            if settings.PERF_LOGGING:
                elapsed_ms = (time.perf_counter() - start_time) * 1000
                logger.info(
                    "Session event recorded in %.1fms type=%s",
                    elapsed_ms,
                    event_type
                )
            return event

        except Exception as e:
            logger.error(f"Error recording event: {e}", exc_info=True)
            db.rollback()
            if settings.PERF_LOGGING:
                elapsed_ms = (time.perf_counter() - start_time) * 1000
                logger.info(
                    "Session event failed in %.1fms type=%s",
                    elapsed_ms,
                    event_type
                )
            return None

    def end_session(self, campaign_id: UUID, db: DBSession, generate_recap: bool = True) -> bool:
        """
        End the active session for a campaign.

        Args:
            campaign_id: Campaign identifier
            db: Database session
            generate_recap: Whether to auto-generate session recap

        Returns:
            True if session was ended, False otherwise
        """
        try:
            cached_session_id = self.active_sessions.get(campaign_id)
            if cached_session_id:
                session = db.query(GameSession).filter(
                    GameSession.id == cached_session_id
                ).first()

                if session and session.is_active():
                    session.end_session()
                    db.commit()

                    # Generate session recap asynchronously if requested
                    if generate_recap:
                        try:
                            from app.services.game.session_recap import SessionRecapService
                            import asyncio

                            recap_service = SessionRecapService(db)

                            # Try to generate recap (async)
                            # We use asyncio.create_task to not block session end
                            async def generate_recap_async():
                                try:
                                    result = await recap_service.generate_recap(str(session.id))
                                    if result['success']:
                                        logger.info(f"Generated recap for session {session.id}")
                                    else:
                                        logger.warning(f"Failed to generate recap: {result.get('error')}")
                                except Exception as e:
                                    logger.error(f"Error generating recap: {e}")

                            # Schedule recap generation
                            try:
                                loop = asyncio.get_event_loop()
                                if loop.is_running():
                                    asyncio.create_task(generate_recap_async())
                                else:
                                    loop.run_until_complete(generate_recap_async())
                            except Exception:
                                # If we can't get event loop, skip recap generation
                                logger.warning(f"Could not schedule recap generation for session {session.id}")

                        except Exception as e:
                            logger.error(f"Error setting up recap generation: {e}")
                            # Don't fail session end if recap fails

                    # Clear cache
                    del self.active_sessions[campaign_id]
                    if campaign_id in self.last_save_times:
                        del self.last_save_times[campaign_id]

                    logger.info(f"Ended session {session.id} for campaign {campaign_id}")
                    return True

            return False

        except Exception as e:
            logger.error(f"Error ending session: {e}", exc_info=True)
            db.rollback()
            return False


    def get_recent_events(
        self,
        campaign_id: UUID,
        db: DBSession,
        limit: int = 50
    ) -> list:
        """
        Get recent session events for a campaign.

        Args:
            campaign_id: Campaign identifier
            db: Database session
            limit: Maximum number of events to return

        Returns:
            List of event dictionaries
        """
        try:
            # Get active session
            session = self.get_or_create_session(campaign_id, db)

            # Query recent events
            events = db.query(SessionEvent).filter(
                SessionEvent.session_id == session.id
            ).order_by(
                SessionEvent.timestamp.desc()
            ).limit(limit).all()

            # Convert to dictionaries (reverse to get chronological order)
            result = []
            for event in reversed(events):
                result.append({
                    'id': str(event.id),
                    'event_type': event.event_type,
                    'speaker': event.speaker,
                    'content': event.content,
                    'timestamp': event.timestamp.isoformat() if event.timestamp else None,
                    'player_id': str(event.player_id) if event.player_id else None,
                    'character_id': str(event.character_id) if event.character_id else None,
                    'metadata': event.event_metadata or {}
                })

            return result

        except Exception as e:
            logger.error(f"Error getting recent events: {e}", exc_info=True)
            return []

    def get_session_state(
        self,
        campaign_id: UUID,
        db: DBSession
    ) -> Optional[dict]:
        """
        Get the saved game state for the active session.

        Args:
            campaign_id: Campaign identifier
            db: Database session

        Returns:
            Game state dictionary or None
        """
        try:
            session = self.get_or_create_session(campaign_id, db)
            return session.game_state
        except Exception as e:
            logger.error(f"Error getting session state: {e}", exc_info=True)
            return None


# Global instance
session_manager = SessionPersistenceManager(auto_save_interval=300)  # 5 minutes
