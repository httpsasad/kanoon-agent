"""Backend tests for KanoonAgent — pure logic + API.

Run from the repo root with the venv:
    python -m pytest backend/tests -v
All tests are deterministic; no LLM, no network, no real OCR needed.
"""

import io
import os
import sys

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from backend.kanoon import (analyze_text, classify_clause, detect_document_type,
                            explain_clause, extract_numbers, generate_draft,
                            score_clause, split_clauses)  # noqa: E402
from backend.main import app  # noqa: E402

SAMPLES_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "data", "samples")


def _sample(name: str) -> str:
    with open(os.path.join(SAMPLES_DIR, name), encoding="utf-8") as f:
        return f.read()


# ---------------------------------------------------------------------------
# Pure logic
# ---------------------------------------------------------------------------

def test_detect_rent_agreement():
    text = _sample("sample-a-fair-agreement.txt")
    assert detect_document_type(text) == "rent_agreement"
    assert detect_document_type("Hello, this is a birthday card.") == "unknown"


def test_split_clauses_counts():
    clauses = split_clauses(_sample("sample-a-fair-agreement.txt"))
    # 1 preamble (number 0) + 9 numbered clauses.
    assert len(clauses) == 10
    assert clauses[0]["number"] == 0
    assert clauses[1]["number"] == 1
    assert "45,000" in clauses[1]["text"]


def test_split_clauses_unnumbered_paragraphs():
    clauses = split_clauses("This is a preamble.\nIt continues here.\n\n1. Rent is Rs 10,000.\n2. Deposit is Rs 20,000.")
    assert clauses[0]["number"] == 0
    assert clauses[1]["number"] == 1
    assert clauses[2]["number"] == 2


def test_classify_clause():
    assert classify_clause("The security deposit is Rs 90,000.") == "security_deposit"
    assert classify_clause("The landlord may ask the tenant to vacate with 7 days' notice.") == "eviction_notice"
    assert classify_clause("The landlord may increase the rent by 25% every year.") == "rent_increase"
    assert classify_clause("The tenant shall bear all repair costs.") == "maintenance"
    assert classify_clause("The lock-in period is 24 months.") == "lock_in"
    assert classify_clause("The tenant shall pay all utility bills.") == "utilities"
    assert classify_clause("The tenant shall not sublet the house.") == "subletting"
    assert classify_clause("The weather is pleasant today.") == "other"


def test_extract_numbers():
    nums = extract_numbers("Deposit is Rs 360,000, equal to 6 months' rent, with 7 days' notice and a 25% increase.")
    assert nums["amounts_rs"] == [360000.0]
    assert nums["months"] == [6.0]
    assert nums["days"] == [7.0]
    assert nums["percent"] == [25.0]


def test_risk_deposit_red_over_3_months():
    risk, _, ru = score_clause("security_deposit",
                               "Security deposit of Rs 360,000, equal to 6 months' rent.",
                               extract_numbers("6 months' rent"))
    assert risk == "red"
    assert "6" in ru


def test_risk_deposit_green_two_months():
    risk, _, _ = score_clause("security_deposit",
                              "Security deposit of Rs 90,000, equal to 2 months' rent.",
                              extract_numbers("2 months' rent"))
    assert risk == "green"


def test_risk_deposit_red_non_refundable():
    risk, _, _ = score_clause("security_deposit",
                              "The deposit is non-refundable.",
                              extract_numbers("The deposit is non-refundable."))
    assert risk == "red"


def test_risk_eviction_red_short_notice():
    risk, _, _ = score_clause("eviction_notice",
                              "Vacate with only 7 days' notice.",
                              extract_numbers("7 days' notice"))
    assert risk == "red"


def test_risk_increase_red_over_10_percent():
    risk, _, _ = score_clause("rent_increase",
                              "Rent may increase by 25% every year.",
                              extract_numbers("25%"))
    assert risk == "red"


