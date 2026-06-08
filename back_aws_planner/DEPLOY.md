# Guía de Despliegue — Aurora Planner AWS

Esta guía cubre los pasos manuales necesarios para desplegar Aurora Planner en AWS.
El `template.yaml` (SAM) maneja las Lambdas y API Gateway; esta guía cubre la
infraestructura que se configura una sola vez.

---

## Pre-requisitos

- AWS CLI configurado (`aws configure`)
- AWS SAM CLI instalado (`sam --version`)
- Docker instalado y corriendo
- Una cuenta AWS con permisos de administrador

---

## 1. Crear la base de datos RDS PostgreSQL

```bash
# Crear un security group para RDS
aws ec2 create-security-group \
  --group-name aurora-planner-rds-sg \
  --description "Security group for Aurora Planner RDS" \
  --vpc-id <TU-VPC-ID>

# Permitir tráfico PostgreSQL desde las Lambdas
aws ec2 authorize-security-group-ingress \
  --group-id <SG-ID> \
  --protocol tcp \
  --port 5432 \
  --source-group <LAMBDA-SG-ID>

# Crear la instancia RDS
aws rds create-db-instance \
  --db-instance-identifier aurora-planner-db \
  --db-instance-class db.t3.micro \
  --engine postgres \
  --engine-version 15.4 \
  --master-username aurora_user \
  --master-user-password <TU-PASSWORD-SEGURO> \
  --allocated-storage 20 \
  --storage-type gp2 \
  --db-name aurora_planner \
  --vpc-security-group-ids <SG-ID> \
  --db-subnet-group-name <TU-SUBNET-GROUP> \
  --no-publicly-accessible \
  --backup-retention-period 7
```

Anota el endpoint cuando esté disponible:
```bash
aws rds describe-db-instances \
  --db-instance-identifier aurora-planner-db \
  --query 'DBInstances[0].Endpoint.Address'
```

---

## 2. Crear el secreto en Secrets Manager

```bash
aws secretsmanager create-secret \
  --name aurora/production \
  --description "Aurora Planner production secrets" \
  --secret-string '{
    "DATABASE_URL": "postgresql+pg8000://aurora_user:<PASSWORD>@<RDS-ENDPOINT>:5432/aurora_planner",
    "ENCRYPTION_KEY": "<BASE64-URL-SAFE-32-BYTES-FERNET-KEY>",
    "GEMINI_API_KEY": "<TU-GOOGLE-GEMINI-API-KEY>"
  }'
```

Para generar una Fernet key:
```python
from cryptography.fernet import Fernet
print(Fernet.generate_key().decode())
```

---

## 3. Build y deploy con SAM

Desde la carpeta `back_aws_planner/`:

```bash
# Build — construye las imágenes Docker de cada Lambda
sam build

# Deploy — primera vez (interactivo)
sam deploy --guided
```

Parámetros sugeridos para `--guided`:
- Stack name: `aurora-planner`
- Region: `us-east-1` (o tu región preferida)
- Confirm changes: `Y`
- Allow SAM CLI IAM role creation: `Y`
- Save arguments to `samconfig.toml`: `Y`

Deploys posteriores:
```bash
sam build && sam deploy
```

Anota la salida `ApiUrl` — es tu endpoint de API Gateway.

---

## 4. Crear el S3 Bucket para el frontend

```bash
# Crear bucket con acceso público completamente bloqueado
aws s3api create-bucket \
  --bucket aurora-planner-frontend \
  --region us-east-1 \
  --create-bucket-configuration LocationConstraint=us-east-1

aws s3api put-public-access-block \
  --bucket aurora-planner-frontend \
  --public-access-block-configuration \
    BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true
```

---

## 5. Crear la distribución CloudFront con OAC

```bash
# Crear Origin Access Control
aws cloudfront create-origin-access-control \
  --origin-access-control-config \
    Name=aurora-planner-oac,\
    SigningProtocol=sigv4,\
    SigningBehavior=always,\
    OriginAccessControlOriginType=s3

# Crear la distribución (usar la consola es más práctico para esto)
# Configuración clave:
#   - Origin: aurora-planner-frontend.s3.us-east-1.amazonaws.com
#   - OAC: aurora-planner-oac
#   - Viewer protocol: redirect-to-https
#   - Default root object: index.html
#   - Custom error responses:
#       403 → /index.html (200)
#       404 → /index.html (200)
#   - Cache behavior:
#       - /assets/*  → TTL largo (31536000s)
#       - Default (*) → TTL 0, Cache-Control: no-cache
```

Agregar la bucket policy para que CloudFront pueda acceder:
```json
{
  "Version": "2012-10-17",
  "Statement": [{
    "Sid": "AllowCloudFrontServicePrincipal",
    "Effect": "Allow",
    "Principal": {
      "Service": "cloudfront.amazonaws.com"
    },
    "Action": "s3:GetObject",
    "Resource": "arn:aws:s3:::aurora-planner-frontend/*",
    "Condition": {
      "StringEquals": {
        "AWS:SourceArn": "arn:aws:cloudfront::<ACCOUNT-ID>:distribution/<DISTRIBUTION-ID>"
      }
    }
  }]
}
```

---

## 6. Desplegar el frontend

Actualizar `front/.env.production` con la URL real del API Gateway:
```bash
VITE_API_URL=https://<api-id>.execute-api.<region>.amazonaws.com/prod
```

Build y subir a S3:
```bash
cd front
npm run build
aws s3 sync dist/ s3://aurora-planner-frontend/ --delete
```

Invalidar caché de CloudFront:
```bash
aws cloudfront create-invalidation \
  --distribution-id <DISTRIBUTION-ID> \
  --paths "/*"
```

---

## 7. Actualizar ALLOWED_ORIGINS en las Lambdas

Editar `back_aws_planner/layer/python/lambda_utils.py` y reemplazar el placeholder:
```python
ALLOWED_ORIGINS = [
    "https://<DISTRIBUTION-ID>.cloudfront.net",
]
```

Luego re-deploy:
```bash
cd back_aws_planner
sam build && sam deploy
```

---

## 8. Verificación post-deploy

```bash
# Test de registro
curl -X POST https://<api-url>/prod/auth/register/ \
  -H "Content-Type: application/json" \
  -d '{"email": "test@example.com", "password": "Test1234!"}'

# Test de login
curl -X POST https://<api-url>/prod/auth/login/ \
  -H "Content-Type: application/json" \
  -d '{"email": "test@example.com", "password": "Test1234!"}'

# Test de crear tarea
curl -X POST "https://<api-url>/prod/tasks/?user_id=<USER-ID>" \
  -H "Content-Type: application/json" \
  -d '{"title": "Test task", "start_time": "2026-06-05T10:00:00-06:00", "end_time": "2026-06-05T11:00:00-06:00"}'

# Test de listar tareas
curl "https://<api-url>/prod/tasks/?user_id=<USER-ID>"
```

---

## Notas

- **VPC**: Si las Lambdas están en una VPC (necesario para acceder a RDS privado), necesitarás un NAT Gateway para que puedan llegar a Secrets Manager y Gemini API.
- **Costo estimado**: ~$15-25/mes (RDS t3.micro + NAT Gateway + Lambda invocations mínimas)
- **Logs**: Todos los errores van a CloudWatch en `/aws/lambda/<function-name>`
- **Escalamiento**: Las Lambdas escalan automáticamente. RDS puede necesitar upgrade de instancia si hay mucho tráfico.
