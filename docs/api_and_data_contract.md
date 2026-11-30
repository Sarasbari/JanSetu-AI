# API & Data Contract — JanSetu AI

## 1. CSV Ingestion & Canonical Field Mapping
Before running Phase 1, inspect the 3 local CSV headers and update `backend/config/csv_mapping.json`. All internal code MUST reference canonical names below:

| CSV File | Canonical Internal Fields |
|---|---|
| `grievance_category_master.csv` | `category_id`, `category_name`, `department_id`, `sla_hours`, `severity_base`, `is_sensitive`, `auto_resolve_allowed`, `standard_sop` |
| `department_directory.csv` | `department_id`, `department_name`, `officer_name`, `officer_email`, `escalation_email`, `taluka_scope`, `webhook_url` |
| `mock_grievance_history.csv` | `history_id`, `category_name`, `department_id`, `taluka`, `description`, `resolution_text`, `resolution_hours`, `status`, `created_at` |

## 2. Relational Database Schema (SQLAlchemy / SQL)
1. **`departments`**: `id (PK)`, `name`, `officer_name`, `officer_email`, `escalation_email`, `webhook_url`
2. **`categories`**: `id (PK)`, `name`, `department_id (FK)`, `sla_hours (int)`, `severity_base (int)`, `is_sensitive (bool)`, `auto_resolve_allowed (bool)`, `standard_sop (text)`
3. **`incident_clusters`**: `id (PK)`, `department_id (FK)`, `category_id (FK)`, `taluka`, `summary`, `ticket_count (int)`, `unique_reporters (int)`, `urgency_score (float)`, `status`, `created_at`, `updated_at`
4. **`grievances`**: `ref_id (PK, e.g. JS-2026-0001)`, `citizen_name_masked`, `citizen_contact_hash`, `language (mr|hi|en)`, `raw_text`, `normalized_en_text`, `category_id (FK)`, `department_id (FK)`, `taluka`, `cluster_id (FK nullable)`, `status (DRAFT|OPEN|AUTO_RESOLVED|HUMAN_REVIEW|IN_PROGRESS|RESOLVED|REOPENED_DISPUTED)`, `policy_locked (bool)`, `policy_lock_reason (text)`, `sla_deadline (datetime)`, `sla_risk_score (float)`, `sla_risk_level (LOW|MEDIUM|HIGH)`, `urgency_score (float)`, `rag_evidence_json (JSON)`, `resolution_text (text)`, `langfuse_trace_id (text)`, `langfuse_trace_url (text)`, `dispute_count (int default 0)`, `created_at`, `updated_at`
5. **`audit_logs` (Append-Only)**: `id (PK)`, `ref_id (FK)`, `actor (AI_SYSTEM|CITIZEN|OFFICER)`, `action`, `trace_id`, `reasoning`, `before_state_json`, `after_state_json`, `created_at`
6. **`webhook_outbox`**: `id (PK)`, `ref_id (FK)`, `event_type`, `target_url`, `payload_json`, `status (SENT|MOCK_DELIVERED|FAILED)`, `created_at`

## 3. Mandatory `AI_SYSTEM` Audit Log Contract
Every automated state change MUST persist this exact shape:
```json
{
  "ref_id": "JS-2026-0142",
  "actor": "AI_SYSTEM",
  "action": "POLICY_GATE_HARD_LOCK",
  "trace_id": "lf_trace_98a7c1d2",
  "reasoning": "Category 'Harassment / Safety' has is_sensitive=true. Auto-resolution blocked by deterministic Policy-as-Code gate.",
  "before_state": { "status": "OPEN", "policy_locked": false },
  "after_state": { "status": "HUMAN_REVIEW", "policy_locked": true },
  "created_at": "2026-11-28T00:15:00Z"
}
```

## 4. REST API Endpoints (`/api/v1`)

### Citizen Flow
- **`POST /intake/voice`**: Multipart audio (`webm/wav/mp3`). Calls Groq Whisper -> returns `{ transcript, detected_language }`.
- **`POST /intake/draft`**: Input `{ text, language, taluka?, reporter_contact? }`. Masks PII, runs extraction LLM -> returns structured draft `{ normalized_en_text, suggested_category, suggested_department, taluka, extracted_summary, confidence }` for Citizen Confirmation.
- **`POST /grievances/submit`**: Input confirmed draft. Runs full 5-node LangGraph pipeline -> returns full `GrievanceResponse` including `ref_id`, `status`, `policy_locked`, `cluster_id`, `sla_risk_level`, `rag_evidence`, `langfuse_trace_url`.
- **`GET /grievances/{ref_id}`**: Returns ticket details, linked cluster info, resolution text, and chronological `audit_logs`.
- **`POST /grievances/{ref_id}/dispute`**: Input `{ reason }`. Forces `status="REOPENED_DISPUTED"`, `policy_locked=True`, increments `dispute_count`, dispatches escalation webhook, writes `CITIZEN` + `AI_SYSTEM` audit logs.

### Officer & Admin Flow
- **`GET /officer/queue`**: Query params `department_id`, `status`, `risk_level`, `sort=urgency|sla_risk`. Returns prioritized tickets + cluster metadata.
- **`POST /officer/grievances/{ref_id}/resolve`**: Input `{ officer_name, resolution_text }`. Sets `status="RESOLVED"`, dispatches notification webhook, writes `OFFICER` audit log.
- **`GET /clusters`**: Lists active zero-drop incident clusters with linked `ref_id[]` and anti-brigading urgency score.
- **`GET /analytics/sla-risk`**: Returns $P_{90}$ department metrics, open high-risk tickets, and taluka counts.
- **`GET /webhooks/outbox`**: Returns mock dispatched webhook/email/WhatsApp payloads.
- **`POST /admin/ingest-csv`**: Multipart upload to hot-reload any of the 3 CSVs and refresh ChromaDB index.