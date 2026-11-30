from sqlalchemy.orm import Session

from app.db.models import AuditLog, Category, Department, Grievance, IncidentCluster
from app.db.schemas import AuditLogResponse, GrievanceResponse


def serialize_audit_log(log: AuditLog) -> AuditLogResponse:
    return AuditLogResponse(
        id=log.id,
        ref_id=log.ref_id,
        actor=log.actor,
        action=log.action,
        trace_id=log.trace_id,
        reasoning=log.reasoning,
        before_state=log.before_state_json or {},
        after_state=log.after_state_json or {},
        created_at=log.created_at,
    )


def serialize_grievance(db: Session, g: Grievance, include_logs: bool = True) -> GrievanceResponse:
    cat = db.get(Category, g.category_id)
    dept = db.get(Department, g.department_id)
    cluster = db.get(IncidentCluster, g.cluster_id) if g.cluster_id else None

    logs: list[AuditLogResponse] = []
    if include_logs:
        rows = (
            db.query(AuditLog)
            .filter(AuditLog.ref_id == g.ref_id)
            .order_by(AuditLog.id.asc())
            .all()
        )
        logs = [serialize_audit_log(row) for row in rows]

    return GrievanceResponse(
        ref_id=g.ref_id,
        citizen_name_masked=g.citizen_name_masked,
        language=g.language,
        raw_text=g.raw_text,
        normalized_en_text=g.normalized_en_text,
        extracted_summary=g.extracted_summary,
        llm_confidence=g.llm_confidence,
        category_id=g.category_id,
        category_name=cat.name if cat else g.category_id,
        department_id=g.department_id,
        department_name=dept.name if dept else g.department_id,
        taluka=g.taluka,
        cluster_id=g.cluster_id,
        cluster_ticket_count=cluster.ticket_count if cluster else 1,
        status=g.status,
        policy_locked=g.policy_locked,
        policy_lock_reason=g.policy_lock_reason,
        sla_deadline=g.sla_deadline,
        sla_risk_score=g.sla_risk_score,
        sla_risk_level=g.sla_risk_level,
        urgency_score=g.urgency_score,
        rag_evidence=g.rag_evidence_json or [],
        resolution_text=g.resolution_text,
        langfuse_trace_id=g.langfuse_trace_id,
        langfuse_trace_url=g.langfuse_trace_url,
        langfuse_trace_status=g.langfuse_trace_status or "UNAVAILABLE",
        dispute_count=g.dispute_count,
        created_at=g.created_at,
        updated_at=g.updated_at,
        audit_logs=logs,
    )
