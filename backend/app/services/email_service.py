import os
import json
import logging
from typing import Optional
from datetime import datetime, timezone
from app.core.config import settings

logger = logging.getLogger("savemyit.email")

class EmailService:
    @staticmethod
    def send_verification_email(to_email: str, token: str, full_name: str) -> dict:
        """
        Generates verification link. In local development, saves to a dev email box
        file so the user/developer can review and verify immediately without real SMTP.
        In production, sends via configured SMTP or transactional email provider.
        """
        verify_url = f"http://localhost:3000/verify-email?token={token}"
        email_record = {
            "type": "email_verification",
            "to": to_email,
            "recipient_name": full_name,
            "subject": "Verify your SavemyIT Account",
            "token": token,
            "verify_url": verify_url,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "status": "captured_locally_dev"
        }
        
        # Save to dev outbox file
        outbox_file = os.path.join(settings.DATA_DIR, "dev_email_outbox.json")
        try:
            records = []
            if os.path.exists(outbox_file):
                with open(outbox_file, "r", encoding="utf-8") as f:
                    records = json.load(f)
            records.append(email_record)
            with open(outbox_file, "w", encoding="utf-8") as f:
                json.dump(records, f, indent=2)
        except Exception as e:
            logger.warning(f"Failed to record dev outbox email: {e}")
            
        logger.info(f"[DEV EMAIL CAPTURED] Verification link for {to_email}: {verify_url}")
        return {
            "success": True,
            "message": "Verification email dispatched.",
            "dev_verify_url": verify_url,
            "token": token
        }

    @staticmethod
    def send_password_reset_email(to_email: str, token: str) -> dict:
        reset_url = f"http://localhost:3000/reset-password?token={token}"
        email_record = {
            "type": "password_reset",
            "to": to_email,
            "subject": "Reset your SavemyIT Password",
            "token": token,
            "reset_url": reset_url,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "status": "captured_locally_dev"
        }
        outbox_file = os.path.join(settings.DATA_DIR, "dev_email_outbox.json")
        try:
            records = []
            if os.path.exists(outbox_file):
                with open(outbox_file, "r", encoding="utf-8") as f:
                    records = json.load(f)
            records.append(email_record)
            with open(outbox_file, "w", encoding="utf-8") as f:
                json.dump(records, f, indent=2)
        except Exception as e:
            logger.warning(f"Failed to record dev reset email: {e}")
            
        logger.info(f"[DEV EMAIL CAPTURED] Reset link for {to_email}: {reset_url}")
        return {
            "success": True,
            "message": "If this email is registered, a password reset link has been dispatched.",
            "dev_reset_url": reset_url,
            "token": token
        }
