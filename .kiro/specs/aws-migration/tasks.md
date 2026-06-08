# Implementation Plan: Migración de Aurora Planner a AWS

## Overview

Migración del backend FastAPI/SQLite al conjunto de siete Lambda Functions independientes detrás de API Gateway, con base de datos RDS PostgreSQL, gestión de secretos via Secrets Manager, y el frontend estático en S3 + CloudFront. Los módulos compartidos se empaquetan en un Lambda Layer reutilizable.

**Nota estructural:** Todo el código AWS vive en `back_aws_planner/` (carpeta nueva, independiente de `back/` que permanece intacta). Cada Lambda se despliega como imagen Docker (Lambda container image) para garantizar portabilidad y reproducibilidad del entorno Python x86_64.

## Tasks

- [x] 1. Preparar estructura del proyecto y módulos compartidos (Lambda Layer)
  - [x] 1.1 Crear estructura de directorios del proyecto AWS
    - Crear `back_aws_planner/lambdas/` con subdirectorios para cada función: `register_user/`, `login_user/`, `create_task/`, `get_tasks/`, `get_task/`, `delete_task/`, `create_task_from_ai/`
    - Cada subdirectorio de Lambda debe contener: `handler.py`, `Dockerfile`, `requirements.txt`
    - Crear `back_aws_planner/layer/python/` para los módulos compartidos del Lambda Layer
    - Crear `back_aws_planner/tests/` con `conftest.py`, `test_properties.py`, `test_examples.py`
    - Crear `back_aws_planner/shared/` con los módulos Python compartidos (se montarán en las imágenes)
    - _Requirements: 1.1, 7.4_

  - [x] 1.2 Adaptar `database.py` para PostgreSQL y Secrets Manager
    - Tomar `back/database.py` como base; NO modificar el original
    - Modificar la copia para leer `DATABASE_URL` desde Secrets Manager en lugar de variables de entorno locales
    - Eliminar `connect_args={"check_same_thread": False}` cuando la URL sea PostgreSQL
    - Implementar `create_engine_for_url(db_url: str)` que detecta el prefijo de la URL y construye el engine correcto
    - Llamar `Base.metadata.create_all()` durante la inicialización
    - Copiar el archivo adaptado a `back_aws_planner/layer/python/database.py`
    - _Requirements: 2.2, 2.3, 2.5_

  - [x] 1.3 Adaptar `security.py` y `agent.py` para leer secretos desde Secrets Manager
    - Tomar `back/security.py` y `back/agent.py` como base; NO modificar los originales
    - Modificar `security.py` para recibir `ENCRYPTION_KEY` como parámetro en lugar de leerlo de variables de entorno
    - Modificar `agent.py` para recibir `GEMINI_API_KEY` como parámetro
    - Copiar ambos archivos adaptados a `back_aws_planner/layer/python/`
    - _Requirements: 3.2, 3.5, 8.4_

  - [x] 1.4 Crear `shared_init.py` en el Lambda Layer
    - Implementar `_load_secrets()` con caché de módulo (`_secrets: dict | None = None`)
    - Implementar `get_fernet() -> Fernet` como singleton usando `ENCRYPTION_KEY` de Secrets Manager
    - Implementar `get_secrets() -> dict` que llama a `_load_secrets()`
    - Implementar `get_db_session()` que inicializa el engine de SQLAlchemy usando `DATABASE_URL` de Secrets Manager
    - Colocar en `back_aws_planner/layer/python/shared_init.py`
    - _Requirements: 3.2, 3.3, 3.5, 8.4_

  - [ ]* 1.5 Escribir property test: Propiedad 5 — Idempotencia del cold start
    - **Property 5: Idempotencia del cold start (caché de secretos)**
    - **Validates: Requirements 3.3, 8.4**
    - Mockear `boto3.client` para registrar llamadas a `get_secret_value`
    - Invocar `get_secrets()` múltiples veces en el mismo proceso y verificar que `get_secret_value` se llame exactamente una vez
    - Añadir fixture en `conftest.py` para resetear `shared_init._secrets = None` antes de cada test

  - [ ]* 1.6 Escribir property test: Propiedad 6 — Engine SQLAlchemy sin connect_args de SQLite
    - **Property 6: Engine SQLAlchemy sin connect_args de SQLite para PostgreSQL**
    - **Validates: Requirements 2.5**
    - Usar `@given(st.from_regex(r'postgresql(\+pg8000)?://\w+:\w+@[\w.]+/\w+', fullmatch=True))` para generar URLs PostgreSQL
    - Mockear `sqlalchemy.create_engine` y verificar que `connect_args` no contiene `check_same_thread`