def test_risk_increase_amber_no_cap():
    risk, _, _ = score_clause("rent_increase",
                              "The landlord may increase the rent after every 12 months.",
                              extract_numbers("The landlord may increase the rent."))
    assert risk == "amber"


def test_risk_termination_red_one_sided():
    risk, _, _ = score_clause(
        "termination",
        "The landlord may terminate this agreement at any time without giving any reason.",
        extract_numbers("The landlord may terminate this agreement."))
    assert risk == "red"


def test_explain_clause_is_roman_urdu():
    text = explain_clause("security_deposit", "Security deposit is Rs 90,000.")
    assert "advance" in text.lower() or "security deposit" in text.lower()
    assert len(text) > 20


def test_analyze_fair_sample_mostly_green():
    analysis = analyze_text(_sample("sample-a-fair-agreement.txt"))
    assert analysis["document_type"] == "rent_agreement"
    assert analysis["generation_mode"] == "rule-based-demo"
    assert analysis["red_count"] == 0
    assert analysis["overall_risk"] in ("green", "amber")
    assert len(analysis["clauses"]) == 9
    assert "not legal advice" in analysis["disclaimer"]


def test_analyze_risky_sample_has_reds():
    analysis = analyze_text(_sample("sample-b-risky-agreement.txt"))
    assert analysis["red_count"] >= 3
    assert analysis["overall_risk"] == "red"
    red_categories = {c["category"] for c in analysis["clauses"] if c["risk"] == "red"}
    assert "security_deposit" in red_categories
    assert "eviction_notice" in red_categories
    assert "rent_increase" in red_categories
    # Every clause carries a Roman Urdu explanation and a Roman Urdu reason.
    for c in analysis["clauses"]:
        assert c["explanation_roman_urdu"]
        assert c["risk_reason_roman_urdu"]


def test_analyze_mixed_sample_has_ambers_no_reds():
    analysis = analyze_text(_sample("sample-c-mixed-agreement.txt"))
    assert analysis["red_count"] == 0
    assert analysis["amber_count"] >= 2
    assert analysis["overall_risk"] == "amber"


def test_generate_draft_flags_risky_clauses():
    analysis = analyze_text(_sample("sample-b-risky-agreement.txt"))
    draft = generate_draft(analysis, tenant_name="Ayesha Khan",
                           landlord_name="Chaudhry Naveed",
                           property_address="Flat 7, Model Town, Lahore",
                           date="11 Dec 2026")
    assert "Ayesha Khan" in draft["body"]
    assert "Chaudhry Naveed" in draft["body"]
    assert "Flat 7, Model Town, Lahore" in draft["body"]
    assert len(draft["flagged_clause_numbers"]) >= 3
    assert draft["generation_mode"] == "rule-based-demo"
    assert "not legal advice" in draft["disclaimer"]


def test_generate_draft_fair_sample_only_one_amber():
    # Sample A is fair, but the subletting ban (clause 8) is still amber —
    # the draft should flag only that, not sound the alarm.
    analysis = analyze_text(_sample("sample-a-fair-agreement.txt"))
    draft = generate_draft(analysis)
    assert draft["flagged_clause_numbers"] == [8]
    assert "Subletting" in draft["body"]


def test_no_law_citations_invented():
    """The analysis must never emit a section number or case citation."""
    for name in ("sample-a-fair-agreement.txt", "sample-b-risky-agreement.txt",
                 "sample-c-mixed-agreement.txt"):
        analysis = analyze_text(_sample(name))
        blob = analysis["summary_roman_urdu"] + " ".join(
            c["risk_reason_en"] + c["risk_reason_roman_urdu"] for c in analysis["clauses"])
        assert "Section " not in blob
        assert " v. " not in blob
        assert "PLD " not in blob


# ---------------------------------------------------------------------------
# API (TestClient, fresh DB per test module via the app's lifespan seed)
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def client(tmp_path_factory):
    db_path = tmp_path_factory.mktemp("db") / "test.db"
    os.environ["DATABASE_URL"] = f"sqlite:///{db_path}"
    # Re-import app modules bound to the fresh DB is heavy; instead use the
    # default app DB but a unique user per run so tests are isolated.
    with TestClient(app) as c:
        yield c


