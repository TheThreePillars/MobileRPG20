"""
Database initialization script.

This script creates all database tables based on the defined models.
Run this before starting the server for the first time.
"""
import sys
from pathlib import Path

# Add parent directory to path to import app modules
sys.path.insert(0, str(Path(__file__).parent))

from app.db.database import init_db, engine
from app.db.models import (
    Player,
    Character,
    Campaign,
    CampaignParticipant,
    Session,
    SessionEvent,
    DiceRoll,
    TokenUsage,
)

def main():
    """Initialize the database."""
    print("Initializing database...")
    print(f"Database URL: {engine.url}")

    # Create all tables
    init_db()

    print("\nDatabase tables created successfully!")
    print("\nCreated tables:")
    print("  - players")
    print("  - characters")
    print("  - campaigns")
    print("  - campaign_participants")
    print("  - sessions")
    print("  - session_events")
    print("  - dice_rolls")
    print("  - token_usage")

    print("\nYou can now start the server:")
    print("  uvicorn main:app --reload")


if __name__ == "__main__":
    main()
