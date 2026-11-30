from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from sqlalchemy.orm import Session

from app.agent.graph import run_grievance_pipeline
from app.agent.tools import dispatch_mock_webhook, write_ai_audit_log
from app.api import limiter
from app.api.serializers import serialize_grievance
from app.db.models import Category, Department, Grievance
from app.db.schemas import (
    DisputeRequest,
    DraftIntakeRequest,
    DraftIntakeResponse,
    GrievanceResponse,
    GrievanceSubmitRequest,
    VoiceIntakeResponse,
)
from app.db.session import get_db
from app.security.pii_masker import mask_pii
from app.services.llm_client import extract_grievance_draft
from app.services.voice_stt import transcribe_audio_bytes

router = APIRouter(tags=["Citizen"])


@router.get("/categories")
def list_categories(db: Session = Depends(get_db)) -> list[dict]:
    cats = db.query(Category).order_by(Category.id.asc()).all()
    return [
        {
            "id": c.id,
            "name": c.name,
            "parent_category": c.parent_category,
            "department_id": c.department_id,
            "sla_hours": c.sla_hours,
            "is_sensitive": c.is_sensitive,
        }
        for c in cats
    ]


@router.get("/departments")
def list_departments(db: Session = Depends(get_db)) -> list[dict]:
    depts = db.query(Department).order_by(Department.id.asc()).all()
    return [{"id": d.id, "name": d.name, "taluka_scope": d.taluka_scope} for d in depts]


@router.post("/intake/voice", response_model=VoiceIntakeResponse)
@limiter.limit("30/minute")
async def intake_voice(
    request: Request,
    file: UploadFile = File(...),
) -> VoiceIntakeResponse:
    audio_bytes = await file.read()
    result = transcribe_audio_bytes(audio_bytes, file.filename or "audio.webm")
    return VoiceIntakeResponse(**result)


@router.post("/intake/draft", response_model=DraftIntakeResponse)
@limiter.limit("30/minute")
def intake_draft(
    request: Request,
    payload: DraftIntakeRequest,
    db: Session = Depends(get_db),
) -> DraftIntakeResponse:
    masked_text, redacted_types = mask_pii(payload.text)
    draft, _ = extract_grievance_draft(
        raw_text=payload.text,
        language=payload.language,
        taluka=payload.taluka,
        db=db,
    )
    norm_masked, _ = mask_pii(draft.normalized_en_text)
    summary_masked, _ = mask_pii(draft.extracted_summary)
    dept = db.get(Department, draft.suggested_department_id)
    cat = db.get(Category, draft.suggested_category_id)
    return DraftIntakeResponse(
        masked_text=masked_text,
        redacted_pii_types=redacted_types,
        normalized_en_text=norm_masked,
        suggested_category_id=cat.id if cat else draft.suggested_category_id,
        suggested_category=cat.name if cat else draft.suggested_category_name,
        suggested_department_id=dept.id if dept else draft.suggested_department_id,
        suggested_department=dept.name if dept else draft.suggested_department_id,
        taluka=payload.taluka or draft.taluka,
        extracted_summary=summary_masked,
        confidence=draft.confidence,
        detected_language=draft.detected_language,
        llm_provider=draft.llm_provider,
        llm_model=draft.llm_model,
    )


@router.post("/grievances/submit", response_model=GrievanceResponse)
@limiter.limit("30/minute")
def submit_grievance(
    request: Request,
    payload: GrievanceSubmitRequest,
    db: Session = Depends(get_db),
) -> GrievanceResponse:
    grievance = run_grievance_pipeline(
        db=db,
        raw_text=payload.raw_text,
        normalized_en_text=payload.normalized_en_text or payload.raw_text,
        extracted_summary=payload.extracted_summary or payload.raw_text[:180],
        language=payload.language,
        taluka=payload.taluka,
        category_id=payload.category_id,
        llm_confidence=payload.llm_confidence,
        citizen_name=payload.citizen_name,
        reporter_contact=payload.reporter_contact,
    )
    return serialize_grievance(db, grievance)


@router.get("/grievances/{ref_id}", response_model=GrievanceResponse)
def get_grievance(ref_id: str, db: Session = Depends(get_db)) -> GrievanceResponse:
    grievance = db.get(Grievance, ref_id)
    if grievance is None:
        raise HTTPException(status_code=404, detail=f"Grievance '{ref_id}' not found.")
    return serialize_grievance(db, grievance)


@router.post("/grievances/{ref_id}/dispute", response_model=GrievanceResponse)
def dispute_grievance(
    ref_id: str,
    payload: DisputeRequest,
    db: Session = Depends(get_db),
) -> GrievanceResponse:
    grievance = db.get(Grievance, ref_id)
    if grievance is None:
        raise HTTPException(status_code=404, detail=f"Grievance '{ref_id}' not found.")

    masked_reason, _ = mask_pii(payload.reason)
    before = {
        "status": grievance.status,
        "policy_locked": grievance.policy_locked,
        "dispute_count": grievance.dispute_count,
    }

    grievance.status = "REOPENED_DISPUTED"
    grievance.policy_locked = True
    grievance.dispute_count += 1
    grievance.policy_lock_reason = (
        f"Citizen disputed resolution (#{grievance.dispute_count}): {masked_reason}. "
        "Permanently locked for senior human officer review."
    )

    after = {
        "status": grievance.status,
        "policy_locked": grievance.policy_locked,
        "dispute_count": grievance.dispute_count,
    }

    write_ai_audit_log(
        db=db,
        ref_id=ref_id,
        actor="CITIZEN",
        action="CITIZEN_DISPUTE_REOPEN",
        trace_id=grievance.langfuse_trace_id,
        reasoning=f"Citizen reopened ticket: {masked_reason}",
        before_state=before,
        after_state=after,
    )
    write_ai_audit_log(
        db=db,
        ref_id=ref_id,
        actor="AI_SYSTEM",
        action="DISPUTE_PERMANENT_POLICY_LOCK",
        trace_id=grievance.langfuse_trace_id,
        reasoning="Dispute loop triggered; auto-resolution permanently disabled and escalated to senior officer.",
        before_state=before,
        after_state=after,
    )

    dept = db.get(Department, grievance.department_id)
    target = (dept.webhook_url if dept else "") or f"MOCK-WEBHOOK-{grievance.department_id}"
    dispatch_mock_webhook(
        db=db,
        ref_id=ref_id,
        event_type="DISPUTE_ESCALATION",
        target_url=target,
        payload={
            "ref_id": ref_id,
            "department_id": grievance.department_id,
            "escalation_email": dept.escalation_email if dept else "",
            "dispute_count": grievance.dispute_count,
            "reason": masked_reason,
        },
    )

    db.commit()
    db.refresh(grievance)
    return serialize_grievance(db, grievance)
