"""Hearing reminder logic for tracked cases.

Free-tier friendly and honest about its limits:
- In-app reminders (upcoming / due lists) always work.
- Calendar export (.ics with VALARM) always works — the user's own
  calendar app does the reminding, no server needed.
- Email reminders send ONLY when SMTP_* environment variables are
  configured. Without them, nothing is sent and the API says so.
- WhatsApp reminders are NOT implemented: they need a paid
  WhatsApp Business API provider.
"""

import os
import smtplib
from datetime import date, datetime, timedelta, timezone
from email.message import EmailMessage

from sqlalchemy.orm import Session

from .models import LegalCase, TrackedCase, User

ALLOWED_REMIND_DAYS = (0, 1, 3, 7)
DEFAULT_REMIND_DAYS = 1


def parse_hearing_date(value: str) -> date | None:
    """Parse an ISO date (YYYY-MM-DD); return None for empty/invalid."""
    if not value:
        return None
    try:
        return date.fromisoformat(value.strip()[:10])
    except ValueError:
        return None


def days_until(hearing: date, today: date) -> int:
    return (hearing - today).days


def reminder_due(hearing: date, remind_days_before: int, today: date) -> bool:
    """Due when today is inside the reminder window and the hearing
    has not passed: hearing - remind_days_before <= today <= hearing."""
    if hearing < today:
        return False
    return today >= hearing - timedelta(days=remind_days_before)


def _reminder_dict(row: TrackedCase, case: LegalCase, hearing: date,
                   today: date) -> dict:
    remind = row.remind_days_before
    if remind is None:
        remind = DEFAULT_REMIND_DAYS
    return {
        "tracked_id": row.id,
        "case_id": case.id,
        "case_number": case.case_number,
        "title": case.title,
        "court": case.court,
        "case_type": case.case_type,
        "status": case.status,
        "status_detail": case.status_detail,
        "next_hearing_date": hearing.isoformat(),
        "judge": case.judge,
        "is_demo": bool(case.is_demo),
        "tracking_note": row.note,
        "remind_days_before": remind,
        "days_until": days_until(hearing, today),
        "reminder_due": reminder_due(hearing, remind, today),
    }


def upcoming_reminders(db: Session, user: User,
                       today: date | None = None) -> list[dict]:
    """Tracked cases with a future (or today) hearing, soonest first."""
    today = today or date.today()
    rows = (db.query(TrackedCase)
            .filter(TrackedCase.user_id == user.id).all())
    out = []
    for row in rows:
        case = db.query(LegalCase).filter(
            LegalCase.id == row.case_id).first()
        if not case:
            continue
        hearing = parse_hearing_date(case.next_hearing_date)
        if hearing is None or hearing < today:
            continue
        out.append(_reminder_dict(row, case, hearing, today))
    out.sort(key=lambda r: (r["next_hearing_date"], r["case_number"]))
    return out


def due_reminders(db: Session, user: User,
                  today: date | None = None) -> list[dict]:
    """Reminders whose window has started (for the in-app banner)."""
    return [r for r in upcoming_reminders(db, user, today)
            if r["reminder_due"]]


# ---------------------------------------------------------------------------
# iCalendar (.ics) export
# ---------------------------------------------------------------------------

def _ics_escape(text: str) -> str:
    return (text.replace("\\", "\\\\").replace(";", "\\;")
            .replace(",", "\\,").replace("\r\n", "\\n")
            .replace("\n", "\\n"))


