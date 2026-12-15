"""Hearing reminder API for tracked cases.

Upcoming/due lists, per-case reminder preference, .ics calendar
export, and optional SMTP email sending (only when configured).
"""

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..database import get_db
from ..models import LegalCase, TrackedCase, User
from ..reminders import (ALLOWED_REMIND_DAYS, build_ics, due_reminders,
                         parse_hearing_date, send_due_reminder_emails,
                         upcoming_reminders)

router = APIRouter()


class ReminderPrefIn(BaseModel):
    remind_days_before: int


def _tracked_row(db: Session, user: User, case_id: int) -> TrackedCase:
    row = db.query(TrackedCase).filter(
        TrackedCase.user_id == user.id,
        TrackedCase.case_id == case_id).first()
    if not row:
        raise HTTPException(status_code=404,
                            detail="You are not tracking this case")
    return row


@router.get("/upcoming")
def upcoming(user: User = Depends(get_current_user),
             db: Session = Depends(get_db)):
    items = upcoming_reminders(db, user)
    return {"count": len(items), "upcoming": items,
            "allowed_remind_days": list(ALLOWED_REMIND_DAYS)}


@router.get("/due")
def due(user: User = Depends(get_current_user),
        db: Session = Depends(get_db)):
    items = due_reminders(db, user)
    return {"count": len(items), "due": items}


@router.get("/calendar.ics")
def calendar_all(user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    items = upcoming_reminders(db, user)
    return PlainTextResponse(
        build_ics(items), media_type="text/calendar",
        headers={"Content-Disposition":
                 'attachment; filename="kanoon-hearings.ics"'})


@router.get("/{case_id}/calendar.ics")
def calendar_one(case_id: int, user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    row = _tracked_row(db, user, case_id)
    case = db.query(LegalCase).filter(LegalCase.id == case_id).first()
    hearing = parse_hearing_date(case.next_hearing_date) if case else None
    if not case or hearing is None:
        raise HTTPException(
            status_code=400,
            detail="This case has no next hearing date to export")
    items = [r for r in upcoming_reminders(db, user)
             if r["case_id"] == case_id]
    if not items:
        # Hearing exists but is in the past; still export it as-is.
        from datetime import date
        from ..reminders import _reminder_dict
        items = [_reminder_dict(row, case, hearing, date.today())]
    return PlainTextResponse(
        build_ics(items), media_type="text/calendar",
        headers={"Content-Disposition":
                 f'attachment; filename="kanoon-hearing-{case_id}.ics"'})


@router.put("/{case_id}")
@router.patch("/{case_id}")
def set_preference(case_id: int, payload: ReminderPrefIn,
                   user: User = Depends(get_current_user),
                   db: Session = Depends(get_db)):
    if payload.remind_days_before not in ALLOWED_REMIND_DAYS:
        raise HTTPException(
            status_code=400,
            detail=("remind_days_before must be one of: "
                    + ", ".join(str(d) for d in ALLOWED_REMIND_DAYS)))
    row = _tracked_row(db, user, case_id)
    row.remind_days_before = payload.remind_days_before
    db.commit()
    items = [r for r in upcoming_reminders(db, user)
             if r["case_id"] == case_id]
    return {"case_id": case_id,
            "remind_days_before": row.remind_days_before,
            "reminder": items[0] if items else None}


@router.post("/send-due")
def send_due(user: User = Depends(get_current_user),
             db: Session = Depends(get_db)):
    """Send due reminders by email — only if SMTP env vars are set.
    Returns an honest 'email not configured' result otherwise."""
    try:
        return send_due_reminder_emails(db, user)
    except Exception as exc:  # SMTP errors must not fake success
        raise HTTPException(
            status_code=502,
            detail=f"Email sending failed: {exc}") from exc
