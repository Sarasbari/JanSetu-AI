# PRD — JanSetu AI (HackFusion 4)

## 1. Product Overview
- **Name:** JanSetu AI
- **Team:** Team Crazzy (VCET)
- **Goal:** Autonomous, policy-gated multi-agent grievance redressal ecosystem for civic/district portals (Marathi, Hindi, English).
- **Core Rule:** Satisfy all 6 HackFusion 4 capabilities + `AI_SYSTEM` audit trail + public Langfuse trace + Citizen/Officer UI + Citizen Dispute Reopen Loop before Part E bonuses.

## 2. Core Differentiators (Anti-Generic Architecture)
1. **Deterministic Policy-as-Code Gate:** Hard Python enforcement of `grievance_category_master.csv` rules. Sensitive categories hard-lock `auto_resolve=False` regardless of LLM output.
2. **Zero-Drop Incident Graph:** Duplicate complaints link to a `parent_cluster_id` while preserving every citizen's individual `ref_id` and status notifications.
3. **Empirical P90 SLA Risk Model:** Computes historical $P_{90}$ resolution time per `(department, category, taluka)` from `mock_grievance_history.csv` and fires proactive alerts before breach.
4. **Anti-Brigading Priority Score:** Logarithmic cluster weighting prevents coordinated spam bursts from starving isolated high-severity complaints.

## 3. User Roles
- **Citizen:** Submits voice/text grievance (MR/HI/EN), reviews structured draft before submit, tracks `ref_id`, views resolution evidence, triggers 1-click Dispute Reopen.
- **Department Officer:** Views prioritized queue, sees Policy Hard-Lock badges, inspects Top-k RAG historical matches, reviews SLA breach warnings, approves/resolves/reassigns cases, clicks direct Langfuse trace links.
- **System / Judge (Admin View):** Uploads unseen CSVs to test schema-agnostic ingestion, inspects `AI_SYSTEM` audit ledger and Mock Webhook Outbox.

## 4. Functional Requirements (Core v1)
- **FR-1 Multilingual Voice & Text Intake:** Accept Marathi, Hindi, English audio/text. Transcribe via Groq `whisper-large-v3-turbo`, normalize into structured JSON draft (category, department, taluka, severity, summary). Require explicit citizen confirmation before final DB commit.
- **FR-2 Policy Master Enforcement:** Load `grievance_category_master.csv` dynamically. Route categories, enforce SLA hours, and hard-lock sensitive/safety/harassment/corruption cases to Human Officer review. Zero auto-rejection allowed.
- **FR-3 Historical RAG Memory:** Index `mock_grievance_history.csv` in ChromaDB. Retrieve top-$k$ ($k=5$) similar resolved cases with similarity scores and resolution templates as grounded evidence.
- **FR-4 Geo-Time Duplicate Clustering:** Detect semantic + spatial (taluka/ward) + temporal (72h window) duplicates. Link child tickets to a single `incident_cluster` without dropping or deleting citizen `ref_id`s.
- **FR-5 Proactive SLA Breach Prediction:** Compute breach probability from historical $P_{90}$ latency, current queue depth, and remaining SLA window. Auto-escalate tickets exceeding risk threshold ($R \ge 0.75$) before deadline.
- **FR-6 Autonomous Tool Actions & Audit Ledger:** Agent executes structured tool calls (DB status write, department routing, cluster linking, mock webhook dispatch). Every mutation writes an immutable `audit_logs` record with `actor="AI_SYSTEM"`, `trace_id`, `reasoning`, and `before/after` state.
- **FR-7 Citizen Dispute Reopen Loop:** Any auto-resolved or officer-closed ticket exposes a Citizen Dispute action. Dispute immediately sets status `REOPENED_DISPUTED`, bypasses auto-resolution permanently for that ticket, escalates to senior officer, and logs `AI_SYSTEM` + `CITIZEN` audit events.
- **FR-8 Full Observability:** Every agent execution emits full Chain-of-Thought, tool calls, latency, token usage, and policy gate verdicts to a public **Langfuse** project. UI renders direct `trace_url` per ticket.

## 5. Phase 2 Bonus Scope (Post-Core Only)
- **B-1 GIS 16-Taluka Hotspot Map:** Interactive Leaflet heatmap showing cluster density and SLA risk by taluka.
- **B-2 Mock Webhook / WhatsApp / Email Outbox UI:** Live inspector showing dispatched JSON payloads and delivery status.
- **B-3 Before/After Image Verification:** Gemini 2.5 Flash Vision compares citizen upload vs officer resolution photo.

## 6. Non-Functional Requirements
- **Cost:** ₹0 (free tiers: Groq, Gemini 2.5 Flash, Langfuse Cloud, Render, Vercel, Supabase/SQLite).
- **Latency:** Intake draft $< 4\text{s}$; full agent triage pipeline $< 8\text{s}$.
- **Adaptability:** Must ingest unseen judging CSVs without code changes via dynamic header mapping.