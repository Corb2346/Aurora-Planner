# Design Document: Migración de Aurora Planner a AWS

## Overview

Este documento describe el diseño técnico para migrar Aurora Planner de un entorno de desarrollo local (FastAPI + SQLite + Vite dev server) a una arquitectura serverless en AWS. El objetivo es reemplazar el servidor FastAPI/Uvicorn con siete funciones Lambda independientes —una por endpoint— detrás de API Gateway REST, migrar la base de datos de SQLite a RDS PostgreSQL, y servir el frontend estático desde S3 + CloudFront.

La arquitectura resultante elimina la necesidad de un servidor permanente, reduce costos operativos mediante el modelo de pago por invocación de Lambda, y permite escalar cada función de forma independiente. Los módulos compartidos (`database.py`, `models.py`, `security.py`, `agent.py`) se empaquetan en un Lambda Layer reutilizable, evitando duplicación de código entre funciones.

**Decisiones de diseño clave:**

- **Sin FastAPI en producción**: Cada Lambda procesa directamente el evento de API Gateway (dict Python), sin intermediario ASGI (Mangum). Esto reduce la superficie de dependencias y el cold start time.
- **Lambda Layer para módulos compartidos**: Los cuatro módulos del backend actual más las librerías comunes (pg8000, bcrypt, cryptography, boto3, google-genai) se empaquetan en un Layer, adjunto a las siete Lambdas.
- **Secrets Manager como única fuente de configuración**: No se utilizan variables de entorno Lambda para secretos; todos los valores sensibles se leen de Secrets Manager en el cold start y se cachean en memoria durante el ciclo de vida del contenedor.
- **PostgreSQL con pg8000**: Driver puro Python, compatible con Lambda sin binarios nativos adicionales. La URL de conexión incluye el prefijo `postgresql+pg8000://`.

---

## Architecture

```mermaid
graph TB
    subgraph "Frontend (Static)"
        CF[CloudFront Distribution]
        S3[S3 Bucket<br/>aurora-planner-frontend]
        CF -->|OAC| S3
    end

    subgraph "User"
        Browser[Browser / React App]
    end

    Browser -->|HTTPS| CF
    Browser -->|HTTPS + CORS| APIGW

    subgraph "API Layer"
        APIGW[API Gateway REST API<br/>aurora-planner-api]
    end

    subgraph "Compute - Lambda Functions"
        L1[register_user<br/>POST /auth/register/]
        L2[login_user<br/>POST /auth/login/]
        L3[create_task<br/>POST /tasks/]
        L4[get_tasks<br/>GET /tasks/]
        L5[get_task<br/>GET /tasks/{task_id}]
        L6[delete_task<br/>DELETE /tasks/{task_id}]
        L7[create_task_from_ai<br/>POST /tasks/ai/]
    end

    subgraph "Lambda Layer"
        LL[aurora-shared-layer<br/>database.py · models.py<br/>security.py · agent.py<br/>+ librerías Python]
    end

    APIGW --> L1 & L2 & L3 & L4 & L5 & L6 & L7
    LL -.->|adjunto a| L1 & L2 & L3 & L4 & L5 & L6 & L7

    subgraph "Data & Secrets"
        RDS[(RDS PostgreSQL<br/>aurora-planner-db)]
        SM[Secrets Manager<br/>DATABASE_URL<br/>ENCRYPTION_KEY<br/>GEMINI_API_KEY]
    end

    L1 & L2 & L3 & L4 & L5 & L6 & L7 --> RDS
    L1 & L2 & L3 & L4 & L5 & L6 & L7 --> SM
    L7 -->|Gemini API| GeminiAPI[Google Gemini API<br/>gemini-2.5-flash]

    subgraph "Observability"
        CW[CloudWatch Logs<br/>/aws/lambda/*]
    end

    L1 & L2 & L3 & L4 & L5 & L6 & L7 --> CW
```

### Flujo de Request (ejemplo: `create_task`)

