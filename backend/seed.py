"""Seed data: demo user + the 3 sample rent agreements."""

import os

from sqlalchemy.orm import Session

from .auth import hash_password
from .cases import normalize  # noqa: F401  (kept for future seed checks)
from .kanoon import analyze_text
from .models import (CASE_STATUSES, CaseStatusEvent, Clause, Document,
                     LegalCase, User)

DEMO_EMAIL = "demo@kanoon.pk"
DEMO_PASSWORD = "Demo1234!"
DEMO_NAME = "Demo User"

SAMPLES = [
    ("sample-a-fair-agreement.txt", "Sample A — Fair Rent Agreement (mostly green)"),
    ("sample-b-risky-agreement.txt", "Sample B — Risky Rent Agreement (several red flags)"),
    ("sample-c-mixed-agreement.txt", "Sample C — Mixed Rent Agreement (amber flags)"),
]

# ---------------------------------------------------------------------------
# DEMO case database (Layer A). ALL parties/cases are invented demo data —
# no real person's real case. Covers every status in CASE_STATUSES.
# ---------------------------------------------------------------------------

DEMO_CASES = [
    {
        "case_number": "CRL-MISC-4521/2025", "court": "Lahore High Court",
        "case_type": "Criminal", "title": "Ahmed Raza v State",
        "petitioner": "Ahmed Raza", "respondent": "State",
        "fir_number": "FIR 123/2025", "section_law": "PPC 302/34",
        "status": "Bail Granted",
        "status_detail": "Post-arrest bail granted on surety of Rs 500,000.",
        "filing_date": "2025-03-02", "last_hearing_date": "2026-12-02",
        "next_hearing_date": "2027-01-15", "judge": "Justice (Demo) A. Khan",
        "summary": "Bail matter arising from FIR 123/2025. Trial is pending in the sessions court.",
        "cited_case_numbers": "SC-789/2024",
        "events": [("2025-03-02", "Pending", "Bail petition filed."),
                   ("2025-04-10", "Pending", "Arguments heard; order reserved."),
                   ("2026-12-02", "Bail Granted", "Bail granted on surety of Rs 500,000.")],
    },
    {
        "case_number": "SC-789/2024", "court": "Supreme Court of Pakistan",
        "case_type": "Criminal", "title": "State v Ahmed Raza",
        "petitioner": "State", "respondent": "Ahmed Raza",
        "fir_number": "FIR 123/2025", "section_law": "PPC 302/34",
        "status": "Pending",
        "status_detail": "Trial pending before the sessions court; next date fixed.",
        "filing_date": "2024-11-20", "last_hearing_date": "2026-11-18",
        "next_hearing_date": "2027-01-20", "judge": "Sessions Judge (Demo) Lahore",
        "summary": "Main trial case on the same FIR as the bail matter.",
        "cited_case_numbers": "CRL-MISC-4521/2025",
        "events": [("2024-11-20", "Pending", "Challan submitted; trial started."),
                   ("2026-11-18", "Pending", "Prosecution evidence recorded.")],
    },
    {
        "case_number": "CRL-APPEAL-88/2026", "court": "Lahore High Court",
        "case_type": "Criminal", "title": "Ahmed Raza v State",
        "petitioner": "Ahmed Raza", "respondent": "State",
        "fir_number": "FIR 123/2025", "section_law": "PPC 302/34",
        "status": "Appeal Filed",
        "status_detail": "Appeal filed against the trial court's interim order.",
        "filing_date": "2026-02-05", "last_hearing_date": "2026-11-25",
        "next_hearing_date": "2027-02-02", "judge": "Justice (Demo) S. Malik",
        "summary": "Appeal in the same FIR; linked to the bail and trial cases.",
        "cited_case_numbers": "CRL-MISC-4521/2025, SC-789/2024",
        "events": [("2026-02-05", "Appeal Filed", "Appeal filed."),
                   ("2026-11-25", "Appeal Filed", "Notice issued to the other side.")],
    },
    {
        "case_number": "CIVIL-SUIT-234/2024", "court": "Lahore Civil Court",
        "case_type": "Civil", "title": "Bilal Hussain v Fatima Tariq",
        "petitioner": "Bilal Hussain", "respondent": "Fatima Tariq",
        "fir_number": "", "section_law": "Specific Relief Act",
        "status": "Pending",
        "status_detail": "Suit for declaration and possession; evidence stage.",
        "filing_date": "2024-05-14", "last_hearing_date": "2026-11-30",
        "next_hearing_date": "2027-01-12", "judge": "Civil Judge (Demo) Lahore",
        "summary": "Property dispute over a house in Gulberg, Lahore.",
        "cited_case_numbers": "",
        "events": [("2024-05-14", "Pending", "Suit filed."),
                   ("2026-11-30", "Pending", "Plaintiff evidence in progress.")],
    },
    {
        "case_number": "CIVIL-SUIT-500/2023", "court": "Lahore Civil Court",
        "case_type": "Civil", "title": "Bilal Hussain v Fatima Tariq",
        "petitioner": "Bilal Hussain", "respondent": "Fatima Tariq",
        "fir_number": "", "section_law": "Specific Relief Act",
        "status": "Dismissed",
        "status_detail": "Suit dismissed for non-prosecution.",
        "filing_date": "2023-08-01", "last_hearing_date": "2025-09-15",
        "next_hearing_date": "", "judge": "Civil Judge (Demo) Lahore",
        "summary": "Earlier suit between the same parties, dismissed.",
        "cited_case_numbers": "CIVIL-SUIT-234/2024",
        "events": [("2023-08-01", "Pending", "Suit filed."),
                   ("2025-09-15", "Dismissed", "Dismissed for non-prosecution.")],
    },
    {
        "case_number": "FAMILY-SUIT-56/2025", "court": "Lahore Family Court",
        "case_type": "Family", "title": "Ayesha Khan v Usman Ali",
        "petitioner": "Ayesha Khan", "respondent": "Usman Ali",
        "fir_number": "", "section_law": "Family Courts Act 1964",
        "status": "Pending",
        "status_detail": "Khula suit; reconciliation stage.",
        "filing_date": "2025-06-10", "last_hearing_date": "2026-12-01",
        "next_hearing_date": "2027-01-08", "judge": "Family Judge (Demo) Lahore",
        "summary": "Family suit between Ayesha Khan and Usman Ali.",
        "cited_case_numbers": "",
        "events": [("2025-06-10", "Pending", "Suit filed."),
                   ("2026-12-01", "Pending", "Reconciliation attempted.")],
    },
    {
        "case_number": "FAMILY-APPEAL-33/2026", "court": "Lahore High Court",
        "case_type": "Family", "title": "Ayesha Khan v Usman Ali",
        "petitioner": "Ayesha Khan", "respondent": "Usman Ali",
        "fir_number": "", "section_law": "Family Courts Act 1964",
        "status": "Appeal Filed",
        "status_detail": "Appeal filed against the family court's interim order.",
        "filing_date": "2026-09-20", "last_hearing_date": "2026-11-22",
        "next_hearing_date": "2027-01-25", "judge": "Justice (Demo) N. Ahmed",
        "summary": "Appeal in the same family matter.",
        "cited_case_numbers": "FAMILY-SUIT-56/2025",
        "events": [("2026-09-20", "Appeal Filed", "Appeal filed.")],
    },
    {
        "case_number": "CRL-MISC-901/2025", "court": "Lahore High Court",
        "case_type": "Criminal", "title": "Usman Ali v State",
        "petitioner": "Usman Ali", "respondent": "State",
        "fir_number": "FIR 45/2025", "section_law": "PPC 489-F",
        "status": "Bail Rejected",
        "status_detail": "Post-arrest bail rejected; petitioner in custody.",
        "filing_date": "2025-07-11", "last_hearing_date": "2026-10-05",
        "next_hearing_date": "", "judge": "Justice (Demo) R. Shah",
        "summary": "Cheque-dishonour bail matter; bail was refused.",
        "cited_case_numbers": "SC-112/2023",
        "events": [("2025-07-11", "Pending", "Bail petition filed."),
                   ("2026-10-05", "Bail Rejected", "Bail rejected.")],
    },
    {
        "case_number": "SC-112/2023", "court": "Supreme Court of Pakistan",
        "case_type": "Criminal", "title": "State v Usman Ali",
        "petitioner": "State", "respondent": "Usman Ali",
        "fir_number": "FIR 45/2025", "section_law": "PPC 489-F",
        "status": "Convicted-Sentenced",
        "status_detail": "Convicted; sentenced to 3 years' imprisonment.",
        "filing_date": "2023-04-18", "last_hearing_date": "2026-08-30",
        "next_hearing_date": "", "judge": "Sessions Judge (Demo) Lahore",
        "summary": "Trial on the same FIR as the bail matter; ended in conviction.",
        "cited_case_numbers": "CRL-MISC-901/2025",
        "events": [("2023-04-18", "Pending", "Trial started."),
                   ("2026-08-30", "Convicted-Sentenced", "Convicted; 3 years' sentence.")],
    },
    {
        "case_number": "CRL-REV-12/2024", "court": "Lahore High Court",
        "case_type": "Criminal", "title": "State v Hassan Iqbal",
        "petitioner": "State", "respondent": "Hassan Iqbal",
        "fir_number": "FIR 9/2023", "section_law": "PPC 420",
        "status": "Acquitted",
        "status_detail": "Acquitted — prosecution could not prove the charge.",
        "filing_date": "2024-01-15", "last_hearing_date": "2026-05-20",
        "next_hearing_date": "", "judge": "Justice (Demo) K. Yousuf",
        "summary": "Fraud trial that ended in acquittal.",
        "cited_case_numbers": "CRL-MISC-777/2026",
        "events": [("2024-01-15", "Pending", "Trial started."),
                   ("2026-05-20", "Acquitted", "Acquitted by the court.")],
    },
    {
        "case_number": "CRL-MISC-777/2026", "court": "Lahore High Court",
        "case_type": "Criminal", "title": "Hassan Iqbal v State",
        "petitioner": "Hassan Iqbal", "respondent": "State",
        "fir_number": "FIR 9/2023", "section_law": "PPC 420",
        "status": "Bail Granted",
        "status_detail": "Bail granted during the trial.",
        "filing_date": "2026-01-09", "last_hearing_date": "2026-06-11",
        "next_hearing_date": "", "judge": "Justice (Demo) K. Yousuf",
        "summary": "Bail matter in the same FIR as the acquittal case.",
        "cited_case_numbers": "CRL-REV-12/2024",
        "events": [("2026-01-09", "Pending", "Bail petition filed."),
                   ("2026-06-11", "Bail Granted", "Bail granted.")],
    },
    {
        "case_number": "CONST-PET-77/2025", "court": "Lahore High Court",
        "case_type": "Constitutional", "title": "Citizens v Federation of Pakistan",
        "petitioner": "Citizens", "respondent": "Federation of Pakistan",
        "fir_number": "", "section_law": "Constitution 1973, Art. 199",
        "status": "Dismissed",
        "status_detail": "Petition dismissed as not maintainable.",
        "filing_date": "2025-02-14", "last_hearing_date": "2026-03-19",
        "next_hearing_date": "", "judge": "Justice (Demo) M. Iqbal",
        "summary": "Constitutional petition dismissed at the admission stage.",
        "cited_case_numbers": "",
        "events": [("2025-02-14", "Pending", "Petition filed."),
                   ("2026-03-19", "Dismissed", "Dismissed as not maintainable.")],
    },
    {
        "case_number": "TAX-REF-45/2025", "court": "Lahore High Court",
        "case_type": "Tax", "title": "M/s Traders v FBR",
        "petitioner": "M/s Traders", "respondent": "FBR",
        "fir_number": "", "section_law": "Income Tax Ordinance 2001",
        "status": "Pending",
        "status_detail": "Tax reference pending; arguments partly heard.",
        "filing_date": "2025-08-22", "last_hearing_date": "2026-11-10",
        "next_hearing_date": "2027-02-10", "judge": "Justice (Demo) T. Raza",
        "summary": "Tax dispute over an assessment order.",
        "cited_case_numbers": "",
        "events": [("2025-08-22", "Pending", "Reference filed."),
                   ("2026-11-10", "Pending", "Arguments partly heard.")],
    },
]

