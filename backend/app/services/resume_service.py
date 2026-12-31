from __future__ import annotations

import io
import re
import uuid
from pathlib import Path

import pymupdf
from docx import Document
from fastapi import HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.resume import Resume
from app.models.user import User
from app.services.skill_engine import extract_skills_from_text

ALLOWED_EXTENSIONS = {".pdf", ".docx"}
SECTION_HEADERS = {
    "skills": ["skills", "technical skills", "core competencies", "technologies", "tech stack"],
    "experience": ["experience", "work experience", "employment", "internships", "professional experience"],
    "projects": ["projects", "academic projects", "personal projects", "key projects"],
    "education": ["education", "academic background", "qualifications"],
    "certifications": ["certifications", "certificates", "licenses", "courses"],
}


def clean_text(raw: str) -> str:
    text = raw.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def extract_text_from_pdf(data: bytes) -> str:
    doc = pymupdf.open(stream=data, filetype="pdf")
    try:
        return "\n".join(page.get_text("text") for page in doc)
    finally:
        doc.close()


def extract_text_from_docx(data: bytes) -> str:
    doc = Document(io.BytesIO(data))
    parts = [p.text for p in doc.paragraphs if p.text.strip()]
    for table in doc.tables:
        for row in table.rows:
            parts.append(" | ".join(cell.text.strip() for cell in row.cells if cell.text.strip()))
    return "\n".join(parts)


def identify_sections(text: str) -> dict[str, str]:
    sections: dict[str, list[str]] = {"general": []}
    current = "general"
    for line in text.split("\n"):
        stripped = line.strip()
        if not stripped:
            continue
        low = re.sub(r"[:\-\s]+$", "", stripped.lower())
        matched_section = None
        if len(low) <= 40:
            for key, headers in SECTION_HEADERS.items():
                if low in headers:
                    matched_section = key
                    break
        if matched_section:
            current = matched_section
            sections.setdefault(current, [])
        else:
            sections.setdefault(current, []).append(stripped)
    return {k: "\n".join(v) for k, v in sections.items() if v}


def detect_experience(text: str) -> dict:
    years_matches = re.findall(r"(\d+(?:\.\d+)?)\s*\+?\s*(?:years?|yrs?)\b", text.lower())
    years = max((float(m) for m in years_matches), default=0.0)
    years = min(years, 40.0)
    lower = text.lower()
    if years >= 5:
        level = "senior"
    elif years >= 2:
        level = "mid"
    elif years > 0 or "intern" in lower or "internship" in lower:
        level = "entry" if years >= 1 else "intern"
    else:
        level = "student"
    return {"estimated_years": years, "detected_level": level}


def parse_and_store_resume(
    db: Session,
    user: User,
    upload: UploadFile,
    consent_given: bool,
) -> Resume:
    if not consent_given:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Explicit user consent is required before processing a resume.",
        )

    settings = get_settings()
    filename = Path(upload.filename or "resume.pdf").name
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type '{ext}'. Allowed formats: PDF, DOCX.",
        )

    raw_bytes = upload.file.read()
    max_bytes = settings.max_resume_size_mb * 1024 * 1024
    if not raw_bytes:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty.")
    if len(raw_bytes) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Resume exceeds maximum allowed size of {settings.max_resume_size_mb} MB.",
        )

    try:
        if ext == ".pdf":
            raw_text = extract_text_from_pdf(raw_bytes)
        else:
            raw_text = extract_text_from_docx(raw_bytes)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Could not extract text from resume: {exc}",
        ) from exc

    cleaned = clean_text(raw_text)
    sections = identify_sections(cleaned)
    experience = detect_experience(cleaned)
    skill_candidates = extract_skills_from_text(db, cleaned, use_semantic_fallback=True)

    # Save file securely inside per-user directory with UUID filename
    user_dir = Path(settings.upload_dir) / str(user.id)
    user_dir.mkdir(parents=True, exist_ok=True)
    stored_file = user_dir / f"{uuid.uuid4()}{ext}"
    stored_file.write_bytes(raw_bytes)

    parsed_payload = {
        "sections_detected": list(sections.keys()),
        "skills": [
            {**c, "skill_id": str(c["skill_id"])} for c in skill_candidates
        ],
        "experience": experience,
        "education_snippet": sections.get("education", "")[:600],
        "projects_snippet": sections.get("projects", "")[:800],
        "certifications_snippet": sections.get("certifications", "")[:600],
        "note": "Please confirm or adjust extracted skills and proficiency levels before saving.",
    }

    resume = Resume(
        user_id=user.id,
        original_filename=filename,
        stored_path=str(stored_file),
        mime_type=upload.content_type or ("application/pdf" if ext == ".pdf" else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
        size_bytes=len(raw_bytes),
        consent_given=True,
        status="parsed",
        extracted_text=cleaned[:20000],
        parsed_data=parsed_payload,
    )
    db.add(resume)
    db.commit()
    db.refresh(resume)
    return resume


def delete_resume_file(resume: Resume) -> None:
    try:
        path = Path(resume.stored_path)
        if path.exists() and path.is_file():
            path.unlink()
    except OSError:
        pass
