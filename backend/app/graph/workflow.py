"""LangGraph 8-node StockPulse-AI replenishment orchestrator with Send fan-out & HITL interrupt."""

from __future__ import annotations

import logging
import time
import uuid
from datetime import UTC, date, datetime
from typing import Any

from langgraph.graph import END, START, StateGraph
from langgraph.types import Send, interrupt
from sqlalchemy import desc, select

from backend.app.core.config import get_settings
from backend.app.db.models import (
    SKU,
    DarkStore,
    IncidentPostmortem,
    InventoryTimeseries,
    PurchaseOrder,
)
from backend.app.db.session import db_manager, embed_text_384
from backend.app.graph.state import StockPulseState
from backend.app.models.schemas import CovariateOverrides
from backend.app.services.run_bus import run_event_bus
from backend.app.tools.telemetry_tools import (
    detect_rolling_zscore_anomaly,
    find_pgvector_incidents,
    load_store_sku_context,
    run_sku_forecast_and_optimize,
)
from data.open_meteo import BengaluruWeatherSnapshot, fetch_bengaluru_weather

logger = logging.getLogger(__name__)


async def _emit(
    state: StockPulseState,
    event_type: Any,
    node: str,
    status: str,
    message: str,
    latency_ms: float = 0.0,
    evidence: list[dict[str, Any]] | None = None,
    data: dict[str, Any] | None = None,
) -> None:
    await run_event_bus.publish(
        thread_id=state["thread_id"],
        run_id=state["run_id"],
        event_type=event_type,
        node=node,
        status=status,
        latency_ms=latency_ms,
        message=message,
        evidence=evidence,
        data=data,
    )


async def supervisor_router(state: StockPulseState) -> dict[str, Any]:
    """1. Validate store/SKU scope and fetch live Open-Meteo Bengaluru weather covariates."""
    t0 = time.perf_counter()
    await _emit(
        state,
        "node_start",
        "supervisor_router",
        "running",
        "Validating Bengaluru dark-store scope and fetching Open-Meteo live covariates.",
    )

    if db_manager.session_factory is None:
        raise RuntimeError("DatabaseManager is not initialized")

    async with db_manager.session_factory() as session:
        all_stores = (await session.execute(select(DarkStore.store_id))).scalars().all()
        all_skus = (await session.execute(select(SKU.sku_id))).scalars().all()

    target_stores = [s for s in (state.get("target_stores") or list(all_stores)) if s in all_stores]
    if not target_stores:
        target_stores = list(all_stores)

    target_skus = [k for k in (state.get("target_skus") or list(all_skus)) if k in all_skus]
    if not target_skus:
        target_skus = list(all_skus)

    weather = await fetch_bengaluru_weather(forecast_hours=24)
    latency_ms = (time.perf_counter() - t0) * 1000.0
    overrides = state.get("covariate_overrides") or {}
    eff_rain = overrides.get("rain_mm") if overrides.get("rain_mm") is not None else weather["current_rain_mm"]
    eff_temp = overrides.get("temp_c") if overrides.get("temp_c") is not None else weather["current_temp_c"]

    audit_entry = {
        "node": "supervisor_router",
        "latency_ms": round(latency_ms, 1),
        "stores": target_stores,
        "skus": target_skus,
        "weather_source": weather["source"],
    }
    await _emit(
        state,
        "node_complete",
        "supervisor_router",
        "completed",
        f"Scoped {len(target_stores)} dark stores × {len(target_skus)} SKUs "
        f"({weather['source']}: {eff_rain:.1f}mm/hr rain, {eff_temp:.1f}°C). Dispatching parallel batches.",
        latency_ms=latency_ms,
        data={"target_stores": target_stores, "target_skus": target_skus, "weather": weather},
    )
    return {
        "target_stores": target_stores,
        "target_skus": target_skus,
        "weather_snapshot": dict(weather),
        "audit_log": [audit_entry],
    }


def route_store_batches(state: StockPulseState) -> list[Send]:
    """Fan out anomaly + pgvector incident retrieval across target dark stores via Send."""
    stores = state.get("target_stores", [])
    return [
        Send(
            "anomaly_memory_detective",
            {
                **state,
                "batch_store_id": store_id,
            },
        )
        for store_id in stores
    ]


