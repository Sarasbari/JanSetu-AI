# Security & Responsible AI Constraints — JanSetu AI

## 1. Non-Negotiable Policy-as-Code Invariants
1. **Hard-Lock Sensitive Cases:** If `category.is_sensitive == True` OR `category.auto_resolve_allowed == False` OR `grievance.dispute_count > 0` OR `llm_confidence < 0.85`, Python code MUST force `status = "HUMAN_REVIEW"` and `policy_locked = True`. The LLM is NEVER given authority to override this gate.
2. **Zero Auto-Reject:** The system has NO tool or status to automatically reject or dismiss a citizen grievance. Unclear submissions route to `HUMAN_REVIEW` with a clarification request.
3. **Zero Silent Drops:** Duplicate detection MUST create a real `grievances` row with a unique `ref_id` and link it via `cluster_id`. Dropping or overwriting duplicate complaints is prohibited.
4. **Dispute Permanence:** Once a citizen disputes a ticket (`dispute_count >= 1`), `policy_locked` stays `True` permanently for that `ref_id`.

## 2. PII Redaction Before External Egress
Before sending any citizen text to Groq, Gemini, or Langfuse, run `security/pii_masker.py`:
- **Aadhaar:** `\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b` -> `[REDACTED_AADHAAR]`
- **Phone (IN):** `\b(?:\+91[\s-]?)?[6-9]\d{9}\b` -> `[REDACTED_PHONE]`
- **Email:** Standard RFC regex -> `[REDACTED_EMAIL]`
- **PAN:** `\b[A-Z]{5}\d{4}[A-Z]\b` -> `[REDACTED_PAN]`
- Store only salted SHA-256 hash of reporter contact in `citizen_contact_hash` (used solely for unique-reporter anti-brigading counts).

## 3. Prompt Injection & Tool Safety
- **Delimiter Isolation:** Wrap untrusted citizen input inside `<citizen_grievance>...</citizen_grievance>` XML tags in all prompts with explicit instruction to treat inner content strictly as data.
- **Structured Outputs Only:** Enforce Pydantic JSON schema parsing on every LLM response. Reject and fallback to `HUMAN_REVIEW` if schema validation fails after 1 retry.
- **Strict Tool Allowlist:** Agent can ONLY call registered, typed Python tools (`assign_department`, `link_cluster`, `set_auto_resolve`, `escalate_sla`, `dispatch_mock_webhook`). No arbitrary SQL, shell, or HTTP execution.

## 4. API & Infrastructure Security
- **CORS:** Restrict `allow_origins` on Render backend to Vercel production URL + `http://localhost:5173`.
- **Secrets:** Zero hardcoded API keys. All keys (`GROQ_API_KEY`, `GEMINI_API_KEY`, `LANGFUSE_SECRET_KEY`, `DATABASE_URL`) loaded via `.env` / Render Secrets. `.env` strictly in `.gitignore`.
- **Rate Limiting:** `slowapi` limit of `30 req/min` per IP on `/intake/*` and `/grievances/submit` to protect free-tier LLM quotas.
- **Audit Immutability:** No `UPDATE` or `DELETE` endpoints exist for `audit_logs`.
- **Webhook Integrity:** Include `X-JanSetu-Signature` (HMAC-SHA256) and `X-Idempotency-Key` on every mock webhook payload.