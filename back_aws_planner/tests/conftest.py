"""
conftest.py — Pytest fixtures for Aurora Planner AWS backend tests.

Fixtures are populated incrementally as tasks are implemented:
  - task 1.4: reset shared_init._secrets between tests
  - task 3.2: Fernet instance for encryption round-trip tests
  - task 5.5: SQLite in-memory db_session for task persistence tests
"""
import pytest


# ---------------------------------------------------------------------------
# Placeholder: fixture for resetting shared_init module-level cache.
# Uncomment and complete in task 1.5 once shared_init.py exists.
# ---------------------------------------------------------------------------
# @pytest.fixture(autouse=True)
# def reset_shared_init_secrets():
#     import shared_init
#     shared_init._secrets = None
#     yield
#     shared_init._secrets = None


# ---------------------------------------------------------------------------
# Placeholder: Fernet fixture for encryption tests (task 3.2).
# ---------------------------------------------------------------------------
# @pytest.fixture
# def test_fernet():
#     from cryptography.fernet import Fernet
#     return Fernet(Fernet.generate_key())


# ---------------------------------------------------------------------------
# Placeholder: SQLite in-memory session fixture for task persistence (task 5.5).
# ---------------------------------------------------------------------------
# @pytest.fixture
# def db_session():
#     from sqlalchemy import create_engine
#     from sqlalchemy.orm import sessionmaker
#     from models import Base
#     engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
#     Base.metadata.create_all(engine)
#     Session = sessionmaker(bind=engine)
#     session = Session()
#     yield session
#     session.close()