- [x] 2. Implementar helper `build_response` y patrón de wrapping de errores
  - [x] 2.1 Crear módulo utilitario `back_aws_planner/layer/python/lambda_utils.py`
    - Implementar `build_response(status_code: int, body: dict, origin: str = "") -> dict`
    - Incluir constante `ALLOWED_ORIGINS` con el dominio CloudFront
    - Incluir manejo de origen: usar origin si está en `ALLOWED_ORIGINS`, sino usar el primero de la lista
    - Implementar `handle_preflight(event: dict) -> dict | None` que retorna respuesta 200 para `OPTIONS`
    - _Requirements: 1.4, 5.3, 5.4_

  - [ ]* 2.2 Escribir property test: Propiedad 1 — Formato de respuesta Lambda
    - **Property 1: Formato de respuesta Lambda**
    - **Validates: Requirements 1.4**
    - Usar `@given(st.integers(min_value=200, max_value=599), st.dictionaries(...), st.text())` para generar respuestas
    - Verificar que `build_response` siempre retorna un dict con `statusCode`, `headers` (incluyendo `Content-Type: application/json` y `Access-Control-Allow-Origin`), y `body` que es JSON válido

  - [ ]* 2.3 Escribir property test: Propiedad 7 — Preflight OPTIONS retorna CORS válido
    - **Property 7: Preflight OPTIONS retorna CORS válido**
    - **Validates: Requirements 5.4**
    - Usar `@given(st.sampled_from(ALLOWED_ORIGINS))` para generar orígenes válidos
    - Construir evento `OPTIONS` con el origen y verificar `statusCode == 200` y `Access-Control-Allow-Origin == origin`

- [x] 3. Implementar cifrado/descifrado y sus tests
  - [x] 3.1 Implementar funciones `encrypt_text` / `decrypt_text` en el Layer
    - Agregar a `back_aws_planner/layer/python/security.py` las funciones `encrypt_text(fernet: Fernet, text: str) -> str` y `decrypt_text(fernet: Fernet, ciphertext: str) -> str`
    - Implementar manejo de error en `decrypt_text`: retornar `"[Error de Descifrado]"` si falla la desencriptación
    - _Requirements: 8.1, 8.2, 8.3_

  - [ ]* 3.2 Escribir property test: Propiedad 4 — Round-trip de cifrado
    - **Property 4: Round-trip de cifrado de tareas**
    - **Validates: Requirements 3.5, 8.1, 8.2**
    - Usar `@given(st.text(min_size=1))` con `@settings(max_examples=200)`
    - Crear una instancia Fernet de prueba en `conftest.py`
    - Verificar que `decrypt_text(fernet, encrypt_text(fernet, text)) == text` para cualquier texto

  - [ ]* 3.3 Escribir tests de ejemplo para descifrado de datos corruptos
    - Verificar que `decrypt_text` con datos corruptos retorna `"[Error de Descifrado]"` sin lanzar excepción
    - _Requirements: 8.3_

