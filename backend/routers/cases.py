"""Case Search & Tracker API (core product).

Search by case number, party name, FIR number, court or case type, with
status filters. Related cases, tracking, hearing updates, user-entered
cases, and the public-sources directory (Layers B/C — link-out only).
"""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..cases import related_cases, search_cases, status_counts
from ..database import get_db
from ..kanoon import DISCLAIMER
from ..models import (CASE_STATUSES, CaseStatusEvent, LegalCase, TrackedCase,
                      User)
from ..sources import CASE_TYPES, COURTS, SOURCES

router = APIRouter()

DEMO_DISCLAIMER = ("Demo data only. Case status must be verified on the official "
                   "court portal / with a lawyer. This is not legal advice.")


class CaseIn(BaseModel):
    case_number: str
    title: str
    court: str
    case_type: str = "Criminal"
    fir_number: str = ""
    petitioner: str = ""
    respondent: str = ""
    section_law: str = ""
    status: str = "Pending"
    status_detail: str = ""
    filing_date: str = ""
    last_hearing_date: str = ""
    next_hearing_date: str = ""
    judge: str = ""
    summary: str = ""
    cited_case_numbers: str = ""


class HearingIn(BaseModel):
    event_date: str
    status: str
    note: str = ""


class TrackIn(BaseModel):
    note: str = ""
    remind_days_before: int = 1


def _case_dict(c: LegalCase) -> dict:
    return {
        "id": c.id, "case_number": c.case_number, "title": c.title,
        "court": c.court, "case_type": c.case_type, "fir_number": c.fir_number,
        "petitioner": c.petitioner, "respondent": c.respondent,
        "section_law": c.section_law, "status": c.status,
        "status_detail": c.status_detail, "filing_date": c.filing_date,
        "last_hearing_date": c.last_hearing_date,
        "next_hearing_date": c.next_hearing_date, "judge": c.judge,
        "summary": c.summary,
        "cited_case_numbers": c.cited_case_numbers,
        "is_demo": bool(c.is_demo), "source": c.source,
    }


def _case_detail(c: LegalCase, db: Session, user: User | None) -> dict:
    all_cases = db.query(LegalCase).all()
    events = (db.query(CaseStatusEvent)
              .filter(CaseStatusEvent.case_id == c.id)
              .order_by(CaseStatusEvent.event_date).all())
    tracked = False
    if user is not None:
        tracked = db.query(TrackedCase).filter(
            TrackedCase.user_id == user.id, TrackedCase.case_id == c.id).first() is not None
    return {
        **_case_dict(c),
        "disclaimer": DEMO_DISCLAIMER if c.is_demo else DISCLAIMER,
        "related": [{"case": _case_dict(rc["case"]), "reason": rc["reason"]}
                    for rc in related_cases(c, all_cases)],
        "events": [{"id": e.id, "event_date": e.event_date, "status": e.status,
                    "note": e.note, "added_by": e.added_by} for e in events],
        "tracked_by_you": tracked,
    }


@router.get("/statuses")
def statuses():
    return {"statuses": CASE_STATUSES,
            "courts": COURTS, "case_types": CASE_TYPES,
            "disclaimer": DEMO_DISCLAIMER}


@router.get("/sources")
def sources():
    return {"sources": SOURCES,
            "note": "Link-out directory only. KanoonAgent does not scrape these "
                    "sites and does not own their data. Verify live status on the "
                    "court's own portal."}


@router.get("/search")
def search(q: str = "", court: str = "", case_type: str = "", status: str = "",
           db: Session = Depends(get_db)):
    cases = db.query(LegalCase).order_by(LegalCase.case_number).all()
    found = search_cases(cases, q=q, court=court, case_type=case_type, status=status)
    return {"query": q, "count": len(found),
            "status_counts": status_counts(cases),
            "disclaimer": DEMO_DISCLAIMER,
            "results": [_case_dict(c) for c in found]}


