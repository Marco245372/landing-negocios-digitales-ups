#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="${PROJECT_DIR:-/var/www/negocios-digitales}"
ENV_FILE="/etc/negocios-digitales.env"
SERVICE_FILE="/etc/systemd/system/negocios-digitales.service"
NGINX_FILE="/etc/nginx/sites-available/negocios-digitales"

if [[ "${EUID}" -ne 0 ]]; then
  echo "Ejecuta este instalador con sudo."
  exit 1
fi

if [[ ! -f "${PROJECT_DIR}/app.py" ]]; then
  echo "No se encontró ${PROJECT_DIR}/app.py. Copia primero el proyecto a esa ruta."
  exit 1
fi

DOMAIN="${1:-}"
if [[ -z "${DOMAIN}" ]]; then
  read -r -p "Dominio o subdominio público: " DOMAIN
fi
if [[ ! "${DOMAIN}" =~ ^[A-Za-z0-9.-]+$ ]]; then
  echo "El dominio contiene caracteres no válidos."
  exit 1
fi

echo "La aplicación de Microsoft Entra debe tener Mail.Send como permiso de aplicación y consentimiento del administrador."
read -r -p "Tenant ID de Microsoft Entra: " OUTLOOK_TENANT_ID
read -r -p "Client ID de la aplicación: " OUTLOOK_CLIENT_ID
read -r -s -p "Client secret de la aplicación: " OUTLOOK_CLIENT_SECRET
echo
read -r -p "Correo de Outlook remitente: " OUTLOOK_SENDER

if [[ -z "${OUTLOOK_TENANT_ID}" || -z "${OUTLOOK_CLIENT_ID}" || -z "${OUTLOOK_CLIENT_SECRET}" || -z "${OUTLOOK_SENDER}" ]]; then
  echo "Tenant ID, Client ID, Client secret y correo remitente son obligatorios."
  unset OUTLOOK_CLIENT_SECRET
  exit 1
fi
if [[ ! "${OUTLOOK_SENDER}" =~ ^[^[:space:]@]+@[^[:space:]@]+\.[^[:space:]@]+$ ]]; then
  echo "El correo remitente no es válido."
  unset OUTLOOK_CLIENT_SECRET
  exit 1
fi

apt-get update
apt-get install -y python3 python3-venv nginx certbot python3-certbot-nginx curl

python3 -m venv "${PROJECT_DIR}/.venv"
"${PROJECT_DIR}/.venv/bin/python" -m pip install --upgrade pip
"${PROJECT_DIR}/.venv/bin/python" -m pip install -r "${PROJECT_DIR}/requirements.txt"

SECRET_KEY="$(python3 -c 'import secrets; print(secrets.token_urlsafe(64))')"

umask 077
cat > "${ENV_FILE}" <<EOF
APP_ENV=production
FLASK_SECRET_KEY=${SECRET_KEY}
PUBLIC_BASE_URL=https://${DOMAIN}/
SESSION_COOKIE_SECURE=true
TRUST_PROXY=true
OUTLOOK_TENANT_ID=${OUTLOOK_TENANT_ID}
OUTLOOK_CLIENT_ID=${OUTLOOK_CLIENT_ID}
OUTLOOK_CLIENT_SECRET=${OUTLOOK_CLIENT_SECRET}
OUTLOOK_SENDER=${OUTLOOK_SENDER}
OUTLOOK_TIMEOUT=20
EOF
chown root:www-data "${ENV_FILE}"
chmod 640 "${ENV_FILE}"
unset OUTLOOK_CLIENT_SECRET SECRET_KEY

install -o root -g root -m 644 \
  "${PROJECT_DIR}/deploy/negocios-digitales.service.example" "${SERVICE_FILE}"
sed "s/__DOMINIO__/${DOMAIN}/g" \
  "${PROJECT_DIR}/deploy/nginx.conf.example" > "${NGINX_FILE}"
ln -sfn "${NGINX_FILE}" /etc/nginx/sites-enabled/negocios-digitales
rm -f /etc/nginx/sites-enabled/default

nginx -t
systemctl daemon-reload
systemctl enable --now negocios-digitales
systemctl enable --now nginx

certbot --nginx --redirect -d "${DOMAIN}"
systemctl restart negocios-digitales nginx

curl --fail --silent --show-error "https://${DOMAIN}/salud"
echo
echo "Landing publicada en https://${DOMAIN}/"
echo "Configuración privada y permanente: ${ENV_FILE}"
echo "Servicio automático: systemctl status negocios-digitales"
