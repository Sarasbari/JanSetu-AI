import os
import shutil
import tempfile
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.db.models import WebhookOutbox
from app.db.schemas import WebhookOutboxResponse
from app.db.session import get_db
from app.services.csv_loader import (
    DEFAULT_MAPPING_PATH,
    HISTORY_RECORDS,
    P90_TABLE,
    _read_normalized_csv,
    get_data_dir,
    ingest_all_csvs,
    load_csv_mapping,
)
from app.services.rag_store import get_rag_store

router = APIRouter(tags=["Admin & Observability"])

ALLOWED_DATASETS = {
    "grievance_category_master": "grievance_category_master.csv",
    "department_directory": "department_directory.csv",
    "mock_grievance_history": "mock_grievance_history.csv",
}

REQUIRED_KEY_BY_DATASET = {
    "grievance_category_master": "category_id",
    "department_directory": "department_id",
    "mock_grievance_history": "category_name",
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

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded CSV file is empty.")

    try:
        content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise HTTPException(status_code=400, detail="Uploaded file must be UTF-8 encoded CSV.") from exc

    active_dir = get_data_dir()
    active_dir.mkdir(parents=True, exist_ok=True)
    target_filename = ALLOWED_DATASETS[dataset_type]
    target_path = active_dir / target_filename
    prev_bytes = target_path.read_bytes() if target_path.exists() else None
    prev_p90 = dict(P90_TABLE)
    prev_history = list(HISTORY_RECORDS)

    with tempfile.TemporaryDirectory() as tmpdir:
        staging_dir = Path(tmpdir)
        for fname in ALLOWED_DATASETS.values():
            src = active_dir / fname
            if src.exists():
                shutil.copy2(src, staging_dir / fname)

        staged_target = staging_dir / target_filename
        staged_target.write_bytes(content)

        mapping = load_csv_mapping(DEFAULT_MAPPING_PATH)
        parsed_rows = _read_normalized_csv(staged_target, mapping[dataset_type], dataset_type)
        required_key = REQUIRED_KEY_BY_DATASET[dataset_type]
        valid_rows = [r for r in parsed_rows if r.get(required_key)]
        if not valid_rows:
            raise HTTPException(
                status_code=400,
                detail=f"CSV validation failed: no valid rows containing '{required_key}'.",
            )

        try:
            counts = ingest_all_csvs(db, data_dir=staging_dir, commit=False)
            if dataset_type == "mock_grievance_history":
                rag = get_rag_store()
                rag.index_history_if_empty(HISTORY_RECORDS, force_rebuild=True)

            # Atomically promote staged file into active_dir before final DB commit
            tmp_promote = active_dir / f".{target_filename}.tmp"
            tmp_promote.write_bytes(content)
            os.replace(tmp_promote, target_path)
            db.commit()
        except HTTPException:
            db.rollback()
            P90_TABLE.clear()
            P90_TABLE.update(prev_p90)
            HISTORY_RECORDS.clear()
            HISTORY_RECORDS.extend(prev_history)
            raise
        except Exception as exc:
            db.rollback()
            P90_TABLE.clear()
            P90_TABLE.update(prev_p90)
            HISTORY_RECORDS.clear()
            HISTORY_RECORDS.extend(prev_history)
            if prev_bytes is not None:
                target_path.write_bytes(prev_bytes)
            raise HTTPException(
                status_code=400,
                detail=f"CSV ingestion failed and was rolled back: {exc}",
            ) from exc

    return {"status": "reloaded", "dataset_type": dataset_type, "counts": counts}
