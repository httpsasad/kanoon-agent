"""Backend tests for the Case Search & Tracker (core product).

Run from the repo root:  python -m pytest backend/tests -v
Deterministic; no network, no scraping, seeded DEMO data only.
"""

import os
import sys
import uuid

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from backend.cases import normalize, related_cases, search_cases, status_counts  # noqa: E402
from backend.main import app  # noqa: E402
from backend.models import CASE_STATUSES  # noqa: E402


def _login(client) -> dict:
    email = f"case-{uuid.uuid4().hex[:8]}@kanoon.pk"
    r = client.post("/api/auth/register",
                    json={"email": email, "password": "Test1234!", "name": "Tester"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _seeded(client):
    # Use a context manager so the app lifespan (table creation + seeding) runs.
    with TestClient(app) as c:
        r = c.get("/api/cases/search")
        assert r.status_code == 200, r.text
        return r.json()


def test_seed_covers_all_statuses():
    data = _seeded(TestClient(app))
    assert data["count"] == 13
    counts = data["status_counts"]
    for status in CASE_STATUSES:
        assert counts[status] >= 1, f"no seeded case with status {status}"
    assert sum(counts.values()) == 13


def test_search_by_case_number():
    data = _seeded(TestClient(app))
    with TestClient(app) as c:
        r = c.get("/api/cases/search", params={"q": "CRL-MISC-4521/2025"})
        assert r.status_code == 200
        assert r.json()["count"] == 1
        assert r.json()["results"][0]["title"] == "Ahmed Raza v State"


def test_search_by_party_name():
    with TestClient(app) as c:
        r = c.get("/api/cases/search", params={"q": "Ahmed Raza"})
        assert r.status_code == 200
        numbers = {x["case_number"] for x in r.json()["results"]}
        assert {"CRL-MISC-4521/2025", "SC-789/2024", "CRL-APPEAL-88/2026"} <= numbers


def test_search_by_fir_number():
    with TestClient(app) as c:
        r = c.get("/api/cases/search", params={"q": "FIR 123/2025"})
        assert r.status_code == 200
        assert r.json()["count"] == 3


def test_search_by_section():
    with TestClient(app) as c:
        r = c.get("/api/cases/search", params={"q": "PPC 489-F"})
        assert r.status_code == 200
        assert r.json()["count"] == 2


def test_filter_by_status():
    with TestClient(app) as c:
        r = c.get("/api/cases/search", params={"status": "Bail Granted"})
        assert r.status_code == 200
        assert r.json()["count"] == 2
        assert all(x["status"] == "Bail Granted" for x in r.json()["results"])
        r = c.get("/api/cases/search", params={"status": "Acquitted"})
        assert r.json()["count"] == 1


def test_filter_by_court_and_type():
    with TestClient(app) as c:
        r = c.get("/api/cases/search", params={"court": "Lahore High Court", "case_type": "Family"})
        assert r.status_code == 200
        assert r.json()["count"] == 1
        assert r.json()["results"][0]["case_number"] == "FAMILY-APPEAL-33/2026"


def test_invalid_status_filter_returns_nothing():
    with TestClient(app) as c:
        r = c.get("/api/cases/search", params={"status": "Won"})
        assert r.status_code == 200
        assert r.json()["count"] == 0


def test_case_detail_has_related_cases():
    with TestClient(app) as c:
        headers = _login(c)
        search = c.get("/api/cases/search", params={"q": "CRL-MISC-4521/2025"})
        case_id = search.json()["results"][0]["id"]
        r = c.get(f"/api/cases/{case_id}", headers=headers)
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["status"] == "Bail Granted"
        assert data["is_demo"] is True
        assert "Demo data only" in data["disclaimer"]
        related = {(x["case"]["case_number"], x["reason"]) for x in data["related"]}
        assert ("SC-789/2024", "Same FIR") in related
        assert ("CRL-APPEAL-88/2026", "Same FIR") in related
        # Status history exists.
        assert len(data["events"]) >= 3
        assert data["events"][-1]["status"] == "Bail Granted"


def test_related_cases_same_party_and_cited():
    with TestClient(app) as c:
        headers = _login(c)
        search = c.get("/api/cases/search", params={"q": "CIVIL-SUIT-234/2024"})
        case_id = search.json()["results"][0]["id"]
        r = c.get(f"/api/cases/{case_id}", headers=headers)
        related = {x["case"]["case_number"] for x in r.json()["related"]}
        assert "CIVIL-SUIT-500/2023" in related  # same parties


def test_related_cases_never_include_self():
    with TestClient(app) as c:
        headers = _login(c)
        for row in c.get("/api/cases/search").json()["results"]:
            r = c.get(f"/api/cases/{row['id']}", headers=headers)
            assert r.status_code == 200
            ids = {x["case"]["id"] for x in r.json()["related"]}
            assert row["id"] not in ids


def test_statuses_and_sources_endpoints():
    with TestClient(app) as c:
        r = c.get("/api/cases/statuses")
        assert r.status_code == 200
        assert r.json()["statuses"] == CASE_STATUSES
        r = c.get("/api/cases/sources")
        assert r.status_code == 200
        sources = r.json()["sources"]
        assert len(sources) >= 6
        assert any("PakLII" in s["name"] for s in sources)
        assert all("Link-out only" in s["live_integration"] for s in sources)
        assert "does not scrape" in r.json()["note"]


def test_track_and_untrack_flow():
    with TestClient(app) as c:
        headers = _login(c)
        search = c.get("/api/cases/search", params={"q": "TAX-REF-45/2025"})
        case_id = search.json()["results"][0]["id"]
        r = c.post(f"/api/cases/{case_id}/track", json={"note": "My tax case"}, headers=headers)
        assert r.status_code == 200
        r = c.get("/api/cases/tracked", headers=headers)
        assert r.status_code == 200
        assert any(x["case_number"] == "TAX-REF-45/2025" for x in r.json()["tracked"])
        r = c.delete(f"/api/cases/tracked/{case_id}", headers=headers)
        assert r.status_code == 200
        r = c.get("/api/cases/tracked", headers=headers)
        assert all(x["case_number"] != "TAX-REF-45/2025" for x in r.json()["tracked"])


def test_add_hearing_updates_status():
    with TestClient(app) as c:
        headers = _login(c)
        search = c.get("/api/cases/search", params={"q": "TAX-REF-45/2025"})
        case_id = search.json()["results"][0]["id"]
        r = c.post(f"/api/cases/{case_id}/hearing",
                   json={"event_date": "2026-12-11", "status": "Dismissed",
                         "note": "Reference dismissed."}, headers=headers)
        assert r.status_code == 200, r.text
        assert r.json()["status"] == "Dismissed"
        assert r.json()["last_hearing_date"] == "2026-12-11"
        # Restore it to Pending so other tests / the demo stay consistent.
        # Dated after the dismissal so the timeline stays truthful.
        c.post(f"/api/cases/{case_id}/hearing",
               json={"event_date": "2026-12-12", "status": "Pending",
                     "note": "Restored after test."}, headers=headers)


def test_add_hearing_rejects_bad_status():
    with TestClient(app) as c:
        headers = _login(c)
        search = c.get("/api/cases/search", params={"q": "TAX-REF-45/2025"})
        case_id = search.json()["results"][0]["id"]
        r = c.post(f"/api/cases/{case_id}/hearing",
                   json={"event_date": "2026-12-11", "status": "Won", "note": "x"},
                   headers=headers)
        assert r.status_code == 400


def test_user_can_add_own_case():
    with TestClient(app) as c:
        headers = _login(c)
        number = f"TEST-{uuid.uuid4().hex[:6].upper()}/2026"
        try:
            r = c.post("/api/cases", json={
                "case_number": number, "title": "Test User v State",
                "court": "Lahore High Court", "case_type": "Criminal",
                "petitioner": "Test User", "respondent": "State",
                "fir_number": "FIR 999/2026", "section_law": "PPC 420",
                "status": "Pending", "summary": "User-entered test case."},
                headers=headers)
            assert r.status_code == 201 or r.status_code == 200, r.text
            assert r.json()["is_demo"] is False
            assert r.json()["source"] == "user-entered"
            r = c.get("/api/cases/search", params={"q": number})
            assert r.json()["count"] == 1
            # Duplicate case number is rejected.
            r = c.post("/api/cases", json={
                "case_number": number, "title": "Dup", "court": "Lahore High Court"},
                headers=headers)
            assert r.status_code == 400
        finally:
            # Clean up the case this test created: the suite shares the live
            # demo DB, and a leftover TEST case breaks test_seed_covers_all_statuses
            # (which asserts exactly 13 seeded cases) on the next run.
            from backend.database import SessionLocal
            from backend.models import LegalCase
            db = SessionLocal()
            try:
                db.query(LegalCase).filter(LegalCase.case_number == number).delete()
                db.commit()
            finally:
                db.close()


def test_add_case_rejects_bad_status_and_court():
    with TestClient(app) as c:
        headers = _login(c)
        r = c.post("/api/cases", json={
            "case_number": "X-1/2026", "title": "x", "court": "Lahore High Court",
            "status": "Won"}, headers=headers)
        assert r.status_code == 400
        r = c.post("/api/cases", json={
            "case_number": "X-2/2026", "title": "x", "court": "Moon Court"},
            headers=headers)
        assert r.status_code == 400


def test_search_requires_no_login():
    with TestClient(app) as c:
        assert c.get("/api/cases/search", params={"q": "Ahmed"}).status_code == 200
        assert c.get("/api/cases/tracked").status_code == 401


def test_normalize_and_status_counts_pure():
    assert normalize("FIR 123/2025") == "fir 123 2025"
    assert normalize("Ahmed Raza v State") == "ahmed raza v state"
