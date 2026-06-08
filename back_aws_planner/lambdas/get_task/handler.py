"""
Lambda handler: get_task
GET /tasks/{task_id}

Requirements: 1.1, 1.2, 1.4, 8.2
"""

import json
import logging

from shared_init import get_secrets, get_fernet, get_db_session
from security import decrypt_text
from lambda_utils import build_response, handle_preflight
from models import Activity

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

logger.info("Lambda initialized (cold start)")


def handler(event: dict, context) -> dict:
    logger.info("Handler invoked. Method: %s", event.get("httpMethod"))
    logger.info("PathParameters: %s", json.dumps(event.get("pathParameters") or {}))

    origin = (event.get("headers") or {}).get("origin", "")

    preflight = handle_preflight(event)
    if preflight:
        logger.info("Returning preflight response")
        return preflight

    # Step 1: Secrets
    logger.info("Step 1: Loading secrets...")
    try:
        get_secrets()
        logger.info("Step 1: Secrets loaded OK")
    except RuntimeError as e:
        logger.error("Step 1 FAILED: %s", e)
        return build_response(500, {"detail": "Internal configuration error"}, origin)

    # Step 2: Extract task_id
    path_params = event.get("pathParameters") or {}
    task_id = path_params.get("task_id")
    logger.info("Step 2: task_id = '%s'", task_id)

    if not task_id:
        logger.error("Step 2 FAILED: no task_id")
        return build_response(400, {"detail": "Missing required path parameter: task_id"}, origin)

    # Step 3: Query and decrypt
    logger.info("Step 3: Querying task...")
    try:
        fernet = get_fernet()

        for db in get_db_session():
            activity = db.query(Activity).filter(Activity.id == task_id).first()

            if not activity:
                logger.warning("Step 3: Task not found: %s", task_id)
                return build_response(404, {"detail": "Task not found"}, origin)

            result = {
                "id": activity.id,
                "user_id": activity.user_id,
                "title": decrypt_text(fernet, activity.title),
                "notes": decrypt_text(fernet, activity.description) if activity.description else None,
                "start_time": activity.start_time.isoformat() if activity.start_time else None,
                "end_time": activity.end_time.isoformat() if activity.end_time else None,
                "is_fixed": activity.is_fixed,
                "priority": activity.priority,
                "prep_time_mins": activity.prep_time_mins,
                "wrap_up_time_mins": activity.wrap_up_time_mins,
                "created_at": activity.created_at.isoformat() if activity.created_at else None,
            }
            logger.info("Step 3: Task found. Returning 200")
            return build_response(200, result, origin)

    except Exception as e:
        logger.error("Step 3 FAILED: %s", e, exc_info=True)
        return build_response(500, {"detail": "Internal server error"}, origin)
