from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class VoiceIntakeResponse(BaseModel):
    transcript: str
    detected_language: str


class DraftIntakeRequest(BaseModel):
    text: str = Field(min_length=3)
    language: str = Field(default="en")
    taluka: str | None = None
    reporter_contact: str = ""
    citizen_name: str = ""


class DraftIntakeResponse(BaseModel):
    masked_text: str
    redacted_pii_types: list[str]
    normalized_en_text: str
    suggested_category_id: str
    suggested_category: str
    suggested_department_id: str
    suggested_department: str
    taluka: str
    extracted_summary: str
    confidence: float
    detected_language: str
    llm_provider: str = "deterministic"
    llm_model: str = "keyword-rules"


class GrievanceSubmitRequest(BaseModel):
    raw_text: str = Field(min_length=3)
    normalized_en_text: str = ""
    extracted_summary: str = ""
    language: str = "en"
    taluka: str = "Nanded"
    category_id: str
    llm_confidence: float = Field(default=0.90, ge=0.0, le=1.0)
    citizen_name: str = ""
    reporter_contact: str = ""


class AuditLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ref_id: str
    actor: str
    action: str
    trace_id: str
    reasoning: str
    before_state: dict[str, Any]
    after_state: dict[str, Any]
    created_at: datetime


class GrievanceResponse(BaseModel):
    ref_id: str
    citizen_name_masked: str
    language: str
    raw_text: str
    normalized_en_text: str
    extracted_summary: str
    llm_confidence: float
    category_id: str
    category_name: str
    department_id: str
    department_name: str
    taluka: str
    cluster_id: str | None
    cluster_ticket_count: int = 1
    status: str
    policy_locked: bool
    policy_lock_reason: str
    sla_deadline: datetime
    sla_risk_score: float
    sla_risk_level: str
    urgency_score: float
    rag_evidence: list[dict[str, Any]]
    resolution_text: str
    langfuse_trace_id: str
    langfuse_trace_url: str
    langfuse_trace_status: str = "UNAVAILABLE"
    dispute_count: int
    created_at: datetime
    updated_at: datetime
    audit_logs: list[AuditLogResponse] = Field(default_factory=list)


class DisputeRequest(BaseModel):
    reason: str = Field(min_length=3)


class ResolveRequest(BaseModel):
    officer_name: str = Field(min_length=2)
    resolution_text: str = Field(min_length=5)


class ClusterResponse(BaseModel):
    id: str
    parent_cluster_id: str
    department_id: str
    category_id: str
    taluka: str
    summary: str
    ticket_count: int
    unique_reporters: int
    urgency_score: float
    status: str
    ref_ids: list[str]
    created_at: datetime
    updated_at: datetime


class WebhookOutboxResponse(BaseModel):
    id: int
    ref_id: str
    event_type: str
    target_url: str
    payload_json: dict[str, Any]
    status: str
    created_at: datetime
