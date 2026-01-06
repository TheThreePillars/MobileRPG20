"""
Campaign and CampaignParticipant models.
Campaign manages the game session with a unique 4-letter code.
"""
from sqlalchemy import Column, String, Text, DateTime, JSON, ForeignKey, Boolean, CheckConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship, validates
from datetime import datetime
import uuid
import random
import string

from app.db.database import Base


class Campaign(Base):
    __tablename__ = "campaigns"

    # Primary Key
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # Unique Campaign Code (4 uppercase letters)
    code = Column(String(4), unique=True, nullable=False, index=True)

    # Basic Information
    name = Column(String(100), nullable=False)
    description = Column(Text, nullable=True)

    # Foreign Keys
    creator_id = Column(UUID(as_uuid=True), ForeignKey("players.id"), nullable=False)
    current_session_id = Column(UUID(as_uuid=True), nullable=True)

    # Campaign Settings and State
    settings = Column(JSON, nullable=True)  # {"difficulty": "normal", "house_rules": [...], ...}
    status = Column(String(20), default="active", nullable=False)  # active, paused, completed
    game_state = Column(JSON, nullable=True)  # {"current_location": "...", "quest_flags": {...}, ...}

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    last_active = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    creator = relationship("Player", back_populates="campaigns_created", foreign_keys=[creator_id])
    participants = relationship("CampaignParticipant", back_populates="campaign", cascade="all, delete-orphan")
    sessions = relationship("Session", back_populates="campaign", cascade="all, delete-orphan")

    # Constraints
    __table_args__ = (
        CheckConstraint("status IN ('setup', 'active', 'paused', 'completed')", name="check_campaign_status"),
    )

    @staticmethod
    def generate_unique_code() -> str:
        """Generate a random 4-letter uppercase code."""
        return ''.join(random.choices(string.ascii_uppercase, k=4))

    @validates("code")
    def validate_code(self, key, value):
        """Validate campaign code is 4 uppercase letters."""
        if value is None:
            return self.generate_unique_code()
        value = value.upper()
        if len(value) != 4 or not value.isalpha():
            raise ValueError("Campaign code must be exactly 4 letters")
        return value

    @validates("status")
    def validate_status(self, key, value):
        """Validate status is one of the allowed values."""
        allowed_statuses = ["setup", "active", "paused", "completed"]
        if value not in allowed_statuses:
            raise ValueError(f"Status must be one of {allowed_statuses}")
        return value

    def __repr__(self):
        return f"<Campaign(id={self.id}, code='{self.code}', name='{self.name}', status='{self.status}')>"


class CampaignParticipant(Base):
    __tablename__ = "campaign_participants"

    # Primary Key
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # Foreign Keys
    campaign_id = Column(UUID(as_uuid=True), ForeignKey("campaigns.id"), nullable=False)
    player_id = Column(UUID(as_uuid=True), ForeignKey("players.id"), nullable=False)
    character_id = Column(UUID(as_uuid=True), ForeignKey("characters.id"), nullable=True)

    # Participant Status
    is_creator = Column(Boolean, default=False, nullable=False)
    joined_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    campaign = relationship("Campaign", back_populates="participants")
    player = relationship("Player", back_populates="campaign_participations")
    character = relationship("Character", back_populates="campaign_participations")

    def __repr__(self):
        return f"<CampaignParticipant(campaign_id={self.campaign_id}, player_id={self.player_id}, character_id={self.character_id})>"
