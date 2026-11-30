import logging
import os
from datetime import datetime, timedelta, timezone
from typing import Any, TypedDict

from langgraph.graph import END, StateGraph
from sqlalchemy.orm import Session

from app.agent.policy_gate import evaluate_policy_gate
from app.agent.sla_predictor import (
    SLA_HIGH_THRESHOLD,
    compute_anti_brigading_urgency,
    compute_sla_risk,
)
from app.agent.tools import (
    assign_department,
    dispatch_mock_webhook,
    escalate_sla,
    link_cluster,
    set_auto_resolve,
    write_ai_audit_log,
)
from app.config import settings
from app.db.models import Category, Grievance, IncidentCluster
from app.security.pii_masker import hash_contact, mask_name, mask_pii
from app.services.rag_store import RagStore, get_rag_store

logger = logging.getLogger("jansetu.graph")

try:
    from langfuse import get_client as get_langfuse_client
    from langfuse import observe
except ImportError:  # pragma: no cover
    get_langfuse_client = None

    def observe(*_args: Any, **_kwargs: Any):  # type: ignore[misc]
        def decorator(fn: Any) -> Any:
            return fn

        return decorator

if settings.langfuse_public_key.strip() and settings.langfuse_secret_key.strip():
    os.environ.setdefault("LANGFUSE_PUBLIC_KEY", settings.langfuse_public_key)
    os.environ.setdefault("LANGFUSE_SECRET_KEY", settings.langfuse_secret_key)
    os.environ.setdefault("LANGFUSE_HOST", settings.langfuse_host)


class GrievanceState(TypedDict, total=False):
    ref_id: str
    raw_text: str
    masked_text: str
    normalized_en_text: str
    extracted_summary: str
    language: str
    taluka: str
    category_id: str
    department_id: str
    llm_confidence: float
    citizen_name_masked: str
    citizen_contact_hash: str
    rag_evidence: list[dict[str, Any]]
    matched_cluster_id: str | None
    cluster_id: str
    status: str
    policy_locked: bool
    policy_lock_reason: str
    policy_action: str
    sla_hours: int
    sla_risk_score: float
    sla_risk_level: str
    urgency_score: float
    resolution_text: str
    trace_id: str
    trace_url: str
    trace_status: str


_LANGFUSE_AUTH_CACHE: dict[tuple[str, str], bool] = {}


def _generate_ref_id(db: Session) -> str:
    count = db.query(Grievance).count() + 1
    candidate = f"JS-2026-{count:04d}"
    while db.get(Grievance, candidate) is not None:
        count += 1
        candidate = f"JS-2026-{count:04d}"
    return candidate


def _resolve_trace_meta() -> tuple[str, str, str]:
    """Resolve verified Langfuse trace metadata without synthesizing unverified URLs."""
    pub = settings.langfuse_public_key.strip()
    sec = settings.langfuse_secret_key.strip()
    host = settings.langfuse_host.strip().rstrip("/")
    if not pub or not sec or get_langfuse_client is None:
        return "", "", "UNAVAILABLE"

    try:
        lf = get_langfuse_client()
        cache_key = (pub, host)
        if cache_key not in _LANGFUSE_AUTH_CACHE:
            _LANGFUSE_AUTH_CACHE[cache_key] = bool(lf.auth_check())
        if not _LANGFUSE_AUTH_CACHE[cache_key]:
            return "", "", "ERROR"

        current_id = lf.get_current_trace_id()
        if not current_id:
            return "", "", "ERROR"

        lf.set_current_trace_as_public()
        trace_url = lf.get_trace_url(trace_id=current_id) or ""
        if not trace_url:
            return current_id, "", "ERROR"
        return current_id, trace_url, "LIVE"
    except Exception as exc:
        logger.warning("Langfuse trace resolution failed: %s", exc)
        return "", "", "ERROR"