```mermaid
sequenceDiagram
    participant Browser
    participant CloudFront
    participant APIGW as API Gateway
    participant Lambda as Lambda create_task
    participant SM as Secrets Manager
    participant RDS

    Browser->>CloudFront: GET /index.html
    CloudFront->>Browser: React App (static)

    Browser->>APIGW: POST /tasks/?user_id=xxx<br/>{ title, start_time, ... }
    APIGW->>Lambda: event{ httpMethod, body, queryStringParameters }

    alt Cold Start
        Lambda->>SM: get_secret_value("aurora/production")
        SM-->>Lambda: { DATABASE_URL, ENCRYPTION_KEY, GEMINI_API_KEY }
        Lambda->>Lambda: Inicializar engine SQLAlchemy + Fernet
    end

    Lambda->>Lambda: Parsear body JSON
    Lambda->>Lambda: encrypt_text(title), encrypt_text(notes)
    Lambda->>RDS: INSERT INTO activities (...)
    RDS-->>Lambda: Activity row creada
    Lambda->>Lambda: Construir TaskResponse (con plaintext)
    Lambda-->>APIGW: { statusCode: 201, headers: {...CORS}, body: JSON }
    APIGW-->>Browser: HTTP 201 + JSON
```

---

## Components and Interfaces

### Lambda Handlers

Cada función Lambda tiene su propio archivo handler. El patrón de estructura es idéntico para todas:

```python
# Estructura de cada handler (ej. lambdas/create_task/handler.py)
import json
from shared_init import get_db_session, fernet  # de la capa compartida

ALLOWED_ORIGINS = ["https://<distribution-id>.cloudfront.net"]

def build_response(status_code: int, body: dict, origin: str = "") -> dict:
    """Construye la respuesta con formato API Gateway."""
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

def handler(event: dict, context) -> dict:
    origin = (event.get("headers") or {}).get("origin", "")
    # 1. Parsear body
    # 2. Validar campos
    # 3. Ejecutar lógica de negocio
    # 4. Retornar build_response(...)
```

#### Interfaces por Lambda

| Lambda | Método | Path | Input | Output |
|--------|--------|------|-------|--------|
| `register_user` | POST | `/auth/register/` | `body: {email, password}` | `201 {message, user_id}` / `400 {detail}` |
| `login_user` | POST | `/auth/login/` | `body: {email, password}` | `200 {message, user_id, email}` / `401 {detail}` |
| `create_task` | POST | `/tasks/` | `body: TaskCreate`, `qs: user_id` | `201 TaskResponse` / `422 {detail}` |
| `get_tasks` | GET | `/tasks/` | `qs: user_id` | `200 [TaskResponse]` |
| `get_task` | GET | `/tasks/{task_id}` | `pathParams: task_id` | `200 TaskResponse` / `404 {detail}` |
| `delete_task` | DELETE | `/tasks/{task_id}` | `pathParams: task_id` | `204` / `404 {detail}` |
| `create_task_from_ai` | POST | `/tasks/ai/` | `body: {prompt}`, `qs: user_id` | `201 TaskResponse` / `400 {detail}` |

### Lambda Layer: `aurora-shared-layer`

El Layer contiene:

```
aurora-shared-layer/
└── python/
    ├── database.py       # SQLAlchemy engine factory (adaptado para PostgreSQL + Secrets Manager)
    ├── models.py         # SQLAlchemy ORM + Pydantic schemas (sin cambios)
    ├── security.py       # bcrypt + Fernet (adaptado para leer ENCRYPTION_KEY de SM)
    ├── agent.py          # Gemini client (adaptado para leer GEMINI_API_KEY de SM)
    ├── shared_init.py    # Módulo de inicialización cold start: carga secretos y crea singletons
    ├── pg8000/           # Driver PostgreSQL puro Python
    ├── bcrypt/
    ├── cryptography/
    ├── boto3/
    ├── botocore/
    └── google_genai/
```

**`shared_init.py`** — Módulo central de inicialización (cold start):

```python
import json, boto3, os
from cryptography.fernet import Fernet

# Variables de módulo — se inicializan una sola vez en el cold start
_secrets: dict | None = None
_fernet: Fernet | None = None

def _load_secrets() -> dict:
    """Carga secretos desde Secrets Manager. Se ejecuta solo en cold start."""
    global _secrets
    if _secrets is not None:
        return _secrets
    try:
        client = boto3.client("secretsmanager", region_name=os.environ["AWS_REGION"])
        response = client.get_secret_value(SecretId="aurora/production")
        _secrets = json.loads(response["SecretString"])
    except Exception as e:
        # Log y re-raise; el handler captura y retorna 500
        raise RuntimeError(f"No se pudo cargar secretos: {e}")
    return _secrets

def get_fernet() -> Fernet:
    """Retorna la instancia singleton de Fernet."""
    global _fernet
    if _fernet is None:
        secrets = _load_secrets()
        _fernet = Fernet(secrets["ENCRYPTION_KEY"].encode())
    return _fernet

def get_secrets() -> dict:
    return _load_secrets()
```