async def anomaly_memory_detective(state: StockPulseState) -> dict[str, Any]:
    """2. Compute rolling Z-scores in Postgres and query pgvector incident postmortems."""
    t0 = time.perf_counter()
    store_id = state.get("batch_store_id") or (state.get("target_stores") or ["BLR-KRM-01"])[0]
    target_skus = state.get("target_skus") or []
    weather = state.get("weather_snapshot") or {}
    overrides = state.get("covariate_overrides") or {}
    rain_mm = float(
        overrides["rain_mm"]
        if overrides.get("rain_mm") is not None
        else weather.get("current_rain_mm", 0.0)
    )
    is_match = bool(overrides.get("is_match_night", False))

    await _emit(
        state,
        "node_start",
        "anomaly_memory_detective",
        "running",
        f"[{store_id}] Computing rolling Z-score velocity spikes & pgvector incident recall.",
    )

    if db_manager.session_factory is None:
        raise RuntimeError("DatabaseManager is not initialized")

    store_anomalies: list[dict[str, Any]] = []
    store_incidents: list[dict[str, Any]] = []
    seen_incident_ids: set[int] = set()

    async with db_manager.session_factory() as session:
        for sku_id in target_skus:
            rows_desc = (
                await session.execute(
                    select(InventoryTimeseries.units_sold)
                    .where(
                        InventoryTimeseries.store_id == store_id,
                        InventoryTimeseries.sku_id == sku_id,
                    )
                    .order_by(desc(InventoryTimeseries.timestamp))
                    .limit(72)
                )
            ).scalars().all()
            units = list(reversed([float(u) for u in rows_desc]))
            z_info = detect_rolling_zscore_anomaly(units)
            if z_info["is_anomaly"] or rain_mm >= 4.0 or is_match:
                incidents = await find_pgvector_incidents(
                    session=session,
                    store_id=store_id,
                    rain_mm=rain_mm,
                    is_match_night=is_match,
                    sku_id=sku_id,
                )
                for inc in incidents:
                    if inc["id"] not in seen_incident_ids:
                        seen_incident_ids.add(inc["id"])
                        store_incidents.append(inc)
            store_anomalies.append(
                {
                    "store_id": store_id,
                    "sku_id": sku_id,
                    **z_info,
                }
            )

    latency_ms = (time.perf_counter() - t0) * 1000.0
    spike_count = sum(1 for a in store_anomalies if a["is_anomaly"])
    await _emit(
        state,
        "node_complete",
        "anomaly_memory_detective",
        "completed",
        f"[{store_id}] Scanned {len(store_anomalies)} series ({spike_count} Z-score spikes); "
        f"retrieved {len(store_incidents)} pgvector incident precedents.",
        latency_ms=latency_ms,
        evidence=store_incidents[:3],
        data={"store_id": store_id, "spikes": spike_count},
    )
    return {
        "anomalies": store_anomalies,
        "historical_incidents": store_incidents,
        "audit_log": [
            {
                "node": "anomaly_memory_detective",
                "store_id": store_id,
                "latency_ms": round(latency_ms, 1),
                "spikes": spike_count,
                "incidents_found": len(store_incidents),
            }
        ],
    }


