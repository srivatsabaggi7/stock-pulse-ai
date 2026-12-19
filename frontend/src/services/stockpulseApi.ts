import type {
  CovariateOverrides,
  DarkStoreHealth,
  ForecastQuantileSeries,
  HealthStatus,
  HITLResumeItem,
  IncidentEvidence,
  PurchaseOrderRecord,
  RunStartResponse,
  RunStateResponse,
  SKUMetricRow,
  WeatherSnapshot,
} from "../types/stockpulse";
import { demoEngine } from "./demoEngine";

const BASE = "/api/v1";
export const IS_DEMO_MODE = import.meta.env.VITE_DEMO_MODE === "true";

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${url}`, {
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
    ...init,
  });
  if (!res.ok) {
    const body = await res.text();
    throw new Error(`API ${res.status}: ${body || res.statusText}`);
  }
  return (await res.json()) as T;
}

export const stockpulseApi = {
  getHealth: () =>
    IS_DEMO_MODE ? demoEngine.getHealth() : requestJson<HealthStatus>("/health"),
  getWeather: () =>
    IS_DEMO_MODE ? demoEngine.getWeather() : requestJson<WeatherSnapshot>("/weather"),
  getStoresHealth: () =>
    IS_DEMO_MODE ? demoEngine.getStoresHealth() : requestJson<DarkStoreHealth[]>("/stores/health"),
  getStoreSkus: (storeId: string) =>
    IS_DEMO_MODE
      ? demoEngine.getStoreSkus(storeId)
      : requestJson<SKUMetricRow[]>(`/stores/${encodeURIComponent(storeId)}/skus`),
  simulateForecast: (
    storeId: string,
    skuId: string,
    horizonHours: number,
    covariates: CovariateOverrides
  ) =>
    IS_DEMO_MODE
      ? demoEngine.simulateForecast(storeId, skuId, horizonHours, covariates)
      : requestJson<ForecastQuantileSeries>("/forecast/simulate", {
          method: "POST",
          body: JSON.stringify({
            store_id: storeId,
            sku_id: skuId,
            horizon_hours: horizonHours,
            covariates,
          }),
        }),
  startRun: (
    targetStores: string[] | null,
    targetSkus: string[] | null,
    covariates: CovariateOverrides
  ) =>
    requestJson<RunStartResponse>("/runs/triage", {
      method: "POST",
      body: JSON.stringify({
        target_stores: targetStores,
        target_skus: targetSkus,
        covariate_overrides: covariates,
      }),
    }),
  getRunState: (threadId: string) =>
    requestJson<RunStateResponse>(`/runs/${encodeURIComponent(threadId)}`),
  resumeRun: (threadId: string, decisions: HITLResumeItem[], reviewer: string) =>
    IS_DEMO_MODE
      ? demoEngine.commitOrders(threadId, decisions)
      : requestJson<RunStateResponse>(`/runs/${encodeURIComponent(threadId)}/resume`, {
          method: "POST",
          body: JSON.stringify({ decisions, reviewer }),
        }),
  getOrders: (limit = 50) =>
    IS_DEMO_MODE
      ? demoEngine.getOrders(limit)
      : requestJson<PurchaseOrderRecord[]>(`/orders?limit=${limit}`),
  searchIncidents: (q?: string, storeId?: string) => {
    if (IS_DEMO_MODE) return demoEngine.searchIncidents(q, storeId);
    const params = new URLSearchParams();
    if (q) params.set("q", q);
    if (storeId) params.set("store_id", storeId);
    const qs = params.toString();
    return requestJson<IncidentEvidence[]>(`/incidents${qs ? `?${qs}` : ""}`);
  },
};
