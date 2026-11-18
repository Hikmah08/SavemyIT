import json
import logging
import os
import smtplib
import ssl
from datetime import datetime, timezone
from email.message import EmailMessage
from urllib.parse import urlencode

from app.core.config import settings

logger = logging.getLogger("savemyit.email")


class EmailNotConfigured(RuntimeError):
    pass


class EmailDeliveryError(RuntimeError):
    pass


class EmailService:
    @staticmethod
    def missing_configuration() -> list[str]:
        required = {
            "SMTP_HOST": settings.SMTP_HOST,
            "SMTP_USERNAME": settings.SMTP_USERNAME,
            "SMTP_PASSWORD": settings.SMTP_PASSWORD,
            "SMTP_FROM_EMAIL": settings.SMTP_FROM_EMAIL,
        }
        return [name for name, value in required.items() if not value]

    @staticmethod
    def is_configured() -> bool:
        return not EmailService.missing_configuration()

    @staticmethod
    def _send(to_email: str, subject: str, body: str) -> None:
        missing = EmailService.missing_configuration()
        if missing:
            raise EmailNotConfigured(
                "Production email delivery is not configured. Set "
                + ", ".join(missing)
                + " in the backend service environment."
            )

        message = EmailMessage()
        message["From"] = f"{settings.SMTP_FROM_NAME} <{settings.SMTP_FROM_EMAIL}>"
        message["To"] = to_email
        message["Subject"] = subject
        message.set_content(body)

        try:
            if settings.SMTP_PORT == 465:
                with smtplib.SMTP_SSL(
                    settings.SMTP_HOST,
                    settings.SMTP_PORT,
                    timeout=20,
                    context=ssl.create_default_context(),
                ) as server:
                    server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
                    server.send_message(message)
            else:
                with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=20) as server:
                    server.starttls(context=ssl.create_default_context())
                    server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
                    server.send_message(message)
        except (OSError, smtplib.SMTPException) as exc:
            raise EmailDeliveryError("The configured email provider could not deliver the message.") from exc

    @staticmethod
    def _dev_capture(record: dict) -> None:
        outbox_file = os.path.join(settings.DATA_DIR, "dev_email_outbox.json")
        try:
            records = []
            if os.path.exists(outbox_file):
                with open(outbox_file, "r", encoding="utf-8") as file:
                    records = json.load(file)
            records.append(record)
            with open(outbox_file, "w", encoding="utf-8") as file:
                json.dump(records, file, indent=2)
        except (OSError, json.JSONDecodeError) as exc:
            logger.warning("Failed to record development email: %s", type(exc).__name__)

    @staticmethod
    def _dispatch(to_email: str, subject: str, body: str, record: dict) -> dict:
        if settings.is_production:
            EmailService._send(to_email, subject, body)
            return {"success": True, "message": "Email dispatched."}

        EmailService._dev_capture(record)
        logger.info("Development email captured for %s", to_email)
        return {
            "success": True,
            "message": "Email captured in the local development outbox.",
            "dev_url": record["url"],
            "token": record["token"],
        }

    @staticmethod
    def send_password_reset_email(to_email: str, token: str) -> dict:
        reset_url = f"{settings.FRONTEND_URL.rstrip('/')}?{urlencode({'reset-password': token})}"
        subject = "Reset your SavemyIT Password"
        body = f"Reset your SavemyIT password using this link:\n{reset_url}\n"
        record = {
            "type": "password_reset",
            "to": to_email,
            "subject": subject,
            "token": token,
            "url": reset_url,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "status": "captured_locally_dev",
        }
        return EmailService._dispatch(to_email, subject, body, record)
