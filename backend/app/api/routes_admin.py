from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.db.models import WebhookOutbox
from app.db.schemas import WebhookOutboxResponse
from app.db.session import get_db
from app.services.csv_loader import DEFAULT_DATA_DIR, HISTORY_RECORDS, ingest_all_csvs
from app.services.rag_store import get_rag_store

router = APIRouter(tags=["Admin & Observability"])

ALLOWED_DATASETS = {
    "grievance_category_master": "grievance_category_master.csv",
    "department_directory": "department_directory.csv",
    "mock_grievance_history": "mock_grievance_history.csv",
}


@router.get("/webhooks/outbox", response_model=list[WebhookOutboxResponse])
def list_webhook_outbox(db: Session = Depends(get_db)) -> list[WebhookOutboxResponse]:
    rows = db.query(WebhookOutbox).order_by(WebhookOutbox.id.desc()).limit(100).all()
    return [
        WebhookOutboxResponse(
            id=r.id,
            ref_id=r.ref_id,
            event_type=r.event_type,
            target_url=r.target_url,
            payload_json=r.payload_json or {},
            status=r.status,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.post("/admin/ingest-csv")
async def ingest_csv_hotswap(
    dataset_type: str = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> dict:
    if dataset_type not in ALLOWED_DATASETS:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid dataset_type '{dataset_type}'. Allowed: {list(ALLOWED_DATASETS)}",
        )

    target_path = DEFAULT_DATA_DIR / ALLOWED_DATASETS[dataset_type]
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded CSV file is empty.")

    target_path.write_bytes(content)
    counts = ingest_all_csvs(db)

    if dataset_type == "mock_grievance_history":
        rag = get_rag_store()
        rag.index_history_if_empty(HISTORY_RECORDS, force_rebuild=True)

    return {"status": "reloaded", "dataset_type": dataset_type, "counts": counts}
