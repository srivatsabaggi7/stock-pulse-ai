import { AlertTriangle, CloudRain, Flame, MapPin } from "lucide-react";
import type { DarkStoreHealth, SLARisk } from "../types/stockpulse";

interface DarkStoreMatrixProps {
  stores: DarkStoreHealth[];
  selectedStoreId: string;
  onSelectStore: (storeId: string) => void;
}

const SLA_STYLES: Record<SLARisk, string> = {
  OPTIMAL: "border-emerald/30 bg-emerald/12 text-emerald",
  WATCH: "border-ochre/35 bg-ochre/12 text-ochre",
  BREACH: "border-garnet/35 bg-garnet/12 text-garnet",
};

export function DarkStoreMatrix({
  stores,
  selectedStoreId,
  onSelectStore,
}: DarkStoreMatrixProps) {
  return (
    <section aria-label="Bengaluru Dark Store Health Matrix">
      <div className="mb-3 flex items-baseline justify-between">
        <h2 className="font-display text-base font-bold text-ink">
          Bengaluru Dark-Store Pulse
        </h2>
        <span className="tabular-telemetry text-xs text-muted">
          {stores.length} Micro-Fulfillment Nodes
        </span>
      </div>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {stores.map((store) => {
          const isSelected = store.store_id === selectedStoreId;
          const capacityPct = Math.min(
            100,
            Math.round((store.total_stock_on_hand / Math.max(1, store.cold_storage_capacity)) * 100)
          );

          return (
            <button
              key={store.store_id}
              type="button"
              onClick={() => onSelectStore(store.store_id)}
              className={`group relative flex flex-col justify-between rounded-xl border p-4 text-left transition-all ${
                isSelected
                  ? "border-plum bg-surface shadow-card ring-1 ring-plum/30"
                  : "border-hairline bg-surface/85 shadow-xs hover:border-muted/50 hover:bg-surface"
              }`}
            >
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <div className="flex items-center gap-1.5 text-[11px] text-muted">
                    <MapPin className={`h-3 w-3 shrink-0 ${isSelected ? "text-plum" : "text-emerald"}`} />
                    <span className="tabular-telemetry font-medium">{store.store_id}</span>
                  </div>
                  <div className="mt-1 truncate font-display text-sm font-bold text-ink">
                    {store.name}
                  </div>
                  <div className="truncate text-[11px] text-muted">{store.zone}</div>
                </div>

                <span
                  className={`shrink-0 rounded-full border px-2.5 py-0.5 font-mono text-[10px] font-semibold ${SLA_STYLES[store.sla_risk]}`}
                >
                  {store.sla_risk}
                </span>
              </div>

              <div className="mt-3.5">
                <div className="mb-1 flex items-center justify-between text-[11px] text-muted">
                  <span>Cold-Bay Load</span>
                  <span className="tabular-telemetry font-medium text-ink">{capacityPct}%</span>
                </div>
                <div className="h-1.5 w-full overflow-hidden rounded-full bg-recessed">
                  <div
                    className={`h-full rounded-full transition-all ${
                      store.sla_risk === "BREACH"
                        ? "bg-garnet"
                        : store.sla_risk === "WATCH"
                          ? "bg-ochre"
                          : "bg-emerald"
                    }`}
                    style={{ width: `${capacityPct}%` }}
                  />
                </div>
              </div>

              <div className="mt-3.5 grid grid-cols-3 gap-2 border-t border-hairline/80 pt-3 text-xs">
                <div>
                  <div className="whitespace-nowrap text-[10px] text-muted">On Hand</div>
                  <div className="tabular-telemetry mt-0.5 text-sm font-semibold text-ink">
                    {Math.round(store.total_stock_on_hand).toLocaleString("en-IN")}
                  </div>
                </div>
                <div>
                  <div className="whitespace-nowrap text-[10px] text-muted">Spoilage</div>
                  <div
                    className={`tabular-telemetry mt-0.5 text-sm font-semibold ${
                      store.avg_spoilage_rate_pct > 10 ? "text-ochre" : "text-emerald"
                    }`}
                  >
                    {store.avg_spoilage_rate_pct.toFixed(1)}%
                  </div>
                </div>
                <div>
                  <div className="whitespace-nowrap text-[10px] text-muted">Below ROP</div>
                  <div
                    className={`tabular-telemetry mt-0.5 text-sm font-semibold ${
                      store.skus_below_rop > 0 ? "text-garnet" : "text-ink"
                    }`}
                  >
                    {store.skus_below_rop}/{store.total_skus}
                  </div>
                </div>
              </div>

              <div className="mt-2.5 flex items-center gap-3 text-[11px] text-muted">
                <span className="inline-flex items-center gap-1 tabular-telemetry">
                  <CloudRain className="h-3 w-3 text-plum" />
                  {store.active_rain_mm.toFixed(1)}mm/h
                </span>
                <span className="tabular-telemetry">{store.active_temp_c.toFixed(1)}°C</span>
                {store.is_match_night && (
                  <span className="inline-flex items-center gap-1 font-semibold text-plum">
                    <Flame className="h-3 w-3" />
                    Match
                  </span>
                )}
                {store.sla_risk === "BREACH" && (
                  <span className="ml-auto inline-flex items-center gap-1 font-semibold text-garnet">
                    <AlertTriangle className="h-3 w-3" />
                    Escalate
                  </span>
                )}
              </div>
            </button>
          );
        })}
      </div>
    </section>
  );
}
