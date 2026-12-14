"""KanoonAgent API — upload / paste a rent agreement, get the four agents'
output: clauses, Roman Urdu explanation, risk flags, draft letter."""

import os
import tempfile

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..database import get_db
from ..kanoon import (DISCLAIMER, GENERATION_MODE, analyze_text,
                      generate_draft)
from ..models import Clause, Document, Draft, User
from ..ocr import ALLOWED_EXTENSIONS, MAX_BYTES, extract_text

router = APIRouter()

SAMPLE_META = [
    {"filename": "sample-a-fair-agreement.txt",
     "title": "Sample A — Fair Rent Agreement (mostly green)",
     "description": "2 months' advance, 60 days' notice, 10% yearly increase cap."},
    {"filename": "sample-b-risky-agreement.txt",
     "title": "Sample B — Risky Rent Agreement (several red flags)",
     "description": "6 months' non-refundable advance, 7 days' eviction notice, 25% increase."},
    {"filename": "sample-c-mixed-agreement.txt",
     "title": "Sample C — Mixed Rent Agreement (amber flags)",
     "description": "3 months' advance, no increase cap, 24-month lock-in penalty."},
]


class AnalyzeTextIn(BaseModel):
    title: str = "Pasted rent agreement"
    text: str


class DraftIn(BaseModel):
    tenant_name: str = "Kirayedar"
    landlord_name: str = "Malik-e-Makan"
    property_address: str = "mentioned property"
    date: str = ""


def _clause_dict(c: Clause) -> dict:
    return {"id": c.id, "number": c.number, "text": c.text,
            "category": c.category, "category_label": c.category_label,
            "risk": c.risk, "risk_reason_en": c.risk_reason_en,
            "risk_reason_roman_urdu": c.risk_reason_roman_urdu,
            "explanation_roman_urdu": c.explanation_roman_urdu}


def _document_dict(doc: Document, db: Session) -> dict:
    clauses = (db.query(Clause).filter(Clause.document_id == doc.id)
               .order_by(Clause.number).all())
    drafts = (db.query(Draft).filter(Draft.document_id == doc.id)
              .order_by(Draft.id.desc()).all())
    clause_dicts = [_clause_dict(c) for c in clauses]
    return {
        "id": doc.id, "title": doc.title, "doc_type": doc.doc_type,
        "filename": doc.filename, "ocr_mode": doc.ocr_mode,
        "overall_risk": doc.overall_risk,
        "summary_roman_urdu": doc.summary_roman_urdu,
        "original_text": doc.original_text,
        "generation_mode": GENERATION_MODE, "disclaimer": DISCLAIMER,
        "red_count": sum(1 for c in clause_dicts if c["risk"] == "red"),
        "amber_count": sum(1 for c in clause_dicts if c["risk"] == "amber"),
        "clauses": clause_dicts,
        "drafts": [{"id": d.id, "title": d.title, "body": d.body,
                    "draft_type": d.draft_type} for d in drafts],
    }


def _save_analysis(db: Session, user: User, title: str, filename: str,
                   text: str, ocr_mode: str) -> Document:
    analysis = analyze_text(text)
    doc = Document(owner_id=user.id, title=title, doc_type=analysis["document_type"],
                   filename=filename, original_text=text, ocr_mode=ocr_mode,
                   overall_risk=analysis["overall_risk"],
                   summary_roman_urdu=analysis["summary_roman_urdu"])
    db.add(doc)
    db.flush()
    for c in analysis["clauses"]:
        db.add(Clause(document_id=doc.id, number=c["number"], text=c["text"],
                      category=c["category"], category_label=c["category_label"],
                      risk=c["risk"], risk_reason_en=c["risk_reason_en"],
                      risk_reason_roman_urdu=c["risk_reason_roman_urdu"],
                      explanation_roman_urdu=c["explanation_roman_urdu"]))
    db.commit()
    db.refresh(doc)
    return doc


@router.get("/document-types")
def document_types():
    return {"supported_mvp": ["rent_agreement"],
            "coming_later": ["fir", "nikah_nama", "court_notice", "job_contract"],
            "note": "MVP covers rent agreements only. Other document types are "
                    "structured in code for later, not analysed yet."}


@router.get("/samples")
def samples():
    return {"samples": SAMPLE_META,
            "note": "Demo documents created for this project. No real person's document."}


@router.post("/analyze-text")
def analyze_text_endpoint(payload: AnalyzeTextIn,
                          user: User = Depends(get_current_user),
                          db: Session = Depends(get_db)):
    if not payload.text or len(payload.text.strip()) < 50:
        raise HTTPException(status_code=400,
                            detail="Text is too short — paste the full agreement text (at least 50 characters).")
    doc = _save_analysis(db, user, payload.title, "pasted-text.txt",
                         payload.text, "text")
    return _document_dict(doc, db)


@router.post("/upload")
async def upload(file: UploadFile = File(...),
                 user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    filename = file.filename or "document"
    ext = os.path.splitext(filename.lower())[1]
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Allowed: .txt, .pdf, .png, .jpg, .jpeg, .webp (max 5 MB).")
    data = await file.read()
    if len(data) > MAX_BYTES:
        raise HTTPException(status_code=400, detail="File is larger than 5 MB.")
    if len(data) == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
        tmp.write(data)
        tmp_path = tmp.name
    try:
        text, ocr_mode, note = extract_text(tmp_path, filename)
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
    if not text.strip():
        # Store nothing; tell the caller exactly why, and offer the paste path.
        return {"uploaded": False, "filename": filename, "ocr_mode": ocr_mode,
                "note": note, "generation_mode": GENERATION_MODE,
                "disclaimer": DISCLAIMER,
                "hint": "Paste the agreement text with the 'Paste text' option instead."}
    doc = _save_analysis(db, user, filename, filename, text, ocr_mode)
    result = _document_dict(doc, db)
    result["uploaded"] = True
    result["ocr_note"] = note
    return result


@router.get("/documents")
def list_documents(user: User = Depends(get_current_user),
                   db: Session = Depends(get_db)):
    docs = (db.query(Document).filter(Document.owner_id == user.id)
            .order_by(Document.id.desc()).all())
    return [{"id": d.id, "title": d.title, "doc_type": d.doc_type,
             "filename": d.filename, "ocr_mode": d.ocr_mode,
             "overall_risk": d.overall_risk,
             "summary_roman_urdu": d.summary_roman_urdu} for d in docs]


@router.get("/documents/{document_id}")
def get_document(document_id: int, user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    doc = (db.query(Document).filter(Document.id == document_id,
                                     Document.owner_id == user.id).first())
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return _document_dict(doc, db)


@router.post("/documents/{document_id}/draft")
def create_draft(document_id: int, payload: DraftIn,
                 user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    doc = (db.query(Document).filter(Document.id == document_id,
                                     Document.owner_id == user.id).first())
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    clauses = (db.query(Clause).filter(Clause.document_id == doc.id)
               .order_by(Clause.number).all())
    analysis = {"clauses": [{"number": c.number, "category": c.category,
                             "category_label": c.category_label, "risk": c.risk,
                             "risk_reason_roman_urdu": c.risk_reason_roman_urdu}
                            for c in clauses]}
    draft = generate_draft(analysis, tenant_name=payload.tenant_name,
                           landlord_name=payload.landlord_name,
                           property_address=payload.property_address,
                           date=payload.date)
    row = Draft(document_id=doc.id, draft_type=draft["draft_type"],
                title=draft["title"], body=draft["body"])
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"id": row.id, **draft}