### API Gateway REST API

- Un recurso por path: `/auth/register`, `/auth/login`, `/tasks`, `/tasks/{task_id}`, `/tasks/ai`
- Integración: Lambda Proxy (pasa el evento completo al handler)
- CORS habilitado a nivel de API Gateway como respaldo, pero cada Lambda retorna sus propias cabeceras CORS (necesario para Lambda Proxy con credenciales)
- Stage: `prod`

### RDS PostgreSQL

- Engine: PostgreSQL 15.x
- Instance class: `db.t3.micro` (suficiente para la carga inicial)
- Multi-AZ: No (entorno inicial; habilitar para producción crítica)
- Storage: 20 GB gp2
- VPC: misma VPC que las Lambdas
- Security Group: permite tráfico TCP/5432 desde el Security Group de las Lambdas

### S3 + CloudFront

- S3 Bucket: acceso público completamente bloqueado; acceso únicamente via CloudFront OAC
- CloudFront: HTTPS obligatorio, HTTP redirigido a HTTPS
- Custom error responses: 403 → `/index.html` (200), 404 → `/index.html` (200)
- Cache: assets con hash en nombre (`/assets/*.js`, `*.css`) con TTL largo; `index.html` con TTL 0 / `Cache-Control: no-cache`

---

## Data Models

### Esquema PostgreSQL

Las tablas son idénticas al esquema actual de SQLite (ya definidas en `models.py`), con la única diferencia de que PostgreSQL se usa como motor:

```sql
CREATE TABLE users (
    id          VARCHAR(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
    email       VARCHAR     NOT NULL UNIQUE,
    password_hash VARCHAR   NOT NULL,
    created_at  TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE activities (
    id               VARCHAR(36) PRIMARY KEY DEFAULT gen_random_uuid()::text,
    user_id          VARCHAR(36) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title            VARCHAR     NOT NULL,       -- Cifrado con Fernet
    description      TEXT,                       -- Cifrado con Fernet (nullable)
    start_time       TIMESTAMPTZ NOT NULL,
    end_time         TIMESTAMPTZ NOT NULL,
    prep_time_mins   INTEGER     DEFAULT 0,
    wrap_up_time_mins INTEGER    DEFAULT 0,
    actual_duration  INTEGER,
    is_fixed         BOOLEAN     DEFAULT FALSE,
    priority         INTEGER     DEFAULT 3,
    created_at       TIMESTAMPTZ DEFAULT NOW()
);
```

### Secreto en Secrets Manager

```json
// SecretId: "aurora/production"
{
    "DATABASE_URL": "postgresql+pg8000://aurora_user:password@aurora-db.xxxx.us-east-1.rds.amazonaws.com:5432/aurora_planner",
    "ENCRYPTION_KEY": "<base64-url-safe-32-bytes-fernet-key>",
    "GEMINI_API_KEY": "<google-gemini-api-key>"
}
```

### Eventos API Gateway → Lambda

**Estructura de event (Lambda Proxy Integration):**

```python
event = {
    "httpMethod": "POST",
    "path": "/tasks/",
    "pathParameters": {"task_id": "uuid-string"},  # None si no hay path params
    "queryStringParameters": {"user_id": "uuid"},   # None si no hay query params
    "headers": {
        "Content-Type": "application/json",
        "origin": "https://xxxx.cloudfront.net"
    },
    "body": '{"title": "...", "start_time": "...", ...}',  # String JSON
    "isBase64Encoded": False
}
```

**Estructura de respuesta Lambda → API Gateway:**

```python
{
    "statusCode": 201,
    "headers": {
        "Content-Type": "application/json",
        "Access-Control-Allow-Origin": "https://xxxx.cloudfront.net",
        "Access-Control-Allow-Credentials": "true",
        "Access-Control-Allow-Methods": "*",
        "Access-Control-Allow-Headers": "*"
    },
    "body": '{"id": "...", "title": "...", ...}'  # JSON string
}
```

