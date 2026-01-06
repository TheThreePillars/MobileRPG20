"""
DiceRoll model - tracks all dice rolls in the game.
Supports various roll types with modifiers and success tracking.
"""
from sqlalchemy import Column, String, Integer, DateTime, ForeignKey, Boolean, CheckConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship, validates
from datetime import datetime
import uuid

from app.db.database import Base


class DiceRoll(Base):
    __tablename__ = "dice_rolls"

    # Primary Key
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # Foreign Keys
    session_id = Column(UUID(as_uuid=True), ForeignKey("sessions.id"), nullable=True)
    player_id = Column(UUID(as_uuid=True), ForeignKey("players.id"), nullable=True)
    character_id = Column(UUID(as_uuid=True), ForeignKey("characters.id"), nullable=True)

    # Roll Information
    roll_type = Column(String(50), nullable=False)  # attack, save, skill, damage, initiative, etc.
    dice = Column(String(20), nullable=False)  # e.g., "1d20", "2d6", "1d8+3"
    modifier = Column(Integer, default=0, nullable=False)

    # Results
    raw_result = Column(Integer, nullable=False)  # The actual dice roll before modifiers
    total_result = Column(Integer, nullable=False)  # raw_result + modifier

    # Success Tracking
    target_dc = Column(Integer, nullable=True)  # Difficulty Class or target number
    success = Column(Boolean, nullable=True)  # True if total_result >= target_dc

    # Visibility Control
    visibility = Column(String(20), default="public", nullable=False)  # public, dm_only, private

    # Timestamp
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)

    # Relationships
    session = relationship("Session", back_populates="dice_rolls")
    player = relationship("Player", back_populates="dice_rolls")
    character = relationship("Character", back_populates="dice_rolls")

    # Constraints
    __table_args__ = (
        CheckConstraint(
            "visibility IN ('public', 'dm_only', 'private')",
            name="check_visibility"
        ),
        CheckConstraint("raw_result >= 1", name="check_raw_result_positive"),
    )

    @validates("visibility")
    def validate_visibility(self, key, value):
        """Validate visibility is one of the allowed values."""
        allowed_visibility = ["public", "dm_only", "private"]
        if value not in allowed_visibility:
            raise ValueError(f"Visibility must be one of {allowed_visibility}")
        return value

    @validates("dice")
    def validate_dice(self, key, value):
        """Basic validation of dice notation format."""
        if not value:
            raise ValueError("Dice notation cannot be empty")
        # Basic format check: should contain 'd' like "1d20" or "2d6"
        if 'd' not in value.lower():
            raise ValueError("Invalid dice notation format")
        return value

    def calculate_success(self):
        """Calculate success based on total_result and target_dc."""
        if self.target_dc is not None:
            self.success = self.total_result >= self.target_dc
        return self.success

    def is_critical_success(self) -> bool:
        """Check if this is a critical success (natural 20 on d20)."""
        return self.dice.lower() in ["1d20", "d20"] and self.raw_result == 20

    def is_critical_failure(self) -> bool:
        """Check if this is a critical failure (natural 1 on d20)."""
        return self.dice.lower() in ["1d20", "d20"] and self.raw_result == 1

    def __repr__(self):
        return f"<DiceRoll(id={self.id}, type='{self.roll_type}', dice='{self.dice}', result={self.total_result})>"
