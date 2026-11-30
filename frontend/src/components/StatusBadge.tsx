import { ShieldAlert, AlertTriangle, CheckCircle2, Clock } from "lucide-react";
import type { GrievanceStatus, RiskLevel } from "../types";

export function PolicyLockBadge({ locked }: { locked: boolean }) {
  if (!locked) return null;
  return (
    <span className="inline-flex items-center gap-1 rounded-md border border-[#F59E0B] bg-[#FFFBEB] px-2 py-0.5 text-xs font-semibold text-[#D97706]">
      <ShieldAlert className="h-3.5 w-3.5" />
      POLICY LOCKED
    </span>
  );
}

export function StatusBadge({ status }: { status: GrievanceStatus }) {
  const styles: Record<GrievanceStatus, string> = {
    DRAFT: "border-slate-300 bg-slate-100 text-slate-700",
    OPEN: "border-blue-200 bg-blue-50 text-[#1B365D]",
    AUTO_RESOLVED: "border-teal-200 bg-teal-50 text-[#0F766E]",
    HUMAN_REVIEW: "border-[#F59E0B] bg-[#FFFBEB] text-[#D97706]",
    IN_PROGRESS: "border-blue-200 bg-blue-50 text-[#1B365D]",
    RESOLVED: "border-teal-200 bg-teal-50 text-[#0F766E]",
    REOPENED_DISPUTED: "border-red-300 bg-[#FEF2F2] text-[#DC2626]",
  };

  return (
    <span className={`inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-xs font-semibold ${styles[status]}`}>
      {status === "AUTO_RESOLVED" || status === "RESOLVED" ? (
        <CheckCircle2 className="h-3 w-3" />
      ) : status === "REOPENED_DISPUTED" ? (
        <AlertTriangle className="h-3 w-3" />
      ) : (
        <Clock className="h-3 w-3" />
      )}
      {status}
    </span>
  );
}

export function RiskBadge({ level, score }: { level: RiskLevel; score?: number }) {
  const styles: Record<RiskLevel, string> = {
    LOW: "border-slate-200 bg-slate-50 text-slate-700",
    MEDIUM: "border-[#F59E0B] bg-[#FFFBEB] text-[#D97706]",
    HIGH: "border-red-300 bg-[#FEF2F2] text-[#DC2626]",
  };
  return (
    <span className={`inline-flex items-center rounded-md border px-2 py-0.5 font-mono text-xs font-semibold ${styles[level]}`}>
      SLA {level}{score !== undefined ? ` (${Math.round(score * 100)}%)` : ""}
    </span>
  );
}
