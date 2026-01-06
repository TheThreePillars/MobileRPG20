"""
Player model - represents a user/player in the system.
"""
from sqlalchemy import Column, String, DateTime, JSON
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from datetime import datetime
import uuid

from app.db.database import Base


class Player(Base):
    __tablename__ = "players"

    # Primary Key
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # Basic Information
    name = Column(String(100), nullable=False)

    # JSON Fields
    voice_preferences = Column(JSON, nullable=True)
    settings = Column(JSON, nullable=True)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    last_active = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    characters = relationship("Character", back_populates="player", cascade="all, delete-orphan")
    campaigns_created = relationship("Campaign", back_populates="creator", foreign_keys="Campaign.creator_id")
    campaign_participations = relationship("CampaignParticipant", back_populates="player", cascade="all, delete-orphan")
    dice_rolls = relationship("DiceRoll", back_populates="player")

    def __repr__(self):
        return f"<Player(id={self.id}, name='{self.name}')>"
