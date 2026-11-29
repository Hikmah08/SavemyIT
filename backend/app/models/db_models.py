from datetime import datetime, timezone
from sqlalchemy import (
    create_engine, Column, String, Integer, Boolean, Text, DateTime, ForeignKey, UniqueConstraint, inspect
)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker
from app.core.config import settings

Base = declarative_base()

class DBUser(Base):
    __tablename__ = "users"
    
    id = Column(String, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    username = Column(String, unique=True, index=True, nullable=True)
    hashed_password = Column(String, nullable=False)
    full_name = Column(String, nullable=False)
    display_name = Column(String, nullable=True)
    is_active = Column(Boolean, default=True)
    token_version = Column(Integer, nullable=False, default=0, server_default="0")
    password_reset_token = Column(String, nullable=True, index=True)
    password_reset_expires = Column(DateTime, nullable=True)
    avatar_url = Column(String, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    # Relationships
    profile = relationship("DBProfile", back_populates="user", uselist=False, cascade="all, delete-orphan")
    applications = relationship("DBApplication", back_populates="user", cascade="all, delete-orphan")
    documents = relationship("DBDocument", back_populates="user", cascade="all, delete-orphan")

class DBProfile(Base):
    __tablename__ = "profiles"
    
    id = Column(String, primary_key=True, index=True)
    user_id = Column(String, ForeignKey("users.id"), unique=True, nullable=False)
    headline = Column(String, nullable=True)
    phone = Column(String, nullable=True)
    country = Column(String, nullable=True)
    region = Column(String, nullable=True)
    city = Column(String, nullable=True)
    bio = Column(Text, nullable=True)
    
    # Serialized JSON fields for structured details
    education_data = Column(Text, default="[]")
    skills_data = Column(Text, default="[]")
    skill_records_data = Column(Text, default="[]")
    experience_data = Column(Text, default="[]")
    projects_data = Column(Text, default="[]")
    certifications_data = Column(Text, default="[]")
    achievements_data = Column(Text, default="[]")
    links_data = Column(Text, default="[]")
    social_profiles_data = Column(Text, default="[]")
    reusable_vault_data = Column(Text, default="{}")
    preferences_data = Column(Text, default="{}")
    # User-entered identity details (nationality, state of origin, ...). Stored as JSON
    # so new optional form fields never require destructive schema changes.
    personal_details_data = Column(Text, default="{}")
    onboarding_completed = Column(Boolean, default=False)
    onboarding_step = Column(Integer, default=1)
    
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    user = relationship("DBUser", back_populates="profile")

class DBDocument(Base):
    __tablename__ = "documents"
    
    id = Column(String, primary_key=True, index=True)
    user_id = Column(String, ForeignKey("users.id"), nullable=False, index=True)
    filename = Column(String, nullable=False)
    original_filename = Column(String, nullable=False)
    file_type = Column(String, nullable=False)
    file_size = Column(Integer, nullable=False)
    document_type = Column(String, default="cv")
    extracted_text = Column(Text, nullable=True)
    # SHA-256 of the stored bytes; binds approvals to the exact attached file contents.
    file_sha256 = Column(String, nullable=True)
    provenance = Column(String, default="user_upload")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    user = relationship("DBUser", back_populates="documents")

class DBOpportunity(Base):
    __tablename__ = "opportunities"
    
    id = Column(String, primary_key=True, index=True)
    title = Column(String, nullable=False)
    organization = Column(String, nullable=False)
    department = Column(String, nullable=True)
    location = Column(String, nullable=False)
    country = Column(String, default="Not specified by source")
    is_remote = Column(Boolean, default=False)
    industry = Column(String, nullable=False)
    category = Column(String, default="Opportunity")
    employment_type = Column(String, default="Not specified by source")
    duration = Column(String, nullable=True)
    compensation = Column(String, nullable=True)
    deadline = Column(String, nullable=False)
    publication_date = Column(String, nullable=True)
    url = Column(String, nullable=False)
    description = Column(Text, nullable=False)
    requirements_data = Column(Text, default="[]")
    preferred_skills_data = Column(Text, default="[]")
    eligible_levels_data = Column(Text, default="[]")
    source = Column(String, default="External source (unverified)")
    source_type = Column(String, default="External job board")
    verified = Column(Boolean, nullable=False, default=False, server_default="false")
    status = Column(String, default="active")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

class DBApplication(Base):
    __tablename__ = "applications"
    
    id = Column(String, primary_key=True, index=True)
    user_id = Column(String, ForeignKey("users.id"), nullable=False, index=True)
    opportunity_id = Column(String, ForeignKey("opportunities.id"), nullable=False)
    opportunity_title = Column(String, nullable=False)
    organization = Column(String, nullable=False)
    status = Column(String, default="Preparing")
    
    cover_letter = Column(Text, default="")
    cv_version = Column(String, default="Standard CV v1")
    cv_recommendations_data = Column(Text, default="[]")
    answers_data = Column(Text, default="[]")
    attached_document_ids_data = Column(Text, default="[]")
    form_fields_data = Column(Text, default="{}")
    checklist_data = Column(Text, default="{}")
    notes = Column(Text, default="")
    deadline = Column(String, default="")
    
    submission_date = Column(String, nullable=True)
    # How the submission was recorded. SavemyIT does not transmit applications to
    # employers, so the only supported value is "user_reported_external".
    submission_method = Column(String, nullable=True)
    interview_date = Column(String, nullable=True)
    version = Column(Integer, default=1)
    content_hash = Column(String, nullable=True)
    is_approved = Column(Boolean, default=False)
    approved_hash = Column(String, nullable=True)
    approved_at = Column(DateTime, nullable=True)
    
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    user = relationship("DBUser", back_populates="applications")

class DBApprovalRecord(Base):
    __tablename__ = "approval_records"
    
    id = Column(String, primary_key=True, index=True)
    application_id = Column(String, ForeignKey("applications.id"), nullable=False, index=True)
    user_id = Column(String, ForeignKey("users.id"), nullable=False, index=True)
    application_version = Column(Integer, nullable=False)
    content_hash = Column(String, nullable=False)
    user_confirmed = Column(Boolean, default=True)
    approved_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    approver_ip = Column(String, nullable=True)


class DBSavedOpportunity(Base):
    """Per-user bookmark of an opportunity (opportunity rows are shared across users)."""
    __tablename__ = "saved_opportunities"
    __table_args__ = (UniqueConstraint("user_id", "opportunity_id", name="uq_saved_opportunity_user"),)

    id = Column(String, primary_key=True)
    user_id = Column(String, ForeignKey("users.id"), nullable=False, index=True)
    opportunity_id = Column(String, ForeignKey("opportunities.id"), nullable=False, index=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

# Database Engine (Supports SQLite locally and PostgreSQL in production)
def get_engine_args():
    url = settings.db_url
    if "sqlite" in url:
        return {"connect_args": {"check_same_thread": False}}
    # PostgreSQL pool settings
    return {
        "pool_pre_ping": True,
        "pool_size": 10,
        "max_overflow": 20
    }

engine = create_engine(settings.db_url, **get_engine_args())

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def init_db():
    Base.metadata.create_all(bind=engine)
    migrations = {
        "users": {
            "username": "VARCHAR",
            "display_name": "VARCHAR",
            "token_version": "INTEGER NOT NULL DEFAULT 0",
            "password_reset_token": "VARCHAR",
            "password_reset_expires": "TIMESTAMP",
            "avatar_url": "VARCHAR",
        },
        "profiles": {
            "reusable_vault_data": "TEXT DEFAULT '{}'",
            "skill_records_data": "TEXT DEFAULT '[]'",
            "social_profiles_data": "TEXT DEFAULT '[]'",
            "personal_details_data": "TEXT DEFAULT '{}'",
        },
        "documents": {
            "file_sha256": "VARCHAR",
        },
        "applications": {
            "attached_document_ids_data": "TEXT DEFAULT '[]'",
            "checklist_data": "TEXT DEFAULT '{}'",
            "submission_method": "VARCHAR",
            "form_fields_data": "TEXT DEFAULT '{}'",
        },
        "opportunities": {
            "country": "VARCHAR DEFAULT 'Not specified by source'",
            "category": "VARCHAR DEFAULT 'Opportunity'",
            "publication_date": "VARCHAR",
            "eligible_levels_data": "TEXT DEFAULT '[]'",
            "source_type": "VARCHAR DEFAULT 'External job board'",
            "verified": "BOOLEAN NOT NULL DEFAULT FALSE",
        },
    }

    with engine.begin() as conn:
        inspector = inspect(conn)
        existing_tables = set(inspector.get_table_names())
        for table_name, columns in migrations.items():
            if table_name not in existing_tables:
                continue
            existing_columns = {
                column["name"] for column in inspector.get_columns(table_name)
            }
            for column_name, definition in columns.items():
                if column_name not in existing_columns:
                    conn.exec_driver_sql(
                        f"ALTER TABLE {table_name} ADD COLUMN {column_name} {definition}"
                    )
