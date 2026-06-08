"""
Lambda handler: login_user
POST /auth/login/

Requirements: 1.1, 1.2, 1.4, 1.5, 1.6, 1.8
"""

import json
import logging

from shared_init import get_secrets, get_db_session
from security import verify_password
from lambda_utils import build_response, handle_preflight
from models import User

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

logger.info("Lambda initialized (cold start)")


def handler(event: dict, context) -> dict:
    logger.info("Handler invoked. Method: %s", event.get("httpMethod"))
    logger.info("Headers: %s", json.dumps(event.get("headers") or {}))
    logger.info("Body (raw): %s", event.get("body"))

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
        logger.info("Step 2: Body parsed OK")
    except json.JSONDecodeError as e:
        logger.error("Step 2 FAILED: %s", e)
        return build_response(400, {"detail": f"Invalid JSON body: {e}"}, origin)

    # Step 3: Validate fields
    logger.info("Step 3: Validating fields...")
    try:
        email = body["email"]
        password = body["password"]
    except KeyError as e:
        logger.error("Step 3 FAILED: missing %s", e)
        return build_response(422, {"detail": f"Missing required field: {e}"}, origin)

    if not isinstance(email, str) or not email.strip():
        logger.error("Step 3 FAILED: invalid email")
        return build_response(422, {"detail": "Field 'email' must be a non-empty string"}, origin)
    if not isinstance(password, str) or not password:
        logger.error("Step 3 FAILED: invalid password")
        return build_response(422, {"detail": "Field 'password' must be a non-empty string"}, origin)

    logger.info("Step 3: Fields valid. email='%s'", email)

    # Step 4: Verify credentials
    logger.info("Step 4: Querying user and verifying password...")
    try:
        for db in get_db_session():
            user = db.query(User).filter(User.email == email).first()

            if user is None or not verify_password(password, user.password_hash):
                logger.warning("Step 4: Invalid credentials for '%s'", email)
                return build_response(401, {"detail": "Correo electrónico o contraseña incorrectos."}, origin)

            logger.info("Step 4: Login successful. user_id=%s", user.id)
            return build_response(200, {"message": "Inicio de sesión exitoso.", "user_id": user.id, "email": user.email}, origin)
    except Exception as e:
        logger.error("Step 4 FAILED: %s", e, exc_info=True)
        return build_response(500, {"detail": "Internal server error"}, origin)
