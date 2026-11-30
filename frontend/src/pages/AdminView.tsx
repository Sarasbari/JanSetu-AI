import { Fragment, useEffect, useState } from "react";
import { GitMerge, MapPin, RefreshCw, Upload, Webhook } from "lucide-react";
import { api } from "../api/client";
import type { ClusterItem, SlaAnalytics, WebhookOutboxItem } from "../types";

const ALL_16_TALUKAS = [
  "Nanded",
  "Ardhapur",
  "Mudkhed",
  "Bhokar",
  "Biloli",
  "Degloor",
  "Kandhar",
  "Loha",
  "Naigaon",
  "Hadgaon",
  "Kinwat",
  "Mahur",
  "Dharmabad",
  "Umri",
  "Himayatnagar",
  "Mukhed",
];

export function AdminView() {
  const [subTab, setSubTab] = useState<"clusters" | "webhooks" | "csv" | "gis">("clusters");
  const [clusters, setClusters] = useState<ClusterItem[]>([]);
  const [webhooks, setWebhooks] = useState<WebhookOutboxItem[]>([]);
  const [analytics, setAnalytics] = useState<SlaAnalytics | null>(null);
  const [expandedWebhookId, setExpandedWebhookId] = useState<number | null>(null);
  const [csvStatus, setCsvStatus] = useState("");
  const [loading, setLoading] = useState(false);

  async function refresh() {
    setLoading(true);
    try {
      const [c, w, a] = await Promise.all([
        api.getClusters(),
        api.getWebhookOutbox(),
        api.getSlaAnalytics(),
      ]);
      setClusters(c);
      setWebhooks(w);
      setAnalytics(a);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    refresh();
  }, []);

  async function handleCsvUpload(datasetType: string, file: File | undefined) {
    if (!file) return;
    setLoading(true);
    setCsvStatus("");
    try {
      const res = await api.ingestCsv(datasetType, file);
      setCsvStatus(`Reloaded ${res.dataset_type}: ${JSON.stringify(res.counts)}`);
      await refresh();
    } catch (err) {
      setCsvStatus(err instanceof Error ? err.message : "CSV upload failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="mx-auto max-w-7xl space-y-5 px-4 py-6 sm:px-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-1 rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-1">
          <button
            type="button"
            onClick={() => setSubTab("clusters")}
            className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold ${
              subTab === "clusters" ? "bg-[#1B365D] text-white" : "text-slate-600"
            }`}
          >
            <GitMerge className="h-3.5 w-3.5" />
            Zero-Drop Clusters ({clusters.length})
          </button>
          <button
            type="button"
            onClick={() => setSubTab("webhooks")}
            className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold ${
              subTab === "webhooks" ? "bg-[#1B365D] text-white" : "text-slate-600"
            }`}
          >
            <Webhook className="h-3.5 w-3.5" />
            Mock Webhook Outbox ({webhooks.length})
          </button>
          <button
            type="button"
            onClick={() => setSubTab("csv")}
            className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold ${
              subTab === "csv" ? "bg-[#1B365D] text-white" : "text-slate-600"
            }`}
          >
            <Upload className="h-3.5 w-3.5" />
            CSV Hot-Reload
          </button>
          <button
            type="button"
            onClick={() => setSubTab("gis")}
            className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold ${
              subTab === "gis" ? "bg-[#1B365D] text-white" : "text-slate-600"
            }`}
          >
            <MapPin className="h-3.5 w-3.5" />
            16-Taluka GIS Heatmap
          </button>
        </div>

        <button
          type="button"
          onClick={refresh}
          className="inline-flex items-center gap-1.5 rounded-lg border border-[#E2E8F0] bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
          Refresh
        </button>
      </div>

      {subTab === "clusters" && (
        <div className="space-y-3">
          {clusters.length === 0 && (
            <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-8 text-center text-sm text-slate-500">
              No incident clusters yet. Trigger "Duplicate Burst" in the top bar to see Zero-Drop clustering.
            </div>
          )}
          {clusters.map((c) => (
            <div key={c.id} className="rounded-xl border border-[#E2E8F0] bg-white p-4 space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <span className="font-mono text-sm font-bold text-[#1B365D]">{c.id}</span>
                  <span className="ml-2 text-xs text-slate-500">
                    {c.taluka} · Dept {c.department_id} · Category {c.category_id}
                  </span>
                </div>
                <div className="flex items-center gap-2 font-mono text-xs">
                  <span className="rounded bg-[#F8FAFC] border border-[#E2E8F0] px-2 py-0.5">
                    Tickets: {c.ticket_count}
                  </span>
                  <span className="rounded bg-teal-50 border border-teal-200 px-2 py-0.5 text-[#0F766E]">
                    Unique Reporters: {c.unique_reporters}
                  </span>
                  <span className="rounded bg-[#FFFBEB] border border-[#F59E0B] px-2 py-0.5 text-[#D97706]">
                    Anti-Brigading U={c.urgency_score.toFixed(2)}
                  </span>
                </div>
              </div>
              <p className="text-sm text-slate-700">{c.summary}</p>
              <div className="flex flex-wrap gap-1.5 pt-1">
                {c.ref_ids.map((rid) => (
                  <span
                    key={rid}
                    className="rounded border border-[#E2E8F0] bg-[#F8FAFC] px-2 py-0.5 font-mono text-xs text-[#1B365D]"
                  >
                    {rid}
                  </span>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}

      {subTab === "webhooks" && (
        <div className="rounded-xl border border-[#E2E8F0] bg-white overflow-hidden">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-[#E2E8F0] bg-[#F8FAFC] text-slate-600">
              <tr>
                <th className="px-4 py-3 font-semibold">Ref ID</th>
                <th className="px-4 py-3 font-semibold">Event Type</th>
                <th className="px-4 py-3 font-semibold">Target</th>
                <th className="px-4 py-3 font-semibold">Status</th>
                <th className="px-4 py-3 font-semibold">Payload</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#E2E8F0]">
              {webhooks.map((w) => (
                <Fragment key={w.id}>
                  <tr className="hover:bg-slate-50">
                    <td className="px-4 py-3 font-mono font-semibold text-[#1B365D]">{w.ref_id}</td>
                    <td className="px-4 py-3 font-mono">{w.event_type}</td>
                    <td className="px-4 py-3 font-mono text-slate-600">{w.target_url}</td>
                    <td className="px-4 py-3">
                      <span className="rounded border border-teal-200 bg-teal-50 px-2 py-0.5 font-mono text-[11px] font-semibold text-[#0F766E]">
                        {w.status}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <button
                        type="button"
                        onClick={() =>
                          setExpandedWebhookId(expandedWebhookId === w.id ? null : w.id)
                        }
                        className="font-semibold text-[#1B365D] hover:underline"
                      >
                        {expandedWebhookId === w.id ? "Hide JSON" : "Inspect JSON"}
                      </button>
                    </td>
                  </tr>
                  {expandedWebhookId === w.id && (
                    <tr className="bg-[#F8FAFC]">
                      <td colSpan={5} className="px-4 py-3">
                        <pre className="overflow-x-auto rounded border border-[#E2E8F0] bg-white p-3 font-mono text-[11px] text-slate-800">
                          {JSON.stringify(w.payload_json, null, 2)}
                        </pre>
                      </td>
                    </tr>
                  )}
                </Fragment>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {subTab === "csv" && (
        <div className="rounded-xl border border-[#E2E8F0] bg-white p-5 space-y-4">
          <h3 className="font-heading text-base font-bold text-[#1B365D]">
            Schema-Agnostic CSV Hot-Reload (Unseen Judging Data)
          </h3>
          <p className="text-xs text-slate-600">
            Upload a replacement CSV for any dataset below. Changes apply immediately without restarting the backend.
          </p>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            {[
              { id: "grievance_category_master", label: "grievance_category_master.csv" },
              { id: "department_directory", label: "department_directory.csv" },
              { id: "mock_grievance_history", label: "mock_grievance_history.csv" },
            ].map((ds) => (
              <label
                key={ds.id}
                className="flex cursor-pointer flex-col items-center justify-center rounded-xl border border-dashed border-[#E2E8F0] bg-[#F8FAFC] p-5 text-center hover:border-[#1B365D]"
              >
                <Upload className="h-5 w-5 text-[#1B365D]" />
                <span className="mt-2 font-mono text-xs font-semibold text-[#1B365D]">
                  {ds.label}
                </span>
                <input
                  type="file"
                  accept=".csv"
                  className="hidden"
                  onChange={(e) => handleCsvUpload(ds.id, e.target.files?.[0])}
                />
              </label>
            ))}
          </div>
          {csvStatus && (
            <div className="rounded-lg border border-teal-200 bg-teal-50 px-3 py-2 font-mono text-xs text-[#0F766E]">
              {csvStatus}
            </div>
          )}
        </div>
      )}

      {subTab === "gis" && (
        <div className="rounded-xl border border-[#E2E8F0] bg-white p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="font-heading text-base font-bold text-[#1B365D]">
              Nanded 16-Taluka Grievance Hotspot Grid
            </h3>
            <span className="font-mono text-xs text-slate-500">
              Total Active Tickets: {analytics?.total_grievances ?? 0}
            </span>
          </div>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            {ALL_16_TALUKAS.map((taluka) => {
              const count = analytics?.taluka_counts[taluka] ?? 0;
              const intensity =
                count >= 4
                  ? "border-red-300 bg-[#FEF2F2] text-[#DC2626]"
                  : count >= 1
                    ? "border-[#F59E0B] bg-[#FFFBEB] text-[#D97706]"
                    : "border-[#E2E8F0] bg-[#F8FAFC] text-slate-600";
              return (
                <div key={taluka} className={`rounded-lg border p-3 ${intensity}`}>
                  <div className="font-heading text-sm font-bold">{taluka}</div>
                  <div className="mt-1 font-mono text-xs">{count} ticket(s)</div>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
