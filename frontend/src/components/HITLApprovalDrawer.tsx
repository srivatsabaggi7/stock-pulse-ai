import { useEffect, useState } from "react";
import { Check, ShieldAlert, X } from "lucide-react";
import type { DraftPOItem, HITLResumeItem } from "../types/stockpulse";

interface HITLApprovalDrawerProps {
  open: boolean;
  threadId: string | null;
  escalatedPOs: DraftPOItem[];
  allDraftPOs: DraftPOItem[];
  isSubmitting: boolean;
  onClose: () => void;
  onSubmit: (decisions: HITLResumeItem[], reviewer: string) => Promise<void>;
}

interface EditableRowState {
  action: "APPROVE" | "EDIT" | "REJECT";
  qty: number;
}

export function HITLApprovalDrawer({
  open,
  threadId,
  escalatedPOs,
  allDraftPOs,
  isSubmitting,
  onClose,
  onSubmit,
}: HITLApprovalDrawerProps) {
  const [reviewer, setReviewer] = useState("Bengaluru Ops Lead");
  const [edits, setEdits] = useState<Record<string, EditableRowState>>({});

  useEffect(() => {
    const initial: Record<string, EditableRowState> = {};
    for (const po of allDraftPOs) {
      initial[po.po_id] = {
        action: "APPROVE",
        qty: po.recommended_qty,
      };
    }
    setEdits(initial);
  }, [allDraftPOs]);

  if (!open) return null;

  const autoApprovedCount = allDraftPOs.length - escalatedPOs.length;

  const handleConfirm = async () => {
    const decisions: HITLResumeItem[] = escalatedPOs.map((po) => {
      const row = edits[po.po_id] ?? { action: "APPROVE", qty: po.recommended_qty };
      return {
        po_id: po.po_id,
        action: row.action,
        approved_qty: row.action === "REJECT" ? 0 : row.qty,
      };
    });
    await onSubmit(decisions, reviewer);
  };

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-ink/35 backdrop-blur-xs">
      <div className="flex h-full w-full max-w-2xl flex-col border-l border-hairline bg-canvas shadow-drawer">
        <div className="flex items-center justify-between border-b border-hairline bg-surface px-5 py-4">
          <div className="flex items-center gap-3">
            <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-garnet/12 text-garnet">
              <ShieldAlert className="h-5 w-5" />
            </span>
            <div>
              <h2 className="font-display text-base font-bold text-ink">
                HITL Purchase Order Policy Gate
              </h2>
              <div className="tabular-telemetry text-xs text-muted">
                Thread {threadId} · {escalatedPOs.length} escalated · {autoApprovedCount}{" "}
                auto-cleared
              </div>
            </div>
          </div>

          <button
            type="button"
            onClick={onClose}
            aria-label="Close approval drawer"
            className="rounded-lg border border-hairline bg-recessed/50 p-1.5 text-muted hover:text-ink"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="flex-1 space-y-4 overflow-y-auto p-5">
          {escalatedPOs.map((po) => {
            const current = edits[po.po_id] ?? {
              action: "APPROVE" as const,
              qty: po.recommended_qty,
            };
            const projectedCost =
              current.action === "REJECT" ? 0 : current.qty * po.unit_cost_inr;

            return (
              <div
                key={po.po_id}
                className="rounded-xl border border-hairline bg-surface p-4 shadow-xs"
              >
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <div className="tabular-telemetry text-xs font-semibold text-plum">
                      {po.po_id} · {po.store_name}
                    </div>
                    <h3 className="mt-0.5 font-display text-sm font-bold text-ink">
                      {po.sku_name}
                    </h3>
                    <div className="text-xs text-muted">
                      {po.vendor_name} · Lead time {po.lead_time_hrs.toFixed(1)}h · Shelf life{" "}
                      {po.shelf_life_hours}h
                    </div>
                  </div>
                  {po.hitl_reason && (
                    <span className="rounded-full border border-garnet/35 bg-garnet/10 px-2.5 py-1 font-mono text-[11px] font-semibold text-garnet">
                      {po.hitl_reason}
                    </span>
                  )}
                </div>

                <div className="mt-3 grid grid-cols-3 gap-2 border-y border-hairline/80 py-2.5 text-xs">
                  <div>
                    <div className="text-muted">Stock / ROP</div>
                    <div className="tabular-telemetry mt-0.5 font-semibold text-ink">
                      {po.current_stock.toFixed(0)} / {po.rop.toFixed(1)} u
                    </div>
                  </div>
                  <div>
                    <div className="text-muted">Spoilage vs Stockout</div>
                    <div className="tabular-telemetry mt-0.5 font-semibold">
                      <span className="text-ochre">{po.spoilage_risk_pct.toFixed(1)}%</span>
                      <span className="text-muted"> / </span>
                      <span className="text-garnet">{po.stockout_risk_pct.toFixed(1)}%</span>
                    </div>
                  </div>
                  <div>
                    <div className="text-muted">Order Value</div>
                    <div className="tabular-telemetry mt-0.5 font-bold text-ink">
                      ₹{projectedCost.toLocaleString("en-IN", { maximumFractionDigits: 0 })}
                    </div>
                  </div>
                </div>

                <p className="mt-2.5 text-xs leading-relaxed text-muted">{po.reasoning}</p>

                <div className="mt-3.5 flex flex-wrap items-center justify-between gap-3 pt-1">
                  <div className="flex items-center gap-2 text-xs">
                    <label htmlFor={`qty-${po.po_id}`} className="font-medium text-muted">
                      Order Qty
                    </label>
                    <input
                      id={`qty-${po.po_id}`}
                      type="number"
                      min={0}
                      disabled={current.action === "REJECT"}
                      value={current.qty}
                      onChange={(e) => {
                        const nextQty = Math.max(0, Number(e.target.value));
                        setEdits((prev) => ({
                          ...prev,
                          [po.po_id]: {
                            action: nextQty !== po.recommended_qty ? "EDIT" : "APPROVE",
                            qty: nextQty,
                          },
                        }));
                      }}
                      className="tabular-telemetry w-24 rounded-lg border border-hairline bg-canvas px-2.5 py-1.5 text-ink focus:border-emerald focus:outline-none disabled:opacity-40"
                    />
                  </div>

                  <div className="flex items-center gap-1.5 text-xs">
                    <button
                      type="button"
                      onClick={() =>
                        setEdits((prev) => ({
                          ...prev,
                          [po.po_id]: {
                            action:
                              current.qty !== po.recommended_qty ? "EDIT" : "APPROVE",
                            qty: current.qty,
                          },
                        }))
                      }
                      className={`rounded-lg border px-3 py-1.5 font-semibold transition-colors ${
                        current.action !== "REJECT"
                          ? "border-emerald bg-emerald/15 text-emerald"
                          : "border-hairline text-muted hover:text-ink"
                      }`}
                    >
                      {current.qty !== po.recommended_qty ? "Modify & Approve" : "Approve"}
                    </button>
                    <button
                      type="button"
                      onClick={() =>
                        setEdits((prev) => ({
                          ...prev,
                          [po.po_id]: { action: "REJECT", qty: 0 },
                        }))
                      }
                      className={`rounded-lg border px-3 py-1.5 font-semibold transition-colors ${
                        current.action === "REJECT"
                          ? "border-garnet bg-garnet/15 text-garnet"
                          : "border-hairline text-muted hover:text-ink"
                      }`}
                    >
                      Reject
                    </button>
                  </div>
                </div>
              </div>
            );
          })}
        </div>

        <div className="border-t border-hairline bg-surface px-5 py-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2 text-xs">
              <label htmlFor="hitl-reviewer" className="font-medium text-muted">
                Operator
              </label>
              <input
                id="hitl-reviewer"
                type="text"
                value={reviewer}
                onChange={(e) => setReviewer(e.target.value)}
                className="rounded-lg border border-hairline bg-canvas px-3 py-1.5 text-ink focus:border-emerald focus:outline-none"
              />
            </div>

            <button
              type="button"
              disabled={isSubmitting}
              onClick={handleConfirm}
              className="inline-flex items-center gap-2 rounded-lg bg-emerald px-5 py-2.5 font-display text-xs font-semibold text-surface transition-opacity hover:opacity-90 disabled:opacity-50"
            >
              <Check className="h-4 w-4" />
              <span>{isSubmitting ? "Resuming LangGraph..." : "Commit Decision & Resume"}</span>
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
