from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy.orm import Session

from app.agent.tools import dispatch_mock_webhook, write_ai_audit_log
from app.api.serializers import serialize_grievance
from app.config import settings
from app.db.models import Department, Grievance, IncidentCluster
from app.db.schemas import ClusterResponse, GrievanceResponse, ResolveRequest
from app.db.session import get_db
from app.services.csv_loader import P90_TABLE

router = APIRouter(tags=["Officer & Analytics"])


@router.get("/officer/queue", response_model=list[GrievanceResponse])
def get_officer_queue(
    department_id: str | None = Query(default=None),
    status: str | None = Query(default=None),
    risk_level: str | None = Query(default=None),
    sort: str = Query(default="urgency", pattern="^(urgency|sla_risk)$"),
    db: Session = Depends(get_db),
) -> list[GrievanceResponse]:
    q = db.query(Grievance)
    if department_id:
        q = q.filter(Grievance.department_id == department_id)
    if status:
        q = q.filter(Grievance.status == status)
    if risk_level:
        q = q.filter(Grievance.sla_risk_level == risk_level.upper())

    if sort == "sla_risk":
        q = q.order_by(Grievance.sla_risk_score.desc(), Grievance.created_at.desc())
    else:
        q = q.order_by(Grievance.policy_locked.desc(), Grievance.urgency_score.desc(), Grievance.created_at.desc())

    rows = q.limit(100).all()
    return [serialize_grievance(db, row, include_logs=True) for row in rows]


@router.post("/officer/grievances/{ref_id}/resolve", response_model=GrievanceResponse)
def resolve_grievance(
    ref_id: str,
    payload: ResolveRequest,
    db: Session = Depends(get_db),
) -> GrievanceResponse:
    grievance = db.get(Grievance, ref_id)
    if grievance is None:
        raise HTTPException(status_code=404, detail=f"Grievance '{ref_id}' not found.")

    before = {"status": grievance.status, "resolution_text": grievance.resolution_text}
    grievance.status = "RESOLVED"
    grievance.resolution_text = payload.resolution_text.strip()

    after = {"status": grievance.status, "resolution_text": grievance.resolution_text}

    write_ai_audit_log(
        db=db,
        ref_id=ref_id,
        actor="OFFICER",
        action="OFFICER_RESOLVED",
        trace_id=grievance.langfuse_trace_id,
        reasoning=f"Resolved by officer {payload.officer_name.strip()}",
        before_state=before,
        after_state=after,
    )

    dept = db.get(Department, grievance.department_id)
    target = (dept.webhook_url if dept else "") or f"MOCK-WEBHOOK-{grievance.department_id}"
    dispatch_mock_webhook(
        db=db,
        ref_id=ref_id,
        event_type="GRIEVANCE_RESOLVED",
        target_url=target,
        payload={
            "ref_id": ref_id,
            "officer_name": payload.officer_name.strip(),
            "status": "RESOLVED",
        },
    )

    db.commit()
    db.refresh(grievance)
    return serialize_grievance(db, grievance)


@router.get("/clusters", response_model=list[ClusterResponse])
def list_clusters(db: Session = Depends(get_db)) -> list[ClusterResponse]:
    clusters = (
        db.query(IncidentCluster)
        .order_by(IncidentCluster.urgency_score.desc(), IncidentCluster.updated_at.desc())
        .all()
    )
    results: list[ClusterResponse] = []
    for c in clusters:
        ref_ids = [
            row[0]
            for row in db.query(Grievance.ref_id)
            .filter(Grievance.cluster_id == c.id)
            .order_by(Grievance.created_at.asc())
            .all()
        ]
        results.append(
            ClusterResponse(
                id=c.id,
                parent_cluster_id=c.id,
                department_id=c.department_id,
                category_id=c.category_id,
                taluka=c.taluka,
                summary=c.summary,
                ticket_count=c.ticket_count,
                unique_reporters=c.unique_reporters,
                urgency_score=c.urgency_score,
                status=c.status,
                ref_ids=ref_ids,
                created_at=c.created_at,
                updated_at=c.updated_at,
            )
        )
    return results


@router.get("/analytics/sla-risk")
def get_sla_analytics(db: Session = Depends(get_db)) -> dict:
    all_grievances = db.query(Grievance).all()
    high_risk_open = sum(
        1
        for g in all_grievances
        if g.sla_risk_level == "HIGH" and g.status not in {"RESOLVED", "AUTO_RESOLVED"}
    )
    policy_locked_count = sum(1 for g in all_grievances if g.policy_locked)

    taluka_counts: dict[str, int] = {}
    for g in all_grievances:
        taluka_counts[g.taluka] = taluka_counts.get(g.taluka, 0) + 1

    dept_p90: dict[str, list[float]] = {}
    for (dept_id, _cat), hours in P90_TABLE.items():
        dept_p90.setdefault(dept_id, []).append(hours)

    p90_summary = {
        dept_id: round(sum(vals) / len(vals), 2)
        for dept_id, vals in dept_p90.items()
        if vals
    }

    return {
        "total_grievances": len(all_grievances),
        "high_risk_open": high_risk_open,
        "policy_locked_count": policy_locked_count,
        "taluka_counts": taluka_counts,
        "department_avg_p90_hours": p90_summary,
    }


@router.post("/officer/grievances/{ref_id}/verify-image")
async def verify_before_after_images(
    ref_id: str,
    before_image: UploadFile = File(...),
    after_image: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> dict:
    """Part E Bonus: Gemini 2.5 Flash Vision comparison of before/after resolution photos."""
    grievance = db.get(Grievance, ref_id)
    if grievance is None:
        raise HTTPException(status_code=404, detail=f"Grievance '{ref_id}' not found.")

    before_bytes = await before_image.read()
    after_bytes = await after_image.read()
    if not before_bytes or not after_bytes:
        raise HTTPException(status_code=400, detail="Both before_image and after_image are required.")

    assessment = (
        "[AI-Generated Assessment] Gemini Vision key not configured; "
        f"received before ({len(before_bytes)} bytes) and after ({len(after_bytes)} bytes) for human inspection."
    )
    verified = False

    if settings.gemini_api_key.strip():
        try:
            from google import genai
            from google.genai import types

            client = genai.Client(
                api_key=settings.gemini_api_key,
                http_options=types.HttpOptions(timeout=20000),
            )
            prompt = (
                f"Compare these Before and After civic work photos for grievance '{grievance.normalized_en_text}'. "
                "State whether the issue appears resolved in 2 concise sentences."
            )
            resp = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=[
                    prompt,
                    types.Part.from_bytes(
                        data=before_bytes, mime_type=before_image.content_type or "image/jpeg"
                    ),
                    types.Part.from_bytes(
                        data=after_bytes, mime_type=after_image.content_type or "image/jpeg"
                    ),
                ],
            )
            assessment = f"[AI-Generated Assessment] {(resp.text or '').strip()}"
            verified = "resolved" in assessment.lower()
        except Exception as exc:
            assessment = f"[AI-Generated Assessment] Gemini Vision fallback ({exc}); requires officer review."

    write_ai_audit_log(
        db=db,
        ref_id=ref_id,
        actor="AI_SYSTEM",
        action="VISION_VERIFICATION_ASSESSMENT",
        trace_id=grievance.langfuse_trace_id,
        reasoning=assessment,
        before_state={"status": grievance.status},
        after_state={"status": grievance.status, "vision_verified": verified},
    )
    db.commit()
    return {"ref_id": ref_id, "vision_verified": verified, "assessment": assessment}
