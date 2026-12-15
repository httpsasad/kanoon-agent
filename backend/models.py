from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from .database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    name = Column(String, nullable=False)
    hashed_password = Column(String, nullable=False)
    role = Column(String, default="user")
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    documents = relationship("Document", back_populates="owner")


class Document(Base):
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, index=True)
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    title = Column(String, nullable=False, default="Untitled document")
    doc_type = Column(String, default="unknown")
    filename = Column(String, default="")
    original_text = Column(Text, default="")
    ocr_mode = Column(String, default="text")
    overall_risk = Column(String, default="green")
    summary_roman_urdu = Column(Text, default="")
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    owner = relationship("User", back_populates="documents")
    clauses = relationship("Clause", back_populates="document",
                           cascade="all, delete-orphan")
    drafts = relationship("Draft", back_populates="document",
                          cascade="all, delete-orphan")


class Clause(Base):
    __tablename__ = "clauses"

    id = Column(Integer, primary_key=True, index=True)
    document_id = Column(Integer, ForeignKey("documents.id"), nullable=False)
    number = Column(Integer, default=0)
    text = Column(Text, default="")
    category = Column(String, default="other")
    category_label = Column(String, default="")
    risk = Column(String, default="green")
    risk_reason_en = Column(Text, default="")
    risk_reason_roman_urdu = Column(Text, default="")
    explanation_roman_urdu = Column(Text, default="")

    document = relationship("Document", back_populates="clauses")


class Draft(Base):
    __tablename__ = "drafts"

    id = Column(Integer, primary_key=True, index=True)
    document_id = Column(Integer, ForeignKey("documents.id"), nullable=False)
    draft_type = Column(String, default="tenant_reply_letter")
    title = Column(String, default="")
    body = Column(Text, default="")
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    document = relationship("Document", back_populates="drafts")


# ---------------------------------------------------------------------------
# Case Search & Tracker (core product)
# ---------------------------------------------------------------------------

CASE_STATUSES = [
    "Pending",
    "Bail Granted",
    "Bail Rejected",
    "Convicted-Sentenced",
    "Acquitted",
    "Dismissed",
    "Appeal Filed",
]


class LegalCase(Base):
    """One case. Seeded rows are DEMO data (is_demo=True, source='DEMO seed');
    user-entered rows are real user input (is_demo=False, source='user-entered').
    Status must always be verified on the official court portal."""
    __tablename__ = "legal_cases"

    id = Column(Integer, primary_key=True, index=True)
    case_number = Column(String, unique=True, index=True, nullable=False)
    title = Column(String, nullable=False)
    court = Column(String, nullable=False)
    case_type = Column(String, default="Criminal")
    fir_number = Column(String, default="")
    petitioner = Column(String, default="")
    respondent = Column(String, default="")
    section_law = Column(String, default="")
    status = Column(String, default="Pending")
    status_detail = Column(Text, default="")
    filing_date = Column(String, default="")
    last_hearing_date = Column(String, default="")
    next_hearing_date = Column(String, default="")
    judge = Column(String, default="")
    summary = Column(Text, default="")
    cited_case_numbers = Column(Text, default="")  # comma-separated case numbers
    is_demo = Column(Integer, default=1)
    source = Column(String, default="DEMO seed")
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    events = relationship("CaseStatusEvent", back_populates="case",
                          cascade="all, delete-orphan")
    trackers = relationship("TrackedCase", back_populates="case",
                            cascade="all, delete-orphan")


class CaseStatusEvent(Base):
    """Status history / hearing updates for one case."""
    __tablename__ = "case_status_events"

    id = Column(Integer, primary_key=True, index=True)
    case_id = Column(Integer, ForeignKey("legal_cases.id"), nullable=False)
    event_date = Column(String, default="")
    status = Column(String, default="Pending")
    note = Column(Text, default="")
    added_by = Column(String, default="")
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    case = relationship("LegalCase", back_populates="events")


class TrackedCase(Base):
    """A user tracking a case for updates."""
    __tablename__ = "tracked_cases"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    case_id = Column(Integer, ForeignKey("legal_cases.id"), nullable=False)
    note = Column(Text, default="")
    # Hearing reminder preference: remind this many days before the
    # case's next_hearing_date (0 = same day). Default: 1 day before.
    remind_days_before = Column(Integer, default=1, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    case = relationship("LegalCase", back_populates="trackers")
