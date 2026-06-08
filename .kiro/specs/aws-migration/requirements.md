# Requirements Document

## Introducción

Este documento describe los requisitos para migrar Aurora Planner de un entorno de desarrollo local a AWS. La aplicación actual consiste en un backend FastAPI con SQLite y un frontend React/Vite. La arquitectura objetivo despliega el backend como un conjunto de funciones Lambda individuales —una por endpoint— detrás de API Gateway, con una base de datos RDS PostgreSQL, y el frontend estático en S3 con distribución CloudFront. Cada Lambda implementa directamente su lógica de negocio procesando eventos de API Gateway sin intermediarios ASGI, compartiendo los módulos `database.py`, `models.py`, `security.py` y `agent.py` mediante un Lambda Layer reutilizable. Los secretos de configuración se migran a AWS Secrets Manager y las URLs hardcodeadas del frontend se reemplazan con variables de entorno de build.

## Glosario

- **API_Gateway**: El servicio de AWS API Gateway que actúa como punto de entrada HTTP para el conjunto de Lambda_Functions.
- **Aurora_Frontend**: La aplicación React/Vite de Aurora Planner desplegada como contenido estático.
- **CloudFront**: La distribución CDN de AWS que sirve el frontend desde S3 con HTTPS.
- **CORS_Config**: La configuración de cabeceras Cross-Origin Resource Sharing retornadas por cada Lambda_Function en sus respuestas HTTP.
- **Fernet_Cipher**: El módulo de cifrado simétrico de Aurora Planner que encripta títulos y notas de tareas con una clave almacenada en Secrets Manager.
- **Lambda_Functions**: El conjunto de siete funciones AWS Lambda independientes —`register_user`, `login_user`, `create_task`, `get_tasks`, `get_task`, `delete_task` y `create_task_from_ai`— cada una implementando directamente la lógica de negocio de su endpoint correspondiente procesando eventos de API Gateway sin FastAPI ni adaptador ASGI.
- **Lambda_Layer**: La capa de AWS Lambda que empaqueta los módulos compartidos `database.py`, `models.py`, `security.py` y `agent.py`, reutilizable por todas las Lambda_Functions.
- **RDS_Instance**: La instancia de Amazon RDS con motor PostgreSQL que reemplaza el archivo SQLite local.
- **S3_Bucket**: El bucket de Amazon S3 configurado para alojar y servir el build estático del frontend.
- **Secrets_Manager**: El servicio AWS Secrets Manager que almacena GEMINI_API_KEY, ENCRYPTION_KEY y DATABASE_URL.
- **VITE_API_URL**: La variable de entorno de build de Vite que contiene la URL base del API Gateway, reemplazando las URLs hardcodeadas `http://127.0.0.1:8000`.

---

## Requisitos

### Requisito 1: Funciones Lambda Individuales por Endpoint

**User Story:** Como desarrollador, quiero que cada endpoint del backend se implemente como una función Lambda independiente que procese directamente eventos de API Gateway, para eliminar la dependencia de FastAPI y Mangum en tiempo de ejecución y simplificar el despliegue y escalado de cada función por separado.

#### Criterios de Aceptación

1. THE Lambda_Functions SHALL implementarse como siete funciones Python independientes: `register_user` (POST /auth/register/), `login_user` (POST /auth/login/), `create_task` (POST /tasks/), `get_tasks` (GET /tasks/), `get_task` (GET /tasks/{task_id}), `delete_task` (DELETE /tasks/{task_id}) y `create_task_from_ai` (POST /tasks/ai/), cada una con su propio archivo handler.
2. WHEN API_Gateway enruta una solicitud HTTP a una Lambda_Function, THE Lambda_Function SHALL extraer path parameters desde `event["pathParameters"]`, query strings desde `event["queryStringParameters"]` y el cuerpo desde `event["body"]` del evento de API Gateway directamente, sin utilizar FastAPI ni ningún adaptador ASGI.
3. THE Lambda_Functions SHALL importar y utilizar los módulos compartidos `database.py`, `models.py`, `security.py` y `agent.py` provistos por Lambda_Layer, sin duplicar su código entre funciones.
4. WHEN una Lambda_Function completa su ejecución, THE Lambda_Function SHALL retornar un objeto Python con las claves `statusCode` (entero HTTP), `headers` (diccionario incluyendo `Content-Type: application/json` y las cabeceras CORS necesarias) y `body` (string JSON serializado).
5. IF el cuerpo de la solicitud recibido por una Lambda_Function no puede deserializarse como JSON válido, THEN THE Lambda_Function SHALL retornar una respuesta con `statusCode` 400 y un `body` JSON con la clave `detail` describiendo el error de parseo.
6. IF una Lambda_Function recibe un evento con parámetros obligatorios ausentes o con formato inválido, THEN THE Lambda_Function SHALL retornar una respuesta con `statusCode` 422 y un `body` JSON con la clave `detail` describiendo los campos inválidos.
7. THE Lambda_Function `create_task_from_ai` SHALL tener un timeout configurado de al menos 30 segundos para acomodar las llamadas a la API de Google Gemini, mientras que las demás Lambda_Functions SHALL tener un timeout mínimo de 10 segundos.
8. THE Lambda_Functions SHALL tener asignado un rol IAM con permisos de lectura sobre los secretos en Secrets_Manager y permisos de escritura en CloudWatch Logs.

