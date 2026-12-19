import { useEffect, useState } from "react";
import { Search } from "lucide-react";
import { stockpulseApi } from "../services/stockpulseApi";
import type { IncidentEvidence, PurchaseOrderRecord } from "../types/stockpulse";

export function OrderAuditPage() {
  const [orders, setOrders] = useState<PurchaseOrderRecord[]>([]);
  const [incidents, setIncidents] = useState<IncidentEvidence[]>([]);
  const [query, setQuery] = useState("");

  useEffect(() => {
    void stockpulseApi.getOrders(50).then(setOrders);
    void stockpulseApi.searchIncidents().then(setIncidents);
  }, []);

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    const res = await stockpulseApi.searchIncidents(query.trim() || undefined);
    setIncidents(res);
  };

  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
      <section className="overflow-hidden rounded-xl border border-hairline bg-surface shadow-card lg:col-span-7">
        <div className="flex items-center justify-between border-b border-hairline px-5 py-3.5">
          <h2 className="font-display text-base font-bold text-ink">
            Purchase Order Audit Ledger
          </h2>
          <span className="tabular-telemetry text-xs text-muted">
            {orders.length} Records
          </span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left text-xs">
            <thead>
              <tr className="border-b border-hairline bg-recessed/70 text-[11px] text-muted">
                <th className="px-5 py-3 font-semibold">PO ID / Thread</th>
                <th className="px-3 py-3 font-semibold">Store · SKU</th>
                <th className="px-3 py-3 text-right font-semibold">Rec / Approved</th>
                <th className="px-3 py-3 text-right font-semibold">Value (₹)</th>
                <th className="px-3 py-3 text-right font-semibold">Spoilage</th>
                <th className="px-5 py-3 text-right font-semibold">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-hairline/75">
              {orders.map((po) => (
                <tr key={po.po_id} className="hover:bg-recessed/50">
                  <td className="px-5 py-3">
                    <div className="tabular-telemetry font-semibold text-ink">{po.po_id}</div>
                    <div className="tabular-telemetry text-[11px] text-muted">{po.thread_id}</div>
                  </td>
                  <td className="px-3 py-3">
                    <div className="tabular-telemetry font-medium text-ink">{po.store_id}</div>
                    <div className="tabular-telemetry text-[11px] text-muted">{po.sku_id}</div>
                  </td>
                  <td className="tabular-telemetry px-3 py-3 text-right text-ink">
                    {po.recommended_qty} / {po.approved_qty ?? "—"}
                  </td>
                  <td className="tabular-telemetry px-3 py-3 text-right font-semibold text-ink">
                    ₹{po.total_cost_inr.toLocaleString("en-IN", { maximumFractionDigits: 0 })}
                  </td>
                  <td className="tabular-telemetry px-3 py-3 text-right font-medium text-ochre">
                    {po.spoilage_risk_pct.toFixed(1)}%
                  </td>
                  <td className="px-5 py-3 text-right">
                    <span
                      className={`inline-block rounded-full border px-2.5 py-0.5 font-mono text-[10px] font-semibold ${
                        po.status === "REJECTED"
                          ? "border-garnet/35 bg-garnet/10 text-garnet"
                          : "border-emerald/35 bg-emerald/10 text-emerald"
                      }`}
                    >
                      {po.status}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="overflow-hidden rounded-xl border border-hairline bg-surface shadow-card lg:col-span-5">
        <div className="border-b border-hairline px-5 py-4">
          <h2 className="font-display text-base font-bold text-ink">
            pgvector Incident Memory Recall
          </h2>
          <form onSubmit={handleSearch} className="mt-3 flex gap-2">
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search e.g. monsoon cloudburst, IPL match night, spoilage..."
              className="flex-1 rounded-lg border border-hairline bg-canvas px-3 py-2 text-xs text-ink placeholder:text-muted focus:border-emerald focus:outline-none"
            />
            <button
              type="submit"
              className="inline-flex items-center gap-1.5 rounded-lg bg-emerald px-3.5 py-2 font-display text-xs font-semibold text-surface hover:opacity-90"
            >
              <Search className="h-3.5 w-3.5" />
              Search
            </button>
          </form>
        </div>

        <div className="divide-y divide-hairline/75">
          {incidents.map((inc) => (
            <div key={inc.id} className="p-4 text-xs">
              <div className="flex items-center justify-between text-muted">
                <span className="tabular-telemetry font-semibold text-plum">
                  {inc.store_id} · {inc.sku_id}
                </span>
                <span className="tabular-telemetry">
                  {inc.event_date} · {(inc.similarity * 100).toFixed(0)}% match
                </span>
              </div>
              <p className="mt-1.5 font-medium text-ink">{inc.summary}</p>
              <p className="mt-1 text-muted">Root cause: {inc.root_cause}</p>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
