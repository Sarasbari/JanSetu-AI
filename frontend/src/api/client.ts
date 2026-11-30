import type {
  CategoryItem,
  ClusterItem,
  DraftResponse,
  Grievance,
  SlaAnalytics,
  WebhookOutboxItem,
} from "../types";

const BASE_URL = (import.meta.env.VITE_API_BASE_URL || "http://localhost:8000").replace(/\/$/, "");
const API = `${BASE_URL}/api/v1`;

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API}${path}`, init);
  if (!res.ok) {
    const body = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(body.detail || `HTTP ${res.status}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  getCategories: () => request<CategoryItem[]>("/categories"),

  transcribeVoice: (blob: Blob, filename = "recording.webm") => {
    const form = new FormData();
    form.append("file", blob, filename);
    return request<{ transcript: string; detected_language: string }>("/intake/voice", {
      method: "POST",
      body: form,
    });
  },

  createDraft: (payload: {
    text: string;
    language: string;
    taluka?: string;
    reporter_contact?: string;
    citizen_name?: string;
  }) =>
    request<DraftResponse>("/intake/draft", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  submitGrievance: (payload: {
    raw_text: string;
    normalized_en_text: string;
    extracted_summary: string;
    language: string;
    taluka: string;
    category_id: string;
    llm_confidence: number;
    citizen_name?: string;
    reporter_contact?: string;
  }) =>
    request<Grievance>("/grievances/submit", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  getGrievance: (refId: string) => request<Grievance>(`/grievances/${encodeURIComponent(refId)}`),

  disputeGrievance: (refId: string, reason: string) =>
    request<Grievance>(`/grievances/${encodeURIComponent(refId)}/dispute`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ reason }),
    }),

  getOfficerQueue: (params?: { sort?: "urgency" | "sla_risk"; status?: string; risk_level?: string }) => {
    const qs = new URLSearchParams();
    if (params?.sort) qs.set("sort", params.sort);
    if (params?.status) qs.set("status", params.status);
    if (params?.risk_level) qs.set("risk_level", params.risk_level);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request<Grievance[]>(`/officer/queue${suffix}`);
  },

  resolveGrievance: (refId: string, officer_name: string, resolution_text: string) =>
    request<Grievance>(`/officer/grievances/${encodeURIComponent(refId)}/resolve`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ officer_name, resolution_text }),
    }),

  getClusters: () => request<ClusterItem[]>("/clusters"),
  getSlaAnalytics: () => request<SlaAnalytics>("/analytics/sla-risk"),
  getWebhookOutbox: () => request<WebhookOutboxItem[]>("/webhooks/outbox"),

  ingestCsv: (datasetType: string, file: File) => {
    const form = new FormData();
    form.append("dataset_type", datasetType);
    form.append("file", file);
    return request<{ status: string; dataset_type: string; counts: Record<string, number> }>(
      "/admin/ingest-csv",
      { method: "POST", body: form }
    );
  },

  verifyImages: (refId: string, beforeFile: File, afterFile: File) => {
    const form = new FormData();
    form.append("before_image", beforeFile);
    form.append("after_image", afterFile);
    return request<{ ref_id: string; vision_verified: boolean; assessment: string }>(
      `/officer/grievances/${encodeURIComponent(refId)}/verify-image`,
      { method: "POST", body: form }
    );
  },
};
