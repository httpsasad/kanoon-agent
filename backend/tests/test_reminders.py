"""Backend tests for the hearing reminder system.

Run from the repo root:  python -m pytest backend/tests -v
Deterministic; no network, no real email (SMTP unconfigured path only).
"""

import os
import sys
import uuid
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from backend.main import app  # noqa: E402
from backend.reminders import build_ics, parse_hearing_date, reminder_due  # noqa: E402


def _login(client) -> dict:
    email = f"remind-{uuid.uuid4().hex[:8]}@kanoon.pk"
    r = client.post("/api/auth/register",
                    json={"email": email, "password": "Test1234!",
                          "name": "Tester"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _add_tracked_case(client, headers, hearing: date,
                      remind_days_before: int = 1) -> int:
    case_number = f"REM-{uuid.uuid4().hex[:8].upper()}/2026"
    r = client.post("/api/cases", headers=headers, json={
        "case_number": case_number,
        "title": "Reminder Test v State",
        "court": "Lahore High Court",
        "status": "Pending",
        "next_hearing_date": hearing.isoformat(),
    })
    assert r.status_code == 200, r.text
    case_id = r.json()["id"]
    r = client.post(f"/api/cases/{case_id}/track", headers=headers,
                    json={"note": "", "remind_days_before": remind_days_before})
    assert r.status_code == 200, r.text
    return case_id


# --- Pure due-calculation boundaries -------------------------------------

def test_reminder_due_boundaries():
    today = date(2026, 12, 15)
    # Hearing in 3 days, remind 3 days before -> due today (boundary).
    assert reminder_due(date(2026, 12, 18), 3, today) is True
    # Hearing in 4 days, remind 3 days before -> not yet.
    assert reminder_due(date(2026, 12, 19), 3, today) is False
    # Same-day reminder on the hearing day -> due.
    assert reminder_due(today, 0, today) is True
    # Same-day reminder before the hearing day -> not due.
    assert reminder_due(date(2026, 12, 16), 0, today) is False
    # 7-day window covers a hearing tomorrow.
    assert reminder_due(date(2026, 12, 16), 7, today) is True
    # Past hearing is never due.
    assert reminder_due(date(2026, 12, 14), 7, today) is False


def test_parse_hearing_date():
    assert parse_hearing_date("2026-12-20") == date(2026, 12, 20)
    assert parse_hearing_date("") is None
    assert parse_hearing_date("not-a-date") is None


# --- .ics generation ------------------------------------------------------

def test_build_ics_valid():
    items = [{
        "case_id": 42, "case_number": "CRL-1/2026", "title": "A v State",
        "court": "Lahore High Court", "status": "Pending",
        "status_detail": "", "next_hearing_date": "2026-12-20",
        "remind_days_before": 3,
    }]
    ics = build_ics(items)
    assert ics.startswith("BEGIN:VCALENDAR")
    assert "BEGIN:VEVENT" in ics and "END:VEVENT" in ics
    assert "DTSTART;VALUE=DATE:20261220" in ics
    assert "DTEND;VALUE=DATE:20261221" in ics
    assert "SUMMARY:Hearing: CRL-1/2026" in ics
    assert "BEGIN:VALARM" in ics
    assert "TRIGGER:-P3D" in ics
    assert ics.rstrip().endswith("END:VCALENDAR")
    assert "\r\n" in ics


def test_build_ics_same_day_alarm():
    items = [{
        "case_id": 7, "case_number": "X-7/2026", "title": "B v State",
        "court": "Sessions Court", "status": "Pending", "status_detail": "",
        "next_hearing_date": "2026-12-15", "remind_days_before": 0,
    }]
    assert "TRIGGER:-PT0S" in build_ics(items)


# --- API behaviour --------------------------------------------------------

def test_upcoming_sorted_and_due_flag():
    today = date.today()
    with TestClient(app) as c:
        headers = _login(c)
        far_id = _add_tracked_case(c, headers, today + timedelta(days=10),
                                   remind_days_before=1)
        near_id = _add_tracked_case(c, headers, today + timedelta(days=1),
                                    remind_days_before=1)
        r = c.get("/api/reminders/upcoming", headers=headers)
        assert r.status_code == 200, r.text
        upcoming = r.json()["upcoming"]
        ids = [u["case_id"] for u in upcoming]
        assert ids.index(near_id) < ids.index(far_id)  # soonest first
        near = next(u for u in upcoming if u["case_id"] == near_id)
        far = next(u for u in upcoming if u["case_id"] == far_id)
        assert near["days_until"] == 1 and near["reminder_due"] is True
        assert far["days_until"] == 10 and far["reminder_due"] is False

        r = c.get("/api/reminders/due", headers=headers)
        assert r.status_code == 200, r.text
        due_ids = [d["case_id"] for d in r.json()["due"]]
        assert near_id in due_ids and far_id not in due_ids


def test_past_hearing_excluded_from_upcoming():
    today = date.today()
    with TestClient(app) as c:
        headers = _login(c)
        past_id = _add_tracked_case(c, headers, today - timedelta(days=2),
                                    remind_days_before=7)
        r = c.get("/api/reminders/upcoming", headers=headers)
        assert past_id not in [u["case_id"] for u in r.json()["upcoming"]]


def test_preference_update_and_validation():
    today = date.today()
    with TestClient(app) as c:
        headers = _login(c)
        case_id = _add_tracked_case(c, headers, today + timedelta(days=5),
                                    remind_days_before=1)
        r = c.put(f"/api/reminders/{case_id}", headers=headers,
                  json={"remind_days_before": 7})
        assert r.status_code == 200, r.text
        assert r.json()["remind_days_before"] == 7
        assert r.json()["reminder"]["reminder_due"] is True

        r = c.patch(f"/api/reminders/{case_id}", headers=headers,
                    json={"remind_days_before": 3})
        assert r.status_code == 200, r.text
        assert r.json()["remind_days_before"] == 3

        r = c.put(f"/api/reminders/{case_id}", headers=headers,
                  json={"remind_days_before": 2})
        assert r.status_code == 400

        # Untracked case -> 404
        other = _login(c)
        r = c.put(f"/api/reminders/{case_id}", headers=other,
                  json={"remind_days_before": 1})
        assert r.status_code == 404


def test_calendar_ics_endpoint():
    today = date.today()
    hearing = today + timedelta(days=3)
    with TestClient(app) as c:
        headers = _login(c)
        case_id = _add_tracked_case(c, headers, hearing,
                                    remind_days_before=3)
        r = c.get("/api/reminders/calendar.ics", headers=headers)
        assert r.status_code == 200, r.text
        assert "text/calendar" in r.headers["content-type"]
        assert "BEGIN:VEVENT" in r.text
        assert f"DTSTART;VALUE=DATE:{hearing:%Y%m%d}" in r.text
        assert "TRIGGER:-P3D" in r.text

        r = c.get(f"/api/reminders/{case_id}/calendar.ics", headers=headers)
        assert r.status_code == 200, r.text
        assert r.text.count("BEGIN:VEVENT") == 1

        # Unauthenticated -> 401 (also proves the route exists, not 404)
        assert c.get("/api/reminders/upcoming").status_code == 401
        assert c.get("/api/reminders/calendar.ics").status_code == 401


def test_send_due_honest_when_smtp_unconfigured(monkeypatch):
    for var in ("SMTP_HOST", "SMTP_PORT", "SMTP_USER",
                "SMTP_PASSWORD", "SMTP_FROM"):
        monkeypatch.delenv(var, raising=False)
    today = date.today()
    with TestClient(app) as c:
        headers = _login(c)
        _add_tracked_case(c, headers, today + timedelta(days=1),
                          remind_days_before=1)
        r = c.post("/api/reminders/send-due", headers=headers)
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["configured"] is False
        assert data["sent"] == 0
        assert data["due_count"] >= 1
        assert "not configured" in data["message"].lower()