### Variable de entorno del Frontend

```bash
# front/.env.production
VITE_API_URL=https://<api-id>.execute-api.<region>.amazonaws.com/prod
```

```typescript
// Constante de módulo en cada componente que hace fetch
const API_BASE = import.meta.env.VITE_API_URL ?? 'http://127.0.0.1:8000';
```

---

## Correctness Properties

*Una propiedad es una característica o comportamiento que debe ser cierto en todas las ejecuciones válidas del sistema — esencialmente, una declaración formal sobre lo que el software debe hacer. Las propiedades sirven como puente entre las especificaciones legibles por humanos y las garantías de correctitud verificables automáticamente.*

### Property 1: Formato de respuesta Lambda

*Para cualquier* evento de API Gateway válido procesado por cualquiera de las siete Lambda Functions, la respuesta retornada SHALL contener exactamente las claves `statusCode` (entero), `headers` (diccionario que incluye `Content-Type: application/json` y `Access-Control-Allow-Origin`), y `body` (string JSON válido deserializable).

**Validates: Requirements 1.4**

### Property 2: Rechazo de body JSON inválido

*Para cualquier* string que no sea JSON válido enviado como body a cualquier Lambda que espera body (register_user, login_user, create_task, create_task_from_ai), la Lambda SHALL retornar `statusCode` 400 con un `body` JSON que contiene la clave `detail`.

**Validates: Requirements 1.5**

### Property 3: Rechazo de campos obligatorios ausentes o inválidos

*Para cualquier* body JSON que omita campos obligatorios (ej. `email` en register, `title` en create_task) o que contenga valores de tipo incorrecto, la Lambda SHALL retornar `statusCode` 422 con un `body` JSON que contiene la clave `detail`.

**Validates: Requirements 1.6**

### Property 4: Round-trip de cifrado de tareas

*Para cualquier* string de texto plano usado como título o notas de una tarea, el resultado de `decrypt_text(encrypt_text(text))` SHALL ser igual al texto original. Esto garantiza que los datos cifrados almacenados en RDS pueden recuperarse íntegramente.

**Validates: Requirements 3.5, 8.1, 8.2**

### Property 5: Idempotencia del cold start (caché de secretos)

*Para cualquier* secuencia de invocaciones Lambda dentro del mismo proceso (mismo contenedor), los secretos de Secrets Manager SHALL recuperarse exactamente una vez (en el cold start), sin llamadas adicionales a `boto3.get_secret_value` en invocaciones subsiguientes.

**Validates: Requirements 3.3, 8.4**

### Property 6: Engine SQLAlchemy sin connect_args de SQLite para PostgreSQL

*Para cualquier* `DATABASE_URL` que comience con el prefijo `postgresql`, el engine de SQLAlchemy SHALL crearse sin el argumento `connect_args={"check_same_thread": False}`, que es exclusivo de SQLite.

**Validates: Requirements 2.5**

### Property 7: Preflight OPTIONS retorna CORS válido

*Para cualquier* origen incluido en la lista de `ALLOWED_ORIGINS`, una solicitud `OPTIONS` a cualquiera de las siete Lambdas SHALL retornar `statusCode` 200 con el header `Access-Control-Allow-Origin` configurado con ese origen exacto.

**Validates: Requirements 5.4**

### Property 8: Persistencia y recuperación de tareas (round-trip)

*Para cualquier* tarea creada mediante `create_task` con un `user_id` válido, una llamada subsiguiente a `get_tasks` con el mismo `user_id` SHALL incluir en su respuesta una tarea con el mismo `title` y `notes` en texto plano (descifrados), preservando todos los campos.

**Validates: Requirements 8.2**

---

## Error Handling

### Estrategia de manejo de errores por capa

**Capa de parsing (event → request):**
- `event["body"]` ausente o no deserializable como JSON → `400 {detail: "Invalid JSON body"}`
- Campos obligatorios ausentes o tipo incorrecto → `422 {detail: "<descripción de campos inválidos>"}`
- `event["pathParameters"]` ausente cuando se esperaba → `400`