@router.get("/tracked")
def my_tracked(user: User = Depends(get_current_user),
               db: Session = Depends(get_db)):
    rows = (db.query(TrackedCase).filter(TrackedCase.user_id == user.id)
            .order_by(TrackedCase.id.desc()).all())
    out = []
    for row in rows:
        case = db.query(LegalCase).filter(LegalCase.id == row.case_id).first()
        if case:
            d = _case_dict(case)
            d["tracking_note"] = row.note
            d["remind_days_before"] = row.remind_days_before
            out.append(d)
    return {"tracked": out, "disclaimer": DEMO_DISCLAIMER}


@router.post("")
def add_case(payload: CaseIn, user: User = Depends(get_current_user),
             db: Session = Depends(get_db)):
    if payload.status not in CASE_STATUSES:
        raise HTTPException(status_code=400,
                            detail=f"Invalid status. Use one of: {', '.join(CASE_STATUSES)}")
    if payload.court not in COURTS:
        raise HTTPException(status_code=400,
                            detail=f"Unknown court. Use one of: {', '.join(COURTS)}")
    if db.query(LegalCase).filter(LegalCase.case_number == payload.case_number).first():
        raise HTTPException(status_code=400, detail="A case with this case number already exists")
    case = LegalCase(**payload.model_dump(), is_demo=0, source="user-entered")
    db.add(case)
    db.commit()
    db.refresh(case)
    db.add(CaseStatusEvent(case_id=case.id, event_date=payload.filing_date or "",
                           status=payload.status,
                           note="Case added by user.", added_by=user.email))
    db.commit()
    return _case_detail(case, db, user)


@router.get("/{case_id}")
def get_case(case_id: int, db: Session = Depends(get_db),
             user: User | None = Depends(get_current_user)):
    case = db.query(LegalCase).filter(LegalCase.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    return _case_detail(case, db, user)


@router.post("/{case_id}/track")
def track_case(case_id: int, payload: TrackIn,
               user: User = Depends(get_current_user),
               db: Session = Depends(get_db)):
    case = db.query(LegalCase).filter(LegalCase.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    existing = db.query(TrackedCase).filter(
        TrackedCase.user_id == user.id, TrackedCase.case_id == case_id).first()
    if payload.remind_days_before not in (0, 1, 3, 7):
        raise HTTPException(status_code=400,
                            detail="remind_days_before must be one of: 0, 1, 3, 7")
    if existing:
        existing.remind_days_before = payload.remind_days_before
        db.commit()
        return {"tracked": True, "message": "Already tracking this case.",
                "remind_days_before": existing.remind_days_before}
    db.add(TrackedCase(user_id=user.id, case_id=case_id, note=payload.note,
                       remind_days_before=payload.remind_days_before))
    db.commit()
    return {"tracked": True, "message": "Case tracked."}


@router.delete("/tracked/{case_id}")
def untrack_case(case_id: int, user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    row = db.query(TrackedCase).filter(
        TrackedCase.user_id == user.id, TrackedCase.case_id == case_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="You are not tracking this case")
    db.delete(row)
    db.commit()
    return {"tracked": False, "message": "Stopped tracking this case."}


@router.post("/{case_id}/hearing")
def add_hearing(case_id: int, payload: HearingIn,
                user: User = Depends(get_current_user),
                db: Session = Depends(get_db)):
    case = db.query(LegalCase).filter(LegalCase.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    if payload.status not in CASE_STATUSES:
        raise HTTPException(status_code=400,
                            detail=f"Invalid status. Use one of: {', '.join(CASE_STATUSES)}")
    event = CaseStatusEvent(case_id=case_id, event_date=payload.event_date,
                            status=payload.status, note=payload.note,
                            added_by=user.email)
    db.add(event)
    # Keep the case's headline status in step with the latest update.
    case.status = payload.status
    case.status_detail = payload.note or case.status_detail
    case.last_hearing_date = payload.event_date
    db.commit()
    db.refresh(case)
    return _case_detail(case, db, user)
