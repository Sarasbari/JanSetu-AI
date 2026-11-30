export type GrievanceStatus =
  | "DRAFT"
  | "OPEN"
  | "AUTO_RESOLVED"
  | "HUMAN_REVIEW"
  | "IN_PROGRESS"
  | "RESOLVED"
  | "REOPENED_DISPUTED";

export type RiskLevel = "LOW" | "MEDIUM" | "HIGH";

export interface AuditLog {
  id: number;
  ref_id: string;
  actor: "AI_SYSTEM" | "CITIZEN" | "OFFICER";
  action: string;
  trace_id: string;
  reasoning: string;
  before_state: Record<string, unknown>;
  after_state: Record<string, unknown>;
  created_at: string;
}

export interface RagEvidence {
  history_id: string;
  category_name: string;
  department_id: string;
  taluka: string;
  description: string;
  resolution_text: string;
  status: string;
  similarity_score: number;
}

export interface Grievance {
  ref_id: string;
  citizen_name_masked: string;
  language: string;
  raw_text: string;
  normalized_en_text: string;
  extracted_summary: string;
  llm_confidence: number;
  category_id: string;
  category_name: string;
  department_id: string;
  department_name: string;
  taluka: string;
  cluster_id: string | null;
  cluster_ticket_count: number;
  status: GrievanceStatus;
  policy_locked: boolean;
  policy_lock_reason: string;
  sla_deadline: string;
  sla_risk_score: number;
  sla_risk_level: RiskLevel;
  urgency_score: number;
  rag_evidence: RagEvidence[];
  resolution_text: string;
  langfuse_trace_id: string;
  langfuse_trace_url: string;
  langfuse_trace_status?: "LIVE" | "UNAVAILABLE" | "ERROR" | string;
  dispute_count: number;
  created_at: string;
  updated_at: string;
  audit_logs: AuditLog[];
}

export interface DraftResponse {
  masked_text: string;
  redacted_pii_types: string[];
  normalized_en_text: string;
  suggested_category_id: string;
  suggested_category: string;
  suggested_department_id: string;
  suggested_department: string;
  taluka: string;
  extracted_summary: string;
  confidence: number;
  detected_language: string;
  llm_provider?: string;
  llm_model?: string;
}

export interface CategoryItem {
  id: string;
  name: string;
  parent_category: string;
  department_id: string;
  sla_hours: number;
  is_sensitive: boolean;
}

export interface ClusterItem {
  id: string;
  parent_cluster_id: string;
  department_id: string;
  category_id: string;
  taluka: string;
  summary: string;
  ticket_count: number;
  unique_reporters: number;
  urgency_score: number;
  status: string;
  ref_ids: string[];
  created_at: string;
  updated_at: string;
}

export interface WebhookOutboxItem {
  id: number;
  ref_id: string;
  event_type: string;
  target_url: string;
  payload_json: Record<string, unknown>;
  status: string;
  created_at: string;
}

export interface SlaAnalytics {
  total_grievances: number;
  high_risk_open: number;
  policy_locked_count: number;
  taluka_counts: Record<string, number>;
  department_avg_p90_hours: Record<string, number>;
}