def _login(client) -> dict:
    import uuid
    email = f"test-{uuid.uuid4().hex[:8]}@kanoon.pk"
    r = client.post("/api/auth/register",
                    json={"email": email, "password": "Test1234!", "name": "Tester"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_health():
    with TestClient(app) as c:
        assert c.get("/health").json()["status"] == "ok"


def test_auth_requires_login():
    with TestClient(app) as c:
        assert c.get("/api/kanoon/documents").status_code == 401


def test_demo_login_works():
    with TestClient(app) as c:
        r = c.post("/api/auth/login",
                   json={"email": "demo@kanoon.pk", "password": "Demo1234!"})
        assert r.status_code == 200, r.text
        assert r.json()["access_token"]


def test_analyze_text_endpoint():
    with TestClient(app) as c:
        headers = _login(c)
        r = c.post("/api/kanoon/analyze-text",
                   json={"title": "Test agreement", "text": _sample("sample-b-risky-agreement.txt")},
                   headers=headers)
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["overall_risk"] == "red"
        assert data["red_count"] >= 3
        assert len(data["clauses"]) == 9
        doc_id = data["id"]
        # Draft generation
        r2 = c.post(f"/api/kanoon/documents/{doc_id}/draft",
                    json={"tenant_name": "Ayesha Khan", "landlord_name": "Chaudhry Naveed",
                          "property_address": "Flat 7, Model Town, Lahore"},
                    headers=headers)
        assert r2.status_code == 200, r2.text
        assert "Ayesha Khan" in r2.json()["body"]
        # Fetch back
        r3 = c.get(f"/api/kanoon/documents/{doc_id}", headers=headers)
        assert r3.status_code == 200
        assert len(r3.json()["drafts"]) == 1


def test_analyze_text_rejects_short_text():
    with TestClient(app) as c:
        headers = _login(c)
        r = c.post("/api/kanoon/analyze-text",
                   json={"title": "x", "text": "too short"}, headers=headers)
        assert r.status_code == 400


def test_upload_txt_sample():
    with TestClient(app) as c:
        headers = _login(c)
        files = {"file": ("sample-c-mixed-agreement.txt",
                          open(os.path.join(SAMPLES_DIR, "sample-c-mixed-agreement.txt"), "rb"),
                          "text/plain")}
        r = c.post("/api/kanoon/upload", files=files, headers=headers)
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["uploaded"] is True
        assert data["ocr_mode"] == "text"
        assert data["overall_risk"] == "amber"


def test_upload_rejects_unsupported_type():
    with TestClient(app) as c:
        headers = _login(c)
        files = {"file": ("evil.exe", io.BytesIO(b"MZ"), "application/octet-stream")}
        r = c.post("/api/kanoon/upload", files=files, headers=headers)
        assert r.status_code == 400


def test_upload_image_without_ocr_is_honest():
    """A photo with no Tesseract installed must NOT fake an OCR result."""
    with TestClient(app) as c:
        headers = _login(c)
        files = {"file": ("photo.png", io.BytesIO(b"\x89PNG\r\n\x1a\n" + b"\x00" * 100),
                          "image/png")}
        r = c.post("/api/kanoon/upload", files=files, headers=headers)
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["uploaded"] is False
        assert data["ocr_mode"] == "unavailable"
        assert "paste" in data["hint"].lower()


def test_samples_and_document_types_endpoints():
    with TestClient(app) as c:
        headers = _login(c)
        r = c.get("/api/kanoon/samples", headers=headers)
        assert r.status_code == 200
        assert len(r.json()["samples"]) == 3
        r = c.get("/api/kanoon/document-types", headers=headers)
        assert r.status_code == 200
        assert r.json()["supported_mvp"] == ["rent_agreement"]
