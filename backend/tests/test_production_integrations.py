import io
import uuid

import boto3
import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.services.document_storage import (
    DocumentStorageUnavailable,
    read_document,
    store_document,
)
from app.services.email_service import EmailNotConfigured, EmailService

client = TestClient(app)


def test_email_requires_authenticated_smtp_configuration(monkeypatch):
    monkeypatch.setattr(settings, "SMTP_HOST", "smtp.example.test")
    monkeypatch.setattr(settings, "SMTP_FROM_EMAIL", "noreply@example.test")
    monkeypatch.setattr(settings, "SMTP_USERNAME", None)
    monkeypatch.setattr(settings, "SMTP_PASSWORD", None)

    assert not EmailService.is_configured()
    assert EmailService.missing_configuration() == ["SMTP_USERNAME", "SMTP_PASSWORD"]

    monkeypatch.setattr(settings, "SMTP_USERNAME", "smtp-user")
    monkeypatch.setattr(settings, "SMTP_PASSWORD", "smtp-password")
    assert EmailService.is_configured()


def test_missing_smtp_configuration_error_names_required_variables(monkeypatch):
    monkeypatch.setattr(settings, "SMTP_HOST", None)
    monkeypatch.setattr(settings, "SMTP_USERNAME", None)
    monkeypatch.setattr(settings, "SMTP_PASSWORD", None)
    monkeypatch.setattr(settings, "SMTP_FROM_EMAIL", None)

    with pytest.raises(
        EmailNotConfigured,
        match="SMTP_HOST, SMTP_USERNAME, SMTP_PASSWORD, SMTP_FROM_EMAIL",
    ):
        EmailService._send("person@example.test", "Test", "Test message")


def test_password_reset_reports_missing_smtp_variable_names(monkeypatch):
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    monkeypatch.setattr(settings, "SMTP_HOST", None)
    monkeypatch.setattr(settings, "SMTP_USERNAME", None)
    monkeypatch.setattr(settings, "SMTP_PASSWORD", None)
    monkeypatch.setattr(settings, "SMTP_FROM_EMAIL", None)

    response = client.post(
        "/api/v1/auth/password-reset-request",
        json={"email": "user@example.com"},
    )

    assert response.status_code == 503
    assert "SMTP_HOST, SMTP_USERNAME, SMTP_PASSWORD, SMTP_FROM_EMAIL" in response.json()["detail"]


def test_production_registration_does_not_require_email_configuration(monkeypatch):
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    monkeypatch.setattr(settings, "SMTP_HOST", None)
    monkeypatch.setattr(settings, "SMTP_USERNAME", None)
    monkeypatch.setattr(settings, "SMTP_PASSWORD", None)
    monkeypatch.setattr(settings, "SMTP_FROM_EMAIL", None)

    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": f"production_{uuid.uuid4().hex}@example.com",
            "full_name": "Production Test",
            "password": "SecurePassword123!",
        },
    )

    assert response.status_code == 200
    assert response.json()["message"] == "Account created successfully."
    assert response.json()["user"]["email"].startswith("production_")
    assert "access_token" not in response.json()
    cookie = response.headers["set-cookie"].lower()
    assert "secure" in cookie
    assert "httponly" in cookie
    assert "samesite=none" in cookie


def test_production_auth_cookie_is_secure_and_cross_site(monkeypatch):
    email = f"cookie_{uuid.uuid4().hex}@example.com"
    registered = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Cookie Test", "password": "SecurePassword123!"},
    )
    assert registered.status_code == 200

    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    response = client.post(
        "/api/v1/auth/sign-in",
        json={"email_or_username": email, "password": "SecurePassword123!"},
    )

    cookie = response.headers["set-cookie"].lower()
    assert response.status_code == 200
    assert "secure" in cookie
    assert "samesite=none" in cookie
    assert "access_token" not in response.json()

    monkeypatch.setattr(settings, "CORS_ORIGINS", ["https://savemyit.vercel.app"])
    session_cookie = response.headers["set-cookie"].split(";", 1)[0]
    blocked = client.put(
        "/api/v1/auth/account",
        json={"display_name": "Blocked"},
        headers={"Cookie": session_cookie, "Origin": "https://attacker.example"},
    )
    allowed = client.put(
        "/api/v1/auth/account",
        json={"display_name": "Cookie Session"},
        headers={"Cookie": session_cookie, "Origin": "https://savemyit.vercel.app"},
    )

    assert blocked.status_code == 403
    assert allowed.status_code == 200


def test_s3_document_storage_uses_private_objects(monkeypatch):
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    monkeypatch.setattr(settings, "S3_ENDPOINT_URL", "https://objects.example.test")
    monkeypatch.setattr(settings, "S3_BUCKET", "private-documents")
    monkeypatch.setattr(settings, "S3_ACCESS_KEY_ID", "test-access-key")
    monkeypatch.setattr(settings, "S3_SECRET_ACCESS_KEY", "test-secret-key")

    class FakeS3:
        def __init__(self):
            self.upload_args = None

        def put_object(self, **kwargs):
            self.upload_args = kwargs

        def get_object(self, **kwargs):
            return {"Body": io.BytesIO(b"private content")}

    fake_s3 = FakeS3()
    monkeypatch.setattr(boto3, "client", lambda *args, **kwargs: fake_s3)

    store_document("user-id_document-id.pdf", b"private content", "application/pdf")

    assert fake_s3.upload_args["Bucket"] == "private-documents"
    assert "ACL" not in fake_s3.upload_args
    assert read_document("user-id_document-id.pdf") == b"private content"


def test_production_document_storage_fails_closed_when_unconfigured(monkeypatch):
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    monkeypatch.setattr(settings, "S3_ENDPOINT_URL", None)
    monkeypatch.setattr(settings, "S3_BUCKET", None)
    monkeypatch.setattr(settings, "S3_ACCESS_KEY_ID", None)
    monkeypatch.setattr(settings, "S3_SECRET_ACCESS_KEY", None)

    with pytest.raises(DocumentStorageUnavailable, match="not configured"):
        store_document("document.pdf", b"content", "application/pdf")
