"""
Lambda handler: register_user
POST /auth/register/

Requirements: 1.1, 1.2, 1.4, 1.5, 1.6, 1.8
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
        logger.info("Step 2: Body parsed OK. Keys: %s", list(body.keys()))
    except json.JSONDecodeError as e:
        logger.error("Step 2 FAILED: %s", e)
        return build_response(400, {"detail": f"Invalid JSON body: {e}"}, origin)

    # Step 3: Validate fields
    logger.info("Step 3: Validating fields...")
    email = body.get("email")
    password = body.get("password")

    if not email or not password:
        missing = [f for f in ("email", "password") if not body.get(f)]
        logger.error("Step 3 FAILED: missing %s", missing)
        return build_response(422, {"detail": f"Campos obligatorios faltantes: {', '.join(missing)}"}, origin)

    if not isinstance(email, str) or not isinstance(password, str):
        logger.error("Step 3 FAILED: invalid types")
        return build_response(422, {"detail": "Los campos email y password deben ser cadenas de texto"}, origin)

    logger.info("Step 3: Fields valid. email='%s'", email)

    # Step 4: DB operations
    logger.info("Step 4: Checking email uniqueness and creating user...")
    try:
        for db in get_db_session():
            existing = db.query(User).filter(User.email == email).first()
            if existing:
                logger.warning("Step 4: Email already exists")
                return build_response(400, {"detail": "El correo electrónico ya está registrado."}, origin)

            logger.info("Step 4: Hashing password...")
            password_hash = get_password_hash(password)
            new_user = User(email=email, password_hash=password_hash)
            db.add(new_user)
            logger.info("Step 4: Committing...")
            db.commit()
            db.refresh(new_user)
            logger.info("Step 4: User created! ID: %s", new_user.id)

            return build_response(201, {"message": "Usuario registrado exitosamente.", "user_id": str(new_user.id)}, origin)
    except Exception as e:
        logger.error("Step 4 FAILED: %s", e, exc_info=True)
        return build_response(500, {"detail": "Internal server error"}, origin)
