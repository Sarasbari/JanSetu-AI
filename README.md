# JanSetu AI — HackFusion 4

Autonomous, policy-gated, multilingual (Marathi, Hindi, English) civic grievance redressal ecosystem.

## Core Architecture
- **Deterministic Policy-as-Code Gate:** Enforces `backend/data/grievance_category_master.csv` in Python (`app/agent/policy_gate.py`). Sensitive, identity-hiding, disputed, or low-confidence (`< 0.85`) cases are hard-locked to `HUMAN_REVIEW`. Zero auto-rejection.
- **Zero-Drop Incident Graph:** Semantic + spatial (taluka) + temporal (72h) duplicate clustering links tickets to `cluster_id` while preserving every citizen's unique `ref_id`.
- **Empirical $P_{90}$ SLA & Anti-Brigading Priority:** Precomputes $P_{90}(d,c)$ from `mock_grievance_history.csv` and applies logarithmic damping $\ln(1 + N_{\text{unique}})$ to prevent coordinated spam bursts from starving severe isolated complaints.
- **5-Node LangGraph + Langfuse + Immutable `AI_SYSTEM` Audit:** Every automated state change logs `AI_SYSTEM` to `audit_logs`, dispatches HMAC-SHA256 signed payloads to `webhook_outbox`, and emits Langfuse traces.

## Local Quickstart

1. **Add API Keys** to `.env` at the repo root (`GROQ_API_KEY`, `GEMINI_API_KEY`, `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`).
2. **Backend:**
   ```powershell
   cd backend
   .\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
   ```
3. **Frontend:**
   ```powershell
   cd frontend
   npm run dev
   ```
4. **Tests:**
   ```powershell
   cd backend
   .\.venv\Scripts\python.exe -m pytest -v
   ```

## Cloud Deployment
- **Backend (Render):** Uses [render.yaml](render.yaml) (`uvicorn app.main:app --host 0.0.0.0 --port $PORT`).
- **Frontend (Vercel):** Set root directory to `frontend`, `VITE_API_BASE_URL` to your Render URL.
