"""
Session and SessionEvent models.
Session represents a play session within a campaign.
SessionEvent tracks all events (narration, actions, rolls) during a session.
"""
from sqlalchemy import Column, String, Integer, Text, DateTime, JSON, ForeignKey, Boolean, CheckConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship, validates
from datetime import datetime
import uuid

from app.db.database import Base


class Session(Base):
    __tablename__ = "sessions"

    # Primary Key
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # Foreign Keys
    campaign_id = Column(UUID(as_uuid=True), ForeignKey("campaigns.id"), nullable=False)

    # Session Information
    session_number = Column(Integer, nullable=False)
    started_at = Column(DateTime, default=datetime.utcnow)
    ended_at = Column(DateTime, nullable=True)
    duration_minutes = Column(Integer, nullable=True)

    # Session Statistics
    statistics = Column(JSON, nullable=True)  # {"turns": 45, "rolls": 67, "tokens_used": 12500, ...}

    # AI-Generated Session Recap
    recap = Column(Text, nullable=True)  # AI-generated narrative summary of session
    recap_generated_at = Column(DateTime, nullable=True)  # When recap was generated

    # Session State (for persistence/save-load)
    game_state = Column(JSON, nullable=True)  # Complete game state snapshot
    last_save_time = Column(DateTime, nullable=True)  # When state was last saved
    save_description = Column(Text, nullable=True)  # Optional description of save point

    # Relationships
    campaign = relationship("Campaign", back_populates="sessions")
    events = relationship("SessionEvent", back_populates="session", cascade="all, delete-orphan")
    dice_rolls = relationship("DiceRoll", back_populates="session", cascade="all, delete-orphan")

    # Constraints
    __table_args__ = (
        CheckConstraint("session_number >= 1", name="check_session_number_positive"),
        CheckConstraint("duration_minutes IS NULL OR duration_minutes >= 0", name="check_duration_positive"),
    )

    def end_session(self):
        """Mark session as ended and calculate duration."""
        if self.ended_at is None:
            self.ended_at = datetime.utcnow()
            if self.started_at:
                delta = self.ended_at - self.started_at
                self.duration_minutes = int(delta.total_seconds() / 60)

    def is_active(self) -> bool:
        """Check if session is currently active."""
        return self.ended_at is None

    def save_state(self, game_state: dict, description: str = None):
        """Save current game state to session."""
        self.game_state = game_state
        self.last_save_time = datetime.utcnow()
        if description:
            self.save_description = description

    def __repr__(self):
        return f"<Session(id={self.id}, campaign_id={self.campaign_id}, session_number={self.session_number})>"


class SessionEvent(Base):
    __tablename__ = "session_events"

    # Primary Key
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # Foreign Keys
    session_id = Column(
        UUID(as_uuid=True),
        ForeignKey("sessions.id"),
        nullable=False,
        index=True
    )
    player_id = Column(UUID(as_uuid=True), ForeignKey("players.id"), nullable=True)
    character_id = Column(UUID(as_uuid=True), ForeignKey("characters.id"), nullable=True)

    # Event Information
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    event_type = Column(String(50), nullable=False)  # narration, player_action, dice_roll, system
    speaker = Column(String(20), nullable=False)  # dm, player, system

    # Event Content
    content = Column(Text, nullable=False)
    audio_url = Column(Text, nullable=True)
    event_metadata = Column("metadata", JSON, nullable=True)  # {"action_type": "attack", "target": "goblin", ...}

    # Relationships
    session = relationship("Session", back_populates="events")

    # Constraints
    __table_args__ = (
        CheckConstraint(
            "event_type IN ('narration', 'player_action', 'dice_roll', 'system')",
            name="check_event_type"
        ),
        CheckConstraint(
            "speaker IN ('dm', 'player', 'system')",
            name="check_speaker"
        ),
    )

    @validates("event_type")
    def validate_event_type(self, key, value):
        """Validate event type is one of the allowed values."""
        allowed_types = ["narration", "player_action", "dice_roll", "system"]
        if value not in allowed_types:
            raise ValueError(f"Event type must be one of {allowed_types}")
        return value

    @validates("speaker")
    def validate_speaker(self, key, value):
        """Validate speaker is one of the allowed values."""
        allowed_speakers = ["dm", "player", "system"]
        if value not in allowed_speakers:
            raise ValueError(f"Speaker must be one of {allowed_speakers}")
        return value

    def __repr__(self):
        return f"<SessionEvent(id={self.id}, type='{self.event_type}', speaker='{self.speaker}')>"
