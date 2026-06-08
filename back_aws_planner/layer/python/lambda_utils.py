"""
lambda_utils.py — Lambda Layer version

Shared utilities for AWS Lambda handlers in the aurora-planner project.

Provides:
- ALLOWED_ORIGINS: list of permitted CORS origins.
- build_response: constructs an API Gateway-compatible response dict.
- handle_preflight: short-circuits OPTIONS requests with a 200 CORS response.
"""

import json

# ---------------------------------------------------------------------------
# CORS configuration
# ---------------------------------------------------------------------------

# Replace the placeholder with the actual CloudFront domain after deployment.
ALLOWED_ORIGINS: list[str] = [
    "https://d1tqd930o6k2ru.cloudfront.net",
]


# ---------------------------------------------------------------------------
# Response builder
# ---------------------------------------------------------------------------

def build_response(status_code: int, body: dict, origin: str = "") -> dict:
    """Construct an API Gateway Lambda Proxy response.

    Args:
        status_code: HTTP status code (e.g. 200, 201, 400, 500).
        body: Response payload. Serialised to JSON via ``json.dumps``.
        origin: The ``Origin`` header value from the incoming request.
                If it matches an entry in ``ALLOWED_ORIGINS`` it is echoed back;
                otherwise ``ALLOWED_ORIGINS[0]`` is used as a safe fallback.

    Returns:
        A dict with ``statusCode``, ``headers``, and ``body`` keys that API
        Gateway can forward directly to the client.
    """
    allow_origin = origin if origin in ALLOWED_ORIGINS else ALLOWED_ORIGINS[0]
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": allow_origin,
            "Access-Control-Allow-Credentials": "true",
            "Access-Control-Allow-Methods": "*",
            "Access-Control-Allow-Headers": "*",
        },
        "body": json.dumps(body, default=str),
    }


# ---------------------------------------------------------------------------
# Preflight handler
# ---------------------------------------------------------------------------

def handle_preflight(event: dict) -> "dict | None":
    """Handle HTTP OPTIONS preflight requests.

    Checks whether the incoming Lambda event represents a CORS preflight
    (``httpMethod == "OPTIONS"``). If so, returns a ``200`` response that
    includes all necessary CORS headers so the browser can proceed with the
    actual request.

    Args:
        event: The raw API Gateway event dict received by the Lambda handler.

    Returns:
        A ``build_response(200, {})`` dict when the method is ``OPTIONS``,
        or ``None`` for any other HTTP method (caller should continue with
        normal handler logic).
    """
    if event.get("httpMethod") == "OPTIONS":
        origin = (event.get("headers") or {}).get("origin", "")
        return build_response(200, {}, origin)
    return None


# ---------------------------------------------------------------------------
# Input validation helpers
# ---------------------------------------------------------------------------

def require_fields(data: dict, fields: list[str]) -> None:
    """Validate that all required fields are present and non-null in *data*.

    Iterates over *fields* and raises ``KeyError`` for the first field that is
    either absent from *data* or whose value is ``None``.

    Args:
        data: The input dictionary to validate (typically a parsed request body).
        fields: Sequence of field names that must be present and non-null.

    Raises:
        KeyError: If a required field is missing or ``None``.

    Example::

        body = {"title": "My task", "user_id": 42}
        require_fields(body, ["title", "user_id"])  # OK

        body = {"title": "My task"}
        require_fields(body, ["title", "user_id"])  # raises KeyError
    """
    for field in fields:
        if field not in data or data[field] is None:
            raise KeyError(f"Missing required field: '{field}'")


def require_types(data: dict, schema: dict[str, type]) -> None:
    """Validate that fields present in *data* match the expected types in *schema*.

    Only checks fields that already exist in *data*; missing fields are not
    validated here (use :func:`require_fields` for presence checks).

    Args:
        data: The input dictionary whose values will be type-checked.
        schema: Mapping of field name → expected Python type.

    Raises:
        TypeError: If a field's value is not an instance of the expected type.

    Example::

        body = {"title": "My task", "priority": 2}
        require_types(body, {"title": str, "priority": int})  # OK

        body = {"title": 123}
        require_types(body, {"title": str})  # raises TypeError
    """
    for field, expected_type in schema.items():
        if field in data and not isinstance(data[field], expected_type):
            raise TypeError(
                f"Field '{field}' must be {expected_type.__name__},"
                f" got {type(data[field]).__name__}"
            )
