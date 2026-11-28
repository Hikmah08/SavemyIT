import re
import io
from typing import Any
import pypdf
import docx

class CVParserService:
    MAX_PDF_PAGES = 40
    MAX_TEXT_CHARS = 200_000

    @staticmethod
    def extract_text_from_pdf(file_bytes: bytes) -> str:
        reader = pypdf.PdfReader(io.BytesIO(file_bytes))
        if reader.is_encrypted:
            raise ValueError("Encrypted PDFs are not supported.")
        parts: list[str] = []
        for page in reader.pages[: CVParserService.MAX_PDF_PAGES]:
            extracted = page.extract_text()
            if extracted:
                parts.append(extracted)
            if sum(len(p) for p in parts) > CVParserService.MAX_TEXT_CHARS:
                break
        return "\n".join(parts)[: CVParserService.MAX_TEXT_CHARS]

    @staticmethod
    def extract_text_from_docx(file_bytes: bytes) -> str:
        doc = docx.Document(io.BytesIO(file_bytes))
        text = []
        for p in doc.paragraphs:
            if p.text:
                text.append(p.text)
        return "\n".join(text)[: CVParserService.MAX_TEXT_CHARS]

    @staticmethod
    def extract_facts(raw_text: str, filename: str) -> dict[str, Any]:
        """
        Extracts structured facts from raw resume text while preserving
        exact provenance and marking facts as requiring user verification.
        Never fabricates facts.
        """
        lines = [line.strip() for line in raw_text.splitlines() if line.strip()]
        
        # Email pattern
        email_match = re.search(r"[\w\.-]+@[\w\.-]+\.\w+", raw_text)
        extracted_email = email_match.group(0) if email_match else None
        
        # Phone pattern
        phone_match = re.search(r"(\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4,6}", raw_text)
        extracted_phone = phone_match.group(0) if phone_match else None
        
        # Detect standard skills keywords present in the text
        known_skills_corpus = [
            "Python", "JavaScript", "TypeScript", "React", "Next.js", "FastAPI",
            "SQL", "PostgreSQL", "Docker", "Git", "REST APIs", "AWS", "Linux",
            "Tailwind CSS", "C++", "Java", "HTML", "CSS", "Node.js", "GraphQL"
        ]
        found_skills = []
        for skill in known_skills_corpus:
            # Word boundary check
            pattern = rf"\b{re.escape(skill)}\b"
            if re.search(pattern, raw_text, re.IGNORECASE):
                found_skills.append(skill)
                
        # Candidate name inference (first non-empty line if reasonably short)
        inferred_name = lines[0] if lines and len(lines[0].split()) <= 4 else None

        return {
            "source_document": filename,
            "raw_text_length": len(raw_text),
            "extracted_data": {
                "inferred_name": inferred_name,
                "email": extracted_email,
                "phone": extracted_phone,
                "skills_found": found_skills,
                "preview_snippets": lines[:8]
            },
            "status": "pending_user_review",
            "note": "Extracted from uploaded document. Review and accept facts before committing to verified profile."
        }