- [x] 4. Implementar Lambda handlers de autenticación
  - [x] 4.1 Implementar `back_aws_planner/lambdas/register_user/handler.py`
    - Extraer `email` y `password` del body JSON con manejo de errores 400/422
    - Verificar email único; retornar 400 si ya existe con mensaje en español
    - Hash de password con bcrypt, persistir en RDS via `get_db_session()`
    - Retornar 201 con `{message, user_id}` usando `build_response`
    - Timeout configurado: 10 segundos
    - Incluir `Dockerfile` basado en `public.ecr.aws/lambda/python:3.12` con `COPY` de los módulos compartidos desde `back_aws_planner/layer/python/`
    - _Requirements: 1.1, 1.2, 1.4, 1.5, 1.6, 1.8_

  - [x] 4.2 Implementar `back_aws_planner/lambdas/login_user/handler.py`
    - Extraer `email` y `password` del body JSON con manejo de errores 400/422
    - Verificar credenciales con bcrypt; retornar 401 si incorrectas con mensaje en español
    - Retornar 200 con `{message, user_id, email}` usando `build_response`
    - Timeout configurado: 10 segundos
    - Incluir `Dockerfile` basado en `public.ecr.aws/lambda/python:3.12`
    - _Requirements: 1.1, 1.2, 1.4, 1.5, 1.6, 1.8_

  - [ ]* 4.3 Escribir tests de ejemplo para autenticación
    - `test_register_user_duplicate_email()` → espera 400 con `detail`
    - `test_login_invalid_credentials()` → espera 401 con `detail`
    - `test_register_user_missing_fields()` → espera 422 con `detail`
    - _Requirements: 1.5, 1.6_

- [x] 5. Implementar Lambda handlers de tareas (CRUD)
  - [x] 5.1 Implementar `back_aws_planner/lambdas/create_task/handler.py`
    - Extraer `user_id` de `queryStringParameters` y body JSON con manejo de errores 400/422
    - Cifrar `title` y `notes` con `get_fernet()` antes de persistir
    - Insertar en tabla `activities` via `get_db_session()` y retornar 201 con `TaskResponse` (texto en claro)
    - Incluir `Dockerfile` basado en `public.ecr.aws/lambda/python:3.12`
    - _Requirements: 1.1, 1.2, 1.4, 8.1_

  - [x] 5.2 Implementar `back_aws_planner/lambdas/get_tasks/handler.py`
    - Extraer `user_id` de `queryStringParameters`; retornar 400 si ausente
    - Consultar todas las actividades del usuario, descifrar `title` y `notes` con `get_fernet()`
    - Retornar 200 con lista `[TaskResponse]` usando `build_response`
    - Incluir `Dockerfile` basado en `public.ecr.aws/lambda/python:3.12`
    - _Requirements: 1.1, 1.2, 1.4, 8.2_

  - [x] 5.3 Implementar `back_aws_planner/lambdas/get_task/handler.py`
    - Extraer `task_id` de `pathParameters`; retornar 400 si ausente
    - Buscar actividad en RDS; retornar 404 si no existe
    - Descifrar campos y retornar 200 con `TaskResponse`
    - Incluir `Dockerfile` basado en `public.ecr.aws/lambda/python:3.12`
    - _Requirements: 1.1, 1.2, 1.4, 8.2_

  - [x] 5.4 Implementar `back_aws_planner/lambdas/delete_task/handler.py`
    - Extraer `task_id` de `pathParameters`; retornar 400 si ausente
    - Verificar existencia; retornar 404 si no existe
    - Eliminar de RDS y retornar 204 (body vacío)
    - Incluir `Dockerfile` basado en `public.ecr.aws/lambda/python:3.12`
    - _Requirements: 1.1, 1.2, 1.4_

  - [ ]* 5.5 Escribir property test: Propiedad 8 — Round-trip de persistencia de tareas
    - **Property 8: Persistencia y recuperación de tareas (round-trip)**
    - **Validates: Requirements 8.2**
    - Usar `@given(title=st.text(min_size=1, max_size=200), notes=st.one_of(st.none(), st.text(max_size=500)))` con `@settings(max_examples=100)`
    - Fixture `db_session` en `conftest.py` usando SQLite in-memory con los mismos modelos
    - Crear tarea con `create_task_in_db`, listar con `get_tasks_from_db`, verificar título y notas en texto claro

  - [ ]* 5.6 Escribir tests de ejemplo para CRUD de tareas
    - `test_get_task_not_found()` → espera 404 con `detail`
    - `test_create_task_missing_user_id()` → espera 400 con `detail`
    - `test_delete_task_not_found()` → espera 404 con `detail`
    - _Requirements: 1.5, 1.6_