**Capa de negocio:**
- Email ya registrado → `400 {detail: "El correo electrónico ya está registrado."}`
- Credenciales incorrectas → `401 {detail: "Correo electrónico o contraseña incorrectos."}`
- Task no encontrada → `404 {detail: "Task not found"}`
- Fecha en el pasado (AI task) → `400 {detail: "No es posible programar una actividad en una fecha o hora pasada."}`
- Error de Gemini API → `500 {detail: "<mensaje del error>"}`

**Capa de infraestructura:**
- Secrets Manager inaccesible (permisos o secreto inexistente) → log en CloudWatch + `500 {detail: "Internal configuration error"}`
- `DATABASE_URL` no disponible → log en CloudWatch + `500`
- Error de conexión a RDS → log en CloudWatch + `500`
- Descifrado falla para un campo → retornar `"[Error de Descifrado]"` solo para ese campo, sin interrumpir la respuesta completa

### Patrón de wrapping en cada handler

```python
def handler(event: dict, context) -> dict:
    origin = (event.get("headers") or {}).get("origin", "")
    try:
        # 1. Cargar secretos (cold start o caché)
        secrets = get_secrets()
    except RuntimeError as e:
        print(f"ERROR [secrets]: {e}")
        return build_response(500, {"detail": "Internal configuration error"}, origin)

    try:
        body_str = event.get("body") or "{}"
        body = json.loads(body_str)
    except json.JSONDecodeError as e:
        return build_response(400, {"detail": f"Invalid JSON body: {e}"}, origin)

    try:
        # Lógica de negocio
        ...
        return build_response(201, result, origin)
    except ValueError as e:
        return build_response(400, {"detail": str(e)}, origin)
    except KeyError as e:
        return build_response(422, {"detail": f"Missing required field: {e}"}, origin)
    except Exception as e:
        print(f"ERROR [handler]: {e}")
        return build_response(500, {"detail": "Internal server error"}, origin)
```

### Logging

Todos los errores se imprimen a stdout (que Lambda redirige automáticamente a CloudWatch Logs en `/aws/lambda/<function-name>`). El formato incluye el nivel (`ERROR`, `INFO`) y contexto suficiente para diagnóstico.

---

## Testing Strategy

### Herramienta de Property-Based Testing

Se utilizará **Hypothesis** (Python) como librería de PBT, configurada para un mínimo de 100 iteraciones por propiedad.

```bash
pip install hypothesis pytest pytest-mock
```

### Estructura de tests

```
back/tests/
├── conftest.py              # Fixtures: mock de boto3, engine SQLite in-memory para unit tests
├── test_properties.py       # Tests de propiedades (Hypothesis)
├── test_examples.py         # Tests de ejemplo (pytest)
└── test_integration.py      # Tests de integración (requieren RDS real o contenedor)
```

### Tests de Propiedades (Hypothesis)

**Property 1 & 2 & 3 — Formato de respuesta y validación de inputs:**

```python
# Feature: aws-migration, Property 1: Formato de respuesta Lambda
# Feature: aws-migration, Property 2: Rechazo de body JSON inválido
# Feature: aws-migration, Property 3: Rechazo de campos obligatorios ausentes
from hypothesis import given, settings
from hypothesis import strategies as st

@given(st.text())
@settings(max_examples=100)
def test_invalid_json_body_returns_400(invalid_body):
    """Para cualquier string que no sea JSON válido, retornar 400."""
    try:
        json.loads(invalid_body)
        assume(False)  # Saltar strings que sí son JSON válido
    except json.JSONDecodeError:
        pass
    event = {"body": invalid_body, "headers": {}, "queryStringParameters": {}}
    response = create_task_handler(event, None)
    assert response["statusCode"] == 400
    assert "detail" in json.loads(response["body"])
```

**Property 4 — Round-trip de cifrado:**

```python
# Feature: aws-migration, Property 4: Round-trip de cifrado de tareas
@given(st.text(min_size=1))
@settings(max_examples=200)
def test_encrypt_decrypt_roundtrip(text):
    """Para cualquier texto plano, encrypt luego decrypt debe recuperar el original."""
    fernet = get_test_fernet()
    encrypted = encrypt_text_with(fernet, text)
    decrypted = decrypt_text_with(fernet, encrypted)
    assert decrypted == text
```

**Property 5 — Idempotencia del cold start:**

