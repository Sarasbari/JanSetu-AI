import logging
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.db.models import AuditLog, Category, Department, Grievance, IncidentCluster, WebhookOutbox
from app.security.webhook_signer import sign_webhook_payload

logger = logging.getLogger("jansetu.tools")


def write_ai_audit_log(
    db: Session,
    ref_id: str,
    action: str,
    trace_id: str,
    reasoning: str,
    before_state: dict[str, Any],
    after_state: dict[str, Any],
    actor: str = "AI_SYSTEM",
) -> AuditLog:
    """Append an immutable audit log record."""
    entry = AuditLog(
        ref_id=ref_id,
        actor=actor,
        action=action,
        trace_id=trace_id,
        reasoning=reasoning,
        before_state_json=before_state,
        after_state_json=after_state,
    )
    db.add(entry)
    return entry


def assign_department(db: Session, category: Category) -> Department | None:
    """Typed tool: resolve responsible department for category."""
    return db.get(Department, category.department_id)


def link_cluster(
    db: Session,
    department_id: str,
    category_id: str,
    taluka: str,
    summary: str,
    contact_hash: str,
    existing_cluster_id: str | None,
    urgency_score: float,
) -> IncidentCluster:
    """
    Typed tool: Zero-Drop Incident Graph clustering.
    Links to existing active cluster within 72h or creates a new one.
    """
    now = datetime.now(timezone.utc)
    cluster: IncidentCluster | None = None

    if existing_cluster_id:
        candidate = db.get(IncidentCluster, existing_cluster_id)
        if candidate and candidate.status == "ACTIVE":
            updated = candidate.updated_at
            if updated.tzinfo is None:
                updated = updated.replace(tzinfo=timezone.utc)
            if (now - updated) <= timedelta(hours=72):
                cluster = candidate

    if cluster is None:
        cluster_id = f"CLU-{now.strftime('%Y%m%d%H%M%S')}-{department_id}"
        # Ensure uniqueness if multiple created in same second
        suffix = 1
        base_id = cluster_id
        while db.get(IncidentCluster, cluster_id) is not None:
            suffix += 1
            cluster_id = f"{base_id}-{suffix}"

        cluster = IncidentCluster(
            id=cluster_id,
            department_id=department_id,
            category_id=category_id,
            taluka=taluka,
            summary=summary[:240],
            ticket_count=1,
            unique_reporters=1,
            urgency_score=urgency_score,
            status="ACTIVE",
        )
        db.add(cluster)
        db.flush()
        return cluster

    # Update existing cluster counts with unique-reporter anti-brigading check
    existing_hashes = {
        row[0]
        for row in db.query(Grievance.citizen_contact_hash)
        .filter(Grievance.cluster_id == cluster.id, Grievance.citizen_contact_hash != "")
        .all()
    }
    if contact_hash and contact_hash not in existing_hashes:
        existing_hashes.add(contact_hash)

    cluster.ticket_count += 1
    cluster.unique_reporters = max(1, len(existing_hashes))
    cluster.urgency_score = max(cluster.urgency_score, urgency_score)
    cluster.updated_at = now
    return cluster


def set_auto_resolve(category: Category) -> str:
    """Typed tool: return standard SOP resolution text for eligible non-sensitive tickets."""
    sop = category.standard_sop.strip()
    if sop:
        return f"[AI-Generated Assessment] {sop} (Category: {category.name})"
    return f"[AI-Generated Assessment] Standard SOP applied for {category.name}."


def escalate_sla(
    db: Session,
    ref_id: str,
    department: Department | None,
    sla_risk_score: float,
    trace_id: str,
) -> WebhookOutbox:
    """Typed tool: fire proactive pre-breach SLA escalation webhook."""
    target = (department.webhook_url if department else "") or f"MOCK-WEBHOOK-{ref_id}"
    return dispatch_mock_webhook(
        db=db,
        ref_id=ref_id,
        event_type="PRE_BREACH_SLA_ESCALATION",
        target_url=target,
        payload={
            "ref_id": ref_id,
            "department_id": department.id if department else "",
            "escalation_email": department.escalation_email if department else "",
            "sla_risk_score": sla_risk_score,
            "trace_id": trace_id,
        },
    )


def dispatch_mock_webhook(
    db: Session,
    ref_id: str,
    event_type: str,
    target_url: str,
    payload: dict[str, Any],
) -> WebhookOutbox:
    """Typed tool: persist HMAC-signed mock webhook payload to webhook_outbox."""
    signature, idempotency_key = sign_webhook_payload(payload)
    enriched_payload = {
        **payload,
        "headers": {
            "X-JanSetu-Signature": signature,
            "X-Idempotency-Key": idempotency_key,
        },
    }
    outbox = WebhookOutbox(
        ref_id=ref_id,
        event_type=event_type,
        target_url=target_url,
        payload_json=enriched_payload,
        status="MOCK_DELIVERED",
    )
    db.add(outbox)
    return outbox
