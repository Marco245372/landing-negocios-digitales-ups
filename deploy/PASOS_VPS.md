# Publicación en una VPS Ubuntu

La aplicación pública utiliza `app.py`. Gunicorn la mantiene activa y systemd carga automáticamente las credenciales privadas desde `/etc/negocios-digitales.env`. Esta configuración se realiza una sola vez; después, lanzar o reiniciar la landing no vuelve a pedir el correo ni la contraseña.

El formulario no usa base de datos ni almacena registros en la VPS. Cada envío válido se manda solamente a `ndigitalesuio@ups.edu.ec`. Gmail es el remitente autenticado y el correo escrito por el visitante se coloca únicamente en `Reply-To`, para que el equipo pueda responderle. El visitante no recibe ningún mensaje automático.

## Preparación única de Gmail

1. Elige la cuenta de Gmail o Google Workspace que funcionará como remitente.
2. Activa la verificación en dos pasos en esa cuenta.
3. En la seguridad de la cuenta, crea una **contraseña de aplicación**.
4. Conserva el código de 16 caracteres. No uses la contraseña normal de Gmail y no envíes ninguna de las dos por chat.

Si la opción de contraseñas de aplicación no aparece, una política de la organización, Protección Avanzada o el método de verificación puede impedir su uso. En ese caso, el administrador de Google Workspace deberá habilitar una alternativa autorizada antes del despliegue.

## Requisitos de la VPS

- VPS con Ubuntu y acceso SSH con `sudo`.
- Dominio o subdominio con un registro DNS `A` hacia la IP pública de la VPS.
- Puertos 80 y 443 abiertos.
- Proyecto copiado a `/var/www/negocios-digitales`.
- Salida de red permitida hacia `smtp.gmail.com` por el puerto 465.

No copies la carpeta `.venv` de Windows a Linux. El instalador crea el entorno correcto para la VPS.

## Instalación

Dentro de la VPS:

```bash
cd /var/www/negocios-digitales
sudo bash deploy/instalar-ubuntu.sh landing.tu-dominio.example
```

El instalador pide una sola vez el correo remitente de Gmail y la contraseña de aplicación de forma oculta. Luego configura Python, Gunicorn, systemd, el archivo privado de credenciales, Nginx y HTTPS.

## Comprobaciones

```bash
sudo systemctl status negocios-digitales
sudo journalctl -u negocios-digitales -n 100 --no-pager
curl https://landing.tu-dominio.example/salud
```

Después, envía un registro controlado desde la URL pública y verifica:

- El mensaje llega únicamente a `ndigitalesuio@ups.edu.ec`.
- La copia aparece en **Enviados** de la cuenta Gmail remitente.
- El botón Responder apunta al correo que escribió la persona.

La autenticación correcta de Gmail mejora la entrega, pero ningún sistema puede garantizar que un proveedor receptor nunca clasifique un mensaje como correo no deseado.
