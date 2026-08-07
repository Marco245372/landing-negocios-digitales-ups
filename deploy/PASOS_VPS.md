# Publicación en una VPS Ubuntu

La aplicación pública utiliza `app.py`. Gunicorn la mantiene ejecutándose y systemd carga automáticamente las credenciales privadas desde `/etc/negocios-digitales.env`. Los visitantes nunca introducen credenciales del sistema.

El formulario no utiliza una base de datos ni almacena registros en la VPS. Cada envío válido sale desde el buzón configurado en `OUTLOOK_SENDER` y se entrega únicamente a `ndigitalesuio@ups.edu.ec` mediante Microsoft Graph. Outlook guarda la copia correspondiente en **Elementos enviados** del remitente. Si Outlook no acepta el envío, la página conserva los valores en pantalla para que la persona pueda reintentarlo, pero no los guarda en el servidor.

## Configuración única en Microsoft 365

Un administrador de Microsoft 365 debe realizar una sola vez estos pasos:

1. Registrar una aplicación en Microsoft Entra ID.
2. Agregar el permiso de **aplicación** `Mail.Send` de Microsoft Graph.
3. Conceder el consentimiento de administrador para ese permiso.
4. Crear un secreto de cliente y conservar su valor en un lugar seguro.
5. Confirmar que el buzón remitente existe y que la aplicación puede enviar desde él. `ndigitalesuio@ups.edu.ec` se utiliza únicamente como destinatario.

Se necesitarán el Tenant ID, Client ID y el valor del Client secret. El secreto se introduce directamente en la VPS; no debe enviarse por chat ni guardarse en el proyecto.

## Requisitos de la VPS

- VPS con Ubuntu y acceso mediante SSH con `sudo`.
- Dominio o subdominio apuntando mediante un registro DNS `A` a la IP pública de la VPS.
- Puertos 80 y 443 abiertos.
- Proyecto copiado de forma privada a `/var/www/negocios-digitales`.

No copies la carpeta `.venv` de Windows a Linux. El instalador crea el entorno correcto para la VPS.

## Instalación

Dentro de la VPS:

```bash
cd /var/www/negocios-digitales
sudo bash deploy/instalar-ubuntu.sh landing.tu-dominio.example
```

El instalador pide una sola vez los identificadores de Microsoft Entra y el secreto de forma oculta. Después configura Python, Gunicorn, systemd, el archivo privado de credenciales, Nginx, HTTPS y la comprobación de `/salud`.

Una vez instalado, reiniciar la VPS o la aplicación no vuelve a pedir las credenciales: systemd las carga automáticamente.

## Comprobaciones

```bash
sudo systemctl status negocios-digitales
sudo journalctl -u negocios-digitales -n 100 --no-pager
curl https://landing.tu-dominio.example/salud
```

Después se debe hacer un registro controlado desde la URL pública y comprobar que llega solamente a `ndigitalesuio@ups.edu.ec`.