---

### Requisito 2: Migración de Base de Datos a RDS PostgreSQL

**User Story:** Como desarrollador, quiero migrar el almacenamiento de datos de SQLite local a RDS PostgreSQL, para que la base de datos sea persistente, escalable y accesible desde Lambda.

#### Criterios de Aceptación

1. THE RDS_Instance SHALL ejecutar PostgreSQL y ser accesible desde Lambda_Function dentro de la misma VPC o mediante security group que permita la conexión desde Lambda.
2. WHEN Aurora_API inicia, THE Aurora_API SHALL leer `DATABASE_URL` desde Secrets_Manager y utilizarla para crear el engine de SQLAlchemy sin leer variables de entorno locales.
3. THE Aurora_API SHALL crear las tablas `users` y `activities` en RDS_Instance si no existen, usando `Base.metadata.create_all()` durante el inicio de la función Lambda.
4. IF `DATABASE_URL` no está disponible en Secrets_Manager al iniciar Lambda, THEN THE Lambda_Function SHALL registrar el error en CloudWatch Logs y retornar HTTP 500.
5. THE Aurora_API SHALL eliminar el argumento `connect_args={"check_same_thread": False}` del engine de SQLAlchemy cuando la URL de base de datos sea PostgreSQL, manteniendo compatibilidad con el código existente en `database.py`.
6. WHEN un usuario registra una cuenta o crea una tarea, THE Aurora_API SHALL persistir los datos en RDS_Instance y retornar la respuesta en menos de 3 segundos bajo carga normal.

---

### Requisito 3: Gestión de Secretos con AWS Secrets Manager

**User Story:** Como desarrollador, quiero que todas las credenciales y claves sensibles se almacenen en AWS Secrets Manager, para que no existan secretos en el código fuente ni en variables de entorno del entorno de ejecución Lambda directamente.

#### Criterios de Aceptación

1. THE Secrets_Manager SHALL almacenar los secretos `GEMINI_API_KEY`, `ENCRYPTION_KEY` y `DATABASE_URL` como entradas individuales o como un único secreto JSON.
2. WHEN Lambda_Function se inicializa en frío (cold start), THE Aurora_API SHALL recuperar los secretos de Secrets_Manager usando boto3 y cargarlos en variables de proceso antes de atender solicitudes.
3. THE Aurora_API SHALL cachear los secretos recuperados durante el ciclo de vida de la instancia Lambda para evitar llamadas redundantes a Secrets_Manager en cada invocación.
4. IF la llamada a Secrets_Manager falla por permisos insuficientes o secreto inexistente, THEN THE Aurora_API SHALL registrar el error con detalle en CloudWatch Logs y retornar HTTP 500.
5. THE Fernet_Cipher SHALL utilizar el valor de `ENCRYPTION_KEY` recuperado de Secrets_Manager, garantizando que los datos cifrados existentes en RDS_Instance puedan descifrarse correctamente con la misma clave.

---

### Requisito 4: Despliegue del Frontend en S3 + CloudFront

**User Story:** Como desarrollador, quiero servir el frontend estático desde S3 con CloudFront, para que los usuarios accedan a la aplicación mediante HTTPS desde cualquier lugar con baja latencia.

#### Criterios de Aceptación

1. THE S3_Bucket SHALL estar configurado con acceso público bloqueado y con una bucket policy que únicamente permita acceso desde la distribución CloudFront mediante Origin Access Control (OAC).
2. THE CloudFront SHALL servir el contenido de S3_Bucket con HTTPS habilitado y redirigir automáticamente el tráfico HTTP a HTTPS.
3. THE CloudFront SHALL estar configurado con un custom error response que redirija errores 403 y 404 a `index.html` con código de respuesta 200, para soportar el enrutamiento del lado del cliente de React Router.
4. WHEN el desarrollador ejecuta `npm run build` en el frontend, THE Aurora_Frontend SHALL generar un directorio `dist/` con todos los assets referenciando `VITE_API_URL` como base de las llamadas HTTP.
5. THE Aurora_Frontend SHALL leer la URL del backend exclusivamente desde la variable de entorno `VITE_API_URL` en todos los componentes que realizan llamadas fetch, eliminando cualquier referencia hardcodeada a `http://127.0.0.1:8000`.

---

### Requisito 5: Configuración de CORS en el Backend Desplegado