```python
# Feature: aws-migration, Property 5: Idempotencia del cold start
def test_secrets_loaded_once(mocker):
    """Secrets Manager debe llamarse exactamente una vez en múltiples invocaciones."""
    mock_boto = mocker.patch("shared_init.boto3.client")
    mock_client = mock_boto.return_value
    mock_client.get_secret_value.return_value = {"SecretString": json.dumps(TEST_SECRETS)}
    
    # Reset global state
    import shared_init
    shared_init._secrets = None
    
    # Invocar múltiples veces
    for _ in range(10):
        shared_init.get_secrets()
    
    assert mock_client.get_secret_value.call_count == 1
```

**Property 6 — Engine sin connect_args SQLite para PostgreSQL:**

```python
# Feature: aws-migration, Property 6: Engine SQLAlchemy sin connect_args de SQLite para PostgreSQL
@given(st.from_regex(r'postgresql(\+pg8000)?://\w+:\w+@[\w.]+/\w+', fullmatch=True))
@settings(max_examples=100)
def test_postgresql_engine_no_sqlite_connect_args(db_url):
    """Para cualquier DATABASE_URL PostgreSQL, el engine no debe tener check_same_thread."""
    with patch("database.create_engine") as mock_engine:
        create_engine_for_url(db_url)
        call_kwargs = mock_engine.call_args[1] if mock_engine.call_args else {}
        connect_args = call_kwargs.get("connect_args", {})
        assert "check_same_thread" not in connect_args
```

**Property 7 — Preflight CORS:**

```python
# Feature: aws-migration, Property 7: Preflight OPTIONS retorna CORS válido
@given(st.sampled_from(ALLOWED_ORIGINS))
@settings(max_examples=100)
def test_options_preflight_returns_cors_headers(origin):
    """Para cualquier origen válido, OPTIONS debe retornar 200 con CORS correcto."""
    event = {
        "httpMethod": "OPTIONS",
        "headers": {"origin": origin},
        "body": None,
        "queryStringParameters": None,
        "pathParameters": None,
    }
    response = any_lambda_handler(event, None)
    assert response["statusCode"] == 200
    assert response["headers"]["Access-Control-Allow-Origin"] == origin
```

**Property 8 — Round-trip de persistencia de tareas:**

```python
# Feature: aws-migration, Property 8: Persistencia y recuperación de tareas (round-trip)
@given(
    title=st.text(min_size=1, max_size=200),
    notes=st.one_of(st.none(), st.text(max_size=500))
)
@settings(max_examples=100)
def test_task_create_get_roundtrip(title, notes, db_session):
    """Para cualquier tarea creada, get_tasks debe retornar el mismo título y notas."""
    fernet = get_test_fernet()
    task = create_task_in_db(db_session, fernet, title, notes, user_id="test-user")
    tasks = get_tasks_from_db(db_session, fernet, user_id="test-user")
    matching = [t for t in tasks if t["id"] == str(task.id)]
    assert len(matching) == 1
    assert matching[0]["title"] == title
    assert matching[0]["notes"] == notes
```

### Tests de Ejemplo (pytest)

- `test_register_user_duplicate_email()` → espera 400
- `test_login_invalid_credentials()` → espera 401
- `test_get_task_not_found()` → espera 404
- `test_secrets_manager_failure_returns_500()` → mock boto3 lanzando excepción
- `test_decrypt_corrupted_data_returns_placeholder()` → espera `"[Error de Descifrado]"`
- `test_create_tables_on_cold_start()` → verifica que `Base.metadata.create_all()` se llama

### Tests de Integración

- Conectividad a RDS PostgreSQL real (requiere `DATABASE_URL` configurado)
- Flujo completo de registro + login + crear tarea + listar tareas
- Verificación de CORS con dominio CloudFront real

### Tests de Smoke (post-deployment)

- Los siete Lambda handlers existen y son importables
- Los timeouts están configurados correctamente en la definición Lambda
- Los secretos `GEMINI_API_KEY`, `ENCRYPTION_KEY` y `DATABASE_URL` existen en Secrets Manager
- El rol IAM de las Lambdas tiene los permisos necesarios (`secretsmanager:GetSecretValue`, `logs:CreateLogGroup`, `logs:PutLogEvents`)
- S3 Bucket tiene acceso público bloqueado
- CloudFront tiene `ViewerProtocolPolicy: redirect-to-https`
- CloudFront tiene custom error responses para 403 y 404
