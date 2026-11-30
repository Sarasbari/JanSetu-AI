import { ShieldCheck, Sparkles } from "lucide-react";

export type AppTab = "citizen" | "officer" | "admin";
export type DemoPresetId = "marathi_water" | "sensitive_threat" | "duplicate_burst";

interface NavbarProps {
  activeTab: AppTab;
  onSelectTab: (tab: AppTab) => void;
  onTriggerDemo: (preset: DemoPresetId) => void;
  demoLoading: boolean;
}

export function Navbar({ activeTab, onSelectTab, onTriggerDemo, demoLoading }: NavbarProps) {
  const tabs: { id: AppTab; label: string }[] = [
    { id: "citizen", label: "Citizen Portal" },
    { id: "officer", label: "Officer Workbench" },
    { id: "admin", label: "System & Observability" },
  ];

  return (
    <header className="sticky top-0 z-20 border-b border-[#E2E8F0] bg-white">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-4 py-3 sm:px-6">
        <div className="flex items-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-[#1B365D] text-white">
            <ShieldCheck className="h-5 w-5" />
          </div>
          <div>
            <span className="font-heading text-lg font-bold tracking-tight text-[#1B365D]">
              JanSetu AI
            </span>
            <span className="ml-2 rounded border border-[#E2E8F0] bg-[#F8FAFC] px-1.5 py-0.5 font-mono text-[11px] font-medium text-slate-600">
              Policy-Gated Civic Triage
            </span>
          </div>
        </div>

        <nav className="flex items-center gap-1 rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-1">
          {tabs.map((t) => (
            <button
              key={t.id}
              type="button"
              onClick={() => onSelectTab(t.id)}
              className={`rounded-md px-3 py-1.5 text-sm font-medium transition-colors ${
                activeTab === t.id
                  ? "bg-[#1B365D] text-white"
                  : "text-slate-600 hover:text-[#1B365D]"
              }`}
            >
              {t.label}
            </button>
          ))}
        </nav>

        <div className="flex items-center gap-1.5">
          <span className="inline-flex items-center gap-1 text-xs font-medium text-slate-500">
            <Sparkles className="h-3.5 w-3.5 text-[#0F766E]" />
            Demo:
          </span>
          <button
            type="button"
            disabled={demoLoading}
            onClick={() => onTriggerDemo("marathi_water")}
            className="rounded border border-[#E2E8F0] bg-[#F8FAFC] px-2 py-1 text-xs font-medium text-[#1B365D] hover:bg-slate-100 disabled:opacity-50"
          >
            Routine Marathi
          </button>
          <button
            type="button"
            disabled={demoLoading}
            onClick={() => onTriggerDemo("sensitive_threat")}
            className="rounded border border-[#F59E0B] bg-[#FFFBEB] px-2 py-1 text-xs font-medium text-[#D97706] hover:bg-amber-100 disabled:opacity-50"
          >
            Sensitive Lock
          </button>
          <button
            type="button"
            disabled={demoLoading}
            onClick={() => onTriggerDemo("duplicate_burst")}
            className="rounded border border-teal-200 bg-teal-50 px-2 py-1 text-xs font-medium text-[#0F766E] hover:bg-teal-100 disabled:opacity-50"
          >
            Duplicate Burst
          </button>
        </div>
      </div>
    </header>
  );
}
