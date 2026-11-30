# AGENTS.md — Codex & Antigravity Engineering Rules

## 1. Repository Layout
```text
jansetu-ai/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI app, CORS, startup CSV + ChromaDB lifespan
│   │   ├── config.py            # Pydantic Settings (.env loader)
│   │   ├── db/                  # SQLAlchemy models, session, CRUD
│   │   ├── security/            # pii_masker.py, webhook_signer.py
│   │   ├── services/            # csv_loader.py, rag_store.py, voice_stt.py
│   │   ├── agent/               # graph.py, policy_gate.py, sla_predictor.py, tools.py
│   │   └── api/                 # routes_citizen.py, routes_officer.py, routes_admin.py
│   ├── config/csv_mapping.json  # Header aliases for the 3 HackFusion CSVs
│   ├── data/                    # 3 local CSV datasets
│   ├── tests/                   # pytest unit + integration suite
│   └── requirements.txt
└── frontend/
    ├── src/
    │   ├── api/client.ts        # Typed Axios/Fetch wrapper
    │   ├── components/          # Reusable Civic UI components
    │   ├── pages/               # CitizenPortal.tsx, OfficerWorkbench.tsx, AdminView.tsx
    │   └── types/index.ts       # Mirrors backend Pydantic contracts
    └── package.json
```

## 2. Hard Invariants (NEVER VIOLATE)
1. **Policy Gate Is Code, Not Prompt:** Never rely on LLM system prompts alone to block sensitive auto-resolution. `app/agent/policy_gate.py` MUST enforce deterministic Python boolean checks after LLM classification.
2. **Never Auto-Reject:** Do not create an `AUTO_REJECTED` status or rejection tool.
3. **Never Drop Duplicate IDs:** Every submitted grievance MUST receive and keep its own `ref_id`. Link duplicates via `cluster_id` only.
4. **Always Log `AI_SYSTEM`:** Every automated mutation MUST insert a row into `audit_logs` with `actor="AI_SYSTEM"`, `trace_id`, `reasoning`, `before_state_json`, `after_state_json`.
5. **Never Leak Raw PII:** Always call `mask_pii(text)` BEFORE any Groq, Gemini, or Langfuse SDK call.
6. **Never Hardcode CSV Column Names:** Read column mappings through `config/csv_mapping.json` so unseen judging CSVs work without refactoring.

## 3. Code & Style Standards
- **Python:** Python 3.11+, strict type hints, Pydantic v2 (`model_validate`, `model_dump`), async FastAPI endpoints, structured `logging` (no stray `print()`).
- **TypeScript/React:** Strict TS (`noImplicitAny`), functional components, Tailwind CSS utility classes matching `UI_DESIGN.md` tokens (`#FFFFFF`, `#1B365D`, `#0F766E`, `#D97706`). No dark-mode defaults.
- **Error Handling:** External API failures (Groq rate limit, Whisper timeout) MUST gracefully fallback (e.g., Groq -> Gemini 2.5 Flash; LLM failure -> route safely to `HUMAN_REVIEW` with audit note, never 500 crash).

## 4. Verification Commands
- Backend tests: `cd backend && pytest -v`
- Backend dev: `cd backend && uvicorn app.main:app --reload --port 8000`
- Frontend typecheck & build: `cd frontend && npm run build`