async def timesfm_forecaster(state: StockPulseState) -> dict[str, Any]:
    """3. Execute covariate-aware TimesFM 3.0 forecasting across scoped store-SKU pairs."""
    t0 = time.perf_counter()
    await _emit(
        state,
        "node_start",
        "timesfm_forecaster",
        "running",
        "Running TimesFM 3.0 multivariate covariate forecasting (P10-P90 deciles).",
    )

    if db_manager.session_factory is None:
        raise RuntimeError("DatabaseManager is not initialized")

    settings = get_settings()
    weather: BengaluruWeatherSnapshot = state.get("weather_snapshot")  # type: ignore[assignment]
    ov = CovariateOverrides(**(state.get("covariate_overrides") or {}))
    stores = state.get("target_stores") or []
    skus = state.get("target_skus") or []

    forecast_records: list[dict[str, Any]] = []
    engine_used = "timesfm3-statistical-fallback"

    async with db_manager.session_factory() as session:
        for store_id in stores:
            for sku_id in skus:
                ctx = await load_store_sku_context(
                    session=session,
                    store_id=store_id,
                    sku_id=sku_id,
                    context_hours=settings.default_context_hrs,
                )
                q_res, opt, hist_ts, fut_ts, applied_cov = run_sku_forecast_and_optimize(
                    ctx=ctx,
                    weather=weather,
                    horizon_hours=settings.default_forecast_horizon_hrs,
                    overrides=ov,
                )
                engine_used = q_res.engine
                store_obj: DarkStore = ctx["store"]
                sku_obj: SKU = ctx["sku"]
                vendor_obj = ctx["vendor"]
                rows = ctx["timeseries"]

                forecast_records.append(
                    {
                        "store_id": store_id,
                        "store_name": store_obj.name,
                        "sku_id": sku_id,
                        "sku_name": sku_obj.name,
                        "category": sku_obj.category,
                        "shelf_life_hours": sku_obj.shelf_life_hours,
                        "unit_cost_inr": sku_obj.unit_cost_inr,
                        "selling_price_inr": sku_obj.selling_price_inr,
                        "stockout_penalty_inr": sku_obj.stockout_penalty_inr,
                        "vendor_id": vendor_obj.vendor_id,
                        "vendor_name": vendor_obj.vendor_name,
                        "mean_lead_time_hrs": vendor_obj.mean_lead_time_hrs,
                        "lead_time_std_hrs": vendor_obj.lead_time_std_hrs,
                        "min_order_qty": vendor_obj.min_order_qty,
                        "current_stock": float(rows[-1].stock_on_hand),
                        "engine": q_res.engine,
                        "p10": q_res.p10,
                        "p25": q_res.p25,
                        "p50": q_res.p50,
                        "p75": q_res.p75,
                        "p90": q_res.p90,
                        "applied_covariates": applied_cov,
                        "future_timestamps": fut_ts,
                        "historical_timestamps": hist_ts,
                        # Keep pre-computed optimization metrics attached for optimizer node
                        "_pre_opt": {
                            "rop": opt.rop,
                            "safety_stock": opt.safety_stock,
                            "eoq": opt.eoq,
                            "recommended_qty": opt.recommended_qty,
                            "spoilage_risk_pct": opt.spoilage_risk_pct,
                            "stockout_risk_pct": opt.stockout_risk_pct,
                            "critical_fractile": opt.critical_fractile,
                            "decision": opt.decision,
                            "reasoning": opt.reasoning,
                        },
                    }
                )

    latency_ms = (time.perf_counter() - t0) * 1000.0
    await _emit(
        state,
        "node_complete",
        "timesfm_forecaster",
        "completed",
        f"Generated 24h P10-P90 quantile trajectories for {len(forecast_records)} store-SKU series via {engine_used}.",
        latency_ms=latency_ms,
        data={"series_count": len(forecast_records), "engine": engine_used},
    )
    return {
        "forecasts": forecast_records,
        "audit_log": [
            {
                "node": "timesfm_forecaster",
                "latency_ms": round(latency_ms, 1),
                "series_count": len(forecast_records),
                "engine": engine_used,
            }
        ],
    }


async def perishability_risk_optimizer(state: StockPulseState) -> dict[str, Any]:
    """4. Compute stochastic ROP, perishability-capped EOQ, and Newsvendor risk tradeoffs."""
    t0 = time.perf_counter()
    await _emit(
        state,
        "node_start",
        "perishability_risk_optimizer",
        "running",
        "Optimizing stochastic ROP, shelf-life capped EOQ, and spoilage-vs-stockout fractiles.",
    )

    forecasts = state.get("forecasts") or []
    plans: list[dict[str, Any]] = []
    for fc in forecasts:
        pre = fc["_pre_opt"]
        plans.append(
            {
                "store_id": fc["store_id"],
                "store_name": fc["store_name"],
                "sku_id": fc["sku_id"],
                "sku_name": fc["sku_name"],
                "vendor_id": fc["vendor_id"],
                "vendor_name": fc["vendor_name"],
                "shelf_life_hours": fc["shelf_life_hours"],
                "lead_time_hrs": fc["mean_lead_time_hrs"],
                "unit_cost_inr": fc["unit_cost_inr"],
                "current_stock": fc["current_stock"],
                **pre,
            }
        )

    order_count = sum(1 for p in plans if p["decision"] == "ORDER")
    latency_ms = (time.perf_counter() - t0) * 1000.0
    await _emit(
        state,
        "node_complete",
        "perishability_risk_optimizer",
        "completed",
        f"Evaluated {len(plans)} SKU plans: {order_count} below stochastic ROP requiring replenishment.",
        latency_ms=latency_ms,
        data={"total_plans": len(plans), "orders_flagged": order_count},
    )
    return {
        "optimization_plans": plans,
        "audit_log": [
            {
                "node": "perishability_risk_optimizer",
                "latency_ms": round(latency_ms, 1),
                "orders_flagged": order_count,
            }
        ],
    }