def build_ics(reminders: list[dict], now: datetime | None = None) -> str:
    """One all-day VEVENT per hearing, with a VALARM that fires
    remind_days_before days before the hearing date."""
    stamp = (now or datetime.now(timezone.utc)).strftime("%Y%m%dT%H%M%SZ")
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//KanoonAgent//Hearing Reminders//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "X-WR-CALNAME:KanoonAgent Hearings",
    ]
    for r in reminders:
        hearing = date.fromisoformat(r["next_hearing_date"])
        remind = r.get("remind_days_before", DEFAULT_REMIND_DAYS)
        trigger = f"-P{remind}D" if remind > 0 else "-PT0S"
        summary = f"Hearing: {r['case_number']} — {r['court']}"
        description = (
            f"{r['title']}\nStatus: {r['status']}"
            + (f"\n{r['status_detail']}" if r.get("status_detail") else "")
            + "\nVerify the hearing date/status on the official court "
              "portal. KanoonAgent demo — not legal advice."
        )
        lines += [
            "BEGIN:VEVENT",
            f"UID:kanoon-hearing-{r['case_id']}-{hearing:%Y%m%d}@kanoon-agent",
            f"DTSTAMP:{stamp}",
            f"DTSTART;VALUE=DATE:{hearing:%Y%m%d}",
            f"DTEND;VALUE=DATE:{hearing + timedelta(days=1):%Y%m%d}",
            f"SUMMARY:{_ics_escape(summary)}",
            f"LOCATION:{_ics_escape(r['court'])}",
            f"DESCRIPTION:{_ics_escape(description)}",
            "BEGIN:VALARM",
            "ACTION:DISPLAY",
            f"TRIGGER:{trigger}",
            f"DESCRIPTION:{_ics_escape('Hearing reminder: ' + summary)}",
            "END:VALARM",
            "END:VEVENT",
        ]
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"


# ---------------------------------------------------------------------------
# Optional email reminders (SMTP env vars only; never faked)
# ---------------------------------------------------------------------------

def smtp_config() -> dict | None:
    """SMTP settings from the environment, or None if not configured."""
    host = os.getenv("SMTP_HOST", "").strip()
    user = os.getenv("SMTP_USER", "").strip()
    password = os.getenv("SMTP_PASSWORD", "")
    sender = os.getenv("SMTP_FROM", "").strip() or user
    if not (host and user and password and sender):
        return None
    try:
        port = int(os.getenv("SMTP_PORT", "587"))
    except ValueError:
        port = 587
    return {"host": host, "port": port, "user": user,
            "password": password, "from": sender}


def send_due_reminder_emails(db: Session, user: User,
                             today: date | None = None) -> dict:
    """Email the user one summary of reminders due today.

    Honest behaviour: if SMTP is not configured, send nothing and say
    so. `sent` counts emails actually handed to the SMTP server."""
    due = due_reminders(db, user, today)
    cfg = smtp_config()
    if cfg is None:
        return {
            "configured": False,
            "sent": 0,
            "due_count": len(due),
            "message": ("Email not configured: set SMTP_HOST, SMTP_PORT, "
                        "SMTP_USER, SMTP_PASSWORD and SMTP_FROM to enable "
                        "email reminders. Nothing was sent."),
        }
    if not due:
        return {"configured": True, "sent": 0, "due_count": 0,
                "message": "No hearing reminders are due today."}

    lines = ["Assalam-o-Alaikum,", "",
             "Aapke tracked cases ki hearing qareeb hai:", ""]
    for r in due:
        when = ("aaj" if r["days_until"] == 0
                else "kal" if r["days_until"] == 1
                else f"{r['days_until']} din baad")
        lines.append(
            f"- {r['case_number']} ({r['title']}) — {r['court']}, "
            f"hearing {r['next_hearing_date']} ({when}), "
            f"status: {r['status']}")
    lines += ["",
              "Hearing ki date/status official court portal par verify "
              "kar lein. Ye demo reminder hai, legal advice nahi.",
              "— KanoonAgent"]
    msg = EmailMessage()
    msg["Subject"] = f"KanoonAgent: {len(due)} hearing reminder(s) due"
    msg["From"] = cfg["from"]
    msg["To"] = user.email
    msg.set_content("\n".join(lines))

    if cfg["port"] == 465:
        server = smtplib.SMTP_SSL(cfg["host"], cfg["port"], timeout=30)
    else:
        server = smtplib.SMTP(cfg["host"], cfg["port"], timeout=30)
        server.starttls()
    try:
        server.login(cfg["user"], cfg["password"])
        server.send_message(msg)
    finally:
        server.quit()
    return {"configured": True, "sent": 1, "due_count": len(due),
            "message": f"Reminder email sent to {user.email}."}
