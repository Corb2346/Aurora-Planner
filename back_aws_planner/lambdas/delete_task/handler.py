"""
Lambda handler: delete_task
DELETE /tasks/{task_id}

Requirements: 1.1, 1.2, 1.4
"""

import json
import logging

from shared_init import get_secrets, get_db_session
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

    # Step 3: Delete from DB
    logger.info("Step 3: Deleting task...")
    try:
        for db in get_db_session():
            activity = db.query(Activity).filter(Activity.id == task_id).first()

            if not activity:
                logger.warning("Step 3: Task not found: %s", task_id)
                return build_response(404, {"detail": "Task not found"}, origin)

            db.delete(activity)
            db.commit()
            logger.info("Step 3: Task deleted successfully")

        return build_response(204, {}, origin)

    except Exception as e:
        logger.error("Step 3 FAILED: %s", e, exc_info=True)
        return build_response(500, {"detail": "Internal server error"}, origin)
