"""
Test script for TokenBudgetManager

Demonstrates usage and validates functionality.
"""

import sys
from pathlib import Path

# Add backend to path
backend_path = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(backend_path))

from app.db.database import SessionLocal, init_db
from app.services.ai.token_budget import get_budget_manager


def test_token_estimation():
    """Test token estimation functionality."""
    db = SessionLocal()
    manager = get_budget_manager(db)

    print("\n=== Token Estimation Tests ===\n")

    # Test 1: Simple text estimation
    text = "You enter a dark dungeon filled with ancient treasures."
    tokens = manager.estimate_tokens(text)
    print(f"Text: '{text}'")
    print(f"Tokens: {tokens}\n")

    # Test 2: Messages estimation
    messages = [
        {"role": "system", "content": "You are a D&D Dungeon Master."},
        {"role": "user", "content": "I attack the goblin with my sword!"},
        {"role": "assistant", "content": "Roll for attack! What did you get?"}
    ]
    tokens = manager.estimate_messages_tokens(messages)
    print(f"Messages: {len(messages)} messages")
    print(f"Total tokens: {tokens}\n")

    # Test 3: Full request estimation
    estimate = manager.estimate_request_tokens(
        messages=messages,
        max_completion_tokens=800,
        model='gpt-4o-mini'
    )
    print(f"Request estimate:")
    print(f"  Input: {estimate['input']} tokens")
    print(f"  Output (max): {estimate['estimated_output']} tokens")
    print(f"  Total: {estimate['total']} tokens\n")

    db.close()


def test_budget_checking():
    """Test budget checking functionality."""
    db = SessionLocal()
    manager = get_budget_manager(db)

    print("\n=== Budget Checking Tests ===\n")

    # Test 1: Check if request can be made (mini model)
    can_proceed, message = manager.can_make_request(1000, 'gpt-4o-mini')
    print(f"Mini model request (1,000 tokens):")
    print(f"  Can proceed: {can_proceed}")
    print(f"  Message: {message}\n")

    # Test 2: Check premium model
    can_proceed, message = manager.can_make_request(1000, 'gpt-4o')
    print(f"Premium model request (1,000 tokens):")
    print(f"  Can proceed: {can_proceed}")
    print(f"  Message: {message}\n")

    # Test 3: Check remaining tokens
    mini_remaining = manager.get_remaining_tokens('gpt-4o-mini')
    premium_remaining = manager.get_remaining_tokens('gpt-4o')
    print(f"Remaining tokens:")
    print(f"  Mini model: {mini_remaining:,}")
    print(f"  Premium model: {premium_remaining:,}\n")

    db.close()


def test_usage_recording():
    """Test usage recording functionality."""
    db = SessionLocal()
    manager = get_budget_manager(db)

    print("\n=== Usage Recording Tests ===\n")

    # Record some usage
    print("Recording usage: 500 input + 300 output = 800 total tokens (mini model)")
    manager.record_usage(
        input_tokens=500,
        output_tokens=300,
        model='gpt-4o-mini',
        request_metadata={'action': 'test', 'session_id': 'test123'}
    )

    print("\nRecording usage: 200 input + 400 output = 600 total tokens (premium model)")
    manager.record_usage(
        input_tokens=200,
        output_tokens=400,
        model='gpt-4o',
        request_metadata={'action': 'test', 'session_id': 'test456'}
    )

    db.close()


def test_usage_stats():
    """Test usage statistics retrieval."""
    db = SessionLocal()
    manager = get_budget_manager(db)

    print("\n=== Usage Statistics ===\n")

    stats = manager.get_usage_stats()

    print(f"Date: {stats['date']}")
    print(f"Total requests: {stats['total_requests']}")
    print(f"\nMini models:")
    print(f"  Used: {stats['mini_models']['used']:,} tokens")
    print(f"  Limit: {stats['mini_models']['limit']:,} tokens")
    print(f"  Remaining: {stats['mini_models']['remaining']:,} tokens")
    print(f"  Usage: {stats['mini_models']['percent_used']:.2f}%")
    print(f"\nPremium models:")
    print(f"  Used: {stats['premium_models']['used']:,} tokens")
    print(f"  Limit: {stats['premium_models']['limit']:,} tokens")
    print(f"  Remaining: {stats['premium_models']['remaining']:,} tokens")
    print(f"  Usage: {stats['premium_models']['percent_used']:.2f}%")
    print(f"\nBudget resets at: {stats['resets_at']}")

    db.close()


def test_budget_overflow():
    """Test budget overflow protection."""
    db = SessionLocal()
    manager = get_budget_manager(db)

    print("\n=== Budget Overflow Test ===\n")

    # Try to exceed budget
    large_request = 3_000_000  # More than mini model limit
    can_proceed, message = manager.can_make_request(large_request, 'gpt-4o-mini')

    print(f"Attempting request of {large_request:,} tokens (mini model):")
    print(f"  Can proceed: {can_proceed}")
    print(f"  Message: {message}\n")

    db.close()


def test_historical_usage():
    """Test historical usage retrieval."""
    db = SessionLocal()
    manager = get_budget_manager(db)

    print("\n=== Historical Usage ===\n")

    history = manager.get_historical_usage(days=7)

    if not history:
        print("No historical data available yet.")
    else:
        for record in history:
            print(f"Date: {record['date']}")
            print(f"  Mini tokens: {record['mini_tokens']:,}")
            print(f"  Premium tokens: {record['premium_tokens']:,}")
            print(f"  Requests: {record['total_requests']}")
            print()

    db.close()


if __name__ == '__main__':
    print("\n" + "="*60)
    print("TokenBudgetManager Test Suite")
    print("="*60)

    # Initialize database
    print("\nInitializing database...")
    init_db()
    print("Database initialized.\n")

    # Run tests
    try:
        test_token_estimation()
        test_budget_checking()
        test_usage_recording()
        test_usage_stats()
        test_budget_overflow()
        test_historical_usage()

        print("\n" + "="*60)
        print("All tests completed successfully!")
        print("="*60 + "\n")

    except Exception as e:
        print(f"\nError during testing: {e}")
        import traceback
        traceback.print_exc()
