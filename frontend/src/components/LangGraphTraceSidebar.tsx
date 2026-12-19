import { CheckCircle2, Clock, GitBranch, PauseCircle, ShieldAlert, Terminal } from "lucide-react";
import type { StreamStatus } from "../hooks/useLangGraphStream";
import type { DraftPOItem, SSEEventPayload } from "../types/stockpulse";

interface LangGraphTraceSidebarProps {
  threadId: string | null;
  runId: string | null;
  status: StreamStatus;
  events: SSEEventPayload[];
  escalatedPOs: DraftPOItem[];
  onOpenDrawer: () => void;
  errorMsg: string | null;
}

const NODE_LABELS: Record<string, string> = {
  supervisor_router: "Supervisor Router",
  anomaly_memory_detective: "Anomaly & pgvector Detective",
  timesfm_forecaster: "TimesFM 3.0 Forecaster",
  perishability_risk_optimizer: "Perishability Optimizer",
  decision_synthesizer: "Decision Synthesizer",
  hitl_approval_gate: "Policy Gate (HITL Interrupt)",
  commit_purchase_orders: "Commit Purchase Orders",
};

const STATUS_STYLE: Record<StreamStatus, string> = {
  IDLE: "border-hairline bg-recessed/70 text-muted",
  RUNNING: "border-plum/35 bg-plum/12 text-plum",
  INTERRUPTED: "border-garnet/35 bg-garnet/12 text-garnet",
  COMPLETED: "border-emerald/35 bg-emerald/12 text-emerald",
  ERROR: "border-garnet bg-garnet/15 text-garnet",
};

export function LangGraphTraceSidebar({
  threadId,
  runId,
  status,
  events,
  escalatedPOs,
  onOpenDrawer,
  errorMsg,
}: LangGraphTraceSidebarProps) {
  return (
    <aside className="flex h-full flex-col overflow-hidden rounded-xl border border-hairline bg-surface shadow-card">
      <div className="flex items-center justify-between border-b border-hairline px-4 py-3.5">
        <div className="flex items-center gap-2">
          <GitBranch className="h-4 w-4 text-emerald" />
          <h2 className="font-display text-sm font-bold text-ink">
            LangGraph SSE Execution
          </h2>
        </div>
        <span
          className={`rounded-full border px-2.5 py-0.5 font-mono text-[10px] font-semibold ${STATUS_STYLE[status]}`}
        >
          {status}
        </span>
      </div>

      {threadId && (
        <div className="flex items-center justify-between border-b border-hairline bg-recessed/65 px-4 py-2 text-[11px] text-muted">
          <span className="tabular-telemetry">
            Run <strong className="text-ink">{runId}</strong>
          </span>
          <span className="tabular-telemetry">{threadId}</span>
        </div>
      )}

      {status === "INTERRUPTED" && escalatedPOs.length > 0 && (
        <div className="border-b border-garnet/30 bg-garnet/10 p-4">
          <div className="flex items-start gap-2.5">
            <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-garnet" />
            <div className="flex-1 text-xs">
              <div className="font-display font-bold text-ink">
                Policy Gate Paused ({escalatedPOs.length} Escalated)
              </div>
              <p className="mt-0.5 text-muted">
                PO exceeded ₹50,000 or 15% perishability threshold.
              </p>
              <button
                type="button"
                onClick={onOpenDrawer}
                className="mt-2.5 rounded-lg bg-garnet px-3.5 py-1.5 font-display text-[11px] font-semibold text-surface transition-opacity hover:opacity-90"
              >
                Review Escalated Orders
              </button>
            </div>
          </div>
        </div>
      )}

      {errorMsg && (
        <div className="border-b border-garnet/35 bg-garnet/10 px-4 py-2.5 text-xs text-garnet">
          {errorMsg}
        </div>
      )}

      <div className="flex-1 overflow-y-auto p-4">
        {events.length === 0 ? (
          <div className="flex flex-col items-start gap-2.5 rounded-xl border border-dashed border-hairline bg-recessed/40 p-4 text-xs text-muted">
            <Terminal className="h-4 w-4 text-emerald" />
            <p className="font-semibold text-ink">Ready for autonomous dispatch.</p>
            <p className="leading-relaxed">
              Click <strong className="text-emerald">Run Replenishment</strong> to stream parallel
              store anomaly scans, pgvector incident recall, TimesFM 3.0 quantile forecasting, and
              Policy Gate interrupts.
            </p>
          </div>
        ) : (
          <ol className="relative space-y-3 border-l border-hairline pl-4">
            {events.map((ev, idx) => {
              const isInterrupt = ev.event_type === "interrupt";
              const isComplete = ev.event_type === "node_complete" || ev.event_type === "completed";
              return (
                <li key={`${ev.node}-${ev.event_type}-${idx}`} className="relative">
                  <span
                    className={`absolute -left-[23px] top-3 flex h-3.5 w-3.5 items-center justify-center rounded-full border bg-surface ${
                      isInterrupt
                        ? "border-garnet text-garnet"
                        : isComplete
                          ? "border-emerald text-emerald"
                          : "border-plum text-plum"
                    }`}
                  >
                    {isInterrupt ? (
                      <PauseCircle className="h-2.5 w-2.5" />
                    ) : isComplete ? (
                      <CheckCircle2 className="h-2.5 w-2.5" />
                    ) : (
                      <Clock className="h-2.5 w-2.5 animate-spin" />
                    )}
                  </span>

                  <div
                    className={`rounded-lg border p-3 text-xs ${
                      isInterrupt
                        ? "border-garnet/35 bg-garnet/10"
                        : isComplete
                          ? "border-hairline bg-canvas/55"
                          : "border-plum/30 bg-plum/8"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-ink">
                        {NODE_LABELS[ev.node] ?? ev.node}
                      </span>
                      {ev.latency_ms > 0 && (
                        <span className="tabular-telemetry rounded bg-recessed px-1.5 py-0.5 text-[10px] text-muted">
                          {ev.latency_ms.toFixed(0)} ms
                        </span>
                      )}
                    </div>

                    <p className="mt-1 leading-relaxed text-muted">{ev.message}</p>

                    {ev.evidence && ev.evidence.length > 0 && (
                      <div className="mt-2.5 space-y-1.5 border-t border-hairline/80 pt-2">
                        <div className="font-mono text-[10px] font-semibold text-ochre">
                          pgvector Precedents ({ev.evidence.length})
                        </div>
                        {ev.evidence.map((inc) => (
                          <div
                            key={inc.id}
                            className="rounded-md border border-hairline bg-surface p-2 text-[11px]"
                          >
                            <div className="flex items-center justify-between text-muted">
                              <span className="tabular-telemetry font-semibold text-ink">
                                {inc.store_id} · {inc.event_date}
                              </span>
                              <span className="tabular-telemetry font-semibold text-emerald">
                                {(inc.similarity * 100).toFixed(0)}% match
                              </span>
                            </div>
                            <div className="mt-1 text-muted">{inc.summary}</div>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                </li>
              );
            })}
          </ol>
        )}
      </div>
    </aside>
  );
}
