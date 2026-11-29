"""Explicit-approval gate for application content.

The SHA-256 content hash proves *integrity*: it identifies exactly which
application content a user approved. It does not prove identity or consent on
its own; those come from the authenticated session plus the explicit
``confirmed`` flag and the user-supplied hash of the content they reviewed.

SavemyIT does not transmit applications to employers. "Submission" here means
the user confirms they submitted the approved version through the employer's
own channel; it is recorded as ``user_reported_external``.
"""
from __future__ import annotations

import hashlib
import json
import re
import uuid
from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.models.db_models import DBApplication, DBApprovalRecord, DBDocument, DBOpportunity

HASH_SCHEME = "savemyit-application-v2"
SUBMISSION_METHOD_EXTERNAL = "user_reported_external"
# Statuses after which an application can no longer be re-approved or re-submitted.
FINAL_STATUSES = {"Submitted", "Interview", "Assessment", "Rejected", "Accepted", "Withdrawn"}
_PLACEHOLDER = re.compile(r"\[(?:Add|Insert|Your)\b[^\]]*\]", re.IGNORECASE)


class ApprovalError(ValueError):
    """A request that violates the approval invariants (HTTP 400/409)."""


class ApprovalConflict(ApprovalError):
    """The stored application differs from the version the user reviewed (HTTP 409)."""


def _loads_list(raw: str | None) -> list[Any]:
    try:
        value = json.loads(raw) if raw else []
    except (TypeError, ValueError):
        return []
    return value if isinstance(value, list) else []


