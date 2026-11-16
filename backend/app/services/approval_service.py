import hashlib
import json
import uuid
from datetime import datetime, timezone
from typing import Any
from sqlalchemy.orm import Session
from app.models.db_models import DBApplication, DBApprovalRecord
from app.models.schemas import Application

class ApprovalSafetyService:
    @staticmethod
    def calculate_content_hash(app: DBApplication) -> str:
        payload = {
            "application_id": app.id,
            "opportunity_id": app.opportunity_id,
            "cover_letter": (app.cover_letter or "").strip(),
            "cv_version": (app.cv_version or "").strip(),
            "answers": json.loads(app.answers_data or "[]")
        }
        serialized = json.dumps(payload, sort_keys=True)
        return hashlib.sha256(serialized.encode("utf-8")).hexdigest()

    @staticmethod
    def approve_application(db: Session, app_id: str, user_id: str, user_confirmed: bool) -> dict[str, Any]:
        if not user_confirmed:
            raise ValueError("Explicit user confirmation is mandatory to approve an application.")
            
        app = db.query(DBApplication).filter(DBApplication.id == app_id, DBApplication.user_id == user_id).first()
        if not app:
            raise ValueError(f"Application {app_id} not found or access denied.")
            
        current_hash = ApprovalSafetyService.calculate_content_hash(app)
        
        app.content_hash = current_hash
        app.approved_hash = current_hash
        app.is_approved = True
        app.approved_at = datetime.now(timezone.utc)
        app.status = "Approved"
        
        approval_rec = DBApprovalRecord(
            id=f"appr_{uuid.uuid4().hex[:12]}",
            application_id=app.id,
            user_id=user_id,
            application_version=app.version,
            content_hash=current_hash,
            user_confirmed=True
        )
        db.add(approval_rec)
        db.commit()
        db.refresh(app)
        
        return {
            "status": "success",
            "message": "Application approved successfully. Content hash cryptographically sealed.",
            "content_hash": current_hash,
            "version": app.version
        }

    @staticmethod
    def verify_and_submit(db: Session, app_id: str, user_id: str) -> dict[str, Any]:
        app = db.query(DBApplication).filter(DBApplication.id == app_id, DBApplication.user_id == user_id).first()
        if not app:
            raise ValueError("Application not found or access denied.")
            
        current_hash = ApprovalSafetyService.calculate_content_hash(app)
        
        if not app.is_approved or not app.approved_hash:
            raise ValueError("Submission blocked: Application has not been approved by user.")
            
        if app.approved_hash != current_hash:
            app.is_approved = False
            app.status = "Ready for review"
            db.commit()
            raise ValueError(
                "Submission blocked: Material content was modified after approval. "
                "Previous approval invalidated. Please re-review and approve before submission."
            )
            
        app.status = "Submitted"
        app.submission_date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        db.commit()
        db.refresh(app)
        
        return {
            "status": "success",
            "message": "Submission verified and successfully recorded.",
            "application_status": app.status,
            "submission_date": app.submission_date
        }
