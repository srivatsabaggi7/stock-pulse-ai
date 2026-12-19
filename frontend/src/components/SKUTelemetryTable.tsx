import type { ReplenishmentDecision, SKUMetricRow } from "../types/stockpulse";

interface SKUTelemetryTableProps {
  skus: SKUMetricRow[];
  selectedSkuId: string;
  onSelectSku: (skuId: string) => void;
}

const DECISION_BADGE: Record<ReplenishmentDecision, string> = {
  ORDER: "border-garnet/35 bg-garnet/12 text-garnet",
  WATCH: "border-ochre/35 bg-ochre/12 text-ochre",
  HOLD: "border-emerald/30 bg-emerald/12 text-emerald",
};

export function SKUTelemetryTable({
  skus,
  selectedSkuId,
  onSelectSku,
}: SKUTelemetryTableProps) {
  return (
    <section className="overflow-hidden rounded-xl border border-hairline bg-surface shadow-card">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-hairline px-5 py-3.5">
        <h2 className="font-display text-base font-bold text-ink">
          SKU Perishability & Replenishment Ledger
        </h2>
        <span className="text-xs text-muted">
          Select a row to inspect its TimesFM 3.0 quantile distribution
        </span>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full border-collapse text-left text-xs">
          <thead>
            <tr className="border-b border-hairline bg-recessed/70 text-[11px] text-muted">
              <th className="px-5 py-3 font-semibold">SKU</th>
              <th className="px-3 py-3 font-semibold">Shelf Life</th>
              <th className="px-3 py-3 text-right font-semibold">Stock vs ROP</th>
              <th className="px-3 py-3 text-right font-semibold">Velocity</th>
              <th className="px-3 py-3 text-right font-semibold">Capped EOQ</th>
              <th className="px-3 py-3 text-right font-semibold">Spoilage Risk</th>
              <th className="px-3 py-3 font-semibold">Vendor SLA</th>
              <th className="px-5 py-3 text-right font-semibold">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-hairline/75">
            {skus.map((sku) => {
              const selected = sku.sku_id === selectedSkuId;
              const coverPct = Math.min(100, Math.round((sku.current_stock / Math.max(1, sku.rop * 1.4)) * 100));

              return (
                <tr
                  key={sku.sku_id}
                  onClick={() => onSelectSku(sku.sku_id)}
                  className={`cursor-pointer transition-colors hover:bg-recessed/55 ${
                    selected ? "bg-recessed/80" : ""
                  }`}
                >
                  <td className="px-5 py-3">
                    <div className="flex items-center gap-2">
                      {selected && <span className="h-4 w-1 rounded-full bg-plum" />}
                      <div>
                        <div className="font-semibold text-ink">{sku.name}</div>
                        <div className="tabular-telemetry text-[11px] text-muted">
                          {sku.sku_id} · ₹{sku.unit_cost_inr.toFixed(0)} unit cost
                        </div>
                      </div>
                    </div>
                  </td>
                  <td className="tabular-telemetry px-3 py-3 text-muted">
                    {sku.shelf_life_hours}h
                  </td>
                  <td className="px-3 py-3 text-right">
                    <div className="tabular-telemetry font-semibold text-ink">
                      {sku.current_stock.toFixed(0)}{" "}
                      <span className="font-normal text-muted">/</span>{" "}
                      <span className="text-plum">{sku.rop.toFixed(0)}</span>
                    </div>
                    <div className="ml-auto mt-1 h-1 w-20 overflow-hidden rounded-full bg-recessed">
                      <div
                        className={`h-full rounded-full ${
                          sku.current_stock < sku.rop ? "bg-garnet" : "bg-emerald"
                        }`}
                        style={{ width: `${coverPct}%` }}
                      />
                    </div>
                  </td>
                  <td className="tabular-telemetry px-3 py-3 text-right text-muted">
                    {sku.hourly_velocity.toFixed(1)}/h
                  </td>
                  <td className="tabular-telemetry px-3 py-3 text-right font-medium text-ink">
                    {sku.eoq} u
                  </td>
                  <td
                    className={`tabular-telemetry px-3 py-3 text-right font-semibold ${
                      sku.spoilage_burn_pct > 15 ? "text-garnet" : "text-ochre"
                    }`}
                  >
                    {sku.spoilage_burn_pct.toFixed(1)}%
                  </td>
                  <td className="px-3 py-3 text-muted">
                    <div className="font-medium text-ink">{sku.vendor_name}</div>
                    <div className="tabular-telemetry text-[11px]">
                      {sku.mean_lead_time_hrs.toFixed(1)}h ± {sku.lead_time_std_hrs.toFixed(1)}h
                    </div>
                  </td>
                  <td className="px-5 py-3 text-right">
                    <span
                      className={`inline-block rounded-full border px-2.5 py-0.5 font-mono text-[10px] font-semibold ${DECISION_BADGE[sku.status]}`}
                    >
                      {sku.status}
                    </span>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}
