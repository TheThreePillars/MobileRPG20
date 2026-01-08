"""
Database connection and session management.
Supports both SQLite (development) and PostgreSQL (production).
"""
from sqlalchemy import create_engine, event
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import QueuePool, NullPool
from typing import Generator
import logging

from app.core.config import settings

logger = logging.getLogger(__name__)


def get_database_url() -> str:
    """
    Get and normalize database URL.
    Handles postgres:// to postgresql:// conversion for compatibility.
    """
    url = settings.DATABASE_URL

    # Some cloud providers (like Heroku) use postgres:// which is deprecated
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql://", 1)
        logger.warning("Converted postgres:// to postgresql:// in DATABASE_URL")

    return url


def create_database_engine():
    """
    Create database engine with appropriate settings for SQLite vs PostgreSQL.
    """
    database_url = get_database_url()

    # SQLite-specific configuration
    if database_url.startswith("sqlite"):
        engine = create_engine(
            database_url,
            connect_args={"check_same_thread": False},
            poolclass=NullPool,  # SQLite doesn't benefit from connection pooling
            echo=settings.DEBUG,
        )

        # Enable foreign key support for SQLite
        @event.listens_for(engine, "connect")
        def set_sqlite_pragma(dbapi_conn, connection_record):
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        logger.info("Database engine created: SQLite")

    # PostgreSQL-specific configuration
    else:
        engine = create_engine(
            database_url,
            poolclass=QueuePool,
            pool_size=10,  # Number of connections to maintain in pool
            max_overflow=20,  # Max connections above pool_size
            pool_timeout=30,  # Wait max 30s for connection (prevents deadlock)
            pool_pre_ping=True,  # Verify connections before using them
            pool_recycle=1800,  # Recycle connections after 30 min (was 1 hour)
            echo=settings.DEBUG,
        )
        logger.info("Database engine created: PostgreSQL with connection pooling")

    return engine


# Create database engine
engine = create_database_engine()

# Session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Base class for models
Base = declarative_base()


def get_db() -> Generator[Session, None, None]:
    """
    Dependency that provides a database session.
    Ensures the session is closed after the request.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """
    Initialize database tables.
    WARNING: Only use for development. Use Alembic migrations in production.
    """
    logger.warning("Creating all database tables via Base.metadata.create_all()")
    Base.metadata.create_all(bind=engine)


def check_db_connection() -> bool:
    """
    Check if database connection is working.
    Returns True if successful, False otherwise.
    """
    try:
        with engine.connect() as conn:
            conn.execute("SELECT 1")
        logger.info("Database connection check: SUCCESS")
        return True
    except Exception as e:
        logger.error(f"Database connection check: FAILED - {e}")
        return False


def get_db_info() -> dict:
    """
    Get database connection information (for debugging/monitoring).
    """
    database_url = get_database_url()

    # Determine database type
    if database_url.startswith("sqlite"):
        db_type = "SQLite"
        db_file = database_url.replace("sqlite:///", "")
    elif database_url.startswith("postgresql"):
        db_type = "PostgreSQL"
        # Extract host/db name without exposing credentials
        parts = database_url.split("@")
        db_file = parts[-1] if len(parts) > 1 else "unknown"
    else:
        db_type = "Unknown"
        db_file = "unknown"

    return {
        "type": db_type,
        "location": db_file,
        "pool_size": engine.pool.size() if hasattr(engine.pool, 'size') else None,
        "echo": engine.echo,
    }
