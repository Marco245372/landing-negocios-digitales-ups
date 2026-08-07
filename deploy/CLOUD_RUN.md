# Despliegue en Google Cloud Run

Cloud Run construye la imagen desde el `Dockerfile`, asigna la variable `PORT` y publica la landing mediante HTTPS. Los formularios no se almacenan en Cloud Run: se envían a `ndigitalesuio@ups.edu.ec` mediante Microsoft Graph.

## Requisitos

- Proyecto de Google Cloud con facturación habilitada.
- Google Cloud CLI (`gcloud`) o Cloud Shell.
- Aplicación de Microsoft Entra configurada con `Mail.Send` y consentimiento administrativo.
- Tenant ID, Client ID, Client secret y dirección del buzón remitente de Microsoft Entra.

No escribas el Client secret en GitHub, el `Dockerfile` ni un comando que quede guardado en el historial.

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

Si la cuenta de servicio ya existe, Google mostrará un aviso y puedes continuar.

## 2. Guardar los secretos

El Client secret se solicita de forma oculta. La clave de Flask se genera automáticamente:

```bash
read -rsp "Client secret de Microsoft Entra: " OUTLOOK_SECRET
echo
printf '%s' "$OUTLOOK_SECRET" | \
  gcloud secrets create outlook-client-secret --data-file=-
unset OUTLOOK_SECRET

python3 -c 'import secrets; print(secrets.token_urlsafe(64))' | \
  gcloud secrets create flask-secret-key --data-file=-

for SECRET in outlook-client-secret flask-secret-key; do
  gcloud secrets add-iam-policy-binding "$SECRET" \
    --member="serviceAccount:${SERVICE_ACCOUNT_EMAIL}" \
    --role="roles/secretmanager.secretAccessor"
done
```

Si un secreto ya existe, agrega una nueva versión con `gcloud secrets versions add NOMBRE --data-file=-` en lugar de volver a crearlo.

## 3. Desplegar desde el repositorio

Descarga el repositorio y entra en su carpeta:

```bash
git clone https://github.com/Marco245372/landing-negocios-digitales-ups.git
cd landing-negocios-digitales-ups
```

Sustituye los dos identificadores de Microsoft Entra y despliega:

```bash
gcloud run deploy "$SERVICE" \
  --source . \
  --region "$REGION" \
  --service-account "$SERVICE_ACCOUNT_EMAIL" \
  --allow-unauthenticated \
  --memory 512Mi \
  --concurrency 8 \
  --max-instances 5 \
  --set-env-vars "APP_ENV=production,SESSION_COOKIE_SECURE=true,TRUST_PROXY=true,OUTLOOK_TENANT_ID=TU_TENANT_ID,OUTLOOK_CLIENT_ID=TU_CLIENT_ID,OUTLOOK_SENDER=TU_CORREO_REMITENTE" \
  --set-secrets "OUTLOOK_CLIENT_SECRET=outlook-client-secret:latest,FLASK_SECRET_KEY=flask-secret-key:latest"
```

Cloud Build detectará el `Dockerfile`, construirá la imagen y Cloud Run mostrará la URL pública.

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

La respuesta de salud debe ser `{"status":"ok"}`. Después realiza un formulario controlado: debe llegar a `ndigitalesuio@ups.edu.ec` y la copia debe aparecer en **Elementos enviados** del buzón configurado como `OUTLOOK_SENDER`.
