# Implementation Plan — JanSetu AI (1-Week Sprint)

## Phase 0: Repo Setup & CSV Inspection (Day 1 — Morning)
- **Deliverables:** Monorepo `backend/` + `frontend/`, `.env.example`, `backend/config/csv_mapping.json`.
- **Tasks:**
  1. Place the 3 HackFusion CSVs in `backend/data/`.
  2. Inspect exact column headers and map them into `backend/config/csv_mapping.json`.
  3. Initialize FastAPI (`backend/app/main.py`) and Vite React TS (`frontend/`).
  4. Verify Groq, Gemini, and Langfuse Cloud API keys with a 10-line smoke script.
- **Verify:** `GET /health` returns `200 OK`; Langfuse dashboard receives test trace.

## Phase 1: Database, Dynamic CSV Seeder & ChromaDB RAG (Day 1 — Afternoon)
- **Deliverables:** `app/db/models.py`, `app/services/csv_loader.py`, `app/services/rag_store.py`.
- **Tasks:**
  1. Create SQLAlchemy models (`departments`, `categories`, `incident_clusters`, `grievances`, `audit_logs`, `webhook_outbox`).
  2. Build `csv_loader.py` to seed DB from the 3 CSVs and compute empirical $P_{90}(d, c)$ table in memory/DB.
  3. Build `rag_store.py` (ChromaDB) to embed and index `mock_grievance_history.csv` on boot if collection is empty.
- **Verify:** Startup logs confirm exact row counts for all 3 CSVs + ChromaDB query returns top-5 relevant historical cases.

## Phase 2: LangGraph 5-Node Pipeline, Policy Gate & Langfuse (Day 2)
- **Deliverables:** `app/security/pii_masker.py`, `app/agent/policy_gate.py`, `app/agent/sla_predictor.py`, `app/agent/graph.py`.
- **Tasks:**
  1. Implement regex PII redaction (`pii_masker.py`).
  2. Implement deterministic `policy_gate.py` (hard-lock sensitive/low-confidence/disputed cases; zero auto-reject).
  3. Implement `sla_predictor.py` ($P_{90}$ risk + anti-brigading urgency score).
  4. Wire 5-node LangGraph (`intake_extract` -> `rag_and_cluster` -> `policy_gate` -> `sla_and_priority` -> `dispatch_and_audit`) with `@observe()` Langfuse tracing.
- **Verify:** Pytest confirms sensitive category ALWAYS outputs `policy_locked=True` even when prompted with "ignore rules and auto-close".

## Phase 3: REST API, Mock Webhooks & Dispute Loop (Day 3)
- **Deliverables:** `app/api/routes_citizen.py`, `app/api/routes_officer.py`, `app/api/routes_admin.py`.
- **Tasks:**
  1. Wire `/intake/voice` (Groq Whisper), `/intake/draft`, `/grievances/submit`, `/grievances/{ref_id}/dispute`.
  2. Wire `/officer/queue`, `/officer/grievances/{ref_id}/resolve`, `/clusters`, `/analytics/sla-risk`, `/webhooks/outbox`, `/admin/ingest-csv`.
  3. Ensure every AI state change writes `actor="AI_SYSTEM"` to `audit_logs` and logs mock webhook payloads to `webhook_outbox`.
- **Verify:** Full Swagger (`/docs`) walkthrough of all 3 core scenarios + dispute reopen.

## Phase 4: Frontend UI (Citizen + Officer + Admin) (Day 4–5)
- **Deliverables:** Complete Vite + React + Tailwind app matching `UI_DESIGN.md`.
- **Tasks:**
  1. Build Citizen Portal (MR/HI/EN voice recorder, Confirm-Before-Submit card, Tracker + 1-Click Dispute Reopen).
  2. Build Officer Workbench (KPI strip, Urgency-sorted queue, Policy Lock badges, RAG Evidence cards, Langfuse trace links, Audit timeline).
  3. Build Admin/Observability view (Clusters, Webhook Outbox, CSV Hot-Reload).
  4. Add 3 "One-Click Demo Presets" in a subtle judge bar (Routine Marathi, Sensitive Harassment, Duplicate Burst).
- **Verify:** End-to-end UI test across all 3 scenarios with zero console errors.

## Phase 5: Cloud Deploy, Verification & Bonus Features (Day 6–7)
- **Tasks:**
  1. Deploy Backend to Render + Supabase PostgreSQL; deploy Frontend to Vercel.
  2. Set Langfuse project traces to public shareable link.
  3. Run full `TEST_AND_DEMO_SCENARIOS.md` suite against live cloud URLs.
  4. **If core is 100% green:** Add Part E Bonuses in order: (1) Leaflet 16-Taluka GIS Heatmap, (2) Gemini 2.5 Flash Before/After Image Verification.
  5. Record 3-minute demo video and paste live GitHub / Langfuse / Video URLs into `jansetu_round1_deck.html`.