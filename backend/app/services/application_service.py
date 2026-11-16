import json
import uuid
from typing import Any
from sqlalchemy.orm import Session
from app.models.db_models import DBApplication, DBOpportunity
from app.repositories.database import repo
from app.services.approval_service import ApprovalSafetyService

class ApplicationService:
    @staticmethod
    def create_application_from_opportunity(db: Session, opp_id: str, user_id: str) -> DBApplication:
        opp = repo.get_opportunity(db, opp_id)
        if not opp:
            # Check curated feed and auto-import the opportunity into DB on first application
            from app.services.opportunity_discovery import NIGERIA_AND_GLOBAL_FEEDS
            feed_item = next((item for item in NIGERIA_AND_GLOBAL_FEEDS if item["id"] == opp_id), None)
            if feed_item:
                opp = DBOpportunity(
                    id=feed_item["id"],
                    title=feed_item["title"],
                    organization=feed_item["organization"],
                    department=feed_item.get("department"),
                    location=feed_item["location"],
                    is_remote=feed_item.get("is_remote", False),
                    industry=feed_item["industry"],
                    employment_type=feed_item.get("employment_type", "Internship"),
                    duration=feed_item.get("duration"),
                    compensation=feed_item.get("compensation"),
                    deadline=feed_item["deadline"],
                    url=feed_item["url"],
                    description=feed_item["description"],
                    requirements_data=json.dumps(feed_item.get("requirements", [])),
                    preferred_skills_data=json.dumps(feed_item.get("preferred_skills", [])),
                    source=feed_item.get("source", "Verified Feed"),
                    status="active"
                )
                db.add(opp)
                db.commit()
                db.refresh(opp)
            else:
                raise ValueError(f"Opportunity {opp_id} not found.")
            
        profile = repo.get_full_profile(db, user_id)
        if not profile:
            raise ValueError("Profile not found.")
            
        app_id = f"app_{uuid.uuid4().hex[:12]}"
        
        # Prepare tailored draft
        edu_str = profile.education[0].institution if profile.education else "University"
        skills_str = ", ".join(profile.skills[:4]) if profile.skills else "software engineering"
        
        cover_letter = (
            f"Dear Hiring Team at {opp.organization},\n\n"
            f"I am writing to express my strong enthusiasm for the {opp.title} position. "
            f"As a student at {edu_str} with hands-on proficiency in {skills_str}, "
            f"I have developed both academic depth and practical skills.\n\n"
            f"In my technical projects, I have learned the importance of scalable design, robust testing, and collaborative problem-solving. "
            f"{opp.organization}'s work in {opp.industry} is exceptionally motivating to me.\n\n"
            f"I would welcome the opportunity to discuss how my background aligns with your team's goals.\n\n"
            f"Sincerely,\n{profile.full_name}"
        )
        
        answers = [
            {
                "question": f"Why are you interested in joining {opp.organization}?",
                "answer": f"I admire {opp.organization}'s engineering culture and focus on high-impact technology in {opp.industry}."
            },
            {
                "question": "What relevant technical experience do you bring to this role?",
                "answer": f"I have practical experience building web applications and backend APIs using {skills_str}."
            }
        ]
        
        req_skills = json.loads(opp.preferred_skills_data or "[]")
        cv_recommendations = [
            f"Tailor CV bullet points to emphasize relevant technologies: {', '.join(req_skills)}.",
            f"Ensure your experience section highlights projects matching {opp.department or opp.industry} objectives."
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
