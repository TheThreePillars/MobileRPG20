"""
Token budget management routes.
"""
from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.services.ai.token_budget import get_budget_manager, TokenBudgetManager

router = APIRouter()


@router.get("/status")
async def get_budget_status(db: Session = Depends(get_db)):
    """
    Get current token budget status.
    Returns remaining tokens and reset time.
    """
    budget_manager = get_budget_manager(db)

    # Get remaining tokens for both model types
    mini_remaining = budget_manager.get_remaining_tokens('gpt-4o-mini')
    premium_remaining = budget_manager.get_remaining_tokens('gpt-4o')

    # Get usage stats for current day
    stats = budget_manager.get_usage_stats()

    # Calculate next reset time (00:00 UTC tomorrow)
    now_utc = datetime.now(timezone.utc)
    tomorrow = now_utc + timedelta(days=1)
    reset_time = tomorrow.replace(hour=0, minute=0, second=0, microsecond=0)

    return {
        "mini_model": {
            "used": stats['mini_models']['used'],
            "limit": stats['mini_models']['limit'],
            "remaining": mini_remaining,
            "percentage_used": stats['mini_models']['percent_used']
        },
        "premium_model": {
            "used": stats['premium_models']['used'],
            "limit": stats['premium_models']['limit'],
            "remaining": premium_remaining,
            "percentage_used": stats['premium_models']['percent_used']
        },
        "reset_at": reset_time.isoformat().replace('+00:00', 'Z')
    }


@router.get("/stats")
async def get_budget_stats(db: Session = Depends(get_db)):
    """
    Get token usage statistics.
    Returns daily/weekly usage history.
    """
    budget_manager = get_budget_manager(db)

    # Get today's usage stats
    today_stats = budget_manager.get_usage_stats()

    # Calculate total tokens and average
    total_tokens_today = (
        today_stats['mini_models']['used'] +
        today_stats['premium_models']['used']
    )
    total_requests = today_stats['total_requests']

    # Handle division by zero
    avg_tokens_per_request = (
        round(total_tokens_today / total_requests, 2)
        if total_requests > 0
        else 0
    )

    # Get historical data (last 7 days)
    history = budget_manager.get_historical_usage(days=7)

    return {
        "today": {
            "total_requests": total_requests,
            "total_tokens": total_tokens_today,
            "average_tokens_per_request": avg_tokens_per_request,
            "mini_tokens": today_stats['mini_models']['used'],
            "premium_tokens": today_stats['premium_models']['used']
        },
        "history": history
    }
