from __future__ import annotations

import hmac
import json
import os
import re
import secrets
from datetime import datetime, timezone
from html import escape
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

import msal
from flask import Flask, flash, redirect, render_template, request, session, url_for
from werkzeug.middleware.proxy_fix import ProxyFix


PHONE_PATTERN = re.compile(r"^[+0-9() .-]{7,20}$")
EMAIL_PATTERN = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
NOTIFICATION_EMAIL = "ndigitalesuio@ups.edu.ec"
SITUACIONES = (
    "Estoy en el colegio",
    "Ya me gradué",
    "Estoy estudiando otra carrera",
    "Otro",
)
INTERESES = (
    "Marketing Digital",
    "E-commerce",
    "Emprendimiento",
    "Innovación",
    "Redes Sociales",
    "Analítica",
)


def env_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on", "si", "sí"}


def env_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except ValueError:
        return default


def normalize_text(value: str, limit: int) -> str:
    return re.sub(r"\s+", " ", value).strip()[:limit]


def validate_registration(form: Any) -> tuple[dict[str, Any], list[str]]:
    raw_age = form.get("edad", "").strip()
    data: dict[str, Any] = {
        "nombre": normalize_text(form.get("nombre", ""), 100),
        "edad": None,
        "ciudad": normalize_text(form.get("ciudad", ""), 80),
        "whatsapp": normalize_text(form.get("whatsapp", ""), 20),
        "email": normalize_text(form.get("email", ""), 120).lower(),
        "situacion": normalize_text(form.get("situacion", ""), 80),
        "interes": normalize_text(form.get("interes", ""), 80),
        "mensaje": form.get("mensaje", "").strip()[:1000],
        "consentimiento": form.get("consentimiento") == "aceptado",
    }
    errors: list[str] = []

    if len(data["nombre"]) < 3:
        errors.append("Escribe un nombre completo válido.")

    if raw_age:
        try:
            age = int(raw_age)
            if not 14 <= age <= 99:
                raise ValueError
            data["edad"] = age
        except ValueError:
            errors.append("La edad debe estar entre 14 y 99 años.")

    if not PHONE_PATTERN.fullmatch(data["whatsapp"]):
        errors.append("Escribe un número de WhatsApp válido.")

    if not EMAIL_PATTERN.fullmatch(data["email"]):
        errors.append("Escribe un correo electrónico válido.")

    if data["situacion"] not in SITUACIONES:
        errors.append("Selecciona una situación actual válida.")

    if data["interes"] not in INTERESES:
        errors.append("Selecciona un área de interés válida.")

    if not data["consentimiento"]:
        errors.append("Debes aceptar el tratamiento de datos para continuar.")

    return data, errors


def build_email_payload(app: Flask, registration: dict[str, Any]) -> dict[str, Any]:
    subject_name = normalize_text(registration["nombre"], 100)
    fields = (
        ("Fecha UTC", registration["fecha_registro"]),
        ("Nombre completo", registration["nombre"]),
        ("Edad", registration["edad"] or "No indicada"),
        ("Ciudad", registration["ciudad"] or "No indicada"),
        ("WhatsApp", registration["whatsapp"]),
        ("Correo electrónico", registration["email"]),
        ("Situación actual", registration["situacion"]),
        ("Área de interés", registration["interes"]),
        ("Mensaje", registration["mensaje"] or "Sin mensaje"),
        ("Consentimiento", "Aceptado"),
    )

    rows = "".join(
        "<tr>"
        f"<th style='text-align:left;padding:8px;border:1px solid #d8e1eb'>{escape(str(label))}</th>"
        f"<td style='padding:8px;border:1px solid #d8e1eb'>{escape(str(value))}</td>"
        "</tr>"
        for label, value in fields
    )
    html_body = (
        "<!doctype html><html><body>"
        "<h2>Nuevo registro de Negocios Digitales</h2>"
        "<table style='border-collapse:collapse;font-family:Arial,sans-serif'>"
        f"{rows}</table></body></html>"
    )
    return {
        "message": {
            "subject": (
                f"{subject_name} completó el formulario de Negocios Digitales"
            ),
            "body": {"contentType": "HTML", "content": html_body},
            "toRecipients": [
                {
                    "emailAddress": {
                        "address": NOTIFICATION_EMAIL
                    }
                }
            ],
            "replyTo": [
                {"emailAddress": {"address": registration["email"]}}
            ],
        },
        "saveToSentItems": True,
    }