- [x] 6. Implementar Lambda handler de tarea AI
  - [x] 6.1 Implementar `back_aws_planner/lambdas/create_task_from_ai/handler.py`
    - Extraer `prompt` del body JSON y `user_id` de `queryStringParameters`
    - Llamar a `agent.py` usando `GEMINI_API_KEY` de `get_secrets()`
    - Validar que la fecha/hora generada no sea pasada; retornar 400 si lo es con mensaje en español
    - Cifrar título y notas, persistir en RDS, retornar 201 con `TaskResponse`
    - Timeout configurado: 30 segundos
    - Manejar errores de Gemini API: retornar 500 con `detail`
    - Incluir `Dockerfile` basado en `public.ecr.aws/lambda/python:3.12`
    - _Requirements: 1.1, 1.7, 8.1_

  - [ ]* 6.2 Escribir tests de ejemplo para create_task_from_ai
    - `test_create_task_from_ai_past_date()` → mockear Gemini para retornar fecha pasada, esperar 400
    - `test_create_task_from_ai_gemini_failure()` → mockear Gemini para lanzar excepción, esperar 500
    - _Requirements: 1.5, 1.7_

- [ ] 7. Checkpoint — Verificar tests de propiedades y unitarios
  - Ejecutar `pytest back_aws_planner/tests/ -v` y asegurarse de que todos los tests pasen.
  - Verificar cobertura de las ocho propiedades del diseño.
  - Preguntar al usuario si surge alguna duda antes de continuar.

- [ ] 8. Implementar validación de inputs con tests de propiedades
  - [x] 8.1 Agregar función de validación de campos obligatorios en `lambda_utils.py`
    - Implementar `require_fields(data: dict, fields: list[str]) -> None` que lanza `KeyError` si falta algún campo
    - Implementar `require_types(data: dict, schema: dict[str, type]) -> None` que lanza `TypeError` para tipos incorrectos
    - Archivo ubicado en `back_aws_planner/layer/python/lambda_utils.py`
    - _Requirements: 1.6_

  - [ ]* 8.2 Escribir property test: Propiedad 2 — Rechazo de body JSON inválido
    - **Property 2: Rechazo de body JSON inválido**
    - **Validates: Requirements 1.5**
    - Usar `@given(st.text())` con `assume(not is_valid_json(s))` para filtrar strings válidos
    - Probar en los cuatro handlers que esperan body (register_user, login_user, create_task, create_task_from_ai)
    - Verificar `statusCode == 400` y `"detail" in json.loads(response["body"])`

  - [~]* 8.3 Escribir property test: Propiedad 3 — Rechazo de campos obligatorios ausentes o inválidos
    - **Property 3: Rechazo de campos obligatorios ausentes o inválidos**
    - **Validates: Requirements 1.6**
    - Usar `@given(st.fixed_dictionaries({...}).filter(lambda d: missing_required_field(d)))` para generar bodies incompletos
    - Verificar `statusCode == 422` y `"detail" in json.loads(response["body"])`

