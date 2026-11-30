# UI & UX Design Spec — JanSetu AI

## 1. Visual Design System (Synced with Round 1 Deck)
- **Theme:** Pure light-mode civic authority. Clean white canvas, crisp borders, zero neon/dark-mode clutter.
- **Color Tokens:**
  - Canvas Background: `#FFFFFF`
  - Surface / Cards: `#F8FAFC` (border `#E2E8F0`)
  - Primary (Civic Navy): `#1B365D` (Headers, primary CTAs, navigation)
  - Accent (Civic Teal): `#0F766E` (Verified AI steps, auto-resolved badges, active mic)
  - Alert / Policy Lock (Saffron Amber): `#D97706` (bg `#FFFBEB`, border `#F59E0B`)
  - High SLA Risk / Dispute (Crimson): `#DC2626` (bg `#FEF2F2`)
- **Typography:**
  - Headings: `Space Grotesk` (600/700)
  - Body: `Inter` (400/500/600)
  - IDs / Traces / JSON: `JetBrains Mono` (500/600)

## 2. Navigation Architecture
Single clean top navbar with 3 mode tabs (plus quick Demo Preset switcher for judging):
1. **Citizen Portal** (`/`)
2. **Officer Workbench** (`/officer`)
3. **System & Observability** (`/admin` — Clusters, SLA Analytics, Mock Webhook Outbox, CSV Hot-Swap)

## 3. Screen Specifications

### Screen A: Citizen Portal (`/`)
- **Left Column (Submit Grievance):**
  - Language toggle (`मराठी` | `हिन्दी` | `English`).
  - Large Push-to-Talk Voice Recorder button (Web MediaRecorder -> `/intake/voice`) + text area.
  - **Step 2 Confirm-Before-Submit Card:** Displays AI-extracted Category, Department, Taluka, Summary, and Masked PII badge. Citizen can edit fields before clicking **Confirm & Submit**.
- **Right Column (Track & Dispute):**
  - Search by `ref_id` (plus list of recently submitted tickets in session).
  - **Live Status Card:** Shows Status Badge, Linked Cluster Badge (if duplicate), SLA Countdown, Resolution Text, and **View AI Trace (Langfuse)** link.
  - **1-Click Dispute Reopen Button:** Visible on `AUTO_RESOLVED` / `RESOLVED` tickets. Opens brief reason modal -> flips ticket to `REOPENED_DISPUTED` with Amber Hard-Lock badge.

### Screen B: Officer Workbench (`/officer`)
- **Top KPI Strip:** Open Queue | Policy-Locked Sensitive | Pre-Breach SLA Alerts ($R \ge 0.75$) | Active Clusters.
- **Left Pane (Prioritized Queue):** Sortable by Anti-Brigading Urgency Score or SLA Risk. Each row shows `ref_id`, Category, Taluka, Risk Pill, and Amber `POLICY LOCKED` shield if sensitive.
- **Right Pane (Case Detail Drawer):**
  - Citizen text (original + English translation).
  - **Policy Gate Verdict Box:** Shows exact CSV rule triggered (`is_sensitive`, `sla_hours`).
  - **Top-k RAG Evidence Panel:** Cards showing similar historical cases, similarity %, and past resolution templates (1-click "Use Template").
  - **Action Bar:** Resolution text box + **Approve & Resolve** button + direct **Open Langfuse Trace** button.
  - **Immutable `AI_SYSTEM` Audit Timeline:** Chronological log of every AI and human mutation.

### Screen C: System & Observability (`/admin`)
- **Incident Clusters Tab:** Visual list of grouped tickets showing `parent_cluster_id`, linked child `ref_id` chips (proving zero drops), and logarithmic urgency math breakdown.
- **Mock Webhook Outbox Tab:** Live table of dispatched webhooks with expandable JSON payload viewer.
- **CSV Hot-Reload Tab:** Upload boxes for the 3 CSVs to demonstrate unseen judging data support.
- *(Phase 2 Bonus Slot)*: **16-Taluka GIS Map Tab** (React-Leaflet) + **Vision Verification Panel**.