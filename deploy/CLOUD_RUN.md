# Despliegue en Google Cloud Run

Cloud Run construye la imagen desde el `Dockerfile`, asigna `PORT` y publica la landing con HTTPS. Los formularios no se almacenan: Gmail los envía exclusivamente a `ndigitalesuio@ups.edu.ec`.

## Requisitos

- Proyecto de Google Cloud con facturación habilitada.
- Google Cloud CLI (`gcloud`) o Cloud Shell.
- Cuenta remitente de Gmail o Google Workspace con verificación en dos pasos.
- Contraseña de aplicación de 16 caracteres para esa cuenta.

No guardes la contraseña de aplicación en GitHub, el `Dockerfile`, `.env.example` ni el historial de comandos.

## 1. Preparar Google Cloud

Ejecuta en Cloud Shell y sustituye `TU_PROJECT_ID`:

```bash
export PROJECT_ID="TU_PROJECT_ID"
export REGION="us-central1"
export SERVICE="landing-negocios-digitales"
export SERVICE_ACCOUNT="landing-negocios-digitales"

gcloud config set project "$PROJECT_ID"
gcloud services enable \
  run.googleapis.com \
  cloudbuild.googleapis.com \
  artifactregistry.googleapis.com \
  secretmanager.googleapis.com

gcloud iam service-accounts create "$SERVICE_ACCOUNT" \
  --display-name="Landing Negocios Digitales"

export SERVICE_ACCOUNT_EMAIL="${SERVICE_ACCOUNT}@${PROJECT_ID}.iam.gserviceaccount.com"
```

Si la cuenta de servicio ya existe, puedes continuar.

## 2. Guardar los secretos

La contraseña de Gmail se solicita de forma oculta y la clave de Flask se genera automáticamente:

```bash
read -rsp "Contraseña de aplicación de Gmail (16 caracteres): " GMAIL_APP_PASSWORD
echo
GMAIL_APP_PASSWORD="${GMAIL_APP_PASSWORD// /}"
printf '%s' "$GMAIL_APP_PASSWORD" | \
  gcloud secrets create gmail-app-password --data-file=-
unset GMAIL_APP_PASSWORD

python3 -c 'import secrets; print(secrets.token_urlsafe(64))' | \
  gcloud secrets create flask-secret-key --data-file=-

for SECRET in gmail-app-password flask-secret-key; do
  gcloud secrets add-iam-policy-binding "$SECRET" \
    --member="serviceAccount:${SERVICE_ACCOUNT_EMAIL}" \
    --role="roles/secretmanager.secretAccessor"
done
```

Si un secreto ya existe, agrega una versión con `gcloud secrets versions add NOMBRE --data-file=-`.

## 3. Desplegar desde el repositorio

```bash
git clone https://github.com/Marco245372/landing-negocios-digitales-ups.git
cd landing-negocios-digitales-ups
```

Sustituye `TU_CORREO_GMAIL` por el remitente real:

```bash
gcloud run deploy "$SERVICE" \
  --source . \
  --region "$REGION" \
  --service-account "$SERVICE_ACCOUNT_EMAIL" \
  --allow-unauthenticated \
  --memory 512Mi \
  --concurrency 8 \
  --max-instances 5 \
  --set-env-vars "APP_ENV=production,SESSION_COOKIE_SECURE=true,TRUST_PROXY=true,GMAIL_USERNAME=TU_CORREO_GMAIL,GMAIL_SMTP_HOST=smtp.gmail.com,GMAIL_SMTP_PORT=465" \
  --set-secrets "GMAIL_APP_PASSWORD=gmail-app-password:latest,FLASK_SECRET_KEY=flask-secret-key:latest"
```

El valor de `GMAIL_USERNAME` es siempre la cuenta que envía. El destinatario no se configura aquí porque permanece fijado en el código como `ndigitalesuio@ups.edu.ec`.

## 4. Guardar la URL canónica

```bash
export SERVICE_URL="$(gcloud run services describe "$SERVICE" \
  --region "$REGION" \
  --format='value(status.url)')"

gcloud run services update "$SERVICE" \
  --region "$REGION" \
  --update-env-vars "PUBLIC_BASE_URL=${SERVICE_URL}/"

curl --fail "${SERVICE_URL}/salud"
echo "$SERVICE_URL"
```

La respuesta debe ser `{"status":"ok"}`. Finalmente, envía un formulario controlado y comprueba la entrada de `ndigitalesuio@ups.edu.ec` y la carpeta **Enviados** de Gmail.
