# TRD — JanSetu AI Technical Architecture

## 1. Tech Stack Lock
| Layer | Technology | Purpose |
|---|---|---|
| **Frontend** | Vite + React 18 + TypeScript + Tailwind CSS | Citizen Portal, Officer Workbench, Audit/Outbox Inspector |
| **Backend API** | FastAPI (Python 3.11+) + Pydantic v2 | REST API, Mock Civic Backend, Dynamic CSV Seeder |
| **Agent Orchestration** | LangGraph | Deterministic 5-node stateful agent pipeline |
| **Primary LLM** | Groq (`llama-3.3-70b-versatile`) | Fast JSON extraction, triage reasoning, draft responses |
| **STT (Voice)** | Groq (`whisper-large-v3-turbo`) | Marathi, Hindi, English speech-to-text |
| **Multimodal / Fallback** | Google Gemini 2.5 Flash | Vernacular translation polish + Bonus image verification |
| **Vector Store** | ChromaDB (persistent local / auto-rebuild on boot) | Top-$k$ RAG over `mock_grievance_history.csv` + duplicate search |
| **Relational DB** | SQLite (dev) / PostgreSQL via Supabase (prod) | Transactional tables + immutable `audit_logs` |
| **Observability** | Langfuse SDK (Cloud Free Tier) | Public CoT traces, tool spans, policy gate logs |
| **Hosting** | Vercel (Frontend) + Render (Backend) | Cloud deployment with HTTPS |

## 2. System Architecture Flow
```text
[Citizen UI / Voice Audio]
        │
        ▼
(1) INTAKE NODE (Groq Whisper STT -> PII Mask -> Gemini/Groq Draft JSON)
        │  <-- Citizen Confirms Draft (Human-in-the-Loop Intake)
        ▼
(2) MEMORY & CLUSTER NODE (ChromaDB Top-5 RAG + Geo-Time 72h Duplicate Check)
        │  --> Zero-Drop Incident Graph (Link ref_id -> parent_cluster_id)
        ▼
(3) POLICY-AS-CODE GATE (Deterministic Python Engine over category_master.csv)
        │  --> IF sensitive OR dispute_history OR confidence < 0.85: HARD-LOCK HUMAN
        ▼
(4) EMPIRICAL SLA & PRIORITY NODE (P90 Latency Model + Anti-Brigading Score)
        │  --> IF risk >= 0.75: Trigger Pre-Breach Escalation
        ▼
(5) ACTION DISPATCH NODE (SQLite/PG Commit + AI_SYSTEM Audit + Mock Webhook)
        │
        ├───────────────────────────────────────────────────────────┐
        ▼                                                           ▼
[Langfuse Cloud Public Trace]                             [Officer Workbench & Citizen UI]
```

## 3. Core Algorithms & Formulas

### 3.1 Zero-Drop Duplicate Clustering
Ticket $t_{\text{new}}$ links to active cluster $C$ if ALL hold:
1. Same `department_id` and `taluka` (or geospatial distance $\le 2\text{ km}$ if coordinates exist).
2. Created within $\Delta t \le 72\text{ hours}$ of cluster's latest ticket.
3. Embedding cosine similarity $\text{sim}(e_{\text{new}}, e_C) \ge 0.82$.

Result: `t_new.ref_id` stays active and trackable; `t_new.cluster_id = C.id`; `C.ticket_count += 1`.

### 3.2 Anti-Brigading Urgency Score
Prevents raw duplicate spam from drowning isolated severe cases:
$$U = w_s \cdot S_{\text{base}} + w_c \cdot \ln(1 + N_{\text{unique}}) + w_r \cdot R_{\text{SLA}}$$
- $S_{\text{base}} \in [1, 5]$: Policy severity weight from category master.
- $N_{\text{unique}}$: Count of distinct reporters in cluster (logarithmic damping).
- $R_{\text{SLA}} \in [0, 1]$: Predicted SLA breach risk.
- Default weights: $w_s = 0.50$, $w_c = 0.20$, $w_r = 0.30$.

### 3.3 Empirical P90 SLA Breach Predictor
From `mock_grievance_history.csv`, precompute $P_{90}(d, c)$ (90th percentile resolution hours for department $d$, category $c$).
For an open ticket with SLA deadline $T_{\text{SLA}}$, elapsed time $T_{\text{elapsed}}$, and department backlog multiplier $M_q = 1 + 0.05 \cdot \max(0, Q_d - Q_{\text{avg}})$:
$$T_{\text{est}} = P_{90}(d, c) \cdot M_q$$
$$R_{\text{SLA}} = \text{clip}\left(\frac{T_{\text{elapsed}} + T_{\text{est}}}{T_{\text{SLA}}},\ 0,\ 1\right)$$
- $R_{\text{SLA}} \ge 0.75 \implies$ `HIGH_RISK` (proactive escalation + officer alert).
- $0.50 \le R_{\text{SLA}} < 0.75 \implies$ `MEDIUM_RISK`.
- $R_{\text{SLA}} < 0.50 \implies$ `LOW_RISK`.

## 4. Dynamic CSV Ingestion (Unseen Judging Data)
- Backend loads `grievance_category_master.csv`, `mock_grievance_history.csv`, `department_directory.csv` at startup.
- **Schema Normalization:** Uses `config/csv_mapping.json` with fuzzy alias matching (e.g., `category_name` / `category` / `grievance_type`) so swapped judging CSVs ingest cleanly.
- **Render Free-Tier Cold Start Guard:** If ChromaDB directory is empty on container boot, startup lifespan hook automatically embeds and indexes `mock_grievance_history.csv` in $< 10\text{s}$ using lightweight local `all-MiniLM-L6-v2` (or Gemini text-embedding fallback) so vector search never fails after container sleep.

## 5. Deployment Topology
- **Frontend (Vercel):** Static Vite build. Env: `VITE_API_BASE_URL=https://<render-app>.onrender.com`.
- **Backend (Render Web Service):** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`.
- **Database:** Supabase PostgreSQL (`DATABASE_URL`) for persistence across Render restarts; SQLite fallback for local dev.
- **Observability:** Langfuse Cloud (`LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_HOST`).