"""
shared_init.py — Lambda Layer initialization module.

Responsible for cold-start initialization of all shared singletons:
- Secrets Manager secrets (cached for the container lifecycle)
- Fernet cipher singleton (built from ENCRYPTION_KEY)
- SQLAlchemy database engine (initialized from DATABASE_URL)

All module-level state is cached so that Secrets Manager is called exactly once
per container lifecycle, regardless of how many invocations the container handles.

Usage in Lambda handlers:
    from shared_init import get_secrets, get_fernet, get_db_session

    def handler(event, context):
        secrets = get_secrets()         # cached after first call
        fernet  = get_fernet()          # singleton Fernet instance
        for db in get_db_session():     # yields a SQLAlchemy session
            result = db.query(...)
"""

import json
import os

import boto3
from cryptography.fernet import Fernet

import database  # from the same Lambda Layer

# ---------------------------------------------------------------------------
# Module-level singletons — initialized once on cold start, reused thereafter
# ---------------------------------------------------------------------------

_secrets: dict | None = None
_fernet: Fernet | None = None
_db_initialized: bool = False


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _load_secrets() -> dict:
    """Load secrets from AWS Secrets Manager.

    On the first call (cold start) the secret ``aurora/production`` is fetched
    and parsed as JSON, then stored in the module-level ``_secrets`` cache.
    Subsequent calls return the cached value without contacting Secrets Manager.

    Returns
    -------
    dict
        Parsed secret values, expected to contain at minimum:
        ``DATABASE_URL``, ``ENCRYPTION_KEY``, and ``GEMINI_API_KEY``.

    Raises
    ------
    RuntimeError
        If the Secrets Manager call fails for any reason (permissions, network,
        secret not found, etc.).
    """
    global _secrets
    if _secrets is not None:
        return _secrets

    try:
        region = os.environ["AWS_REGION"]
        client = boto3.client("secretsmanager", region_name=region)
        response = client.get_secret_value(SecretId="aurora/production")
        _secrets = json.loads(response["SecretString"])
    except Exception as e:
        # Log to stdout (Lambda forwards this to CloudWatch automatically)
        print(f"ERROR [shared_init._load_secrets]: No se pudo cargar secretos: {e}")
        raise RuntimeError(
            f"No se pudo cargar secretos desde Secrets Manager: {e}"
        ) from e

    return _secrets


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def get_secrets() -> dict:
    """Return the cached secrets dict (loads on first call).

    Returns
    -------
    dict
        Parsed secret values from ``aurora/production``.

    Raises
    ------
    RuntimeError
        If the initial secrets load fails.
    """
    return _load_secrets()


def get_fernet() -> Fernet:
    """Return the cached Fernet singleton.

    Builds the Fernet instance from ``secrets["ENCRYPTION_KEY"]`` on the first
    call and caches it for subsequent invocations within the same container.

    Returns
    -------
    Fernet
        The singleton cipher instance.

    Raises
    ------
    RuntimeError
        If secrets cannot be loaded.
    KeyError
        If ``ENCRYPTION_KEY`` is missing from the secret.
    """
    global _fernet
    if _fernet is None:
        secrets = _load_secrets()
        _fernet = Fernet(secrets["ENCRYPTION_KEY"].encode())
    return _fernet


def get_db_session():
    """Initialize the database engine on first call and yield a SQLAlchemy session.

    On the first invocation (cold start) this function calls
    ``database.init_db(DATABASE_URL)`` to create the SQLAlchemy engine and
    ensure all tables exist.  The ``_db_initialized`` flag prevents repeated
    calls to ``init_db`` across invocations within the same container.

    Yields
    ------
    sqlalchemy.orm.Session
        An open database session.  The session is closed in the ``finally``
        block, whether the caller returns normally or raises an exception.

    Raises
    ------
    RuntimeError
        If secrets cannot be loaded or ``DATABASE_URL`` is missing.
    """
    global _db_initialized

    if not _db_initialized:
        secrets = _load_secrets()
        database.init_db(secrets["DATABASE_URL"])
        _db_initialized = True

    db = database.SessionLocal()
    try:
        yield db
    finally:
        db.close()
