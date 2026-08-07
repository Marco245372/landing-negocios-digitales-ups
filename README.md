# Landing de Negocios Digitales UPS

Landing pública desarrollada con Flask para presentar la carrera de Negocios Digitales y enviar las solicitudes de información al buzón institucional `ndigitalesuio@ups.edu.ec` mediante Microsoft Graph.

## Funcionamiento

- Renderizado del sitio y procesamiento del formulario con Python y Flask.
- Envío desde y hacia `ndigitalesuio@ups.edu.ec`.
- Copia del mensaje en Elementos enviados de Outlook.
- Sin JavaScript y sin base de datos.
- Sin almacenamiento de formularios en la aplicación o la VPS.

## Seguridad

Las credenciales de Microsoft Entra nunca deben subirse al repositorio. La VPS las carga desde `/etc/negocios-digitales.env`. El archivo `.env.example` contiene únicamente nombres y valores de ejemplo.

## Publicación

Consulta [deploy/PASOS_VPS.md](deploy/PASOS_VPS.md) para configurar Microsoft Entra, Gunicorn, systemd, Nginx y HTTPS.

Para Google Cloud Run, utiliza el `Dockerfile` incluido y sigue [deploy/CLOUD_RUN.md](deploy/CLOUD_RUN.md). Las credenciales se cargan desde Secret Manager y nunca se incorporan a la imagen.