async def decision_synthesizer(state: StockPulseState) -> dict[str, Any]:
    """5. Classify SKUs into ORDER/WATCH/HOLD and evaluate HITL policy gate criteria."""
    t0 = time.perf_counter()
    await _emit(
        state,
        "node_start",
        "decision_synthesizer",
        "running",
        "Synthesizing draft Purchase Orders and evaluating policy gate thresholds.",
    )

    settings = get_settings()
    plans = state.get("optimization_plans") or []
    incidents = state.get("historical_incidents") or []
    anomalies = state.get("anomalies") or []
    anomaly_map = {(a["store_id"], a["sku_id"]): a for a in anomalies}

    draft_pos: list[dict[str, Any]] = []
    requires_hitl = False

    for plan in plans:
        if plan["decision"] != "ORDER" or plan["recommended_qty"] <= 0:
            continue

        total_cost_inr = round(float(plan["recommended_qty"]) * float(plan["unit_cost_inr"]), 2)
        spoilage_risk = float(plan["spoilage_risk_pct"])
        hitl_reasons: list[str] = []
        if total_cost_inr > settings.hitl_po_threshold_inr:
            hitl_reasons.append(f"PO value ₹{total_cost_inr:,.0f} > ₹{settings.hitl_po_threshold_inr:,.0f}")
        if spoilage_risk > settings.hitl_spoilage_threshold_pct:
            hitl_reasons.append(f"Spoilage risk {spoilage_risk:.1f}% > {settings.hitl_spoilage_threshold_pct:.0f}%")

        po_requires_hitl = len(hitl_reasons) > 0
        if po_requires_hitl:
            requires_hitl = True

        anom = anomaly_map.get((plan["store_id"], plan["sku_id"]))
        anom_note = (
            f" Z-score velocity spike {anom['z_score']}σ detected."
            if anom and anom.get("is_anomaly")
            else ""
        )
        inc_note = (
            f" Matched {len(incidents)} historical incident(s) in pgvector."
            if incidents
            else ""
        )

        draft_pos.append(
            {
                "po_id": f"PO-{plan['store_id'].split('-')[1]}-{uuid.uuid4().hex[:6].upper()}",
                "store_id": plan["store_id"],
                "store_name": plan["store_name"],
                "sku_id": plan["sku_id"],
                "sku_name": plan["sku_name"],
                "vendor_id": plan["vendor_id"],
                "vendor_name": plan["vendor_name"],
                "recommended_qty": int(plan["recommended_qty"]),
                "approved_qty": None if po_requires_hitl else int(plan["recommended_qty"]),
                "unit_cost_inr": float(plan["unit_cost_inr"]),
                "total_cost_inr": total_cost_inr,
                "spoilage_risk_pct": spoilage_risk,
                "stockout_risk_pct": float(plan["stockout_risk_pct"]),
                "rop": float(plan["rop"]),
                "current_stock": float(plan["current_stock"]),
                "shelf_life_hours": int(plan["shelf_life_hours"]),
                "lead_time_hrs": float(plan["lead_time_hrs"]),
                "decision": plan["decision"],
                "reasoning": f"{plan['reasoning']}{anom_note}{inc_note}",
                "requires_hitl": po_requires_hitl,
                "hitl_reason": " · ".join(hitl_reasons) if hitl_reasons else None,
                "status": "PENDING_HITL" if po_requires_hitl else "AUTO_APPROVED",
            }
        )

    latency_ms = (time.perf_counter() - t0) * 1000.0
    hitl_count = sum(1 for d in draft_pos if d["requires_hitl"])
    await _emit(
        state,
        "node_complete",
        "decision_synthesizer",
        "completed",
        f"Synthesized {len(draft_pos)} draft POs ({hitl_count} escalated to Policy Gate HITL).",
        latency_ms=latency_ms,
        data={"draft_po_count": len(draft_pos), "hitl_escalations": hitl_count, "requires_hitl": requires_hitl},
    )
    return {
        "draft_pos": draft_pos,
        "requires_hitl": requires_hitl,
        "audit_log": [
            {
                "node": "decision_synthesizer",
                "latency_ms": round(latency_ms, 1),
                "draft_pos": len(draft_pos),
                "requires_hitl": requires_hitl,
            }
        ],
    }