def _loads_dict(raw: str | None) -> dict[str, Any]:
    try:
        value = json.loads(raw) if raw else {}
    except (TypeError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def attached_document_ids(app: DBApplication) -> list[str]:
    return [str(doc_id) for doc_id in _loads_list(getattr(app, "attached_document_ids_data", None))]


def resolve_attached_documents(db: Session, app: DBApplication) -> list[DBDocument]:
    ids = attached_document_ids(app)
    if not ids:
        return []
    return (
        db.query(DBDocument)
        .filter(DBDocument.user_id == app.user_id, DBDocument.id.in_(ids))
        .all()
    )


def unresolved_placeholders(app: DBApplication) -> list[str]:
    texts = [app.cover_letter or ""]
    for answer in _loads_list(app.answers_data):
        if isinstance(answer, dict):
            texts.append(str(answer.get("answer") or ""))
    found: list[str] = []
    for text in texts:
        for match in _PLACEHOLDER.findall(text):
            if match not in found:
                found.append(match)
    return found


def source_deadline_passed(deadline: str | None, today: date) -> bool:
    try:
        return date.fromisoformat(str(deadline or "")[:10]) < today
    except ValueError:
        return False  # "Not provided by source" or free text: no deadline claim is made.


class ApprovalSafetyService:
    @staticmethod
    def calculate_content_hash(app: DBApplication, documents: list[DBDocument] | None = None) -> str:
        """Hash every piece of material content that would be sent to an employer.

        Attached documents are bound by id *and* stored-content SHA-256, so replacing,
        deleting or detaching a document after approval changes the hash.
        """
        docs_by_id = {doc.id: doc for doc in (documents or [])}
        attachments = []
        for doc_id in sorted(set(attached_document_ids(app))):
            doc = docs_by_id.get(doc_id)
            attachments.append({
                "id": doc_id,
                "present": doc is not None,
                "sha256": getattr(doc, "file_sha256", None) if doc else None,
                "size": doc.file_size if doc else None,
                "type": doc.document_type if doc else None,
            })
        payload = {
            "scheme": HASH_SCHEME,
            "application_id": app.id,
            "opportunity_id": app.opportunity_id,
            "version": app.version,
            "cover_letter": (app.cover_letter or "").strip(),
            "cv_version": (app.cv_version or "").strip(),
            "answers": _loads_list(app.answers_data),
            "attached_documents": attachments,
        }
        form_fields = _loads_dict(getattr(app, "form_fields_data", None))
        if form_fields:
            # Only included when present, so applications without a form keep their hash.
            payload["form_fields"] = {k: str(v).strip() for k, v in form_fields.items()}
        serialized = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(serialized.encode("utf-8")).hexdigest()

    @staticmethod
    def current_hash(db: Session, app: DBApplication) -> str:
        return ApprovalSafetyService.calculate_content_hash(app, resolve_attached_documents(db, app))

    @staticmethod
    def approve_application(
        db: Session,
        app_id: str,
        user_id: str,
        user_confirmed: bool,
        reviewed_content_hash: str,
        approver_ip: str | None = None,
    ) -> dict[str, Any]:
        if not user_confirmed:
            raise ApprovalError("Explicit user confirmation is mandatory to approve an application.")

        app = (
            db.query(DBApplication)
            .filter(DBApplication.id == app_id, DBApplication.user_id == user_id)
            .with_for_update()
            .first()
        )
        if not app:
            raise LookupError("Application not found.")
        if app.status in FINAL_STATUSES:
            raise ApprovalError(f"Application is already '{app.status}' and cannot be re-approved.")

        documents = resolve_attached_documents(db, app)
        missing = sorted(set(attached_document_ids(app)) - {doc.id for doc in documents})
        if missing:
            raise ApprovalError(
                "Some attached documents no longer exist in your vault. Update the attachments before approving."
            )

        current_hash = ApprovalSafetyService.calculate_content_hash(app, documents)
        if reviewed_content_hash != current_hash:
            raise ApprovalConflict(
                "This application changed since you reviewed it. Reload it, review the latest version, and approve again."
            )

        placeholders = unresolved_placeholders(app)
        if placeholders:
            raise ApprovalError(
                "Replace the remaining placeholders with your own accurate details before approving: "
                + "; ".join(placeholders[:5])
            )

        opportunity = db.query(DBOpportunity).filter(DBOpportunity.id == app.opportunity_id).first()
        today = datetime.now(timezone.utc).date()
        if opportunity and source_deadline_passed(opportunity.deadline, today):
            raise ApprovalError("The employer's stated closing date for this opportunity has passed.")

        if app.is_approved and app.approved_hash == current_hash:
            # Idempotent: the same content is already approved; do not mint a duplicate record.
            return {
                "status": "success",
                "message": "This exact version is already approved.",
                "content_hash": current_hash,
                "version": app.version,
            }

        app.content_hash = current_hash
        app.approved_hash = current_hash
        app.is_approved = True
        app.approved_at = datetime.now(timezone.utc)
        app.status = "Approved"
        db.add(DBApprovalRecord(
            id=f"appr_{uuid.uuid4().hex[:12]}",
            application_id=app.id,
            user_id=user_id,
            application_version=app.version,
            content_hash=current_hash,
            user_confirmed=True,
            approver_ip=approver_ip,
        ))
        db.commit()
        db.refresh(app)

        return {
            "status": "success",
            "message": "Application approved. The approved content is sealed by its SHA-256 hash; any edit requires a new approval.",
            "content_hash": current_hash,
            "version": app.version,
        }

    @staticmethod
    def verify_and_submit(db: Session, app_id: str, user_id: str) -> dict[str, Any]:
        """Record that the user submitted the approved version through the employer's channel."""
        app = (
            db.query(DBApplication)
            .filter(DBApplication.id == app_id, DBApplication.user_id == user_id)
            .with_for_update()
            .first()
        )
        if not app:
            raise LookupError("Application not found.")
        if app.status in FINAL_STATUSES:
            raise ApprovalError(f"Application is already '{app.status}'.")
        if not app.is_approved or not app.approved_hash:
            raise ApprovalError("Submission blocked: Application has not been approved by user.")

        current_hash = ApprovalSafetyService.current_hash(db, app)
        if app.approved_hash != current_hash:
            app.is_approved = False
            app.approved_hash = None
            app.content_hash = current_hash
            app.status = "Ready for review"
            db.commit()
            raise ApprovalError(
                "Submission blocked: Material content was modified after approval. "
                "Previous approval invalidated. Please re-review and approve before submission."
            )

        opportunity = db.query(DBOpportunity).filter(DBOpportunity.id == app.opportunity_id).first()
        app.status = "Submitted"
        app.submission_method = SUBMISSION_METHOD_EXTERNAL
        app.submission_date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        db.commit()
        db.refresh(app)

        return {
            "status": "success",
            "delivery": "not_transmitted_by_savemyit",
            "message": (
                "Recorded as submitted by you. SavemyIT does not send applications to employers; "
                "this records that you submitted the approved version through the employer's own application channel."
            ),
            "application_status": app.status,
            "submission_method": app.submission_method,
            "submission_date": app.submission_date,
            "approved_hash": app.approved_hash,
            "external_application_url": opportunity.url if opportunity else None,
        }