assert all(c["status"] in CASE_STATUSES for c in DEMO_CASES), "seed case has an invalid status"


def seed_cases(db: Session) -> None:
    for data in DEMO_CASES:
        existing = db.query(LegalCase).filter(
            LegalCase.case_number == data["case_number"]).first()
        if existing:
            continue
        events = data.pop("events")
        case = LegalCase(**data, is_demo=1, source="DEMO seed")
        db.add(case)
        db.flush()
        for event_date, status, note in events:
            db.add(CaseStatusEvent(case_id=case.id, event_date=event_date,
                                   status=status, note=note, added_by="system"))
        data["events"] = events
        db.commit()


def seed_db(db: Session) -> None:
    user = db.query(User).filter(User.email == DEMO_EMAIL).first()
    if not user:
        user = User(email=DEMO_EMAIL, name=DEMO_NAME,
                    hashed_password=hash_password(DEMO_PASSWORD), role="user")
        db.add(user)
        db.commit()
        db.refresh(user)

    samples_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                               "data", "samples")
    for filename, title in SAMPLES:
        existing = db.query(Document).filter(
            Document.owner_id == user.id, Document.filename == filename).first()
        if existing:
            continue
        path = os.path.join(samples_dir, filename)
        if not os.path.exists(path):
            continue
        with open(path, encoding="utf-8") as f:
            text = f.read()
        analysis = analyze_text(text)
        doc = Document(owner_id=user.id, title=title, doc_type=analysis["document_type"],
                       filename=filename, original_text=text, ocr_mode="text",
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

    seed_cases(db)