def send_registration_email(app: Flask, registration: dict[str, Any]) -> None:
    client = app.extensions.get("outlook_msal_client")
    if client is None:
        client = msal.ConfidentialClientApplication(
            app.config["OUTLOOK_CLIENT_ID"],
            authority=(
                "https://login.microsoftonline.com/"
                + app.config["OUTLOOK_TENANT_ID"]
            ),
            client_credential=app.config["OUTLOOK_CLIENT_SECRET"],
        )
        app.extensions["outlook_msal_client"] = client

    token_result = client.acquire_token_for_client(
        scopes=["https://graph.microsoft.com/.default"]
    )
    access_token = token_result.get("access_token")
    if not access_token:
        raise RuntimeError("Microsoft no entregó un token para enviar el correo")

    sender = quote(app.config["OUTLOOK_SENDER"], safe="")
    graph_url = f"https://graph.microsoft.com/v1.0/users/{sender}/sendMail"
    graph_request = Request(
        graph_url,
        data=json.dumps(build_email_payload(app, registration)).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urlopen(graph_request, timeout=app.config["OUTLOOK_TIMEOUT"]) as response:
            if response.status != 202:
                raise RuntimeError(
                    f"Microsoft Graph respondió con estado {response.status}"
                )
    except HTTPError as error:
        raise RuntimeError(
            f"Microsoft Graph rechazó el correo con estado {error.code}"
        ) from error
    except URLError as error:
        raise RuntimeError("No fue posible conectar con Microsoft Graph") from error


def form_token() -> str:
    token = session.get("form_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["form_token"] = token
    return token


def public_urls(app: Flask) -> tuple[str, str]:
    configured = app.config["PUBLIC_BASE_URL"]
    base_url = configured.rstrip("/") + "/" if configured else request.url_root
    image_url = f"{base_url.rstrip('/')}{url_for('static', filename='logo-principal.png')}"
    return base_url, image_url


def create_app(test_config: dict[str, Any] | None = None) -> Flask:
    app = Flask(__name__, static_folder="assets", static_url_path="/assets")

    production = os.getenv("APP_ENV", "development").lower() == "production"
    secret_key = os.getenv("FLASK_SECRET_KEY", "")
    if production and not secret_key:
        raise RuntimeError("FLASK_SECRET_KEY es obligatoria en producción")

    app.config.from_mapping(
        SECRET_KEY=secret_key or secrets.token_hex(32),
        MAX_CONTENT_LENGTH=32 * 1024,
        PUBLIC_BASE_URL=os.getenv("PUBLIC_BASE_URL", ""),
        OUTLOOK_TENANT_ID=os.getenv("OUTLOOK_TENANT_ID", ""),
        OUTLOOK_CLIENT_ID=os.getenv("OUTLOOK_CLIENT_ID", ""),
        OUTLOOK_CLIENT_SECRET=os.getenv("OUTLOOK_CLIENT_SECRET", ""),
        OUTLOOK_SENDER=os.getenv("OUTLOOK_SENDER", ""),
        OUTLOOK_TIMEOUT=env_int("OUTLOOK_TIMEOUT", 20),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=env_bool("SESSION_COOKIE_SECURE", production),
    )

    if test_config:
        app.config.update(test_config)

    if production:
        required_settings = (
            "OUTLOOK_TENANT_ID",
            "OUTLOOK_CLIENT_ID",
            "OUTLOOK_CLIENT_SECRET",
            "OUTLOOK_SENDER",
        )
        missing_settings = [
            name for name in required_settings if not app.config.get(name)
        ]
        if missing_settings:
            raise RuntimeError(
                "Faltan variables obligatorias de producción: "
                + ", ".join(missing_settings)
            )
        if app.config["PUBLIC_BASE_URL"] and not str(
            app.config["PUBLIC_BASE_URL"]
        ).startswith("https://"):
            raise RuntimeError("PUBLIC_BASE_URL debe utilizar HTTPS en producción")

    if env_bool("TRUST_PROXY", False):
        app.wsgi_app = ProxyFix(
            app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_port=1
        )

    @app.after_request
    def security_headers(response: Any) -> Any:
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = (
            "camera=(), microphone=(), geolocation=()"
        )
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "img-src 'self' data:; "
            "style-src 'self'; "
            "font-src 'self'; "
            "script-src 'none'; "
            "connect-src 'self'; "
            "form-action 'self'; "
            "object-src 'none'; "
            "base-uri 'self'; "
            "frame-ancestors 'none'"
        )
        return response

    @app.get("/")
    def home() -> str:
        canonical_url, social_image_url = public_urls(app)
        return render_template(
            "index.html",
            canonical_url=canonical_url,
            social_image_url=social_image_url,
            csrf_token=form_token(),
            form_data={},
            errors=[],
            send_error="",
            situaciones=SITUACIONES,
            intereses=INTERESES,
        )

    @app.post("/registro")
    def register() -> Any:
        expected_token = session.get("form_token", "")
        submitted_token = request.form.get("csrf_token", "")
        if not expected_token or not hmac.compare_digest(
            expected_token, submitted_token
        ):
            session.pop("form_token", None)
            flash(
                "La sesión del formulario venció. Inténtalo nuevamente.", "error"
            )
            return redirect(url_for("home", _anchor="formulario"), code=303)

        if request.form.get("_honey", ""):
            session.pop("form_token", None)
            flash("Gracias. Tu registro fue recibido.", "success")
            return redirect(url_for("home", _anchor="formulario"), code=303)

        data, errors = validate_registration(request.form)
        if errors:
            canonical_url, social_image_url = public_urls(app)
            return (
                render_template(
                    "index.html",
                    canonical_url=canonical_url,
                    social_image_url=social_image_url,
                    csrf_token=expected_token,
                    form_data=data,
                    errors=errors,
                    send_error="",
                    situaciones=SITUACIONES,
                    intereses=INTERESES,
                ),
                400,
            )

        registration = {
            **data,
            "fecha_registro": datetime.now(timezone.utc).isoformat(
                timespec="seconds"
            ),
        }
        try:
            send_registration_email(app, registration)
        except Exception:
            app.logger.exception("No se pudo enviar el formulario mediante Outlook")
            canonical_url, social_image_url = public_urls(app)
            return (
                render_template(
                    "index.html",
                    canonical_url=canonical_url,
                    social_image_url=social_image_url,
                    csrf_token=expected_token,
                    form_data=data,
                    errors=[],
                    send_error=(
                        "No pudimos enviar el formulario en este momento. "
                        "Tus datos no se almacenaron. Inténtalo nuevamente."
                    ),
                    situaciones=SITUACIONES,
                    intereses=INTERESES,
                ),
                502,
            )

        session.pop("form_token", None)
        flash("Gracias. Tu formulario fue enviado correctamente.", "success")
        return redirect(url_for("home", _anchor="formulario"), code=303)

    @app.get("/salud")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=env_int("PORT", 5000), debug=False)
