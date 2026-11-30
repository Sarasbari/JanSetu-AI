import { useEffect, useRef, useState } from "react";
import {
  ExternalLink,
  GitMerge,
  Mic,
  RotateCcw,
  Search,
  ShieldCheck,
  Square,
} from "lucide-react";
import { api } from "../api/client";
import type { CategoryItem, DraftResponse, Grievance } from "../types";
import { PolicyLockBadge, RiskBadge, StatusBadge } from "../components/StatusBadge";

const TALUKAS = [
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

interface CitizenPortalProps {
  recentTickets: Grievance[];
  selectedTicket: Grievance | null;
  onTicketCreated: (ticket: Grievance) => void;
  onSelectTicket: (ticket: Grievance) => void;
}

export function CitizenPortal({
  recentTickets,
  selectedTicket,
  onTicketCreated,
  onSelectTicket,
}: CitizenPortalProps) {
  const [language, setLanguage] = useState<"mr" | "hi" | "en">("mr");
  const [text, setText] = useState("");
  const [taluka, setTaluka] = useState("Nanded");
  const [contact, setContact] = useState("");
  const [categories, setCategories] = useState<CategoryItem[]>([]);
  const [draft, setDraft] = useState<DraftResponse | null>(null);
  const [editCategoryId, setEditCategoryId] = useState("");
  const [editSummary, setEditSummary] = useState("");
  const [editTaluka, setEditTaluka] = useState("Nanded");

  const [recording, setRecording] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const [searchRef, setSearchRef] = useState("");
  const [disputeOpen, setDisputeOpen] = useState(false);
  const [disputeReason, setDisputeReason] = useState("");

  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);

  useEffect(() => {
    api.getCategories().then(setCategories).catch(() => {});
  }, []);

  async function toggleRecording() {
    setError("");
    if (recording && mediaRecorderRef.current) {
      mediaRecorderRef.current.stop();
      setRecording(false);
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const recorder = new MediaRecorder(stream);
      chunksRef.current = [];
      recorder.ondataavailable = (e) => {
        if (e.data.size > 0) chunksRef.current.push(e.data);
      };
      recorder.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop());
        const blob = new Blob(chunksRef.current, { type: "audio/webm" });
        setLoading(true);
        try {
          const res = await api.transcribeVoice(blob);
          setText(res.transcript);
          if (res.detected_language === "mr" || res.detected_language === "hi" || res.detected_language === "en") {
            setLanguage(res.detected_language);
          }
        } catch (err) {
          setError(err instanceof Error ? err.message : "Voice transcription failed");
        } finally {
          setLoading(false);
        }
      };
      recorder.start();
      mediaRecorderRef.current = recorder;
      setRecording(true);
    } catch {
      setError("Microphone access denied or unavailable in browser.");
    }
  }

  async function handleGenerateDraft() {
    if (text.trim().length < 3) {
      setError("Please enter or record your grievance first.");
      return;
    }
    setError("");
    setLoading(true);
    try {
      const res = await api.createDraft({
        text,
        language,
        taluka,
        reporter_contact: contact,
      });
      setDraft(res);
      setEditCategoryId(res.suggested_category_id);
      setEditSummary(res.extracted_summary);
      setEditTaluka(res.taluka);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to analyze grievance");
    } finally {
      setLoading(false);
    }
  }

  async function handleConfirmSubmit() {
    if (!draft) return;
    setError("");
    setLoading(true);
    try {
      const ticket = await api.submitGrievance({
        raw_text: draft.masked_text,
        normalized_en_text: draft.normalized_en_text,
        extracted_summary: editSummary,
        language,
        taluka: editTaluka,
        category_id: editCategoryId,
        llm_confidence: draft.confidence,
        reporter_contact: contact,
      });
      onTicketCreated(ticket);
      setDraft(null);
      setText("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Submission failed");
    } finally {
      setLoading(false);
    }
  }

  async function handleLookup(e: React.FormEvent) {
    e.preventDefault();
    if (!searchRef.trim()) return;
    setError("");
    try {
      const ticket = await api.getGrievance(searchRef.trim());
      onSelectTicket(ticket);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Ticket not found");
    }
  }

  async function handleDisputeSubmit() {
    if (!selectedTicket || disputeReason.trim().length < 3) return;
    setLoading(true);
    setError("");
    try {
      const updated = await api.disputeGrievance(selectedTicket.ref_id, disputeReason.trim());
      onSelectTicket(updated);
      setDisputeOpen(false);
      setDisputeReason("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Dispute failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="mx-auto grid max-w-7xl grid-cols-1 gap-6 px-4 py-6 sm:px-6 lg:grid-cols-12">
      {/* Left Column: Intake & Confirm-Before-Submit */}
      <section className="space-y-4 lg:col-span-6">
        <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="font-heading text-lg font-bold text-[#1B365D]">
              Submit Civic Grievance
            </h2>
            <div className="inline-flex rounded-lg border border-[#E2E8F0] bg-white p-0.5 text-xs font-medium">
              {[
                { id: "mr", label: "मराठी" },
                { id: "hi", label: "हिन्दी" },
                { id: "en", label: "English" },
              ].map((lang) => (
                <button
                  key={lang.id}
                  type="button"
                  onClick={() => setLanguage(lang.id as "mr" | "hi" | "en")}
                  className={`rounded-md px-2.5 py-1 ${
                    language === lang.id ? "bg-[#1B365D] text-white" : "text-slate-600"
                  }`}
                >
                  {lang.label}
                </button>
              ))}
            </div>
          </div>

          <div className="mt-4 flex flex-wrap items-center gap-3">
            <button
              type="button"
              onClick={toggleRecording}
              className={`inline-flex items-center gap-2 rounded-lg px-4 py-2 text-sm font-semibold text-white transition-colors ${
                recording ? "bg-[#DC2626]" : "bg-[#0F766E] hover:bg-teal-800"
              }`}
            >
              {recording ? <Square className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
              {recording ? "Stop Recording" : "Push to Talk (Voice)"}
            </button>
            <span className="text-xs text-slate-500">
              Supports Marathi, Hindi & English via Groq Whisper
            </span>
          </div>

          <div className="mt-4 space-y-3">
            <textarea
              rows={4}
              value={text}
              onChange={(e) => setText(e.target.value)}
              placeholder="Describe your issue (e.g., माझ्या भागात 3 दिवसांपासून पाणी येत नाही आहे...)"
              className="w-full rounded-lg border border-[#E2E8F0] bg-white p-3 text-sm text-slate-900 focus:border-[#1B365D] focus:outline-none"
            />
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div>
                <label className="block text-xs font-medium text-slate-600">Taluka</label>
                <select
                  value={taluka}
                  onChange={(e) => setTaluka(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-[#E2E8F0] bg-white px-3 py-2 text-sm"
                >
                  {TALUKAS.map((t) => (
                    <option key={t} value={t}>
                      {t}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-600">
                  Contact (Hashed for Anti-Brigading)
                </label>
                <input
                  type="text"
                  value={contact}
                  onChange={(e) => setContact(e.target.value)}
                  placeholder="Optional phone or email"
                  className="mt-1 w-full rounded-lg border border-[#E2E8F0] bg-white px-3 py-2 text-sm"
                />
              </div>
            </div>

            {error && (
              <p className="rounded-lg border border-red-200 bg-[#FEF2F2] px-3 py-2 text-xs font-medium text-[#DC2626]">
                {error}
              </p>
            )}

            <button
              type="button"
              disabled={loading}
              onClick={handleGenerateDraft}
              className="w-full rounded-lg bg-[#1B365D] px-4 py-2.5 text-sm font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
            >
              {loading ? "Analyzing Grievance..." : "Step 1: Review AI Extraction Draft"}
            </button>
          </div>
        </div>

        {/* Step 2: Confirm-Before-Submit Card */}
        {draft && (
          <div className="rounded-xl border-2 border-[#0F766E] bg-white p-5">
            <div className="flex items-center justify-between gap-2">
              <h3 className="font-heading text-base font-bold text-[#1B365D]">
                Step 2: Confirm Before Submit
              </h3>
              <span className="inline-flex items-center gap-1 rounded border border-teal-200 bg-teal-50 px-2 py-0.5 text-xs font-semibold text-[#0F766E]">
                <ShieldCheck className="h-3.5 w-3.5" />
                {draft.redacted_pii_types.length > 0
                  ? `PII Masked: ${draft.redacted_pii_types.join(", ")}`
                  : "PII Safe"}
              </span>
            </div>

            <div className="mt-3 space-y-3 text-sm">
              <div>
                <label className="block text-xs font-medium text-slate-600">
                  AI-Generated English Summary (Editable)
                </label>
                <input
                  type="text"
                  value={editSummary}
                  onChange={(e) => setEditSummary(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-[#E2E8F0] px-3 py-2 text-sm"
                />
              </div>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div>
                  <label className="block text-xs font-medium text-slate-600">Category</label>
                  <select
                    value={editCategoryId}
                    onChange={(e) => setEditCategoryId(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-[#E2E8F0] px-3 py-2 text-sm"
                  >
                    {categories.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.id} — {c.name} {c.is_sensitive ? "(Sensitive)" : ""}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-600">Taluka</label>
                  <select
                    value={editTaluka}
                    onChange={(e) => setEditTaluka(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-[#E2E8F0] px-3 py-2 text-sm"
                  >
                    {TALUKAS.map((t) => (
                      <option key={t} value={t}>
                        {t}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
              <div className="flex items-center justify-between text-xs text-slate-500">
                <span>AI Assessment Confidence: {(draft.confidence * 100).toFixed(0)}%</span>
                <span>Department: {draft.suggested_department}</span>
              </div>
              <button
                type="button"
                disabled={loading}
                onClick={handleConfirmSubmit}
                className="w-full rounded-lg bg-[#0F766E] px-4 py-2.5 text-sm font-semibold text-white hover:bg-teal-800 disabled:opacity-50"
              >
                Confirm & Submit Grievance
              </button>
            </div>
          </div>
        )}
      </section>

      {/* Right Column: Live Tracker & 1-Click Dispute Reopen */}
      <section className="space-y-4 lg:col-span-6">
        <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-5">
          <h2 className="font-heading text-lg font-bold text-[#1B365D]">
            Track & Dispute Grievance
          </h2>
          <form onSubmit={handleLookup} className="mt-3 flex gap-2">
            <input
              type="text"
              value={searchRef}
              onChange={(e) => setSearchRef(e.target.value)}
              placeholder="Enter Reference ID (e.g., JS-2026-0001)"
              className="flex-1 rounded-lg border border-[#E2E8F0] bg-white px-3 py-2 font-mono text-sm"
            />
            <button
              type="submit"
              className="inline-flex items-center gap-1.5 rounded-lg bg-[#1B365D] px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800"
            >
              <Search className="h-4 w-4" />
              Track
            </button>
          </form>

          {recentTickets.length > 0 && (
            <div className="mt-3 flex flex-wrap gap-1.5">
              {recentTickets.slice(0, 6).map((t) => (
                <button
                  key={t.ref_id}
                  type="button"
                  onClick={() => onSelectTicket(t)}
                  className={`rounded border px-2 py-1 font-mono text-xs ${
                    selectedTicket?.ref_id === t.ref_id
                      ? "border-[#1B365D] bg-[#1B365D] text-white"
                      : "border-[#E2E8F0] bg-white text-slate-700 hover:bg-slate-100"
                  }`}
                >
                  {t.ref_id}
                </button>
              ))}
            </div>
          )}
        </div>

        {selectedTicket && (
          <div className="rounded-xl border border-[#E2E8F0] bg-white p-5 space-y-4">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div>
                <div className="font-mono text-base font-bold text-[#1B365D]">
                  {selectedTicket.ref_id}
                </div>
                <div className="text-xs text-slate-500">
                  {selectedTicket.category_name} · {selectedTicket.department_name} · {selectedTicket.taluka}
                </div>
              </div>
              <div className="flex flex-wrap items-center gap-1.5">
                <StatusBadge status={selectedTicket.status} />
                <PolicyLockBadge locked={selectedTicket.policy_locked} />
                <RiskBadge level={selectedTicket.sla_risk_level} score={selectedTicket.sla_risk_score} />
              </div>
            </div>

            {selectedTicket.cluster_id && (
              <div className="flex items-center gap-2 rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] px-3 py-2 text-xs text-slate-700">
                <GitMerge className="h-4 w-4 text-[#0F766E]" />
                <span>
                  Linked Zero-Drop Cluster:{" "}
                  <strong className="font-mono">{selectedTicket.cluster_id}</strong> (
                  {selectedTicket.cluster_ticket_count} linked citizen tickets preserved)
                </span>
              </div>
            )}

            {selectedTicket.policy_lock_reason && (
              <div
                className={`rounded-lg border p-3 text-xs ${
                  selectedTicket.policy_locked
                    ? "border-[#F59E0B] bg-[#FFFBEB] text-amber-900"
                    : "border-teal-200 bg-teal-50 text-teal-900"
                }`}
              >
                <strong>Policy Gate Verdict:</strong> {selectedTicket.policy_lock_reason}
              </div>
            )}

            {selectedTicket.resolution_text && (
              <div className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-3 text-sm text-slate-800">
                <div className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                  Resolution / SOP Response
                </div>
                <p className="mt-1">{selectedTicket.resolution_text}</p>
              </div>
            )}

            <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
              {selectedTicket.langfuse_trace_status === "LIVE" && selectedTicket.langfuse_trace_url ? (
                <a
                  href={selectedTicket.langfuse_trace_url}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#1B365D] hover:underline"
                >
                  <ExternalLink className="h-3.5 w-3.5" />
                  View AI Trace (Langfuse)
                </a>
              ) : (
                <span className="inline-flex items-center gap-1.5 rounded border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-medium text-slate-500">
                  AI Trace: {selectedTicket.langfuse_trace_status || "UNAVAILABLE"}
                </span>
              )}

              {(selectedTicket.status === "AUTO_RESOLVED" || selectedTicket.status === "RESOLVED") && (
                <button
                  type="button"
                  onClick={() => setDisputeOpen(true)}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-red-300 bg-[#FEF2F2] px-3 py-1.5 text-xs font-semibold text-[#DC2626] hover:bg-red-100"
                >
                  <RotateCcw className="h-3.5 w-3.5" />
                  1-Click Dispute & Reopen
                </button>
              )}
            </div>

            {disputeOpen && (
              <div className="rounded-lg border border-red-300 bg-[#FEF2F2] p-3 space-y-2">
                <div className="text-xs font-semibold text-[#DC2626]">
                  Dispute Resolution (Permanently locks ticket for Senior Human Review)
                </div>
                <input
                  type="text"
                  value={disputeReason}
                  onChange={(e) => setDisputeReason(e.target.value)}
                  placeholder="Why is this issue unresolved?"
                  className="w-full rounded border border-red-200 bg-white px-2.5 py-1.5 text-sm"
                />
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={handleDisputeSubmit}
                    className="rounded bg-[#DC2626] px-3 py-1 text-xs font-semibold text-white"
                  >
                    Confirm Dispute
                  </button>
                  <button
                    type="button"
                    onClick={() => setDisputeOpen(false)}
                    className="rounded border border-slate-300 bg-white px-3 py-1 text-xs text-slate-600"
                  >
                    Cancel
                  </button>
                </div>
              </div>
            )}
          </div>
        )}
      </section>
    </div>
  );
}
