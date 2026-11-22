import os
import uuid
import mimetypes
from urllib.parse import quote
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, status, Response
from sqlalchemy.orm import Session
from app.models.db_models import get_db, DBUser
from app.models.schemas import DocumentOut
from app.repositories.database import repo
from app.core.auth import get_current_user
from app.core.config import settings
from app.services.cv_parser import CVParserService
from app.services.document_storage import (
    DocumentNotFound,
    DocumentStorageUnavailable,
    delete_document,
    generate_presigned_download_url,
    read_document,
    store_document,
)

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

    content = await file.read(MAX_FILE_SIZE + 1)
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(status_code=413, detail="File size exceeds maximum limit of 10MB.")
    if not content:
        raise HTTPException(status_code=400, detail="The uploaded file is empty.")
    _validate_file_signature(ext, content)

    # Unique sanitized storage filename
    storage_name = f"{current_user.id}_{uuid.uuid4().hex}{ext}"
    content_type = mimetypes.guess_type(filename)[0] or "application/octet-stream"
    try:
        store_document(storage_name, content, content_type)
    except DocumentStorageUnavailable as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Private document storage is unavailable. Please try again later."
        ) from exc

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

    try:
        content = read_document(doc.filename)
    except DocumentNotFound as exc:
        raise HTTPException(status_code=404, detail="Document file missing on disk.")
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Document file missing on disk.") from exc
    except DocumentStorageUnavailable as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Private document storage is unavailable. Please try again later."
        ) from exc

    filename = quote(doc.original_filename, safe="")
    return Response(
        content=content,
        media_type=mimetypes.guess_type(doc.original_filename)[0] or "application/octet-stream",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{filename}"},
    )

@router.get("/{doc_id}/download-url")
def get_document_download_url(
    doc_id: str,
    current_user: DBUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    doc = repo.get_document_by_id(db, doc_id, current_user.id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found or access denied.")

    try:
        url = generate_presigned_download_url(doc.filename, expires_in=900)
        return {"download_url": url, "filename": doc.original_filename, "expires_in": 900}
    except DocumentStorageUnavailable:
        # Fallback to direct download endpoint if remote S3 is not configured (e.g. in local development)
        return {"download_url": f"/api/v1/documents/{doc.id}/download", "filename": doc.original_filename}


@router.delete("/{doc_id}")
def remove_document(
    doc_id: str,
    current_user: DBUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    doc = repo.get_document_by_id(db, doc_id, current_user.id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found or access denied.")

    try:
        delete_document(doc.filename)
    except Exception as exc:
        pass  # Continue to clean up DB record even if file was already removed from storage

    repo.delete_document(db, doc_id, current_user.id)
    return {"status": "success", "message": "Document deleted successfully."}


@router.post("/parse-cv")
async def parse_cv(
    file: UploadFile = File(...),
    current_user: DBUser = Depends(get_current_user),
):
    filename = file.filename or "uploaded_cv"
    contents = await file.read(MAX_FILE_SIZE + 1)
    if len(contents) > MAX_FILE_SIZE:
        raise HTTPException(status_code=413, detail="File size exceeds maximum limit of 10MB.")
    if not contents:
        raise HTTPException(status_code=400, detail="The uploaded file is empty.")
    
    ext = os.path.splitext(filename)[1].lower()
    if ext not in (".pdf", ".docx"):
        raise HTTPException(status_code=400, detail="Only .pdf and .docx documents are supported.")
    _validate_file_signature(ext, contents)

    if ext == ".pdf":
        text = CVParserService.extract_text_from_pdf(contents)
    else:
        text = CVParserService.extract_text_from_docx(contents)
        
    extracted_summary = CVParserService.extract_facts(text, filename)
    return extracted_summary


def _validate_file_signature(extension: str, content: bytes) -> None:
    signatures = {
        ".pdf": content.startswith(b"%PDF-"),
        ".docx": content.startswith(b"PK\x03\x04"),
        ".png": content.startswith(b"\x89PNG\r\n\x1a\n"),
        ".jpg": content.startswith(b"\xff\xd8\xff"),
        ".jpeg": content.startswith(b"\xff\xd8\xff"),
    }
    if not signatures.get(extension, False):
        raise HTTPException(status_code=400, detail="File contents do not match the selected file type.")
