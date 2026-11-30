import { useEffect, useState } from "react";
import { Camera, CheckCircle2, ExternalLink, FileText, RefreshCw, ShieldAlert } from "lucide-react";
import { api } from "../api/client";
import type { Grievance, SlaAnalytics } from "../types";
import { PolicyLockBadge, RiskBadge, StatusBadge } from "../components/StatusBadge";

export function OfficerWorkbench() {
  const [queue, setQueue] = useState<Grievance[]>([]);
  const [analytics, setAnalytics] = useState<SlaAnalytics | null>(null);
  const [clusterCount, setClusterCount] = useState(0);
  const [sortBy, setSortBy] = useState<"urgency" | "sla_risk">("urgency");
  const [selected, setSelected] = useState<Grievance | null>(null);

  const [officerName, setOfficerName] = useState("Duty Officer (Demo)");
  const [resolutionText, setResolutionText] = useState("");
  const [beforeImg, setBeforeImg] = useState<File | null>(null);
  const [afterImg, setAfterImg] = useState<File | null>(null);
  const [visionResult, setVisionResult] = useState("");
  const [loading, setLoading] = useState(false);

  async function refresh() {
    setLoading(true);
    try {
      const [q, a, c] = await Promise.all([
        api.getOfficerQueue({ sort: sortBy }),
        api.getSlaAnalytics(),
        api.getClusters(),
      ]);
      setQueue(q);
      setAnalytics(a);
      setClusterCount(c.length);
      if (q.length > 0 && !selected) {
        setSelected(q[0]);
      } else if (selected) {
        const updated = q.find((item) => item.ref_id === selected.ref_id);
        if (updated) setSelected(updated);
      }
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    refresh();
  }, [sortBy]);

  async function handleResolve() {
    if (!selected || resolutionText.trim().length < 5) return;
    setLoading(true);
    try {
      const updated = await api.resolveGrievance(selected.ref_id, officerName, resolutionText.trim());
      setSelected(updated);
      setResolutionText("");
      await refresh();
    } finally {
      setLoading(false);
    }
  }

  async function handleVisionVerify() {
    if (!selected || !beforeImg || !afterImg) return;
    setLoading(true);
    setVisionResult("");
    try {
      const res = await api.verifyImages(selected.ref_id, beforeImg, afterImg);
      setVisionResult(res.assessment);
      await refresh();
    } finally {
      setLoading(false);
    }
  }

  const openCount = queue.filter((g) => !["RESOLVED", "AUTO_RESOLVED"].includes(g.status)).length;

  return (
    <div className="mx-auto max-w-7xl space-y-5 px-4 py-6 sm:px-6">
      {/* Top KPI Strip */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-4">
          <div className="text-xs font-medium text-slate-500">Open Queue</div>
          <div className="mt-1 font-heading text-2xl font-bold text-[#1B365D]">{openCount}</div>
        </div>
        <div className="rounded-xl border border-[#F59E0B] bg-[#FFFBEB] p-4">
          <div className="text-xs font-medium text-[#D97706]">Policy-Locked Sensitive</div>
          <div className="mt-1 font-heading text-2xl font-bold text-[#D97706]">
            {analytics?.policy_locked_count ?? 0}
          </div>
        </div>
        <div className="rounded-xl border border-red-200 bg-[#FEF2F2] p-4">
          <div className="text-xs font-medium text-[#DC2626]">Pre-Breach SLA Alerts (R ≥ 0.75)</div>
          <div className="mt-1 font-heading text-2xl font-bold text-[#DC2626]">
            {analytics?.high_risk_open ?? 0}
          </div>
        </div>
        <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-4">
          <div className="text-xs font-medium text-slate-500">Active Incident Clusters</div>
          <div className="mt-1 font-heading text-2xl font-bold text-[#0F766E]">{clusterCount}</div>
        </div>
      </div>

      {/* Main Two-Pane Workbench */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Left Pane: Prioritized Queue */}
        <div className="space-y-3 lg:col-span-5">
          <div className="flex items-center justify-between">
            <h2 className="font-heading text-base font-bold text-[#1B365D]">Prioritized Queue</h2>
            <div className="flex items-center gap-2">
              <select
                value={sortBy}
                onChange={(e) => setSortBy(e.target.value as "urgency" | "sla_risk")}
                className="rounded-lg border border-[#E2E8F0] bg-white px-2.5 py-1 text-xs font-medium"
              >
                <option value="urgency">Sort: Anti-Brigading Urgency</option>
                <option value="sla_risk">Sort: SLA Breach Risk</option>
              </select>
              <button
                type="button"
                onClick={refresh}
                className="rounded-lg border border-[#E2E8F0] bg-white p-1.5 text-slate-600 hover:bg-slate-50"
              >
                <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
              </button>
            </div>
          </div>

          <div className="space-y-2 max-h-[680px] overflow-y-auto pr-1">
            {queue.length === 0 && (
              <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-6 text-center text-sm text-slate-500">
                No grievances submitted yet. Use Citizen Portal or Demo Presets above.
              </div>
            )}
            {queue.map((item) => (
              <button
                key={item.ref_id}
                type="button"
                onClick={() => setSelected(item)}
                className={`w-full rounded-xl border p-3.5 text-left transition-colors ${
                  selected?.ref_id === item.ref_id
                    ? "border-[#1B365D] bg-[#F8FAFC]"
                    : "border-[#E2E8F0] bg-white hover:bg-slate-50"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-xs font-bold text-[#1B365D]">{item.ref_id}</span>
                  <div className="flex items-center gap-1">
                    <PolicyLockBadge locked={item.policy_locked} />
                    <RiskBadge level={item.sla_risk_level} />
                  </div>
                </div>
                <div className="mt-1.5 text-sm font-medium text-slate-900 line-clamp-1">
                  {item.extracted_summary || item.normalized_en_text}
                </div>
                <div className="mt-1.5 flex items-center justify-between text-xs text-slate-500">
                  <span>
                    {item.category_name} · {item.taluka}
                  </span>
                  <span className="font-mono">U={item.urgency_score.toFixed(2)}</span>
                </div>
              </button>
            ))}
          </div>
        </div>

        {/* Right Pane: Case Detail Drawer */}
        <div className="lg:col-span-7">
          {selected ? (
            <div className="rounded-xl border border-[#E2E8F0] bg-white p-5 space-y-5">
              <div className="flex flex-wrap items-start justify-between gap-3 border-b border-[#E2E8F0] pb-4">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-lg font-bold text-[#1B365D]">
                      {selected.ref_id}
                    </span>
                    <StatusBadge status={selected.status} />
                    <PolicyLockBadge locked={selected.policy_locked} />
                  </div>
                  <p className="mt-1 text-xs text-slate-500">
                    {selected.department_name} · {selected.category_name} · Taluka: {selected.taluka}
                  </p>
                </div>
                {selected.langfuse_trace_status === "LIVE" && selected.langfuse_trace_url ? (
                  <a
                    href={selected.langfuse_trace_url}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1.5 rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] px-3 py-1.5 text-xs font-semibold text-[#1B365D] hover:bg-slate-100"
                  >
                    <ExternalLink className="h-3.5 w-3.5" />
                    Open Langfuse Trace
                  </a>
                ) : (
                  <span className="inline-flex items-center gap-1.5 rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] px-3 py-1.5 text-xs font-medium text-slate-500">
                    AI Trace: {selected.langfuse_trace_status || "UNAVAILABLE"}
                  </span>
                )}
              </div>

              {/* Citizen Text */}
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-3 text-xs">
                  <div className="font-semibold text-slate-500">Original (PII-Masked, {selected.language})</div>
                  <p className="mt-1 text-slate-800">{selected.raw_text}</p>
                </div>
                <div className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-3 text-xs">
                  <div className="font-semibold text-slate-500">Normalized English</div>
                  <p className="mt-1 text-slate-800">{selected.normalized_en_text}</p>
                </div>
              </div>

              {/* Policy Gate Verdict Box */}
              <div
                className={`rounded-lg border p-3 text-xs ${
                  selected.policy_locked
                    ? "border-[#F59E0B] bg-[#FFFBEB] text-amber-950"
                    : "border-teal-200 bg-teal-50 text-teal-950"
                }`}
              >
                <div className="flex items-center gap-1.5 font-semibold">
                  <ShieldAlert className="h-4 w-4" />
                  Policy-as-Code Gate Verdict
                </div>
                <p className="mt-1">{selected.policy_lock_reason}</p>
              </div>

              {/* Top-k RAG Evidence Panel */}
              <div>
                <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                  Top-5 Historical RAG Evidence (AI-Retrieved Precedents)
                </h3>
                <div className="mt-2 space-y-2 max-h-44 overflow-y-auto">
                  {selected.rag_evidence.map((ev) => (
                    <div
                      key={ev.history_id}
                      className="flex items-start justify-between gap-3 rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-2.5 text-xs"
                    >
                      <div className="space-y-0.5">
                        <div className="font-mono font-semibold text-[#1B365D]">
                          {ev.history_id} · Similarity {(ev.similarity_score * 100).toFixed(1)}%
                        </div>
                        <div className="text-slate-600">{ev.description}</div>
                        {ev.resolution_text && (
                          <div className="text-[#0F766E]">Resolution: {ev.resolution_text}</div>
                        )}
                      </div>
                      {ev.resolution_text && (
                        <button
                          type="button"
                          onClick={() => setResolutionText(ev.resolution_text)}
                          className="shrink-0 rounded border border-[#E2E8F0] bg-white px-2 py-1 text-[11px] font-semibold text-[#1B365D] hover:bg-slate-100"
                        >
                          Use Template
                        </button>
                      )}
                    </div>
                  ))}
                </div>
              </div>

              {/* Officer Action Bar */}
              <div className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-3.5 space-y-2.5">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold text-[#1B365D]">Officer Resolution Action</span>
                  <input
                    type="text"
                    value={officerName}
                    onChange={(e) => setOfficerName(e.target.value)}
                    className="rounded border border-[#E2E8F0] bg-white px-2 py-1 text-xs"
                  />
                </div>
                <textarea
                  rows={2}
                  value={resolutionText}
                  onChange={(e) => setResolutionText(e.target.value)}
                  placeholder="Enter verified field action / resolution remarks..."
                  className="w-full rounded-lg border border-[#E2E8F0] bg-white p-2.5 text-sm"
                />
                <button
                  type="button"
                  disabled={loading || resolutionText.trim().length < 5}
                  onClick={handleResolve}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-[#0F766E] px-4 py-2 text-xs font-semibold text-white hover:bg-teal-800 disabled:opacity-50"
                >
                  <CheckCircle2 className="h-4 w-4" />
                  Approve & Resolve Ticket
                </button>
              </div>

              {/* Bonus: Before/After Image Verification */}
              <div className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-3.5 space-y-2">
                <div className="flex items-center gap-1.5 text-xs font-semibold text-[#1B365D]">
                  <Camera className="h-3.5 w-3.5 text-[#0F766E]" />
                  Gemini 2.5 Flash Before/After Image Verification (Optional)
                </div>
                <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 text-xs">
                  <input
                    type="file"
                    accept="image/*"
                    onChange={(e) => setBeforeImg(e.target.files?.[0] ?? null)}
                    className="rounded border border-[#E2E8F0] bg-white p-1.5"
                  />
                  <input
                    type="file"
                    accept="image/*"
                    onChange={(e) => setAfterImg(e.target.files?.[0] ?? null)}
                    className="rounded border border-[#E2E8F0] bg-white p-1.5"
                  />
                </div>
                <button
                  type="button"
                  disabled={loading || !beforeImg || !afterImg}
                  onClick={handleVisionVerify}
                  className="rounded border border-[#1B365D] bg-white px-3 py-1 text-xs font-semibold text-[#1B365D] hover:bg-slate-100 disabled:opacity-50"
                >
                  Run AI Photo Comparison
                </button>
                {visionResult && (
                  <p className="rounded border border-teal-200 bg-teal-50 p-2 text-xs text-teal-900">
                    {visionResult}
                  </p>
                )}
              </div>

              {/* Immutable Audit Timeline */}
              <div>
                <h3 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-slate-500">
                  <FileText className="h-3.5 w-3.5" />
                  Immutable Audit Ledger
                </h3>
                <div className="mt-2 space-y-2">
                  {selected.audit_logs.map((log) => (
                    <div
                      key={log.id}
                      className="rounded-lg border border-[#E2E8F0] bg-white p-2.5 text-xs"
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-mono font-semibold text-[#1B365D]">
                          [{log.actor}] {log.action}
                        </span>
                        <span className="font-mono text-[11px] text-slate-400">
                          {new Date(log.created_at).toLocaleString()}
                        </span>
                      </div>
                      <p className="mt-1 text-slate-600">{log.reasoning}</p>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          ) : (
            <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-8 text-center text-sm text-slate-500">
              Select a grievance from the queue to inspect Policy Gate verdicts, RAG evidence, and Audit logs.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
