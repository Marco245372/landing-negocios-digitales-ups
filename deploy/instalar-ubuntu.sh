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

echo "Usa una cuenta remitente de Gmail o Google Workspace con verificación en dos pasos."
read -r -p "Correo remitente de Gmail: " GMAIL_USERNAME
read -r -s -p "Contraseña de aplicación de Gmail (16 caracteres): " GMAIL_APP_PASSWORD
echo
GMAIL_APP_PASSWORD="${GMAIL_APP_PASSWORD// /}"

if [[ ! "${GMAIL_USERNAME}" =~ ^[^[:space:]@]+@[^[:space:]@]+\.[^[:space:]@]+$ ]]; then
  echo "El correo remitente no es válido."
  unset GMAIL_APP_PASSWORD
  exit 1
fi
if [[ ${#GMAIL_APP_PASSWORD} -ne 16 ]]; then
  echo "La contraseña de aplicación debe tener 16 caracteres."
  unset GMAIL_APP_PASSWORD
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
GMAIL_USERNAME=${GMAIL_USERNAME}
GMAIL_APP_PASSWORD=${GMAIL_APP_PASSWORD}
GMAIL_SMTP_HOST=smtp.gmail.com
GMAIL_SMTP_PORT=465
GMAIL_TIMEOUT=20
EOF
chown root:www-data "${ENV_FILE}"
chmod 640 "${ENV_FILE}"
unset GMAIL_APP_PASSWORD SECRET_KEY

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
