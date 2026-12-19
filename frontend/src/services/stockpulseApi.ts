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

const BASE = "/api/v1";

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
  getHealth: () => requestJson<HealthStatus>("/health"),
  getWeather: () => requestJson<WeatherSnapshot>("/weather"),
  getStoresHealth: () => requestJson<DarkStoreHealth[]>("/stores/health"),
  getStoreSkus: (storeId: string) =>
    requestJson<SKUMetricRow[]>(`/stores/${encodeURIComponent(storeId)}/skus`),
  simulateForecast: (
    storeId: string,
    skuId: string,
    horizonHours: number,
    covariates: CovariateOverrides
  ) =>
    requestJson<ForecastQuantileSeries>("/forecast/simulate", {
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
    requestJson<RunStartResponse>("/runs", {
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
    requestJson<RunStateResponse>(`/runs/${encodeURIComponent(threadId)}/resume`, {
      method: "POST",
      body: JSON.stringify({ decisions, reviewer }),
    }),
  getOrders: (limit = 50) =>
    requestJson<PurchaseOrderRecord[]>(`/orders?limit=${limit}`),
  searchIncidents: (q?: string, storeId?: string) => {
    const params = new URLSearchParams();
    if (q) params.set("q", q);
    if (storeId) params.set("store_id", storeId);
    const qs = params.toString();
    return requestJson<IncidentEvidence[]>(`/incidents${qs ? `?${qs}` : ""}`);
  },
};
