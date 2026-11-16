import os
import uuid
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from app.models.db_models import get_db, DBUser
from app.models.schemas import DocumentOut
from app.repositories.database import repo
from app.core.auth import get_current_user
from app.core.config import settings
from app.services.cv_parser import CVParserService

router = APIRouter()

MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB

@router.post("/upload", response_model=DocumentOut)
async def upload_document(
    file: UploadFile = File(...),
    document_type: str = Form("cv"),
    current_user: DBUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    filename = file.filename or "uploaded_file"
    ext = os.path.splitext(filename)[1].lower()
    
    allowed_exts = [".pdf", ".docx", ".png", ".jpg", ".jpeg"]
    if ext not in allowed_exts:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Allowed types: {', '.join(allowed_exts)}"
        )

    content = await file.read()
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(status_code=400, detail="File size exceeds maximum limit of 10MB.")

    # Unique sanitized storage filename
    storage_name = f"{current_user.id}_{uuid.uuid4().hex[:8]}{ext}"
    storage_path = os.path.join(settings.UPLOADS_DIR, storage_name)

    with open(storage_path, "wb") as f:
        f.write(content)

    extracted_text = None
    if ext == ".pdf":
        try:
            extracted_text = CVParserService.extract_text_from_pdf(content)
        except Exception:
            extracted_text = ""
    elif ext == ".docx":
        try:
            extracted_text = CVParserService.extract_text_from_docx(content)
        except Exception:
            extracted_text = ""

    doc = repo.save_document(
        db=db,
        user_id=current_user.id,
        filename=storage_name,
        original_filename=filename,
        file_type=ext,
        file_size=len(content),
        doc_type=document_type,
        extracted_text=extracted_text
    )

    return doc

@router.get("", response_model=list[DocumentOut])
def list_user_documents(
    current_user: DBUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    return repo.get_user_documents(db, current_user.id)

@router.get("/{doc_id}/download")
def download_document(
    doc_id: str,
    current_user: DBUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    doc = repo.get_document_by_id(db, doc_id, current_user.id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found or access denied.")

    filepath = os.path.join(settings.UPLOADS_DIR, doc.filename)
    if not os.path.exists(filepath):
        raise HTTPException(status_code=404, detail="Document file missing on disk.")

    return FileResponse(filepath, filename=doc.original_filename)

@router.post("/parse-cv")
async def parse_cv(file: UploadFile = File(...)):
    filename = file.filename or "uploaded_cv"
    contents = await file.read()
    
    if filename.lower().endswith(".pdf"):
        text = CVParserService.extract_text_from_pdf(contents)
    elif filename.lower().endswith(".docx"):
        text = CVParserService.extract_text_from_docx(contents)
    else:
        raise HTTPException(status_code=400, detail="Only .pdf and .docx documents are supported.")
        
    extracted_summary = CVParserService.extract_facts(text, filename)
    return extracted_summary