@observe(name="jansetu_grievance_pipeline", capture_input=False, capture_output=False)
def run_grievance_pipeline(
    db: Session,
    *,
    raw_text: str,
    normalized_en_text: str,
    extracted_summary: str,
    language: str,
    taluka: str,
    category_id: str,
    llm_confidence: float,
    citizen_name: str = "",
    reporter_contact: str = "",
    rag_store: RagStore | None = None,
) -> Grievance:
    """Execute the 5-node LangGraph triage pipeline and persist Grievance + AuditLog + Webhook."""
    store = rag_store or get_rag_store()
    trace_id, trace_url, trace_status = _resolve_trace_meta()

    category = db.get(Category, category_id)
    if category is None:
        category = db.query(Category).first()
    if category is None:
        raise ValueError("No categories seeded in database.")

    # Node 1: Intake & PII Masking
    @observe(name="node_intake_extract", capture_input=False, capture_output=False)
    def node_intake(state: GrievanceState) -> GrievanceState:
        masked, _ = mask_pii(state["raw_text"])
        norm_masked, _ = mask_pii(state["normalized_en_text"] or masked)
        summary_masked, _ = mask_pii(state.get("extracted_summary") or norm_masked[:180])
        return {
            **state,
            "masked_text": masked,
            "normalized_en_text": norm_masked,
            "extracted_summary": summary_masked,
            "citizen_name_masked": mask_name(citizen_name),
            "citizen_contact_hash": hash_contact(reporter_contact),
            "department_id": category.department_id,
            "sla_hours": category.sla_hours,
        }

    # Node 2: Historical RAG + Zero-Drop Geo-Time Duplicate Check
    @observe(name="node_rag_and_cluster", capture_input=False, capture_output=False)
    def node_rag_and_cluster(state: GrievanceState) -> GrievanceState:
        rag_matches = store.query_similar_history(
            query_text=state["normalized_en_text"],
            top_k=5,
            department_id=state["department_id"],
        )
        active_matches = store.find_similar_active(
            text=state["normalized_en_text"],
            department_id=state["department_id"],
            taluka=state["taluka"],
            top_k=3,
        )
        matched_cluster_id: str | None = None
        for m in active_matches:
            if m["similarity_score"] >= 0.82 and m.get("cluster_id"):
                matched_cluster_id = m["cluster_id"]
                break

        return {
            **state,
            "rag_evidence": rag_matches,
            "matched_cluster_id": matched_cluster_id,
        }

    # Node 3: Deterministic Policy-as-Code Gate
    @observe(name="node_policy_gate", capture_input=False, capture_output=False)
    def node_policy_gate(state: GrievanceState) -> GrievanceState:
        gate = evaluate_policy_gate(
            category=category,
            llm_confidence=state["llm_confidence"],
            dispute_count=0,
        )
        res_text = set_auto_resolve(category) if gate.status == "AUTO_RESOLVED" else ""
        return {
            **state,
            "status": gate.status,
            "policy_locked": gate.policy_locked,
            "policy_lock_reason": gate.reason,
            "policy_action": gate.action,
            "resolution_text": res_text,
        }

    # Node 4: Empirical P90 SLA & Anti-Brigading Priority
    @observe(name="node_sla_and_priority", capture_input=False, capture_output=False)
    def node_sla_and_priority(state: GrievanceState) -> GrievanceState:
        open_depth = (
            db.query(Grievance)
            .filter(
                Grievance.department_id == state["department_id"],
                Grievance.status.in_(["OPEN", "HUMAN_REVIEW", "IN_PROGRESS", "REOPENED_DISPUTED"]),
            )
            .count()
        )
        risk_score, risk_level, _ = compute_sla_risk(
            department_id=state["department_id"],
            category_name=category.name,
            sla_hours=category.sla_hours,
            queue_depth=open_depth,
        )

        unique_reporters = 1
        if state.get("matched_cluster_id"):
            existing_cluster = db.get(IncidentCluster, state["matched_cluster_id"])
            if existing_cluster:
                unique_reporters = existing_cluster.unique_reporters + (
                    1 if state.get("citizen_contact_hash") else 0
                )

        urgency = compute_anti_brigading_urgency(
            severity_base=category.severity_base,
            unique_reporters=unique_reporters,
            sla_risk_score=risk_score,
        )
        return {
            **state,
            "sla_risk_score": risk_score,
            "sla_risk_level": risk_level,
            "urgency_score": urgency,
        }

    # Node 5: Action Dispatch, DB Commit & Immutable AI_SYSTEM Audit
    @observe(name="node_dispatch_and_audit", capture_input=False, capture_output=False)
    def node_dispatch_and_audit(state: GrievanceState) -> GrievanceState:
        ref_id = _generate_ref_id(db)
        dept = assign_department(db, category)

        cluster = link_cluster(
            db=db,
            department_id=category.department_id,
            category_id=category.id,
            taluka=state["taluka"],
            summary=state["extracted_summary"] or state["normalized_en_text"],
            contact_hash=state.get("citizen_contact_hash", ""),
            existing_cluster_id=state.get("matched_cluster_id"),
            urgency_score=state["urgency_score"],
        )

        now = datetime.now(timezone.utc)
        grievance = Grievance(
            ref_id=ref_id,
            citizen_name_masked=state["citizen_name_masked"],
            citizen_contact_hash=state["citizen_contact_hash"],
            language=state["language"],
            raw_text=state["masked_text"],
            normalized_en_text=state["normalized_en_text"],
            extracted_summary=state["extracted_summary"],
            llm_confidence=state["llm_confidence"],
            category_id=category.id,
            department_id=category.department_id,
            taluka=state["taluka"],
            cluster_id=cluster.id,
            status=state["status"],
            policy_locked=state["policy_locked"],
            policy_lock_reason=state["policy_lock_reason"],
            sla_deadline=now + timedelta(hours=category.sla_hours),
            sla_risk_score=state["sla_risk_score"],
            sla_risk_level=state["sla_risk_level"],
            urgency_score=state["urgency_score"],
            rag_evidence_json=state["rag_evidence"],
            resolution_text=state["resolution_text"],
            langfuse_trace_id=trace_id,
            langfuse_trace_url=trace_url,
            langfuse_trace_status=trace_status,
            dispute_count=0,
        )
        db.add(grievance)
        db.flush()

        # Index into ChromaDB active_grievances for future zero-drop clustering
        store.upsert_active_grievance(
            ref_id=ref_id,
            text=state["normalized_en_text"],
            department_id=category.department_id,
            taluka=state["taluka"],
            cluster_id=cluster.id,
        )

        # Mandatory AI_SYSTEM Audit Log
        write_ai_audit_log(
            db=db,
            ref_id=ref_id,
            action=state["policy_action"],
            trace_id=trace_id,
            reasoning=state["policy_lock_reason"],
            before_state={"status": "DRAFT", "policy_locked": False},
            after_state={
                "status": state["status"],
                "policy_locked": state["policy_locked"],
                "cluster_id": cluster.id,
                "sla_risk_level": state["sla_risk_level"],
            },
        )

        # Dispatch primary routing/resolution webhook
        target = (dept.webhook_url if dept else "") or f"MOCK-WEBHOOK-{category.department_id}"
        dispatch_mock_webhook(
            db=db,
            ref_id=ref_id,
            event_type=f"GRIEVANCE_{state['status']}",
            target_url=target,
            payload={
                "ref_id": ref_id,
                "department_id": category.department_id,
                "category_id": category.id,
                "cluster_id": cluster.id,
                "status": state["status"],
                "policy_locked": state["policy_locked"],
                "trace_id": trace_id,
            },
        )

        # Proactive Pre-Breach SLA Escalation if R_SLA >= 0.75
        if state["sla_risk_score"] >= SLA_HIGH_THRESHOLD:
            escalate_sla(
                db=db,
                ref_id=ref_id,
                department=dept,
                sla_risk_score=state["sla_risk_score"],
                trace_id=trace_id,
            )

        db.commit()
        db.refresh(grievance)
        return {**state, "ref_id": ref_id, "cluster_id": cluster.id}

    workflow = StateGraph(GrievanceState)
    workflow.add_node("intake_extract", node_intake)
    workflow.add_node("rag_and_cluster", node_rag_and_cluster)
    workflow.add_node("policy_gate", node_policy_gate)
    workflow.add_node("sla_and_priority", node_sla_and_priority)
    workflow.add_node("dispatch_and_audit", node_dispatch_and_audit)

    workflow.set_entry_point("intake_extract")
    workflow.add_edge("intake_extract", "rag_and_cluster")
    workflow.add_edge("rag_and_cluster", "policy_gate")
    workflow.add_edge("policy_gate", "sla_and_priority")
    workflow.add_edge("sla_and_priority", "dispatch_and_audit")
    workflow.add_edge("dispatch_and_audit", END)

    compiled = workflow.compile()
    final_state = compiled.invoke(
        {
            "raw_text": raw_text,
            "normalized_en_text": normalized_en_text,
            "extracted_summary": extracted_summary,
            "language": language,
            "taluka": taluka,
            "category_id": category.id,
            "llm_confidence": llm_confidence,
            "trace_id": trace_id,
            "trace_url": trace_url,
            "trace_status": trace_status,
        }
    )

    if trace_status == "LIVE" and get_langfuse_client is not None:
        try:
            get_langfuse_client().flush()
        except Exception:
            pass

    result = db.get(Grievance, final_state["ref_id"])
    assert result is not None
    return result
