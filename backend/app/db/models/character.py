"""
Character model - represents a player's character with Pathfinder stats.
Max 2 characters per player enforced at application level.
"""
from sqlalchemy import Column, String, Integer, Text, DateTime, JSON, ForeignKey, CheckConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship, validates
from datetime import datetime
import uuid

from app.db.database import Base


class Character(Base):
    __tablename__ = "characters"

    # Primary Key
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # Foreign Keys
    player_id = Column(UUID(as_uuid=True), ForeignKey("players.id"), nullable=False)

    # Basic Information
    name = Column(String(100), nullable=False)
    race = Column(String(50), nullable=True)
    class_ = Column("class", String(50), nullable=True)  # 'class' is a Python keyword, use 'class_'
    level = Column(Integer, default=1, nullable=False)
    experience = Column(Integer, default=0, nullable=False)

    # Ability Scores
    strength = Column(Integer, nullable=True)
    dexterity = Column(Integer, nullable=True)
    constitution = Column(Integer, nullable=True)
    intelligence = Column(Integer, nullable=True)
    wisdom = Column(Integer, nullable=True)
    charisma = Column(Integer, nullable=True)

    # Combat Stats
    hp_current = Column(Integer, nullable=True)
    hp_max = Column(Integer, nullable=True)
    ac_total = Column(Integer, nullable=True)
    fortitude_save = Column(Integer, nullable=True)
    reflex_save = Column(Integer, nullable=True)
    will_save = Column(Integer, nullable=True)
    base_attack_bonus = Column(Integer, nullable=True)

    # JSON Data - Complex character data stored as JSON
    skills = Column(JSON, nullable=True)  # {"Acrobatics": 5, "Climb": 3, ...}
    feats = Column(JSON, nullable=True)  # [{"name": "Power Attack", "description": "..."}, ...]
    equipment = Column(JSON, nullable=True)  # [{"name": "Longsword", "equipped": true, ...}, ...]
    spells_prepared = Column(JSON, nullable=True)  # {"1": ["Magic Missile", "Shield"], ...}
    conditions = Column(JSON, nullable=True)  # [{"name": "Poisoned", "duration": 3}, ...]

    # Character Details
    background = Column(Text, nullable=True)
    appearance = Column(Text, nullable=True)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    player = relationship("Player", back_populates="characters")
    campaign_participations = relationship("CampaignParticipant", back_populates="character")
    dice_rolls = relationship("DiceRoll", back_populates="character")

    # Constraints
    __table_args__ = (
        CheckConstraint("level >= 1 AND level <= 20", name="check_level_range"),
        CheckConstraint("experience >= 0", name="check_experience_positive"),
    )

    @validates("strength", "dexterity", "constitution", "intelligence", "wisdom", "charisma")
    def validate_ability_score(self, key, value):
        """Validate ability scores are in valid range (typically 1-30 for Pathfinder)."""
        if value is not None and (value < 1 or value > 50):
            raise ValueError(f"{key} must be between 1 and 50")
        return value

    @validates("hp_current")
    def validate_hp_current(self, key, value):
        """Ensure current HP doesn't exceed max HP."""
        if value is not None and self.hp_max is not None and value > self.hp_max:
            return self.hp_max
        return value

    def get_ability_modifier(self, ability_name: str) -> int:
        """Calculate ability modifier from ability score."""
        ability_score = getattr(self, ability_name, None)
        if ability_score is None:
            return 0
        return (ability_score - 10) // 2

    def is_alive(self) -> bool:
        """Check if character is alive (HP > 0)."""
        return self.hp_current is not None and self.hp_current > 0

    def __repr__(self):
        return f"<Character(id={self.id}, name='{self.name}', level={self.level}, player_id={self.player_id})>"
