import { Activity, CloudRain, Cpu, Database, Play } from "lucide-react";
import type { HealthStatus, WeatherSnapshot } from "../types/stockpulse";

interface TopTelemetryRibbonProps {
  activeView: "terminal" | "audit";
  onChangeView: (view: "terminal" | "audit") => void;
  health: HealthStatus | null;
  weather: WeatherSnapshot | null;
  isRunning: boolean;
  onStartRun: () => void;
}

export function TopTelemetryRibbon({
  activeView,
  onChangeView,
  health,
  weather,
  isRunning,
  onStartRun,
}: TopTelemetryRibbonProps) {
  return (
    <header className="sticky top-0 z-30 border-b border-hairline bg-surface/90 backdrop-blur-md">
      <div className="mx-auto flex max-w-[1680px] flex-wrap items-center justify-between gap-3 px-4 py-3 lg:px-6">
        <div className="flex items-center gap-6">
          <div className="flex items-center gap-3">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-emerald text-surface shadow-xs">
              <span className="h-2.5 w-2.5 rounded-sm bg-surface" />
            </span>
            <div>
              <div className="flex items-center gap-2">
                <span className="font-display text-lg font-bold tracking-tight text-ink">
                  StockPulse AI
                </span>
                <span className="rounded-full border border-emerald/25 bg-emerald/10 px-2 py-0.5 font-mono text-[10px] font-semibold text-emerald">
                  BLR OPS
                </span>
              </div>
              <p className="hidden text-[11px] text-muted sm:block">
                Dark-Store Inventory Intelligence & Autonomous Replenishment
              </p>
            </div>
          </div>

          <nav className="flex items-center rounded-lg border border-hairline bg-recessed/80 p-1 text-xs">
            <button
              type="button"
              onClick={() => onChangeView("terminal")}
              className={`rounded-md px-3.5 py-1.5 font-semibold transition-all ${
                activeView === "terminal"
                  ? "bg-surface text-ink shadow-xs"
                  : "text-muted hover:text-ink"
              }`}
            >
              Dispatch Terminal
            </button>
            <button
              type="button"
              onClick={() => onChangeView("audit")}
              className={`rounded-md px-3.5 py-1.5 font-semibold transition-all ${
                activeView === "audit"
                  ? "bg-surface text-ink shadow-xs"
                  : "text-muted hover:text-ink"
              }`}
            >
              Order Ledger & Memory
            </button>
          </nav>
        </div>

        <div className="flex flex-wrap items-center gap-3 text-xs">
          <div className="hidden items-center gap-4 rounded-lg border border-hairline bg-recessed/55 px-3.5 py-2 text-muted xl:flex">
            <span className="flex items-center gap-1.5">
              <CloudRain className="h-3.5 w-3.5 text-plum" />
              <span>Bengaluru</span>
              <span className="tabular-telemetry font-semibold text-ink">
                {weather
                  ? `${weather.current_rain_mm.toFixed(1)}mm/h · ${weather.current_temp_c.toFixed(1)}°C`
                  : "Loading"}
              </span>
            </span>
            <span className="h-3.5 w-px bg-hairline" />
            <span className="flex items-center gap-1.5">
              <Cpu className="h-3.5 w-3.5 text-emerald" />
              <span>TimesFM 3.0</span>
              <span className="tabular-telemetry font-semibold text-ink">
                {health?.timesfm_weights_enabled ? "PyTorch" : "Covariate Quantile"}
              </span>
            </span>
            <span className="h-3.5 w-px bg-hairline" />
            <span className="flex items-center gap-1.5">
              <Database className="h-3.5 w-3.5 text-muted" />
              <span className="tabular-telemetry font-semibold text-ink">
                {health?.db_backend ?? "connecting"}
              </span>
            </span>
          </div>

          <button
            type="button"
            disabled={isRunning}
            onClick={onStartRun}
            className="inline-flex items-center gap-2 rounded-lg bg-emerald px-4 py-2.5 font-display text-xs font-semibold text-surface shadow-xs transition-all hover:bg-emerald/90 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {isRunning ? (
              <>
                <Activity className="h-3.5 w-3.5 animate-pulse" />
                <span>Executing Graph</span>
              </>
            ) : (
              <>
                <Play className="h-3.5 w-3.5 fill-current" />
                <span>Run Replenishment</span>
              </>
            )}
          </button>
        </div>
      </div>
    </header>
  );
}
