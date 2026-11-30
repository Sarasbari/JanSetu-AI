from datetime import datetime, timezone
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Department(Base):
    __tablename__ = "departments"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    officer_name: Mapped[str] = mapped_column(String(200), default="Duty Officer")
    officer_email: Mapped[str] = mapped_column(String(200), default="")
    escalation_email: Mapped[str] = mapped_column(String(200), default="")
    taluka_scope: Mapped[str] = mapped_column(Text, default="")
    webhook_url: Mapped[str] = mapped_column(String(300), default="")

    categories: Mapped[list["Category"]] = relationship(back_populates="department")


class Category(Base):
    __tablename__ = "categories"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    parent_category: Mapped[str] = mapped_column(String(200), default="")
    department_id: Mapped[str] = mapped_column(ForeignKey("departments.id"), nullable=False)
    sla_hours: Mapped[int] = mapped_column(Integer, nullable=False, default=72)
    severity_base: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    is_sensitive: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    identity_hiding: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    auto_resolve_allowed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    standard_sop: Mapped[str] = mapped_column(Text, default="")

    department: Mapped["Department"] = relationship(back_populates="categories")


class IncidentCluster(Base):
    __tablename__ = "incident_clusters"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    department_id: Mapped[str] = mapped_column(ForeignKey("departments.id"), nullable=False)
    category_id: Mapped[str] = mapped_column(ForeignKey("categories.id"), nullable=False)
    taluka: Mapped[str] = mapped_column(String(120), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    ticket_count: Mapped[int] = mapped_column(Integer, default=1)
    unique_reporters: Mapped[int] = mapped_column(Integer, default=1)
    urgency_score: Mapped[float] = mapped_column(Float, default=0.0)
    status: Mapped[str] = mapped_column(String(32), default="ACTIVE")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)


class Grievance(Base):
    __tablename__ = "grievances"

    ref_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    citizen_name_masked: Mapped[str] = mapped_column(String(120), default="Citizen")
    citizen_contact_hash: Mapped[str] = mapped_column(String(128), default="")
    language: Mapped[str] = mapped_column(String(8), default="en")
    raw_text: Mapped[str] = mapped_column(Text, nullable=False)
    normalized_en_text: Mapped[str] = mapped_column(Text, nullable=False)
    extracted_summary: Mapped[str] = mapped_column(Text, default="")
    llm_confidence: Mapped[float] = mapped_column(Float, default=0.0)
    category_id: Mapped[str] = mapped_column(ForeignKey("categories.id"), nullable=False)
    department_id: Mapped[str] = mapped_column(ForeignKey("departments.id"), nullable=False)
    taluka: Mapped[str] = mapped_column(String(120), nullable=False)
    cluster_id: Mapped[str | None] = mapped_column(ForeignKey("incident_clusters.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="OPEN")
    policy_locked: Mapped[bool] = mapped_column(Boolean, default=False)
    policy_lock_reason: Mapped[str] = mapped_column(Text, default="")
    sla_deadline: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    sla_risk_score: Mapped[float] = mapped_column(Float, default=0.0)
    sla_risk_level: Mapped[str] = mapped_column(String(16), default="LOW")
    urgency_score: Mapped[float] = mapped_column(Float, default=0.0)
    rag_evidence_json: Mapped[list] = mapped_column(JSON, default=list)
    resolution_text: Mapped[str] = mapped_column(Text, default="")
    langfuse_trace_id: Mapped[str] = mapped_column(String(128), default="")
    langfuse_trace_url: Mapped[str] = mapped_column(String(500), default="")
    langfuse_trace_status: Mapped[str] = mapped_column(String(32), default="UNAVAILABLE")
    dispute_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)


class AuditLog(Base):
    """Append-only audit ledger. No UPDATE or DELETE operations permitted."""

    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ref_id: Mapped[str] = mapped_column(ForeignKey("grievances.ref_id"), nullable=False, index=True)
    actor: Mapped[str] = mapped_column(String(32), nullable=False)  # AI_SYSTEM | CITIZEN | OFFICER
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    trace_id: Mapped[str] = mapped_column(String(128), default="")
    reasoning: Mapped[str] = mapped_column(Text, nullable=False)
    before_state_json: Mapped[dict] = mapped_column(JSON, default=dict)
    after_state_json: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class WebhookOutbox(Base):
    __tablename__ = "webhook_outbox"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ref_id: Mapped[str] = mapped_column(ForeignKey("grievances.ref_id"), nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    target_url: Mapped[str] = mapped_column(String(300), nullable=False)
    payload_json: Mapped[dict] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(32), default="MOCK_DELIVERED")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
