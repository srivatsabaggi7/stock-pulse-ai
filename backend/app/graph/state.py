"""LangGraph StockPulse-AI state definition."""

from __future__ import annotations

import operator
from typing import Annotated, Any, TypedDict


class StockPulseState(TypedDict, total=False):
    """Shared state persisted via AsyncPostgresSaver across HITL interrupts."""

    run_id: str
    thread_id: str
    batch_store_id: str
    target_stores: list[str]
    target_skus: list[str]
    covariate_overrides: dict[str, Any]
    weather_snapshot: dict[str, Any]
    anomalies: Annotated[list[dict[str, Any]], operator.add]
    historical_incidents: Annotated[list[dict[str, Any]], operator.add]
    forecasts: Annotated[list[dict[str, Any]], operator.add]
    optimization_plans: list[dict[str, Any]]
    draft_pos: list[dict[str, Any]]
    requires_hitl: bool
    hitl_decision: dict[str, Any]
    audit_log: Annotated[list[dict[str, Any]], operator.add]
