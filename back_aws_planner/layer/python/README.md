# Lambda Layer — aurora-shared-layer

This directory contains the shared Python modules that are bundled into the
`aurora-shared-layer` Lambda Layer. All seven Lambda functions have this layer
attached, so any module placed here is importable directly inside a handler.

## Modules (populated in tasks 1.2 – 1.4 and 3.1)

| File | Description |
|------|-------------|
| `database.py` | SQLAlchemy engine factory adapted for PostgreSQL + Secrets Manager (task 1.2) |
| `models.py` | SQLAlchemy ORM models and Pydantic request/response schemas (task 1.2) |
| `security.py` | bcrypt password hashing and Fernet symmetric encryption (tasks 1.3, 3.1) |
| `agent.py` | Google Gemini client wrapper for AI task parsing (task 1.3) |
| `shared_init.py` | Cold-start initialisation: loads secrets, creates Fernet and DB singletons (task 1.4) |
| `lambda_utils.py` | `build_response`, `handle_preflight`, `require_fields` helpers (tasks 2.1, 8.1) |

## Third-party libraries

The following packages are also included in the layer (installed via pip into this
directory at build time):

- `pg8000` — pure-Python PostgreSQL driver
- `bcrypt` — password hashing
- `cryptography` — Fernet symmetric encryption
- `boto3` / `botocore` — AWS SDK (Secrets Manager, etc.)
- `google-genai` — Google Gemini API client
- `sqlalchemy` — ORM

## Usage

When building the layer ZIP or Docker image, install dependencies directly into
this directory:

```bash
pip install -r requirements-layer.txt -t back_aws_planner/layer/python/
```

AWS Lambda expects the ZIP to have the structure:

```
aurora-shared-layer.zip
└── python/
    ├── database.py
    ├── models.py
    └── ...
```
