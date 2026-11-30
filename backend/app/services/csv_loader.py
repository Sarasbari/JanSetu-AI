import csv
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
from sqlalchemy.orm import Session

from app.config import settings
from app.db.models import Category, Department

logger = logging.getLogger("jansetu.csv_loader")

BACKEND_DIR = Path(__file__).resolve().parents[2]
DEFAULT_MAPPING_PATH = BACKEND_DIR / "config" / "csv_mapping.json"
DEFAULT_DATA_DIR = BACKEND_DIR / "data"


def get_data_dir() -> Path:
    """Return active data directory (overridable via settings.data_dir for safe QA/tests)."""
    return settings.resolved_data_dir

PRIORITY_TO_SEVERITY = {
    "CRITICAL": 5,
    "HIGH": 4,
    "MEDIUM": 3,
    "LOW": 2,
}

# In-memory empirical P90(department_id, category_key) -> hours
P90_TABLE: dict[tuple[str, str], float] = {}
HISTORY_RECORDS: list[dict[str, Any]] = []


def _parse_bool(val: Any) -> bool:
    if isinstance(val, bool):
        return val
    return str(val).strip().lower() in {"true", "1", "yes", "y"}


def _parse_severity(val: Any) -> int:
    s = str(val).strip().upper()
    if s in PRIORITY_TO_SEVERITY:
        return PRIORITY_TO_SEVERITY[s]
    try:
        return max(1, min(5, int(float(s))))
    except ValueError:
        return 3


