"""
Token Budget Manager for OpenAI API Usage Tracking

Manages daily token budgets for different OpenAI models:
- Mini models (gpt-4o-mini): 2,500,000 tokens/day
- Premium models (gpt-4o): 250,000 tokens/day

Resets at 00:00 UTC daily.
"""

import tiktoken
from datetime import datetime, timezone, date
from typing import Dict, Optional, Tuple
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.db.database import get_db
from app.db.models.token_usage import TokenUsage


class TokenBudgetManager:
    """
    Manages token budgets for OpenAI API calls with daily limits.

    Features:
    - Automatic daily reset at 00:00 UTC
    - Separate tracking for mini and premium models
    - Token estimation using tiktoken
    - Database persistence
    """

    # Daily token limits
    MINI_MODEL_DAILY_LIMIT = 2_500_000
    PREMIUM_MODEL_DAILY_LIMIT = 250_000

    # Model categorization
    MINI_MODELS = {'gpt-4o-mini', 'gpt-4o-mini-2024-07-18'}
    PREMIUM_MODELS = {'gpt-4o', 'gpt-4o-2024-08-06', 'gpt-4'}

    def __init__(self, db: Session):
        """
        Initialize TokenBudgetManager.

        Args:
            db: SQLAlchemy database session
        """
        self.db = db

        # Initialize tiktoken encoders (cached for performance)
        self._encoders = {}

    def _get_encoder(self, model: str) -> tiktoken.Encoding:
        """
        Get or create tiktoken encoder for a model.

        Args:
            model: Model name (e.g., 'gpt-4o-mini')

        Returns:
            tiktoken.Encoding instance
        """
        if model not in self._encoders:
            try:
                self._encoders[model] = tiktoken.encoding_for_model(model)
            except KeyError:
                # Fallback to cl100k_base for unknown models
                self._encoders[model] = tiktoken.get_encoding('cl100k_base')

        return self._encoders[model]

    def _get_today_utc(self) -> date:
        """Get current UTC date."""
        return datetime.now(timezone.utc).date()

    def _is_mini_model(self, model: str) -> bool:
        """
        Check if model is a mini model.

        Args:
            model: Model name

        Returns:
            True if mini model, False if premium
        """
        # Check for exact matches first
        if model in self.MINI_MODELS:
            return True
        if model in self.PREMIUM_MODELS:
            return False

        # Fallback to name-based detection
        return 'mini' in model.lower()

    def _get_or_create_usage_record(self, usage_date: date) -> TokenUsage:
        """
        Get or create token usage record for a specific date.

        Args:
            usage_date: Date to get/create record for

        Returns:
            TokenUsage record
        """
        usage = self.db.query(TokenUsage).filter(
            TokenUsage.date == usage_date
        ).first()

        if not usage:
            usage = TokenUsage(
                date=usage_date,
                mini_tokens_used=0,
                premium_tokens_used=0,
                total_requests=0
            )
            self.db.add(usage)
            self.db.commit()
            self.db.refresh(usage)

        return usage

    def estimate_tokens(self, text: str, model: str = 'gpt-4o-mini') -> int:
        """
        Estimate token count for text using tiktoken.

        Args:
            text: Text to estimate tokens for
            model: Model to use for encoding

        Returns:
            Estimated token count
        """
        if not text:
            return 0

        encoder = self._get_encoder(model)
        return len(encoder.encode(text))

    def estimate_messages_tokens(
        self,
        messages: list,
        model: str = 'gpt-4o-mini'
    ) -> int:
        """
        Estimate tokens for a list of chat messages.

        Args:
            messages: List of message dicts with 'role' and 'content'
            model: Model to use for encoding

        Returns:
            Estimated token count
        """
        encoder = self._get_encoder(model)

        # Base tokens per message (format overhead)
        tokens_per_message = 3
        tokens_per_name = 1

        total_tokens = 0

        for message in messages:
            total_tokens += tokens_per_message

            for key, value in message.items():
                if isinstance(value, str):
                    total_tokens += len(encoder.encode(value))
                    if key == 'name':
                        total_tokens += tokens_per_name

        # Add overhead for message formatting
        total_tokens += 3  # Every reply is primed with <|start|>assistant<|message|>

        return total_tokens

    def estimate_request_tokens(
        self,
        messages: list,
        max_completion_tokens: int,
        model: str = 'gpt-4o-mini'
    ) -> Dict[str, int]:
        """
        Estimate total tokens for a complete API request.

        Args:
            messages: List of message dicts
            max_completion_tokens: Maximum tokens for completion
            model: Model to use

        Returns:
            Dict with 'input', 'estimated_output', and 'total' token counts
        """
        input_tokens = self.estimate_messages_tokens(messages, model)

        return {
            'input': input_tokens,
            'estimated_output': max_completion_tokens,
            'total': input_tokens + max_completion_tokens
        }

    def can_make_request(
        self,
        estimated_tokens: int,
        model: str = 'gpt-4o-mini'
    ) -> Tuple[bool, str]:
        """
        Check if request is within daily token budget.

        Args:
            estimated_tokens: Estimated total tokens for request
            model: Model to use

        Returns:
            Tuple of (can_proceed: bool, message: str)
        """
        today = self._get_today_utc()
        usage = self._get_or_create_usage_record(today)

        is_mini = self._is_mini_model(model)

        if is_mini:
            current_usage = usage.mini_tokens_used
            limit = self.MINI_MODEL_DAILY_LIMIT
            model_type = 'mini'
        else:
            current_usage = usage.premium_tokens_used
            limit = self.PREMIUM_MODEL_DAILY_LIMIT
            model_type = 'premium'

        remaining = limit - current_usage

        if current_usage + estimated_tokens > limit:
            return False, (
                f"Token budget exceeded for {model_type} models. "
                f"Used: {current_usage:,}/{limit:,} tokens, "
                f"Remaining: {remaining:,} tokens, "
                f"Request needs: {estimated_tokens:,} tokens. "
                f"Budget resets at 00:00 UTC."
            )

        return True, (
            f"Budget OK. {model_type.capitalize()} model: "
            f"{remaining:,} tokens remaining "
            f"(request: {estimated_tokens:,} tokens)"
        )

    def record_usage(
        self,
        input_tokens: int,
        output_tokens: int,
        model: str = 'gpt-4o-mini',
        request_metadata: Optional[Dict] = None
    ) -> None:
        """
        Record actual token usage from API response.

        Args:
            input_tokens: Actual input tokens used
            output_tokens: Actual output tokens used
            model: Model used
            request_metadata: Optional metadata about the request
        """
        today = self._get_today_utc()
        usage = self._get_or_create_usage_record(today)

        total_tokens = input_tokens + output_tokens
        is_mini = self._is_mini_model(model)

        # Update token counts
        if is_mini:
            usage.mini_tokens_used += total_tokens
        else:
            usage.premium_tokens_used += total_tokens

        # Update request count
        usage.total_requests += 1

        # Update timestamp
        usage.updated_at = datetime.now(timezone.utc)

        # Commit changes
        self.db.commit()
        self.db.refresh(usage)

        print(
            f"Recorded usage: {total_tokens:,} tokens "
            f"({'mini' if is_mini else 'premium'} model) "
            f"- Input: {input_tokens:,}, Output: {output_tokens:,}"
        )

    def get_remaining_tokens(self, model: str = 'gpt-4o-mini') -> int:
        """
        Get remaining tokens for a specific model type.

        Args:
            model: Model to check

        Returns:
            Remaining tokens for the day
        """
        today = self._get_today_utc()
        usage = self._get_or_create_usage_record(today)

        is_mini = self._is_mini_model(model)

        if is_mini:
            return self.MINI_MODEL_DAILY_LIMIT - usage.mini_tokens_used
        else:
            return self.PREMIUM_MODEL_DAILY_LIMIT - usage.premium_tokens_used

    def get_usage_stats(self) -> Dict:
        """
        Get current day usage statistics.

        Returns:
            Dict with usage stats for mini and premium models
        """
        today = self._get_today_utc()
        usage = self._get_or_create_usage_record(today)

        mini_remaining = self.MINI_MODEL_DAILY_LIMIT - usage.mini_tokens_used
        mini_percent = (usage.mini_tokens_used / self.MINI_MODEL_DAILY_LIMIT) * 100

        premium_remaining = self.PREMIUM_MODEL_DAILY_LIMIT - usage.premium_tokens_used
        premium_percent = (usage.premium_tokens_used / self.PREMIUM_MODEL_DAILY_LIMIT) * 100

        return {
            'date': today.isoformat(),
            'mini_models': {
                'used': usage.mini_tokens_used,
                'limit': self.MINI_MODEL_DAILY_LIMIT,
                'remaining': mini_remaining,
                'percent_used': round(mini_percent, 2)
            },
            'premium_models': {
                'used': usage.premium_tokens_used,
                'limit': self.PREMIUM_MODEL_DAILY_LIMIT,
                'remaining': premium_remaining,
                'percent_used': round(premium_percent, 2)
            },
            'total_requests': usage.total_requests,
            'resets_at': f"{today.isoformat()} 23:59:59 UTC"
        }

    def get_historical_usage(self, days: int = 7) -> list:
        """
        Get historical usage for the last N days.

        Args:
            days: Number of days to retrieve

        Returns:
            List of usage records
        """
        records = (
            self.db.query(TokenUsage)
            .order_by(TokenUsage.date.desc())
            .limit(days)
            .all()
        )

        return [
            {
                'date': record.date.isoformat(),
                'mini_tokens': record.mini_tokens_used,
                'premium_tokens': record.premium_tokens_used,
                'total_requests': record.total_requests
            }
            for record in records
        ]


# Singleton pattern with dependency injection
_budget_manager = None


def get_budget_manager(db: Session) -> TokenBudgetManager:
    """
    Get or create TokenBudgetManager instance.

    Args:
        db: Database session

    Returns:
        TokenBudgetManager instance
    """
    return TokenBudgetManager(db)