**User Story:** Como desarrollador, quiero que la configuración CORS del backend permita solicitudes desde el dominio CloudFront, para que el frontend desplegado pueda comunicarse con la API sin errores de política de mismo origen.

#### Criterios de Aceptación

1. THE CORS_Config SHALL incluir el dominio CloudFront (formato `https://<distribution-id>.cloudfront.net`) en la lista `allow_origins` de CORSMiddleware.
2. WHERE un dominio personalizado esté configurado en CloudFront, THE CORS_Config SHALL también incluir ese dominio en `allow_origins`.
3. THE CORS_Config SHALL mantener `allow_credentials=True`, `allow_methods=["*"]` y `allow_headers=["*"]` para preservar el comportamiento actual.
4. WHEN el frontend envía una solicitud preflight OPTIONS desde el dominio CloudFront, THE Aurora_API SHALL retornar las cabeceras CORS correctas con código HTTP 200.

---

### Requisito 6: Eliminación de URLs Hardcodeadas en el Frontend

**User Story:** Como desarrollador, quiero reemplazar todas las URLs hardcodeadas `http://127.0.0.1:8000` en el frontend con una variable de entorno, para que el frontend pueda apuntar a distintos backends según el entorno (local o producción) sin modificar el código fuente.

#### Criterios de Aceptación

1. THE Aurora_Frontend SHALL definir una constante de módulo (ej. `const API_BASE = import.meta.env.VITE_API_URL`) y utilizarla en todos los componentes que realizan llamadas fetch: `AppLayout.tsx`, `TopBar.tsx`, `RegisterModal.tsx` y `AiTaskModal.tsx`.
2. WHEN `VITE_API_URL` no está definida en el momento del build, THE Aurora_Frontend SHALL usar `http://127.0.0.1:8000` como valor por defecto para preservar la compatibilidad con el entorno de desarrollo local.
3. THE Aurora_Frontend SHALL incluir un archivo `.env.production` en el repositorio con la variable `VITE_API_URL` configurada con la URL del API Gateway para el entorno de producción.
4. WHEN un desarrollador ejecuta el frontend en modo desarrollo sin `VITE_API_URL`, THE Aurora_Frontend SHALL conectarse al backend local en `http://127.0.0.1:8000` sin necesidad de configuración adicional.

---

### Requisito 7: Infraestructura como Configuración (IaC)

**User Story:** Como desarrollador, quiero que la infraestructura AWS necesaria esté definida de forma reproducible, para poder recrear el entorno completo de forma consistente.

#### Criterios de Aceptación

1. THE Aurora_API SHALL incluir un archivo de configuración de despliegue (ej. `serverless.yml`, `template.yaml` de SAM, o scripts AWS CLI documentados) que defina Lambda_Function, API_Gateway, y los permisos IAM necesarios.
2. THE Aurora_API SHALL documentar en un archivo `DEPLOY.md` los pasos manuales necesarios: creación de RDS_Instance, creación de secretos en Secrets_Manager, creación de S3_Bucket y distribución CloudFront.
3. WHEN el desarrollador ejecuta el comando de despliegue definido en el archivo de configuración, THE Lambda_Function SHALL actualizarse con el nuevo código del backend sin tiempo de inactividad significativo (less than 5 seconds of disruption).
4. THE Lambda_Functions SHALL estar empaquetadas con sus dependencias Python específicas por función, mientras que los módulos compartidos `database.py`, `models.py`, `security.py` y `agent.py` junto con las librerías comunes pg8000, bcrypt, cryptography, boto3 y google-genai SHALL empaquetarse en Lambda_Layer y adjuntarse a todas las Lambda_Functions.

---

### Requisito 8: Preservación del Cifrado de Datos

**User Story:** Como usuario, quiero que mis tareas permanezcan cifradas en la base de datos de producción, para que mis datos sean privados incluso en caso de acceso no autorizado a la base de datos.

#### Criterios de Aceptación

1. THE Fernet_Cipher SHALL cifrar el título y las notas de cada actividad antes de persistirlas en RDS_Instance, manteniendo el mismo comportamiento que en el entorno local con SQLite.
2. WHEN Aurora_API lee actividades de RDS_Instance, THE Fernet_Cipher SHALL descifrar el título y las notas usando la `ENCRYPTION_KEY` almacenada en Secrets_Manager antes de retornar la respuesta al cliente.
3. IF el descifrado de un campo falla (por ejemplo, datos corruptos o clave incorrecta), THEN THE Aurora_API SHALL retornar el texto `"[Error de Descifrado]"` para ese campo sin interrumpir la respuesta de los demás campos.
4. THE Aurora_API SHALL utilizar una única instancia de Fernet inicializada al cargar los secretos en el cold start, para que el mismo objeto sea reutilizado en todas las invocaciones dentro del mismo contenedor Lambda.
