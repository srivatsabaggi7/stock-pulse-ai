export type SLARisk = "OPTIMAL" | "WATCH" | "BREACH";
export type ReplenishmentDecision = "ORDER" | "WATCH" | "HOLD";

export interface HealthStatus {
  status: string;
  service: string;
  db_backend: string;
  timesfm_checkpoint: string;
  timesfm_weights_enabled: boolean;
  stores_count: number;
  skus_count: number;
  purchase_orders_count: number;
}

export interface WeatherSnapshot {
  source: string;
  latitude: number;
  longitude: number;
  current_temp_c: number;
  current_rain_mm: number;
  hourly: Array<{
    timestamp: string;
    temp_c: number;
    rain_mm: number;
  }>;
}

export interface DarkStoreHealth {
  store_id: string;
  name: string;
  zone: string;
  latitude: number;
  longitude: number;
  cold_storage_capacity: number;
  total_stock_on_hand: number;
  avg_spoilage_rate_pct: number;
  active_rain_mm: number;
  active_temp_c: number;
  is_match_night: boolean;
  sla_risk: SLARisk;
  skus_below_rop: number;
  total_skus: number;
}

export interface SKUMetricRow {
  sku_id: string;
  name: string;
  category: string;
  shelf_life_hours: number;
  unit_cost_inr: number;
  selling_price_inr: number;
  stockout_penalty_inr: number;
  vendor_id: string;
  vendor_name: string;
  mean_lead_time_hrs: number;
  lead_time_std_hrs: number;
  min_order_qty: number;
  reliability_score: number;
  current_stock: number;
  hourly_velocity: number;
  spoilage_burn_pct: number;
  rop: number;
  eoq: number;
  status: ReplenishmentDecision;
}

export interface CovariateOverrides {
  rain_mm: number | null;
  temp_c: number | null;
  is_match_night: boolean | null;
  is_payday: boolean | null;
  promo_pct: number | null;
}

export interface ForecastQuantileSeries {
  store_id: string;
  sku_id: string;
  sku_name: string;
  engine: string;
  horizon_hours: number;
  historical_timestamps: string[];
  historical_units: number[];
  timestamps: string[];
  p10: number[];
  p25: number[];
  p50: number[];
  p75: number[];
  p90: number[];
  quantiles_matrix: number[][];
  rop: number;
  eoq: number;
  current_stock: number;
  spoilage_risk_pct: number;
  applied_covariates: {
    rain_mm: number;
    temp_c: number;
    is_match_night: boolean;
    is_payday: boolean;
    promo_pct: number;
    weather_source: string;
  };
}

export interface IncidentEvidence {
  id: number;
  store_id: string;
  sku_id: string;
  event_date: string;
  summary: string;
  root_cause: string;
  similarity: number;
}

export interface SSEEventPayload {
  event_type: "node_start" | "node_complete" | "interrupt" | "completed" | "error";
  thread_id: string;
  run_id: string;
  node: string;
  status: string;
  latency_ms: number;
  message: string;
  evidence: IncidentEvidence[];
  data: Record<string, unknown>;
  timestamp: string;
}

export interface DraftPOItem {
  po_id: string;
  store_id: string;
  store_name: string;
  sku_id: string;
  sku_name: string;
  vendor_id: string;
  vendor_name: string;
  recommended_qty: number;
  approved_qty: number | null;
  unit_cost_inr: number;
  total_cost_inr: number;
  spoilage_risk_pct: number;
  stockout_risk_pct: number;
  rop: number;
  current_stock: number;
  shelf_life_hours: number;
  lead_time_hrs: number;
  decision: ReplenishmentDecision;
  reasoning: string;
  requires_hitl: boolean;
  hitl_reason: string | null;
  status: string;
}

export interface RunStartResponse {
  run_id: string;
  thread_id: string;
  status: string;
  sse_url: string;
}

export interface RunStateResponse {
  thread_id: string;
  run_id: string;
  status: "RUNNING" | "INTERRUPTED" | "COMPLETED" | "ERROR" | "NOT_FOUND";
  requires_hitl: boolean;
  interrupt_payload: {
    thread_id: string;
    run_id: string;
    reason: string;
    escalated_pos: DraftPOItem[];
    all_draft_pos: DraftPOItem[];
  } | null;
  draft_pos: DraftPOItem[];
  audit_log: Array<Record<string, unknown>>;
}

export interface HITLResumeItem {
  po_id: string;
  action: "APPROVE" | "EDIT" | "REJECT";
  approved_qty: number | null;
  note?: string;
}

export interface PurchaseOrderRecord {
  po_id: string;
  thread_id: string;
  store_id: string;
  sku_id: string;
  vendor_id: string;
  recommended_qty: number;
  approved_qty: number | null;
  total_cost_inr: number;
  spoilage_risk_pct: number;
  status: string;
  reasoning_trace: string;
  created_at: string;
  resolved_at: string | null;
}
