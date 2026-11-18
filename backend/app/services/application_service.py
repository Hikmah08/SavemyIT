import json
import uuid
from typing import Any
from sqlalchemy.orm import Session
from app.models.db_models import DBApplication
from app.repositories.database import repo
from app.services.approval_service import ApprovalSafetyService

class ApplicationService:
    @staticmethod
    def create_application_from_opportunity(db: Session, opp_id: str, user_id: str) -> DBApplication:
        opp = repo.get_public_opportunity(db, opp_id)
        if not opp:
            raise ValueError(f"Opportunity {opp_id} not found.")
            
        profile = repo.get_full_profile(db, user_id)
        if not profile:
            raise ValueError("Profile not found.")
            
        app_id = f"app_{uuid.uuid4().hex[:12]}"
        
        profile_facts = []
        if profile.education:
            education = profile.education[0]
            education_details = " at ".join(
                value for value in (education.course, education.institution) if value
            )
            if education_details:
                profile_facts.append(f"Profile-listed education: {education_details}.")
        if profile.skills:
            profile_facts.append(f"Profile-listed skills: {', '.join(profile.skills[:4])}.")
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
            deadline=opp.deadline,
            version=1
        )
        new_app.content_hash = ApprovalSafetyService.calculate_content_hash(new_app)
        return repo.save_application(db, new_app)

    @staticmethod
    def update_application_content(db: Session, app_id: str, user_id: str, update_data: dict[str, Any]) -> DBApplication:
        app = repo.get_user_application(db, app_id, user_id)
        if not app:
            raise ValueError(f"Application {app_id} not found or access denied.")
            
        material_change = False
        if "cover_letter" in update_data:
            new_cl = update_data["cover_letter"].strip()
            if new_cl != (app.cover_letter or "").strip():
                app.cover_letter = update_data["cover_letter"]
                material_change = True
                
        if "answers" in update_data:
            app.answers_data = json.dumps(update_data["answers"])
            material_change = True
            
        if "cv_version" in update_data:
            new_cv = update_data["cv_version"].strip()
            if new_cv != (app.cv_version or "").strip():
                app.cv_version = update_data["cv_version"]
                material_change = True
            
        if "notes" in update_data:
            app.notes = update_data["notes"]
        if "interview_date" in update_data:
            app.interview_date = update_data["interview_date"]
        if "attached_document_ids" in update_data:
            app.attached_document_ids_data = json.dumps(update_data["attached_document_ids"])
            material_change = True
        if "checklist" in update_data:
            app.checklist_data = json.dumps(update_data["checklist"])
        if "status" in update_data and not material_change:
            app.status = update_data["status"]
            
        if material_change:
            app.version += 1
            app.content_hash = ApprovalSafetyService.calculate_content_hash(app)
            # Invalidate approval immediately on material change
            app.is_approved = False
            app.approved_hash = None
            app.status = "Ready for review"
                
        db.commit()
        db.refresh(app)
        return app
