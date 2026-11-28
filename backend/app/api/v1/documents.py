import hashlib
import io
import logging
import mimetypes
import os
import re
import unicodedata
import uuid
import zipfile
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile, status
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

from app.core.auth import get_current_user
from app.core.config import settings
from app.models.db_models import DBUser, get_db
from app.models.schemas import DocumentOut
from app.repositories.database import repo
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
logger = logging.getLogger("savemyit.documents")

MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB
# DOCX is a zip archive; bound decompressed size and entry count (zip-bomb guard).
MAX_DOCX_UNCOMPRESSED = 60 * 1024 * 1024
MAX_DOCX_ENTRIES = 2000
ALLOWED_EXTENSIONS = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
}
ALLOWED_DOCUMENT_TYPES = {"cv", "transcript", "certificate", "cover_letter", "recommendation_letter", "other"}


def _safe_display_name(filename: str | None) -> str:
    """Keep a readable original name without paths, control characters or unbounded length."""
    name = os.path.basename((filename or "").replace("\\", "/")).strip()
    name = unicodedata.normalize("NFC", name)
    name = "".join(ch for ch in name if unicodedata.category(ch)[0] != "C")
    name = re.sub(r"\s+", " ", name)
    if not name or name in {".", ".."}:
        name = "uploaded_file"
    stem, ext = os.path.splitext(name)
    return stem[:120] + ext[:10]


def _validate_docx_structure(content: bytes) -> None:
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            entries = archive.infolist()
            if len(entries) > MAX_DOCX_ENTRIES or sum(e.file_size for e in entries) > MAX_DOCX_UNCOMPRESSED:
                raise HTTPException(status_code=400, detail="The DOCX file is too large when decompressed.")
            names = {e.filename for e in entries}
            if "[Content_Types].xml" not in names or "word/document.xml" not in names:
                raise HTTPException(status_code=400, detail="The file is not a valid Word (.docx) document.")
    except zipfile.BadZipFile as exc:
        raise HTTPException(status_code=400, detail="The file is not a valid Word (.docx) document.") from exc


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
    if extension == ".docx":
        _validate_docx_structure(content)


def _extract_text(ext: str, content: bytes) -> str:
    if ext == ".pdf":
        return CVParserService.extract_text_from_pdf(content)
    if ext == ".docx":
        return CVParserService.extract_text_from_docx(content)
    return ""


async def _read_upload(file: UploadFile) -> bytes:
    content = await file.read(MAX_FILE_SIZE + 1)
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(status_code=413, detail="File size exceeds maximum limit of 10MB.")
    if not content:
        raise HTTPException(status_code=400, detail="The uploaded file is empty.")
    return content


@router.post("/upload", response_model=DocumentOut)
async def upload_document(
    file: UploadFile = File(...),
    document_type: str = Form("cv"),
    current_user: DBUser = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    document_type = document_type.strip().lower()
    if document_type not in ALLOWED_DOCUMENT_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported document type. Allowed types: {', '.join(sorted(ALLOWED_DOCUMENT_TYPES))}",
        )
    display_name = _safe_display_name(file.filename)
    ext = os.path.splitext(display_name)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Allowed types: {', '.join(ALLOWED_EXTENSIONS)}"
        )

    content = await _read_upload(file)
    _validate_file_signature(ext, content)

    # Storage key is server-generated; the user-supplied name is metadata only.
    storage_name = f"{current_user.id}_{uuid.uuid4().hex}{ext}"
    content_type = ALLOWED_EXTENSIONS[ext]
    try:
        await run_in_threadpool(store_document, storage_name, content, content_type)
    except DocumentStorageUnavailable as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Private document storage is unavailable. Please try again later."
        ) from exc

    try:
        extracted_text = await run_in_threadpool(_extract_text, ext, content)
    except Exception as exc:  # parser libraries raise many types on malformed input
        logger.info("Text extraction failed for uploaded %s: %s", ext, type(exc).__name__)
        extracted_text = ""

    try:
        doc = repo.save_document(
            db=db,
            user_id=current_user.id,
            filename=storage_name,
            original_filename=display_name,
            file_type=ext,
            file_size=len(content),
            doc_type=document_type,
            extracted_text=extracted_text,
            file_sha256=hashlib.sha256(content).hexdigest(),
        )
    except Exception:
        # Do not leave an orphaned private file if the metadata write fails.
        db.rollback()
        try:
            await run_in_threadpool(delete_document, storage_name)
        except DocumentStorageUnavailable:
            logger.error("Could not remove orphaned upload after database failure")
        raise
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
    except (DocumentNotFound, FileNotFoundError) as exc:
        raise HTTPException(status_code=404, detail="Document file is missing from storage.") from exc
    except DocumentStorageUnavailable as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Private document storage is unavailable. Please try again later."
        ) from exc

    filename = quote(doc.original_filename, safe="")
    media_type = ALLOWED_EXTENSIONS.get(doc.file_type) or mimetypes.guess_type(doc.original_filename)[0]
    return Response(
        content=content,
        media_type=media_type or "application/octet-stream",
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{filename}",
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
        },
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
    except DocumentStorageUnavailable as exc:
        if settings.is_production:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Private document storage is unavailable. Please try again later.",
            ) from exc
        # Local development without S3: use the authenticated streaming endpoint.
        return {"download_url": f"{settings.API_V1_STR}/documents/{doc.id}/download", "filename": doc.original_filename}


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
    except DocumentStorageUnavailable as exc:
        # Keep the record so the private file is not orphaned and the user can retry.
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The document could not be deleted from private storage. Please try again later.",
        ) from exc

    repo.delete_document(db, doc_id, current_user.id)
    return {
        "status": "success",
        "message": "Document deleted. Any application that attached it must be re-approved.",
    }


@router.post("/parse-cv")
async def parse_cv(
    file: UploadFile = File(...),
    current_user: DBUser = Depends(get_current_user),
):
    filename = _safe_display_name(file.filename or "uploaded_cv")
    ext = os.path.splitext(filename)[1].lower()
    if ext not in (".pdf", ".docx"):
        raise HTTPException(status_code=400, detail="Only .pdf and .docx documents are supported.")
    contents = await _read_upload(file)
    _validate_file_signature(ext, contents)

    try:
        text = await run_in_threadpool(_extract_text, ext, contents)
    except Exception as exc:
        logger.info("CV parsing failed for %s: %s", ext, type(exc).__name__)
        raise HTTPException(status_code=422, detail="The document could not be read. It may be damaged or password-protected.") from exc

    return CVParserService.extract_facts(text, filename)
