import json
import uuid
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models.db_models import DBApplication, DBDocument
from app.models.schemas import (
    POST_SUBMISSION_STATUSES,
    USER_SETTABLE_DRAFT_STATUSES,
    ApplicationUpdate,
)
from app.repositories.database import repo
from app.services.form_prep_service import validate_form_fields

FORM_FIELD_LABELS = {
    "full_name": "Full legal name", "email": "Email", "phone": "Phone", "graduation_year": "Graduation year",
    "linkedin_url": "LinkedIn URL", "github_portfolio": "GitHub / portfolio URL", "availability": "Availability",
}
from app.services.approval_service import (
    FINAL_STATUSES, ApprovalError, ApprovalSafetyService, source_deadline_passed,
)

# Checklist items derived from server state; clients cannot set them.
SERVER_OWNED_CHECKLIST_KEYS = {"user_approval_received"}


class ApplicationService:
    @staticmethod
    def create_application_from_opportunity(db: Session, opp_id: str, user_id: str) -> DBApplication:
        opp = repo.get_public_opportunity(db, opp_id)
        if not opp:
            raise LookupError(f"Opportunity {opp_id} not found.")
        if source_deadline_passed(opp.deadline, datetime.now(timezone.utc).date()):
            raise ValueError("The employer's stated closing date for this opportunity has passed.")

        profile = repo.get_full_profile(db, user_id)
        if not profile:
            raise LookupError("Profile not found.")

        existing = (
            db.query(DBApplication)
            .filter(
                DBApplication.user_id == user_id,
                DBApplication.opportunity_id == opp.id,
                DBApplication.status.notin_(["Withdrawn"]),
            )
            .order_by(DBApplication.created_at.desc())
            .first()
        )
        if existing:
            # Re-opening the same opportunity returns the existing draft rather than
            # silently creating duplicates the user then has to reconcile.
            return existing

        app_id = f"app_{uuid.uuid4().hex[:12]}"

        # Only facts the user saved are quoted; anything else is an explicit placeholder.
        profile_facts = []
        if profile.education:
            education = profile.education[0]
            education_details = " at ".join(
                value for value in (education.course, education.institution) if value
            )
            if education_details:
                profile_facts.append(f"Profile-listed education: {education_details}.")
        skill_names = profile.get_skill_names()
        if skill_names:
            profile_facts.append(f"Profile-listed skills: {', '.join(skill_names[:4])}.")
        if profile.projects:
            profile_facts.append(f"Profile-listed project: {profile.projects[0].title}.")
        if not profile_facts:
            profile_facts.append(
                "[Add accurate details about your education, skills, projects, and experience before approval.]"
            )

        cover_letter = (
            f"Dear Hiring Team at {opp.organization},\n\n"
            f"I am applying for the {opp.title} position.\n\n"
            f"{' '.join(profile_facts)}\n\n"
            f"[Add your personal reason for applying and any relevant examples before approval.]\n\n"
            f"Sincerely,\n{profile.full_name}"
        )

        answers = [
            {
                "question": f"Why are you interested in joining {opp.organization}?",
                "answer": f"[Add your personal reason for applying to {opp.title} at {opp.organization}.]"
            },
            {
                "question": "What relevant technical experience do you bring to this role?",
                "answer": "[Add a specific, accurate example from your experience or projects before approval.]"
            }
        ]

        req_skills = json.loads(opp.preferred_skills_data or "[]")
        if req_skills:
            cv_recommendations = [
                f"Highlight only profile-listed skills that match source tags: {', '.join(req_skills)}."
            ]
        else:
            cv_recommendations = [
                "Review the original listing and include only skills and experience you can substantiate."
            ]

        new_app = DBApplication(
            id=app_id,
            user_id=user_id,
            opportunity_id=opp.id,
            opportunity_title=opp.title,
            organization=opp.organization,
            status="Preparing",
            cover_letter=cover_letter,
            cv_recommendations_data=json.dumps(cv_recommendations),
            answers_data=json.dumps(answers),
            attached_document_ids_data="[]",
            form_fields_data="{}",
            cv_version="Standard CV v1",
            checklist_data="{}",
            notes="",
            deadline=opp.deadline,
            version=1
        )
        saved = repo.save_application(db, new_app)
        # Hash the persisted row so column defaults can never make the stored hash stale.
        saved.content_hash = ApprovalSafetyService.calculate_content_hash(saved, [])
        db.commit()
        db.refresh(saved)
        return saved

    @staticmethod
    def update_application_content(
        db: Session, app_id: str, user_id: str, update: ApplicationUpdate
    ) -> DBApplication:
        app = repo.get_user_application(db, app_id, user_id, for_update=True)
        if not app:
            raise LookupError(f"Application {app_id} not found.")

        fields = update.model_fields_set
        is_final = app.status in FINAL_STATUSES
        material_change = False

        if "cover_letter" in fields and update.cover_letter is not None:
            if update.cover_letter.strip() != (app.cover_letter or "").strip():
                app.cover_letter = update.cover_letter
                material_change = True

        if "answers" in fields and update.answers is not None:
            new_answers = [answer.model_dump() for answer in update.answers]
            if new_answers != json.loads(app.answers_data or "[]"):
                app.answers_data = json.dumps(new_answers)
                material_change = True

        if "cv_version" in fields and update.cv_version is not None:
            if update.cv_version.strip() != (app.cv_version or "").strip():
                app.cv_version = update.cv_version.strip()
                material_change = True

        if "attached_document_ids" in fields and update.attached_document_ids is not None:
            requested = list(dict.fromkeys(update.attached_document_ids))
            owned = {
                doc_id for (doc_id,) in db.query(DBDocument.id)
                .filter(DBDocument.user_id == user_id, DBDocument.id.in_(requested)).all()
            } if requested else set()
            if set(requested) - owned:
                raise ValueError("Attached documents must be documents in your own vault.")
            if requested != json.loads(app.attached_document_ids_data or "[]"):
                app.attached_document_ids_data = json.dumps(requested)
                material_change = True

        if "form_fields" in fields and update.form_fields is not None:
            cleaned = {k: (v or "").strip() for k, v in update.form_fields.items()}
            errors = validate_form_fields(cleaned)
            if errors:
                raise ValueError(
                    "Fix the application form before saving: "
                    + "; ".join(f"{FORM_FIELD_LABELS.get(k, k)}: {msg}" for k, msg in errors.items())
                )
            cleaned = {k: v for k, v in cleaned.items() if v}
            if cleaned != json.loads(getattr(app, "form_fields_data", None) or "{}"):
                app.form_fields_data = json.dumps(cleaned)
                material_change = True

        if material_change and is_final:
            db.rollback()
            raise ApprovalError(
                f"Application is already '{app.status}'. Its submitted content can no longer be edited."
            )

        if "notes" in fields and update.notes is not None:
            app.notes = update.notes
        if "interview_date" in fields:
            app.interview_date = update.interview_date
        if "checklist" in fields and update.checklist is not None:
            checklist = {
                key: value for key, value in update.checklist.items()
                if key not in SERVER_OWNED_CHECKLIST_KEYS and len(key) <= 80
            }
            app.checklist_data = json.dumps(checklist)

        if "status" in fields and update.status is not None and not material_change:
            ApplicationService._apply_status(app, update.status)

        if material_change:
            app.version = (app.version or 1) + 1
            # Invalidate approval immediately on material change.
            app.is_approved = False
            app.approved_hash = None
            app.approved_at = None
            app.status = "Ready for review"
        app.content_hash = ApprovalSafetyService.current_hash(db, app)

        db.commit()
        db.refresh(app)
        return app

    @staticmethod
    def _apply_status(app: DBApplication, requested: str) -> None:
        """Only tracking statuses are user-settable; approval/submission are server-controlled."""
        if requested == app.status:
            return
        if requested in {"Approved", "Submitted", "Awaiting approval"}:
            raise ApprovalError(f"Status '{requested}' is set only through the approval workflow.")
        if requested == "Withdrawn":
            app.status = requested
            return
        if requested in POST_SUBMISSION_STATUSES:
            if not app.submission_date:
                raise ApprovalError("Interview and outcome statuses apply only after the application is submitted.")
            app.status = requested
            return
        if requested in USER_SETTABLE_DRAFT_STATUSES:
            if app.status in FINAL_STATUSES or app.is_approved:
                raise ApprovalError("An approved or submitted application cannot be moved back to a draft status.")
            app.status = requested
            return
        raise ValueError(f"Unknown application status '{requested}'.")
