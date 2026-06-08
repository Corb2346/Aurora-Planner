"""
Lambda handler: create_task
POST /tasks/?user_id=<uuid>

Creates a new task (activity) for the given user. Encrypts ``title`` and
``notes`` (stored as ``description``) before persisting, and returns the
decrypted values in the response.

Requirements: 1.1, 1.2, 1.4, 8.1
"""

import json
import logging
import uuid
from datetime import datetime

from shared_init import get_secrets, get_fernet, get_db_session
from security import encrypt_text, decrypt_text
from lambda_utils import build_response, handle_preflight
from models import Activity

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

logger.info("Lambda initialized (cold start)")


def handler(event: dict, context) -> dict:
    logger.info("Handler invoked. Method: %s", event.get("httpMethod"))
    logger.info("Headers: %s", json.dumps(event.get("headers") or {}))
    logger.info("QueryString: %s", json.dumps(event.get("queryStringParameters") or {}))
    logger.info("Body (raw): %s", event.get("body"))

    origin = (event.get("headers") or {}).get("origin", "")

    # --- Preflight ---
    preflight = handle_preflight(event)
    if preflight:
        logger.info("Returning preflight response")
        return preflight

    # --- Load secrets (cold start or cached) ---
    logger.info("Step 1: Loading secrets...")
    try:
        get_secrets()
        logger.info("Step 1: Secrets loaded OK")
    except RuntimeError as e:
        logger.error("Step 1 FAILED - secrets: %s", e)
        return build_response(500, {"detail": "Internal configuration error"}, origin)

    # --- Extract user_id ---
    qs = event.get("queryStringParameters") or {}
    user_id = qs.get("user_id")
    logger.info("Step 2: user_id from QS = '%s'", user_id)

    # --- Parse body ---
    logger.info("Step 3: Parsing body...")
    try:
        body_str = event.get("body") or "{}"
        body = json.loads(body_str)
        logger.info("Step 3: Body parsed OK. Keys: %s", list(body.keys()))
    except json.JSONDecodeError as e:
        logger.error("Step 3 FAILED - invalid JSON: %s", e)
        return build_response(400, {"detail": f"Invalid JSON body: {e}"}, origin)

    # Allow user_id from body if not in query params
    if not user_id:
        user_id = body.get("user_id")
        logger.info("user_id from body fallback = '%s'", user_id)

    if not user_id:
        logger.error("No user_id found in QS or body")
        return build_response(400, {"detail": "Missing required query parameter: user_id"}, origin)

    # --- Validate required fields ---
    logger.info("Step 4: Validating required fields...")
    try:
        title = body["title"]
        start_time_raw = body["start_time"]
        end_time_raw = body["end_time"]
        logger.info("Step 4: title='%s', start='%s', end='%s'", title, start_time_raw, end_time_raw)
    except KeyError as e:
        logger.error("Step 4 FAILED - missing field: %s", e)
        return build_response(422, {"detail": f"Missing required field: {e}"}, origin)

    if not title:
        logger.error("Step 4 FAILED - empty title")
        return build_response(422, {"detail": "Field 'title' must not be empty"}, origin)

    # Parse datetimes
    logger.info("Step 5: Parsing datetimes...")
    try:
        if isinstance(start_time_raw, str):
            start_time = datetime.fromisoformat(start_time_raw)
        else:
            start_time = start_time_raw

        if isinstance(end_time_raw, str):
            end_time = datetime.fromisoformat(end_time_raw)
        else:
            end_time = end_time_raw
        logger.info("Step 5: Parsed OK. start=%s, end=%s", start_time, end_time)
    except (ValueError, TypeError) as e:
        logger.error("Step 5 FAILED - datetime parse: %s", e)
        return build_response(422, {"detail": f"Invalid datetime format: {e}"}, origin)

    # Optional fields
    notes = body.get("notes")
    is_fixed = body.get("is_fixed", False)
    priority = body.get("priority", 3)
    prep_time_mins = body.get("prep_time_mins", 0)
    wrap_up_time_mins = body.get("wrap_up_time_mins", 0)

    # Validate priority range
    try:
        priority = int(priority)
        if not (1 <= priority <= 5):
            return build_response(422, {"detail": "Field 'priority' must be between 1 and 5"}, origin)
    except (ValueError, TypeError):
        return build_response(422, {"detail": "Field 'priority' must be an integer"}, origin)

    # --- Business logic ---
    logger.info("Step 6: Encrypting fields...")
    try:
        fernet = get_fernet()
        encrypted_title = encrypt_text(fernet, title)
        encrypted_notes = encrypt_text(fernet, notes) if notes else None
        logger.info("Step 6: Encryption OK. Encrypted title length: %d", len(encrypted_title))

        activity_id = str(uuid.uuid4())
        created_at = datetime.utcnow()

        activity = Activity(
            id=activity_id,
            user_id=user_id,
            title=encrypted_title,
            description=encrypted_notes,
            start_time=start_time,
            end_time=end_time,
            is_fixed=is_fixed,
            priority=priority,
            prep_time_mins=prep_time_mins,
            wrap_up_time_mins=wrap_up_time_mins,
            created_at=created_at,
        )

        logger.info("Step 7: Connecting to DB and inserting...")
        for db in get_db_session():
            db.add(activity)
            logger.info("Step 7: Added to session, committing...")
            db.commit()
            logger.info("Step 7: Committed. Refreshing...")
            db.refresh(activity)
            logger.info("Step 7: DB insert complete!")

        # Build response with plaintext values
        result = {
            "id": activity_id,
            "user_id": user_id,
            "title": title,
            "notes": notes,
            "start_time": start_time.isoformat(),
            "end_time": end_time.isoformat(),
            "is_fixed": is_fixed,
            "priority": priority,
            "prep_time_mins": prep_time_mins,
            "wrap_up_time_mins": wrap_up_time_mins,
            "created_at": created_at.isoformat(),
        }
        logger.info("Step 8: Returning 201. Task ID: %s", activity_id)
        return build_response(201, result, origin)

    except Exception as e:
        logger.error("Handler exception: %s: %s", type(e).__name__, e, exc_info=True)
        return build_response(500, {"detail": "Internal server error"}, origin)
