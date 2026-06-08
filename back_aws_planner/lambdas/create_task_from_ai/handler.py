"""
Lambda handler: create_task_from_ai
POST /tasks/ai/?user_id=<uuid>

Requirements: 1.1, 1.7, 8.1
"""

import json
import logging
import uuid
from datetime import datetime, timezone

from shared_init import get_secrets, get_fernet, get_db_session
from agent import parse_task_prompt
from security import encrypt_text
from lambda_utils import build_response, handle_preflight
from models import Activity

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

logger.info("Lambda initialized (cold start)")


def handler(event: dict, context) -> dict:
    logger.info("Handler invoked. Method: %s", event.get("httpMethod"))
    logger.info("QueryString: %s", json.dumps(event.get("queryStringParameters") or {}))
    logger.info("Body (raw): %s", event.get("body"))

    origin = (event.get("headers") or {}).get("origin", "")

    preflight = handle_preflight(event)
    if preflight is not None:
        logger.info("Returning preflight response")
        return preflight

    # Step 1: Secrets
    logger.info("Step 1: Loading secrets...")
    try:
        secrets = get_secrets()
        logger.info("Step 1: Secrets loaded OK")
    except RuntimeError as e:
        logger.error("Step 1 FAILED: %s", e)
        return build_response(500, {"detail": "Internal configuration error"}, origin)

    # Step 2: Extract user_id
    qs = event.get("queryStringParameters") or {}
    user_id = qs.get("user_id")
    logger.info("Step 2: user_id = '%s'", user_id)
    if not user_id:
        logger.error("Step 2 FAILED: no user_id")
        return build_response(400, {"detail": "Missing required query parameter: user_id"}, origin)

    # Step 3: Parse body
    logger.info("Step 3: Parsing body...")
    try:
        body_str = event.get("body") or "{}"
        body = json.loads(body_str)
        logger.info("Step 3: Body parsed OK")
    except json.JSONDecodeError as e:
        logger.error("Step 3 FAILED: %s", e)
        return build_response(400, {"detail": f"Invalid JSON body: {e}"}, origin)

    # Step 4: Validate prompt
    prompt = body.get("prompt")
    if not prompt or not isinstance(prompt, str) or not prompt.strip():
        logger.error("Step 4 FAILED: invalid prompt")
        return build_response(422, {"detail": "Missing required field: 'prompt' must be a non-empty string"}, origin)
    logger.info("Step 4: prompt = '%s'", prompt[:100])

    # Step 5: Call Gemini
    logger.info("Step 5: Calling Gemini...")
    try:
        gemini_api_key = secrets["GEMINI_API_KEY"]
        task_data = parse_task_prompt(prompt.strip(), gemini_api_key)
        logger.info("Step 5: Gemini response: %s", json.dumps(task_data))
    except (ValueError, RuntimeError) as e:
        logger.error("Step 5 FAILED: %s", e)
        return build_response(500, {"detail": str(e)}, origin)
    except Exception as e:
        logger.error("Step 5 FAILED (unexpected): %s", e, exc_info=True)
        return build_response(500, {"detail": f"Error al procesar el prompt con Gemini: {e}"}, origin)

    # Step 6: Parse and validate datetimes
    logger.info("Step 6: Parsing datetimes...")
    try:
        start_time_raw = task_data["start_time"]
        end_time_raw = task_data["end_time"]
        start_time = datetime.fromisoformat(start_time_raw)
        end_time = datetime.fromisoformat(end_time_raw)
        logger.info("Step 6: start=%s, end=%s", start_time, end_time)
    except (KeyError, ValueError) as e:
        logger.error("Step 6 FAILED: %s", e)
        return build_response(400, {"detail": f"Gemini returned an invalid datetime format: {e}"}, origin)

    now_utc = datetime.now(timezone.utc)
    start_utc = start_time.astimezone(timezone.utc) if start_time.tzinfo else start_time.replace(tzinfo=timezone.utc)

    if start_utc < now_utc:
        logger.warning("Step 6: start_time is in the past")
        return build_response(400, {"detail": "No es posible programar una actividad en una fecha o hora pasada."}, origin)

    # Step 7: Extract fields
    title = task_data.get("title", "")
    notes = task_data.get("notes")
    is_fixed = task_data.get("is_fixed", False)
    priority = int(task_data.get("priority", 3))
    prep_time_mins = int(task_data.get("prep_time_mins", 0))
    wrap_up_time_mins = int(task_data.get("wrap_up_time_mins", 0))

    if not title:
        logger.error("Step 7 FAILED: empty title from Gemini")
        return build_response(400, {"detail": "Gemini no pudo extraer un título de la actividad."}, origin)

    logger.info("Step 7: title='%s', priority=%d", title, priority)

    # Step 8: Encrypt and persist
    logger.info("Step 8: Encrypting and persisting...")
    try:
        fernet = get_fernet()
        encrypted_title = encrypt_text(fernet, title)
        encrypted_notes = encrypt_text(fernet, notes) if notes else None
        logger.info("Step 8: Encryption OK")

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

        for db in get_db_session():
            db.add(activity)
            logger.info("Step 8: Committing...")
            db.commit()
            db.refresh(activity)
            logger.info("Step 8: DB insert complete!")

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
        logger.info("Step 9: Returning 201. Task ID: %s", activity_id)
        return build_response(201, result, origin)

    except Exception as e:
        logger.error("Step 8 FAILED: %s", e, exc_info=True)
        return build_response(500, {"detail": "Internal server error"}, origin)
