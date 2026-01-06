"""
TokenUsage model - tracks daily API token usage for budget management.
Prevents exceeding daily limits for both mini and premium models.
"""
from sqlalchemy import Column, Integer, Date, JSON, CheckConstraint, Index
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import validates
from datetime import date
import uuid

from app.db.database import Base


class TokenUsage(Base):
    __tablename__ = "token_usage"

    # Primary Key
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # Date for tracking (unique per day)
    date = Column(Date, unique=True, nullable=False, index=True)

    # Token Usage Counters
    mini_tokens_used = Column(Integer, default=0, nullable=False)
    premium_tokens_used = Column(Integer, default=0, nullable=False)

    # Token Limits (configurable)
    mini_limit = Column(Integer, default=2_500_000, nullable=False)
    premium_limit = Column(Integer, default=250_000, nullable=False)

    # Request Tracking
    total_requests = Column(Integer, default=0, nullable=False)
    requests = Column(JSON, nullable=True)  # [{"timestamp": "...", "model": "gpt-4o-mini", "tokens": 1500}, ...]

    # Constraints
    __table_args__ = (
        CheckConstraint("mini_tokens_used >= 0", name="check_mini_tokens_positive"),
        CheckConstraint("premium_tokens_used >= 0", name="check_premium_tokens_positive"),
        CheckConstraint("mini_limit > 0", name="check_mini_limit_positive"),
        CheckConstraint("premium_limit > 0", name="check_premium_limit_positive"),
        CheckConstraint("total_requests >= 0", name="check_total_requests_positive"),
        Index("idx_token_usage_date", "date"),
    )

    @validates("mini_tokens_used", "premium_tokens_used")
    def validate_tokens_positive(self, key, value):
        """Ensure token usage is non-negative."""
        if value < 0:
            raise ValueError(f"{key} must be non-negative")
        return value

    def has_mini_capacity(self, tokens_needed: int = 0) -> bool:
        """Check if there's capacity for mini model tokens."""
        limit = self.mini_limit or 2_500_000
        used = self.mini_tokens_used or 0
        return (used + tokens_needed) <= limit

    def has_premium_capacity(self, tokens_needed: int = 0) -> bool:
        """Check if there's capacity for premium model tokens."""
        limit = self.premium_limit or 250_000
        used = self.premium_tokens_used or 0
        return (used + tokens_needed) <= limit

    def add_mini_usage(self, tokens: int) -> bool:
        """
        Add mini model token usage.
        Returns True if successful, False if would exceed limit.
        """
        if not self.has_mini_capacity(tokens):
            return False
        self.mini_tokens_used = (self.mini_tokens_used or 0) + tokens
        self.total_requests = (self.total_requests or 0) + 1
        return True

    def add_premium_usage(self, tokens: int) -> bool:
        """
        Add premium model token usage.
        Returns True if successful, False if would exceed limit.
        """
        if not self.has_premium_capacity(tokens):
            return False
        self.premium_tokens_used = (self.premium_tokens_used or 0) + tokens
        self.total_requests = (self.total_requests or 0) + 1
        return True

    def get_mini_remaining(self) -> int:
        """Get remaining mini tokens available."""
        limit = self.mini_limit or 2_500_000
        used = self.mini_tokens_used or 0
        return max(0, limit - used)

    def get_premium_remaining(self) -> int:
        """Get remaining premium tokens available."""
        limit = self.premium_limit or 250_000
        used = self.premium_tokens_used or 0
        return max(0, limit - used)

    def get_mini_usage_percentage(self) -> float:
        """Get percentage of mini tokens used."""
        limit = self.mini_limit or 2_500_000
        used = self.mini_tokens_used or 0
        if limit == 0:
            return 100.0
        return (used / limit) * 100

    def get_premium_usage_percentage(self) -> float:
        """Get percentage of premium tokens used."""
        limit = self.premium_limit or 250_000
        used = self.premium_tokens_used or 0
        if limit == 0:
            return 100.0
        return (used / limit) * 100

    def is_near_limit(self, threshold: float = 0.9) -> bool:
        """
        Check if either model is near its limit.
        Default threshold is 90%.
        """
        return (
            self.get_mini_usage_percentage() >= (threshold * 100) or
            self.get_premium_usage_percentage() >= (threshold * 100)
        )

    @classmethod
    def get_or_create_today(cls, session) -> "TokenUsage":
        """Get or create TokenUsage record for today."""
        today = date.today()
        usage = session.query(cls).filter_by(date=today).first()
        if not usage:
            usage = cls(date=today)
            session.add(usage)
            session.commit()
        return usage

    def __repr__(self):
        return (
            f"<TokenUsage(date={self.date}, "
            f"mini={self.mini_tokens_used}/{self.mini_limit}, "
            f"premium={self.premium_tokens_used}/{self.premium_limit})>"
        )