- [x] 9. Actualizar el frontend con variable de entorno `VITE_API_URL`
  - [x] 9.1 Reemplazar URLs hardcodeadas en los componentes React
    - En `AppLayout.tsx`, `TopBar.tsx`, `RegisterModal.tsx` y `AiTaskModal.tsx`: reemplazar todas las ocurrencias de `http://127.0.0.1:8000` con `const API_BASE = import.meta.env.VITE_API_URL ?? 'http://127.0.0.1:8000'`
    - Usar `API_BASE` como prefijo en todas las llamadas `fetch`
    - _Requirements: 6.1, 6.2, 6.4_

  - [x] 9.2 Crear `front/.env.production` con `VITE_API_URL`
    - Crear archivo `front/.env.production` con `VITE_API_URL=https://<api-id>.execute-api.<region>.amazonaws.com/prod`
    - Verificar que `npm run build` genera `dist/` con la URL correcta embebida
    - _Requirements: 4.4, 6.3_

- [x] 10. Crear archivos de configuración de infraestructura e IaC
  - [x] 10.1 Crear `back_aws_planner/template.yaml` (AWS SAM)
    - Definir cada una de las siete Lambda Functions con `PackageType: Image`, su `ImageUri`, timeout y rol IAM
    - Definir `AWS::Serverless::Api` con CORS habilitado y stage `prod`
    - Definir `AWS::IAM::Role` con permisos `secretsmanager:GetSecretValue`, `logs:CreateLogGroup` y `logs:PutLogEvents`
    - _Requirements: 1.8, 7.1, 7.3, 7.4_

  - [x] 10.2 Crear `back_aws_planner/DEPLOY.md` con pasos de despliegue
    - Documentar creación de RDS PostgreSQL (engine, clase `db.t3.micro`, VPC, security group)
    - Documentar creación del secreto `aurora/production` en Secrets Manager con los tres campos JSON
    - Documentar build y push de imágenes Docker a ECR (`docker build`, `docker tag`, `docker push`)
    - Documentar creación del S3 Bucket con acceso público bloqueado y la distribución CloudFront con OAC
    - Documentar custom error responses en CloudFront (403/404 → `index.html` con 200)
    - Documentar comandos `sam build` y `sam deploy`
    - _Requirements: 7.2_

- [ ] 11. Checkpoint final — Asegurar integración completa
  - Ejecutar `pytest back_aws_planner/tests/ -v` para confirmar que todos los tests (unitarios y de propiedades) pasan.
  - Verificar que `npm run build` en `front/` produce un `dist/` sin errores con `VITE_API_URL` configurado.
  - Preguntar al usuario si surge alguna duda antes de concluir.

## Notes

- Todo el código AWS nuevo vive en `back_aws_planner/`; la carpeta `back/` original permanece intacta.
- Cada Lambda se despliega como **imagen Docker** (`PackageType: Image`) basada en `public.ecr.aws/lambda/python:3.12`.
- Las tareas marcadas con `*` son opcionales y pueden omitirse para una iteración MVP más rápida.
- Cada tarea referencia los requisitos específicos para trazabilidad.
- Los checkpoints en tareas 7 y 11 aseguran validación incremental.
- Los property tests usan **Hypothesis** (`pip install hypothesis pytest pytest-mock`).
- Los tests de integración (conectividad real a RDS) requieren `DATABASE_URL` configurado y se ejecutan por separado.
- Las imágenes Docker se construyen localmente con `docker build` y se suben a ECR antes del `sam deploy`.

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1"] },
    { "id": 1, "tasks": ["1.2", "1.3"] },
    { "id": 2, "tasks": ["1.4", "3.1", "2.1"] },
    { "id": 3, "tasks": ["1.5", "1.6", "3.2", "3.3", "2.2", "2.3"] },
    { "id": 4, "tasks": ["4.1", "4.2", "5.1", "5.2", "5.3", "5.4", "8.1"] },
    { "id": 5, "tasks": ["4.3", "5.5", "5.6", "6.1", "8.2", "8.3"] },
    { "id": 6, "tasks": ["6.2", "9.1"] },
    { "id": 7, "tasks": ["9.2", "10.1", "10.2"] }
  ]
}
```
