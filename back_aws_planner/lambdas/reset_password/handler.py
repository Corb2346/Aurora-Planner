"""
Lambda handler: reset_password
POST /auth/reset-password/

Resets a user's password directly (no email verification for now).
Expects: email, new_password

Requirements: MVP password reset
"""

import json
import logging

from shared_init import get_secrets, get_db_session
from security import get_password_hash
from lambda_utils import build_response, handle_preflight
from models import User

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

logger.info("Lambda initialized (cold start)")


def handler(event: dict, context) -> dict:
    logger.info("Handler invoked. Method: %s", event.get("httpMethod"))

    preflight = handle_preflight(event)
    if preflight is not None:
        logger.info("Returning preflight response")
        return preflight

    origin = (event.get("headers") or {}).get("origin", "")

    # Step 1: Secrets
    logger.info("Step 1: Loading secrets...")
    try:
        get_secrets()
        logger.info("Step 1: Secrets loaded OK")
    except RuntimeError as e:
        logger.error("Step 1 FAILED: %s", e)
        return build_response(500, {"detail": "Internal configuration error"}, origin)

    # Step 2: Parse body
    logger.info("Step 2: Parsing body...")
    try:
        body_str = event.get("body") or "{}"
        body = json.loads(body_str)
    except json.JSONDecodeError as e:
        logger.error("Step 2 FAILED: %s", e)
        return build_response(400, {"detail": f"Invalid JSON body: {e}"}, origin)

    # Step 3: Validate fields
    email = body.get("email")
    new_password = body.get("new_password")

    if not email or not new_password:
        missing = []
        if not email:
            missing.append("email")
        if not new_password:
            missing.append("new_password")
        logger.error("Step 3 FAILED: missing %s", missing)
        return build_response(422, {"detail": f"Campos obligatorios faltantes: {', '.join(missing)}"}, origin)

    if len(new_password) < 6:
        return build_response(422, {"detail": "La contraseña debe tener al menos 6 caracteres."}, origin)

    logger.info("Step 3: Fields valid. email='%s'", email)

    # Step 4: Find user and update password
    logger.info("Step 4: Updating password...")
    try:
        for db in get_db_session():
            user = db.query(User).filter(User.email == email).first()

            if not user:
                logger.warning("Step 4: User not found: %s", email)
                return build_response(404, {"detail": "No se encontró una cuenta con ese correo electrónico."}, origin)

            user.password_hash = get_password_hash(new_password)
            db.commit()
            logger.info("Step 4: Password updated for user %s", user.id)

            return build_response(200, {"message": "Contraseña actualizada exitosamente."}, origin)
    except Exception as e:
        logger.error("Step 4 FAILED: %s", e, exc_info=True)
        return build_response(500, {"detail": "Internal server error"}, origin)