def _parse_date(val: str) -> datetime | None:
    text = val.strip()
    if not text:
        return None
    for fmt in ("%Y-%m-%d", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%d-%m-%Y"):
        try:
            return datetime.strptime(text[:19], fmt)
        except ValueError:
            continue
    return None


def load_csv_mapping(mapping_path: Path = DEFAULT_MAPPING_PATH) -> dict[str, dict[str, list[str]]]:
    with mapping_path.open("r", encoding="utf-8") as f:
        return json.load(f)


def _resolve_headers(
    fieldnames: list[str],
    aliases_map: dict[str, list[str]],
    dataset_name: str,
) -> dict[str, str]:
    lower_to_actual = {col.strip().lower(): col for col in fieldnames}
    resolved: dict[str, str] = {}
    for canonical, aliases in aliases_map.items():
        for alias in aliases:
            if alias.lower() in lower_to_actual:
                resolved[canonical] = lower_to_actual[alias.lower()]
                break
    logger.info("CSV header mapping for %s: %s", dataset_name, resolved)
    return resolved


def _read_normalized_csv(
    csv_path: Path,
    aliases_map: dict[str, list[str]],
    dataset_name: str,
) -> list[dict[str, str]]:
    if not csv_path.exists():
        logger.warning("CSV file not found: %s", csv_path)
        return []
    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            return []
        col_map = _resolve_headers(list(reader.fieldnames), aliases_map, dataset_name)
        rows: list[dict[str, str]] = []
        for raw_row in reader:
            norm = {
                canonical: (raw_row.get(actual_col) or "").strip()
                for canonical, actual_col in col_map.items()
            }
            rows.append(norm)
        return rows


def seed_departments(
    db: Session, csv_path: Path, mapping: dict[str, Any], *, commit: bool = True
) -> int:
    rows = _read_normalized_csv(csv_path, mapping["department_directory"], "department_directory")
    existing = {d.id: d for d in db.query(Department).all()}
    seeded = 0
    for r in rows:
        dept_id = r.get("department_id", "")
        if not dept_id:
            continue
        dept = existing.get(dept_id)
        if dept is None:
            dept = Department(id=dept_id, name=r.get("department_name", dept_id))
            db.add(dept)
            existing[dept_id] = dept
        dept.name = r.get("department_name", dept.name)
        dept.officer_name = r.get("officer_name") or f"{dept.name} - Duty Officer"
        dept.officer_email = r.get("officer_email", "")
        dept.escalation_email = r.get("escalation_email") or dept.officer_email
        dept.taluka_scope = r.get("taluka_scope", "")
        dept.webhook_url = r.get("webhook_url", "")
        seeded += 1
    if commit:
        db.commit()
    else:
        db.flush()
    logger.info("Seeded %d departments from %s", seeded, csv_path.name)
    return seeded


def seed_categories(
    db: Session, csv_path: Path, mapping: dict[str, Any], *, commit: bool = True
) -> int:
    rows = _read_normalized_csv(csv_path, mapping["grievance_category_master"], "grievance_category_master")
    existing = {c.id: c for c in db.query(Category).all()}
    seeded = 0
    for r in rows:
        cat_id = r.get("category_id", "")
        if not cat_id:
            continue
        cat = existing.get(cat_id)
        if cat is None:
            cat = Category(
                id=cat_id,
                name=r.get("category_name", cat_id),
                department_id=r.get("department_id", "D001"),
            )
            db.add(cat)
            existing[cat_id] = cat
        cat.name = r.get("category_name") or cat.name
        cat.parent_category = r.get("parent_category", "")
        cat.department_id = r.get("department_id") or cat.department_id

        if r.get("sla_hours"):
            cat.sla_hours = max(1, int(float(r["sla_hours"])))
        elif r.get("sla_days"):
            cat.sla_hours = max(1, int(float(r["sla_days"])) * 24)

        cat.severity_base = _parse_severity(r.get("severity_base", "3"))
        is_sens = _parse_bool(r.get("is_sensitive", False))
        id_hide = _parse_bool(r.get("identity_hiding", False))
        cat.identity_hiding = id_hide
        cat.is_sensitive = is_sens or id_hide
        auto_allowed = _parse_bool(r.get("auto_resolve_allowed", False))
        cat.auto_resolve_allowed = False if cat.is_sensitive else auto_allowed
        cat.standard_sop = r.get("standard_sop", "")
        seeded += 1
    if commit:
        db.commit()
    else:
        db.flush()
    logger.info("Seeded %d categories from %s", seeded, csv_path.name)
    return seeded


def load_history_and_compute_p90(
    csv_path: Path,
    mapping: dict[str, Any],
) -> tuple[list[dict[str, Any]], dict[tuple[str, str], float]]:
    rows = _read_normalized_csv(csv_path, mapping["mock_grievance_history"], "mock_grievance_history")
    grouped_hours: dict[tuple[str, str], list[float]] = {}
    records: list[dict[str, Any]] = []

    for r in rows:
        dept_id = r.get("department_id", "")
        cat_name = r.get("category_name", "")
        hours: float | None = None

        if r.get("resolution_hours"):
            try:
                hours = max(1.0, float(r["resolution_hours"]))
            except ValueError:
                hours = None
        elif r.get("created_at") and r.get("resolved_at"):
            dt_start = _parse_date(r["created_at"])
            dt_end = _parse_date(r["resolved_at"])
            if dt_start and dt_end:
                delta_h = (dt_end - dt_start).total_seconds() / 3600.0
                hours = max(24.0, delta_h) if delta_h >= 0 else None

        if hours is not None and dept_id and cat_name:
            grouped_hours.setdefault((dept_id, cat_name.lower()), []).append(hours)

        records.append(
            {
                "history_id": r.get("history_id", ""),
                "category_name": cat_name,
                "department_id": dept_id,
                "taluka": r.get("taluka", ""),
                "description": r.get("description", ""),
                "resolution_text": r.get("resolution_text", ""),
                "resolution_hours": hours if hours is not None else 0.0,
                "status": r.get("status", ""),
                "created_at": r.get("created_at", ""),
            }
        )

    p90: dict[tuple[str, str], float] = {
        key: float(np.percentile(vals, 90)) for key, vals in grouped_hours.items() if vals
    }

    P90_TABLE.clear()
    P90_TABLE.update(p90)
    HISTORY_RECORDS.clear()
    HISTORY_RECORDS.extend(records)

    logger.info(
        "Loaded %d historical grievances and computed %d P90 buckets from %s",
        len(records),
        len(p90),
        csv_path.name,
    )
    return records, p90


def ingest_all_csvs(
    db: Session,
    data_dir: Path | None = None,
    mapping_path: Path = DEFAULT_MAPPING_PATH,
    *,
    commit: bool = True,
) -> dict[str, int]:
    active_dir = data_dir or get_data_dir()
    mapping = load_csv_mapping(mapping_path)
    dept_count = seed_departments(
        db, active_dir / "department_directory.csv", mapping, commit=commit
    )
    cat_count = seed_categories(
        db, active_dir / "grievance_category_master.csv", mapping, commit=commit
    )
    history, p90 = load_history_and_compute_p90(
        active_dir / "mock_grievance_history.csv", mapping
    )
    return {
        "departments": dept_count,
        "categories": cat_count,
        "history_records": len(history),
        "p90_buckets": len(p90),
    }