def policy_gate_router(state: StockPulseState) -> str:
    """6. Conditional Edge: route to HITL interrupt gate if threshold breached."""
    if state.get("requires_hitl"):
        return "hitl_approval_gate"
    return "commit_purchase_orders"


async def hitl_approval_gate(state: StockPulseState) -> dict[str, Any]:
    """7. Suspend LangGraph via interrupt() until human operator approves/edits/rejects POs."""
    draft_pos = state.get("draft_pos") or []
    escalated = [d for d in draft_pos if d.get("requires_hitl")]

    interrupt_payload: dict[str, Any] = {
        "thread_id": state["thread_id"],
        "run_id": state["run_id"],
        "reason": "Policy Gate triggered (PO > ₹50,000 or Spoilage Risk > 15%).",
        "escalated_pos": escalated,
        "all_draft_pos": draft_pos,
    }

    # Emit interrupt event to SSE once before pausing; on resume LangGraph replays this node.
    if run_event_bus.mark_interrupt_emitted(state["thread_id"]):
        run_event_bus.set_status(state["thread_id"], "INTERRUPTED")
        await _emit(
            state,
            "interrupt",
            "hitl_approval_gate",
            "interrupted",
            f"Policy Gate paused execution for {len(escalated)} escalated PO(s). Awaiting operator sign-off.",
            data=interrupt_payload,
        )

    human_decision: dict[str, Any] = interrupt(interrupt_payload)
    run_event_bus.set_status(state["thread_id"], "RUNNING")

    await _emit(
        state,
        "node_complete",
        "hitl_approval_gate",
        "completed",
        f"Operator decision received from {human_decision.get('reviewer', 'Ops Commander')}. Resuming commit.",
        data={"hitl_decision": human_decision},
    )
    return {
        "hitl_decision": human_decision,
        "audit_log": [
            {
                "node": "hitl_approval_gate",
                "reviewer": human_decision.get("reviewer", "Ops Commander"),
                "decisions_count": len(human_decision.get("decisions", [])),
            }
        ],
    }


