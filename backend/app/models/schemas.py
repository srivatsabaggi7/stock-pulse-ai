"""Strict Pydantic v2 schemas for StockPulse-AI API, TimesFM 3.0, and LangGraph SSE."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class CovariateOverrides(BaseModel):
    """Dynamic what-if covariates for TimesFM 3.0 simulation and autonomous runs."""

    rain_mm: float | None = Field(default=None, ge=0.0, le=100.0)
    temp_c: float | None = Field(default=None, ge=10.0, le=45.0)
    is_match_night: bool | None = None
    is_payday: bool | None = None
    promo_pct: float | None = Field(default=None, ge=0.0, le=80.0)


class DarkStoreHealth(BaseModel):
    """Aggregated operational health snapshot for one Bengaluru dark store."""

    store_id: str
    name: str
    zone: str
    latitude: float
    longitude: float
    cold_storage_capacity: int
    total_stock_on_hand: float
    avg_spoilage_rate_pct: float
    active_rain_mm: float
    active_temp_c: float
    is_match_night: bool
    sla_risk: Literal["OPTIMAL", "WATCH", "BREACH"]
    skus_below_rop: int
    total_skus: int


class SKUMetricRow(BaseModel):
    """Detailed SKU telemetry & optimization metrics for a dark store."""

    sku_id: str
    name: str
    category: str
    shelf_life_hours: int
    unit_cost_inr: float
    selling_price_inr: float
    stockout_penalty_inr: float
    vendor_id: str
    vendor_name: str
    mean_lead_time_hrs: float
    lead_time_std_hrs: float
    min_order_qty: int
    reliability_score: float
    current_stock: float
    hourly_velocity: float
    spoilage_burn_pct: float
    rop: float
    eoq: int
    status: Literal["ORDER", "WATCH", "HOLD"]


class ForecastSimulateRequest(BaseModel):
    """Request to compute/simulate P10-P90 quantile trajectories."""

    store_id: str
    sku_id: str
    horizon_hours: int = Field(default=24, ge=6, le=72)
    covariates: CovariateOverrides = Field(default_factory=CovariateOverrides)


class ForecastQuantileSeries(BaseModel):
    """TimesFM 3.0 P10-P90 quantile fan output + historical context."""

    store_id: str
    sku_id: str
    sku_name: str
    engine: str
    horizon_hours: int
    historical_timestamps: list[str]
    historical_units: list[float]
    timestamps: list[str]
    p10: list[float]
    p25: list[float]
    p50: list[float]
    p75: list[float]
    p90: list[float]
    quantiles_matrix: list[list[float]]
    rop: float
    eoq: int
    current_stock: float
    spoilage_risk_pct: float
    applied_covariates: dict[str, Any]


class RunStartRequest(BaseModel):
    """Payload to start an autonomous LangGraph replenishment run."""

    target_stores: list[str] | None = None
    target_skus: list[str] | None = None
    covariate_overrides: CovariateOverrides | None = None


class RunStartResponse(BaseModel):
    """Response returned when launching a LangGraph replenishment thread."""

    run_id: str
    thread_id: str
    status: str
    sse_url: str


class DraftPOItem(BaseModel):
    """Draft Purchase Order evaluated by the policy gate."""

    po_id: str
    store_id: str
    store_name: str
    sku_id: str
    sku_name: str
    vendor_id: str
    vendor_name: str
    recommended_qty: int
    approved_qty: int | None = None
    unit_cost_inr: float
    total_cost_inr: float
    spoilage_risk_pct: float
    stockout_risk_pct: float
    rop: float
    current_stock: float
    shelf_life_hours: int
    lead_time_hrs: float
    decision: Literal["ORDER", "WATCH", "HOLD"]
    reasoning: str
    requires_hitl: bool
    hitl_reason: str | None = None
    status: str


class HITLResumeItem(BaseModel):
    """Single PO decision submitted from the HITL approval drawer."""

    po_id: str
    action: Literal["APPROVE", "EDIT", "REJECT"]
    approved_qty: int | None = Field(default=None, ge=0)
    note: str | None = None


class HITLResumeRequest(BaseModel):
    """Payload for POST /api/v1/runs/{thread_id}/resume."""

    decisions: list[HITLResumeItem]
    reviewer: str = "Ops Commander (Bengaluru)"


class SSEEventPayload(BaseModel):
    """Structured SSE frame emitted during LangGraph execution."""

    event_type: Literal["node_start", "node_complete", "interrupt", "completed", "error"]
    thread_id: str
    run_id: str
    node: str
    status: str
    latency_ms: float = 0.0
    message: str
    evidence: list[dict[str, Any]] = Field(default_factory=list)
    data: dict[str, Any] = Field(default_factory=dict)
    timestamp: str


class PurchaseOrderRecord(BaseModel):
    """Persisted PO record returned by audit & history endpoints."""

    po_id: str
    thread_id: str
    store_id: str
    sku_id: str
    vendor_id: str
    recommended_qty: int
    approved_qty: int | None
    total_cost_inr: float
    spoilage_risk_pct: float
    status: str
    reasoning_trace: str
    created_at: datetime
    resolved_at: datetime | None


class RunStateResponse(BaseModel):
    """Current checkpointed state snapshot for a LangGraph thread."""

    thread_id: str
    run_id: str
    status: Literal["RUNNING", "INTERRUPTED", "COMPLETED", "ERROR", "NOT_FOUND"]
    requires_hitl: bool = False
    interrupt_payload: dict[str, Any] | None = None
    draft_pos: list[DraftPOItem] = Field(default_factory=list)
    audit_log: list[dict[str, Any]] = Field(default_factory=list)


class LegacyDecisionRunRequest(BaseModel):
    """Backwards-compatible payload for legacy /api/decision/run callers."""

    sku: str
    store_id: str = "BLR-KRM-01"
    current_stock: float | None = None
    lead_time_days: float | None = None
    service_level: float = 0.95
