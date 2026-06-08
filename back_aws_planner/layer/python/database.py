"""
database.py — Adapted for AWS Lambda + PostgreSQL + Secrets Manager.

Key differences from back/database.py:
- No dotenv / os.getenv usage; DATABASE_URL is provided by the caller (shared_init.py).
- `create_engine_for_url(db_url)` is the public API: it detects the URL prefix and
  builds the correct SQLAlchemy engine (omitting check_same_thread for PostgreSQL).
- Module-level `SessionLocal` and `Base` start as None and are initialized via
  `init_db(db_url)`, which also calls `Base.metadata.create_all()`.
"""

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

# Public singletons — initialized lazily via init_db()
SessionLocal = None
Base = declarative_base()

# Internal engine reference
_engine = None


def create_engine_for_url(db_url: str):
    """
    Create a SQLAlchemy engine from a database URL.

    - For PostgreSQL URLs (starting with 'postgresql'), the engine is created
      without `connect_args`, which is correct for pg8000 and other PG drivers.
    - For SQLite URLs (starting with 'sqlite'), the engine includes
      `connect_args={"check_same_thread": False}` for compatibility with
      multi-threaded environments.

    Args:
        db_url: A SQLAlchemy database URL string.

    Returns:
        A SQLAlchemy Engine instance.
    """
    if db_url.startswith("sqlite"):
        return create_engine(db_url, connect_args={"check_same_thread": False})
    # PostgreSQL (including postgresql+pg8000://) and any other dialect
    return create_engine(db_url)


def init_db(db_url: str) -> None:
    """
    Initialize the module-level engine, SessionLocal, and create all tables.

    This should be called once during the Lambda cold start (via shared_init.py)
    after the DATABASE_URL has been retrieved from Secrets Manager.

    Args:
        db_url: A SQLAlchemy database URL string (typically from Secrets Manager).
    """
    global _engine, SessionLocal

    _engine = create_engine_for_url(db_url)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=_engine)

    # Create tables if they do not exist (idempotent)
    Base.metadata.create_all(bind=_engine)


def get_db():
    """
    FastAPI / general-purpose dependency: yields a database session and closes it
    when done. Requires `init_db()` to have been called first.
    """
    if SessionLocal is None:
        raise RuntimeError(
            "Database not initialized. Call init_db(db_url) before using get_db()."
        )
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