async def commit_purchase_orders(state: StockPulseState) -> dict[str, Any]:
    """8. Persist final POs to PostgreSQL/SQLite, update stock-in-transit, and record anomalies."""
    t0 = time.perf_counter()
    await _emit(
        state,
        "node_start",
        "commit_purchase_orders",
        "running",
        "Committing approved Purchase Orders to PostgreSQL and updating dark-store stock-in-transit.",
    )

    if db_manager.session_factory is None:
        raise RuntimeError("DatabaseManager is not initialized")

    draft_pos = list(state.get("draft_pos") or [])
    hitl_decision = state.get("hitl_decision") or {}
    decision_map: dict[str, dict[str, Any]] = {
        item["po_id"]: item for item in hitl_decision.get("decisions", [])
    }

    now = datetime.now(UTC)
    committed: list[dict[str, Any]] = []

    async with db_manager.session_factory() as session:
        for po in draft_pos:
            override = decision_map.get(po["po_id"])
            final_status = "AUTO_APPROVED"
            approved_qty: int | None = po["recommended_qty"]

            if override:
                action = override["action"]
                if action == "REJECT":
                    final_status = "REJECTED"
                    approved_qty = 0
                elif action == "EDIT":
                    final_status = "MODIFIED_APPROVED"
                    approved_qty = int(override.get("approved_qty") or po["recommended_qty"])
                else:
                    final_status = "HITL_APPROVED"
                    approved_qty = int(override.get("approved_qty") or po["recommended_qty"])
            elif po.get("requires_hitl"):
                final_status = "HITL_APPROVED"

            final_cost = round(float(approved_qty or 0) * float(po["unit_cost_inr"]), 2)
            record = PurchaseOrder(
                po_id=po["po_id"],
                thread_id=state["thread_id"],
                store_id=po["store_id"],
                sku_id=po["sku_id"],
                vendor_id=po["vendor_id"],
                recommended_qty=int(po["recommended_qty"]),
                approved_qty=approved_qty,
                total_cost_inr=final_cost,
                spoilage_risk_pct=float(po["spoilage_risk_pct"]),
                status=final_status,
                reasoning_trace=po["reasoning"],
                created_at=now,
                resolved_at=now,
            )
            session.add(record)

            # Update latest stock_on_hand in inventory_timeseries for approved deliveries
            if approved_qty and approved_qty > 0:
                latest_ts = (
                    await session.execute(
                        select(InventoryTimeseries)
                        .where(
                            InventoryTimeseries.store_id == po["store_id"],
                            InventoryTimeseries.sku_id == po["sku_id"],
                        )
                        .order_by(desc(InventoryTimeseries.timestamp))
                        .limit(1)
                    )
                ).scalar_one_or_none()
                if latest_ts is not None:
                    latest_ts.stock_on_hand = round(float(latest_ts.stock_on_hand) + approved_qty, 1)

            committed.append({**po, "approved_qty": approved_qty, "total_cost_inr": final_cost, "status": final_status})

        # Persist novel Z-score anomaly embeddings if significant spikes occurred
        for anom in state.get("anomalies") or []:
            if anom.get("is_anomaly") and abs(float(anom.get("z_score", 0.0))) >= 2.6:
                summary = (
                    f"Autonomous run {state['run_id']} detected {anom['z_score']}σ velocity spike "
                    f"for {anom['sku_id']} at {anom['store_id']} ({anom['latest_units']} vs {anom['baseline_mean']} u/hr)."
                )
                session.add(
                    IncidentPostmortem(
                        store_id=anom["store_id"],
                        sku_id=anom["sku_id"],
                        event_date=date.today(),
                        summary=summary,
                        root_cause="Logged automatically by Anomaly Memory Detective during autonomous replenishment.",
                        embedding=embed_text_384(summary),
                    )
                )

        await session.commit()

    latency_ms = (time.perf_counter() - t0) * 1000.0
    run_event_bus.set_status(state["thread_id"], "COMPLETED")
    await _emit(
        state,
        "completed",
        "commit_purchase_orders",
        "completed",
        f"Persisted {len(committed)} Purchase Order(s) to PostgreSQL and closed thread {state['thread_id']}.",
        latency_ms=latency_ms,
        data={"committed_pos": committed},
    )
    return {
        "draft_pos": committed,
        "audit_log": [
            {
                "node": "commit_purchase_orders",
                "latency_ms": round(latency_ms, 1),
                "committed_count": len(committed),
            }
        ],
    }


def build_stockpulse_graph(checkpointer: Any) -> Any:
    """Compile the 8-node StockPulse-AI StateGraph with durable checkpointer."""
    workflow = StateGraph(StockPulseState)

    workflow.add_node("supervisor_router", supervisor_router)
    workflow.add_node("anomaly_memory_detective", anomaly_memory_detective)
    workflow.add_node("timesfm_forecaster", timesfm_forecaster)
    workflow.add_node("perishability_risk_optimizer", perishability_risk_optimizer)
    workflow.add_node("decision_synthesizer", decision_synthesizer)
    workflow.add_node("hitl_approval_gate", hitl_approval_gate)
    workflow.add_node("commit_purchase_orders", commit_purchase_orders)

    workflow.add_edge(START, "supervisor_router")
    workflow.add_conditional_edges(
        "supervisor_router",
        route_store_batches,
        ["anomaly_memory_detective"],
    )
    workflow.add_edge("anomaly_memory_detective", "timesfm_forecaster")
    workflow.add_edge("timesfm_forecaster", "perishability_risk_optimizer")
    workflow.add_edge("perishability_risk_optimizer", "decision_synthesizer")
    workflow.add_conditional_edges(
        "decision_synthesizer",
        policy_gate_router,
        {
            "hitl_approval_gate": "hitl_approval_gate",
            "commit_purchase_orders": "commit_purchase_orders",
        },
    )
    workflow.add_edge("hitl_approval_gate", "commit_purchase_orders")
    workflow.add_edge("commit_purchase_orders", END)

    return workflow.compile(checkpointer=checkpointer)
