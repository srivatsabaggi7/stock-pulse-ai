import { useEffect, useRef } from "react";
import Plotly from "plotly.js/dist/plotly-cartesian.min.js";
import type { Config, Data, Layout } from "plotly.js";
import { RotateCcw, SlidersHorizontal, Sparkles } from "lucide-react";
import type { CovariateOverrides, ForecastQuantileSeries } from "../types/stockpulse";

interface QuantileFanChartProps {
  forecast: ForecastQuantileSeries | null;
  loading: boolean;
  horizonHours: number;
  onChangeHorizon: (hours: number) => void;
  covariates: CovariateOverrides;
  onChangeCovariates: (next: CovariateOverrides) => void;
  onResetCovariates: () => void;
}

export function QuantileFanChart({
  forecast,
  loading,
  horizonHours,
  onChangeHorizon,
  covariates,
  onChangeCovariates,
  onResetCovariates,
}: QuantileFanChartProps) {
  const chartRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const container = chartRef.current;
    if (!container || !forecast) return;

    const histX = forecast.historical_timestamps;
    const histY = forecast.historical_units;
    const futX = forecast.timestamps;
    const allX = [...histX, ...futX];

    const bridgeX = histX.length > 0 ? [histX[histX.length - 1], ...futX] : futX;
    const bridgeP50 =
      histY.length > 0 ? [histY[histY.length - 1], ...forecast.p50] : forecast.p50;

    const traces: Data[] = [
      {
        x: futX,
        y: forecast.p90,
        type: "scatter",
        mode: "lines",
        line: { width: 0, shape: "spline", smoothing: 0.45 },
        showlegend: false,
        hoverinfo: "skip",
      },
      {
        x: futX,
        y: forecast.p10,
        type: "scatter",
        mode: "lines",
        fill: "tonexty",
        fillcolor: "rgba(122, 46, 93, 0.10)",
        line: { width: 0, shape: "spline", smoothing: 0.45 },
        name: "P10–P90 Envelope",
        hovertemplate: "P10: %{y:.1f} u/h<extra></extra>",
      },
      {
        x: futX,
        y: forecast.p75,
        type: "scatter",
        mode: "lines",
        line: { width: 0, shape: "spline", smoothing: 0.45 },
        showlegend: false,
        hoverinfo: "skip",
      },
      {
        x: futX,
        y: forecast.p25,
        type: "scatter",
        mode: "lines",
        fill: "tonexty",
        fillcolor: "rgba(17, 106, 82, 0.18)",
        line: { width: 0, shape: "spline", smoothing: 0.45 },
        name: "P25–P75 IQR",
        hovertemplate: "P25: %{y:.1f} u/h<extra></extra>",
      },
      {
        x: histX,
        y: histY,
        type: "scatter",
        mode: "lines",
        name: "Historical Velocity",
        line: { color: "#456258", width: 2, shape: "spline", smoothing: 0.35 },
        hovertemplate: "%{y:.1f} u/h<extra>Actual</extra>",
      },
      {
        x: bridgeX,
        y: bridgeP50,
        type: "scatter",
        mode: "lines+markers",
        name: "TimesFM P50 Median",
        line: { color: "#116A52", width: 2.8, shape: "spline", smoothing: 0.45 },
        marker: { size: 4, color: "#116A52" },
        hovertemplate: "P50: %{y:.1f} u/h<extra></extra>",
      },
      {
        x: [allX[0], allX[allX.length - 1]],
        y: [forecast.rop, forecast.rop],
        type: "scatter",
        mode: "lines",
        name: `Dynamic ROP (${forecast.rop.toFixed(0)} u)`,
        line: { color: "#7A2E5D", width: 2, dash: "dash" },
        hoverinfo: "name",
      },
    ];

    const layout: Partial<Layout> = {
      paper_bgcolor: "#EBF1ED",
      plot_bgcolor: "#EBF1ED",
      margin: { l: 48, r: 18, t: 22, b: 38 },
      font: {
        family: '"JetBrains Mono", monospace',
        size: 11,
        color: "#456258",
      },
      xaxis: {
        gridcolor: "#D3DFD8",
        zerolinecolor: "#B6C6BE",
        tickformat: "%d %b %H:%M",
      },
      yaxis: {
        title: { text: "Units / Hr", font: { size: 11, color: "#456258" } },
        gridcolor: "#D3DFD8",
        zerolinecolor: "#B6C6BE",
      },
      legend: {
        orientation: "h",
        y: 1.14,
        x: 0,
        font: { size: 11, color: "#162C25" },
      },
      hovermode: "x unified",
      hoverlabel: {
        bgcolor: "#162C25",
        bordercolor: "#116A52",
        font: { color: "#EBF1ED", family: '"JetBrains Mono", monospace', size: 11 },
      },
    };

    const config: Partial<Config> = {
      displayModeBar: false,
      responsive: true,
    };

    void Plotly.react(container, traces, layout, config);

    const observer = new ResizeObserver(() => {
      Plotly.Plots.resize(container);
    });
    observer.observe(container);
    return () => observer.disconnect();
  }, [forecast]);

  const rainVal = covariates.rain_mm ?? forecast?.applied_covariates.rain_mm ?? 0;
  const promoVal = covariates.promo_pct ?? forecast?.applied_covariates.promo_pct ?? 0;
  const matchNight =
    covariates.is_match_night ?? forecast?.applied_covariates.is_match_night ?? false;
  const payday = covariates.is_payday ?? forecast?.applied_covariates.is_payday ?? false;

  return (
    <section className="overflow-hidden rounded-xl border border-hairline bg-surface shadow-card">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-hairline px-5 py-4">
        <div>
          <div className="flex flex-wrap items-center gap-2.5">
            <h2 className="font-display text-lg font-bold text-ink">
              {forecast ? forecast.sku_name : "TimesFM 3.0 Quantile Trajectory"}
            </h2>
            <span className="rounded-full border border-emerald/25 bg-emerald/10 px-2.5 py-0.5 font-mono text-[10px] font-semibold text-emerald">
              {forecast?.engine ?? "timesfm-3.0"}
            </span>
          </div>

          {forecast && (
            <div className="mt-2 flex flex-wrap items-center gap-2 text-xs">
              <span className="rounded-md bg-recessed/70 px-2.5 py-1 text-muted">
                On Hand{" "}
                <strong className="tabular-telemetry text-ink">
                  {forecast.current_stock.toFixed(0)} u
                </strong>
              </span>
              <span className="rounded-md bg-plum/10 px-2.5 py-1 text-plum">
                Dynamic ROP{" "}
                <strong className="tabular-telemetry">{forecast.rop.toFixed(1)} u</strong>
              </span>
              <span className="rounded-md bg-recessed/70 px-2.5 py-1 text-muted">
                Capped EOQ{" "}
                <strong className="tabular-telemetry text-ink">{forecast.eoq} u</strong>
              </span>
              <span
                className={`rounded-md px-2.5 py-1 ${
                  forecast.spoilage_risk_pct > 15
                    ? "bg-garnet/12 text-garnet"
                    : "bg-ochre/12 text-ochre"
                }`}
              >
                Spoilage Risk{" "}
                <strong className="tabular-telemetry">
                  {forecast.spoilage_risk_pct.toFixed(1)}%
                </strong>
              </span>
            </div>
          )}
        </div>

        <div className="flex items-center gap-1 rounded-lg border border-hairline bg-recessed/80 p-1 text-xs">
          {[12, 24, 48].map((h) => (
            <button
              key={h}
              type="button"
              onClick={() => onChangeHorizon(h)}
              className={`tabular-telemetry rounded-md px-3 py-1 font-semibold transition-all ${
                horizonHours === h
                  ? "bg-emerald text-surface shadow-xs"
                  : "text-muted hover:text-ink"
              }`}
            >
              +{h}h
            </button>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12">
        <div className="relative min-h-[340px] p-3 lg:col-span-8 xl:col-span-9">
          {loading && (
            <div className="absolute right-5 top-5 z-10 rounded-full border border-emerald/30 bg-surface/95 px-3 py-1 font-mono text-[11px] font-semibold text-emerald shadow-xs">
              Simulating quantiles...
            </div>
          )}
          <div ref={chartRef} className="h-[340px] w-full" />
        </div>

        <aside className="border-t border-hairline bg-recessed/45 p-5 lg:col-span-4 lg:border-l lg:border-t-0 xl:col-span-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-1.5 font-display text-sm font-bold text-ink">
              <SlidersHorizontal className="h-4 w-4 text-plum" />
              <span>Covariate Simulator</span>
            </div>
            <button
              type="button"
              onClick={onResetCovariates}
              className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-[11px] font-medium text-muted transition-colors hover:bg-recessed hover:text-ink"
            >
              <RotateCcw className="h-3 w-3" />
              Reset
            </button>
          </div>

          <div className="mt-3 flex flex-wrap gap-1.5">
            <button
              type="button"
              onClick={() =>
                onChangeCovariates({
                  ...covariates,
                  rain_mm: 12,
                  is_match_night: false,
                  promo_pct: 0,
                })
              }
              className="inline-flex items-center gap-1 rounded-full border border-hairline bg-surface px-2.5 py-1 text-[11px] font-medium text-ink hover:border-emerald"
            >
              <Sparkles className="h-3 w-3 text-emerald" />
              Monsoon Squall
            </button>
            <button
              type="button"
              onClick={() =>
                onChangeCovariates({
                  ...covariates,
                  rain_mm: 0,
                  is_match_night: true,
                  promo_pct: 15,
                })
              }
              className="inline-flex items-center gap-1 rounded-full border border-hairline bg-surface px-2.5 py-1 text-[11px] font-medium text-ink hover:border-plum"
            >
              <Sparkles className="h-3 w-3 text-plum" />
              Match Night
            </button>
          </div>

          <div className="mt-5 space-y-4 text-xs">
            <div>
              <div className="mb-1.5 flex justify-between text-muted">
                <label htmlFor="cov-rain" className="font-medium">
                  Rain Intensity
                </label>
                <span className="tabular-telemetry font-semibold text-plum">
                  {rainVal.toFixed(1)} mm/h
                </span>
              </div>
              <input
                id="cov-rain"
                type="range"
                min={0}
                max={25}
                step={0.5}
                value={rainVal}
                onChange={(e) =>
                  onChangeCovariates({
                    ...covariates,
                    rain_mm: Number(e.target.value),
                  })
                }
                className="stockpulse-range accent-plum w-full"
              />
            </div>

            <div>
              <div className="mb-1.5 flex justify-between text-muted">
                <label htmlFor="cov-promo" className="font-medium">
                  App Flash Promo
                </label>
                <span className="tabular-telemetry font-semibold text-emerald">
                  {promoVal.toFixed(0)}%
                </span>
              </div>
              <input
                id="cov-promo"
                type="range"
                min={0}
                max={40}
                step={5}
                value={promoVal}
                onChange={(e) =>
                  onChangeCovariates({
                    ...covariates,
                    promo_pct: Number(e.target.value),
                  })
                }
                className="stockpulse-range w-full"
              />
            </div>

            <div className="space-y-2.5 border-t border-hairline pt-4">
              <button
                type="button"
                role="switch"
                aria-checked={matchNight}
                onClick={() =>
                  onChangeCovariates({
                    ...covariates,
                    is_match_night: !matchNight,
                  })
                }
                className="flex w-full items-center justify-between rounded-lg border border-hairline/70 bg-surface/70 px-3 py-2 text-left transition-colors hover:bg-surface"
              >
                <span className="font-medium text-ink">IPL Match Night</span>
                <span
                  className={`relative inline-flex h-5 w-9 shrink-0 items-center rounded-full transition-colors ${
                    matchNight ? "bg-plum" : "bg-hairline"
                  }`}
                >
                  <span
                    className={`inline-block h-3.5 w-3.5 transform rounded-full bg-surface transition-transform ${
                      matchNight ? "translate-x-4.5" : "translate-x-1"
                    }`}
                  />
                </span>
              </button>

              <button
                type="button"
                role="switch"
                aria-checked={payday}
                onClick={() =>
                  onChangeCovariates({
                    ...covariates,
                    is_payday: !payday,
                  })
                }
                className="flex w-full items-center justify-between rounded-lg border border-hairline/70 bg-surface/70 px-3 py-2 text-left transition-colors hover:bg-surface"
              >
                <span className="font-medium text-ink">Bengaluru Payday Surge</span>
                <span
                  className={`relative inline-flex h-5 w-9 shrink-0 items-center rounded-full transition-colors ${
                    payday ? "bg-emerald" : "bg-hairline"
                  }`}
                >
                  <span
                    className={`inline-block h-3.5 w-3.5 transform rounded-full bg-surface transition-transform ${
                      payday ? "translate-x-4.5" : "translate-x-1"
                    }`}
                  />
                </span>
              </button>
            </div>

            {forecast && (
              <div className="border-t border-hairline pt-3 text-[11px] text-muted">
                Feed:{" "}
                <span className="tabular-telemetry font-semibold text-ink">
                  {forecast.applied_covariates.weather_source}
                </span>
              </div>
            )}
          </div>
        </aside>
      </div>
    </section>
  );
}
