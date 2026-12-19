"""StockPulse-AI FastAPI v1 routes: dark-store matrix, TimesFM 3.0 simulator, LangGraph SSE & HITL."""

from __future__ import annotations

import asyncio
import json
import logging
import uuid
from collections.abc import AsyncGenerator
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query
from langgraph.types import Command
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sse_starlette.sse import EventSourceResponse

from backend.app.core.config import get_settings
from backend.app.db.models import (
    SKU,
    DarkStore,
    IncidentPostmortem,
    InventoryTimeseries,
    PurchaseOrder,
    VendorSLA,
)
from backend.app.db.session import db_manager, get_db_session
from backend.app.graph.workflow import build_stockpulse_graph
from backend.app.models.schemas import (
    CovariateOverrides,
    DarkStoreHealth,
    DraftPOItem,
    ForecastQuantileSeries,
    ForecastSimulateRequest,
    HITLResumeRequest,
    PurchaseOrderRecord,
    RunStartRequest,
    RunStartResponse,
    RunStateResponse,
    SKUMetricRow,
)
from backend.app.services.run_bus import run_event_bus
from backend.app.tools.telemetry_tools import (
    load_store_sku_context,
    run_sku_forecast_and_optimize,
)
from data.open_meteo import BengaluruWeatherSnapshot, fetch_bengaluru_weather

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1", tags=["stockpulse-v1"])

_compiled_graph: Any | None = None
_active_tasks: set[asyncio.Task[Any]] = set()


def get_graph() -> Any:
    """Return compiled LangGraph StateGraph bound to the active checkpointer."""
    global _compiled_graph
    if _compiled_graph is None:
        _compiled_graph = build_stockpulse_graph(db_manager.checkpointer)
    return _compiled_graph


def reset_graph_cache() -> None:
    """Reset cached graph (used in tests when checkpointer swaps)."""
    global _compiled_graph
    _compiled_graph = None


@router.get("/health")
async def health_check(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> dict[str, Any]:
    """System health, database engine, and seeded inventory counts."""
    stores_count = (await session.execute(select(func.count()).select_from(DarkStore))).scalar_one()
    skus_count = (await session.execute(select(func.count()).select_from(SKU))).scalar_one()
    pos_count = (await session.execute(select(func.count()).select_from(PurchaseOrder))).scalar_one()
    settings = get_settings()
    return {
        "status": "ok",
        "service": settings.app_name,
        "db_backend": db_manager.backend_kind,
        "timesfm_checkpoint": settings.timesfm_checkpoint,
        "timesfm_weights_enabled": settings.timesfm_enable_model,
        "stores_count": int(stores_count),
        "skus_count": int(skus_count),
        "purchase_orders_count": int(pos_count),
    }


@router.get("/weather")
async def get_weather() -> BengaluruWeatherSnapshot:
    """Live & 24h forecast weather telemetry for Bengaluru from Open-Meteo."""
    return await fetch_bengaluru_weather(forecast_hours=24)


@router.get("/stores/health", response_model=list[DarkStoreHealth])
async def get_stores_health(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> list[DarkStoreHealth]:
    """Compute live operational health & SLA risk matrix across Bengaluru dark stores."""
    stores = (await session.execute(select(DarkStore).order_by(DarkStore.store_id))).scalars().all()
    skus = (await session.execute(select(SKU))).scalars().all()
    vendors = {
        v.vendor_id: v
        for v in (await session.execute(select(VendorSLA))).scalars().all()
    }
    weather = await fetch_bengaluru_weather(forecast_hours=24)

    result: list[DarkStoreHealth] = []
    for store in stores:
        total_stock = 0.0
        spoilage_ratios: list[float] = []
        skus_below_rop = 0
        latest_rain = weather["current_rain_mm"]
        latest_temp = weather["current_temp_c"]
        latest_match = False

        for sku in skus:
            recent_rows = (
                await session.execute(
                    select(InventoryTimeseries)
                    .where(
                        InventoryTimeseries.store_id == store.store_id,
                        InventoryTimeseries.sku_id == sku.sku_id,
                    )
                    .order_by(desc(InventoryTimeseries.timestamp))
                    .limit(24)
                )
            ).scalars().all()
            if not recent_rows:
                continue

            latest = recent_rows[0]
            total_stock += float(latest.stock_on_hand)
            latest_rain = max(latest_rain, float(latest.rain_mm))
            latest_temp = float(latest.temp_c)
            latest_match = latest_match or bool(latest.is_match_night)

            avg_sold = max(0.5, sum(float(r.units_sold) for r in recent_rows) / len(recent_rows))
            avg_spoil = sum(float(r.spoilage_waste_units) for r in recent_rows) / len(recent_rows)
            spoilage_ratios.append((avg_spoil / avg_sold) * 100.0)

            vendor = vendors[sku.vendor_id]
            est_rop = avg_sold * vendor.mean_lead_time_hrs * 1.35
            if float(latest.stock_on_hand) < est_rop:
                skus_below_rop += 1

        avg_spoilage_pct = round(
            sum(spoilage_ratios) / max(1, len(spoilage_ratios)), 2
        )
        if skus_below_rop >= 2 or avg_spoilage_pct > 12.0:
            sla_risk = "BREACH"
        elif skus_below_rop == 1 or avg_spoilage_pct > 7.5:
            sla_risk = "WATCH"
        else:
            sla_risk = "OPTIMAL"

        result.append(
            DarkStoreHealth(
                store_id=store.store_id,
                name=store.name,
                zone=store.zone,
                latitude=store.latitude,
                longitude=store.longitude,
                cold_storage_capacity=store.cold_storage_capacity,
                total_stock_on_hand=round(total_stock, 1),
                avg_spoilage_rate_pct=avg_spoilage_pct,
                active_rain_mm=round(latest_rain, 1),
                active_temp_c=round(latest_temp, 1),
                is_match_night=latest_match,
                sla_risk=sla_risk,
                skus_below_rop=skus_below_rop,
                total_skus=len(skus),
            )
        )
    return result


@router.get("/stores/{store_id}/skus", response_model=list[SKUMetricRow])
async def get_store_skus(
    store_id: str,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> list[SKUMetricRow]:
    """Return SKU-level velocity, ROP, EOQ, and spoilage metrics for one dark store."""
    store = (
        await session.execute(select(DarkStore).where(DarkStore.store_id == store_id))
    ).scalar_one_or_none()
    if store is None:
        raise HTTPException(status_code=404, detail=f"Dark store {store_id} not found")

    skus = (await session.execute(select(SKU).order_by(SKU.sku_id))).scalars().all()
    weather = await fetch_bengaluru_weather(
        latitude=store.latitude, longitude=store.longitude, forecast_hours=24
    )

    rows_out: list[SKUMetricRow] = []
    for sku in skus:
        ctx = await load_store_sku_context(session, store_id=store_id, sku_id=sku.sku_id, context_hours=72)
        q_res, opt, _, _, _ = run_sku_forecast_and_optimize(ctx=ctx, weather=weather, horizon_hours=24)
        ts = ctx["timeseries"]
        vendor: VendorSLA = ctx["vendor"]
        latest = ts[-1]
        avg_vel = round(sum(float(r.units_sold) for r in ts[-12:]) / max(1, len(ts[-12:])), 1)
        rows_out.append(
            SKUMetricRow(
                sku_id=sku.sku_id,
                name=sku.name,
                category=sku.category,
                shelf_life_hours=sku.shelf_life_hours,
                unit_cost_inr=sku.unit_cost_inr,
                selling_price_inr=sku.selling_price_inr,
                stockout_penalty_inr=sku.stockout_penalty_inr,
                vendor_id=vendor.vendor_id,
                vendor_name=vendor.vendor_name,
                mean_lead_time_hrs=vendor.mean_lead_time_hrs,
                lead_time_std_hrs=vendor.lead_time_std_hrs,
                min_order_qty=vendor.min_order_qty,
                reliability_score=vendor.reliability_score,
                current_stock=round(float(latest.stock_on_hand), 1),
                hourly_velocity=avg_vel,
                spoilage_burn_pct=opt.spoilage_risk_pct,
                rop=opt.rop,
                eoq=opt.eoq,
                status=opt.decision,
            )
        )
    return rows_out


@router.post("/forecast/simulate", response_model=ForecastQuantileSeries)
async def simulate_forecast(
    req: ForecastSimulateRequest,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> ForecastQuantileSeries:
    """Compute TimesFM 3.0 P10-P90 quantile fan chart with interactive covariate overrides."""
    try:
        ctx = await load_store_sku_context(
            session=session, store_id=req.store_id, sku_id=req.sku_id, context_hours=168
        )
    except Exception as exc:
        raise HTTPException(
            status_code=404, detail=f"Store/SKU pair {req.store_id}/{req.sku_id} not found"
        ) from exc

    store: DarkStore = ctx["store"]
    sku: SKU = ctx["sku"]
    rows: list[InventoryTimeseries] = ctx["timeseries"]
    weather = await fetch_bengaluru_weather(
        latitude=store.latitude, longitude=store.longitude, forecast_hours=req.horizon_hours
    )

    q_res, opt, hist_ts, fut_ts, applied_cov = run_sku_forecast_and_optimize(
        ctx=ctx,
        weather=weather,
        horizon_hours=req.horizon_hours,
        overrides=req.covariates,
    )

    return ForecastQuantileSeries(
        store_id=req.store_id,
        sku_id=req.sku_id,
        sku_name=sku.name,
        engine=q_res.engine,
        horizon_hours=req.horizon_hours,
        historical_timestamps=hist_ts,
        historical_units=[round(float(r.units_sold), 1) for r in rows[-48:]],
        timestamps=fut_ts,
        p10=q_res.p10,
        p25=q_res.p25,
        p50=q_res.p50,
        p75=q_res.p75,
        p90=q_res.p90,
        quantiles_matrix=q_res.quantiles_matrix,
        rop=opt.rop,
        eoq=opt.eoq,
        current_stock=round(float(rows[-1].stock_on_hand), 1),
        spoilage_risk_pct=opt.spoilage_risk_pct,
        applied_covariates=applied_cov,
    )


async def _execute_graph_background(
    thread_id: str,
    run_id: str,
    initial_input: dict[str, Any] | Command[Any],
) -> None:
    graph = get_graph()
    config = {"configurable": {"thread_id": thread_id}}
    try:
        await graph.ainvoke(initial_input, config)
    except Exception as exc:
        logger.exception("LangGraph run %s failed", thread_id)
        run_event_bus.set_status(thread_id, "ERROR")
        await run_event_bus.publish(
            thread_id=thread_id,
            run_id=run_id,
            event_type="error",
            node="orchestrator",
            status="error",
            message=f"Execution error: {exc}",
        )


@router.post("/runs", response_model=RunStartResponse)
@router.post("/runs/triage", response_model=RunStartResponse)
async def start_replenishment_run(req: RunStartRequest) -> RunStartResponse:
    """Start an asynchronous LangGraph replenishment workflow and return SSE stream details."""
    run_id = f"RUN-{uuid.uuid4().hex[:8].upper()}"
    thread_id = f"thr-{uuid.uuid4().hex[:10]}"
    run_event_bus.register_run(thread_id, run_id)

    overrides_dict = (
        req.covariate_overrides.model_dump() if req.covariate_overrides else CovariateOverrides().model_dump()
    )
    initial_state: dict[str, Any] = {
        "run_id": run_id,
        "thread_id": thread_id,
        "target_stores": req.target_stores or [],
        "target_skus": req.target_skus or [],
        "covariate_overrides": overrides_dict,
        "anomalies": [],
        "historical_incidents": [],
        "forecasts": [],
        "audit_log": [],
    }

    task = asyncio.create_task(_execute_graph_background(thread_id, run_id, initial_state))
    _active_tasks.add(task)
    task.add_done_callback(_active_tasks.discard)

    return RunStartResponse(
        run_id=run_id,
        thread_id=thread_id,
        status="RUNNING",
        sse_url=f"/api/v1/runs/{thread_id}/stream",
    )


@router.get("/runs/{thread_id}/stream")
async def stream_run_events(thread_id: str) -> EventSourceResponse:
    """Stream real-time LangGraph SSE state transitions for a thread_id."""
    history, queue = run_event_bus.subscribe(thread_id)

    async def event_generator() -> AsyncGenerator[dict[str, str], None]:
        try:
            for item in history:
                yield {"event": item.event_type, "data": item.model_dump_json()}
                if item.event_type in ("completed", "error"):
                    return

            while True:
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=20.0)
                except TimeoutError:
                    yield {"event": "ping", "data": json.dumps({"thread_id": thread_id})}
                    continue

                if event is None:
                    return
                yield {"event": event.event_type, "data": event.model_dump_json()}
                if event.event_type in ("completed", "error"):
                    return
        finally:
            run_event_bus.unsubscribe(thread_id, queue)

    return EventSourceResponse(event_generator())


@router.get("/runs/{thread_id}", response_model=RunStateResponse)
async def get_run_state(thread_id: str) -> RunStateResponse:
    """Inspect durable LangGraph checkpoint state including active HITL interrupts."""
    graph = get_graph()
    config = {"configurable": {"thread_id": thread_id}}
    snapshot = await graph.aget_state(config)
    if not snapshot or not snapshot.values:
        meta = run_event_bus.get_meta(thread_id)
        if meta is None:
            raise HTTPException(status_code=404, detail=f"Thread {thread_id} not found")
        return RunStateResponse(
            thread_id=thread_id,
            run_id=meta["run_id"],
            status="RUNNING",
        )

    values = snapshot.values
    interrupt_payload: dict[str, Any] | None = None
    for task in getattr(snapshot, "tasks", ()) or ():
        interrupts = getattr(task, "interrupts", ()) or ()
        if interrupts:
            interrupt_payload = interrupts[0].value
            break

    meta = run_event_bus.get_meta(thread_id)
    if interrupt_payload is not None:
        status: Any = "INTERRUPTED"
    elif meta and meta.get("status") in ("ERROR", "COMPLETED", "RUNNING", "INTERRUPTED"):
        status = meta["status"]
    else:
        status = "COMPLETED" if not snapshot.next else "RUNNING"

    raw_pos = values.get("draft_pos", [])
    draft_pos = [DraftPOItem(**po) for po in raw_pos]

    return RunStateResponse(
        thread_id=thread_id,
        run_id=values.get("run_id", thread_id),
        status=status,
        requires_hitl=bool(values.get("requires_hitl", False)),
        interrupt_payload=interrupt_payload,
        draft_pos=draft_pos,
        audit_log=values.get("audit_log", []),
    )


@router.post("/runs/{thread_id}/resume", response_model=RunStateResponse)
async def resume_hitl_run(thread_id: str, req: HITLResumeRequest) -> RunStateResponse:
    """Resume a paused LangGraph thread via Command(resume=...) with operator PO decisions."""
    graph = get_graph()
    config = {"configurable": {"thread_id": thread_id}}
    snapshot = await graph.aget_state(config)
    if not snapshot or not snapshot.values:
        raise HTTPException(status_code=404, detail=f"Thread {thread_id} not found")

    resume_payload = req.model_dump()
    result_state = await graph.ainvoke(Command(resume=resume_payload), config)
    raw_pos = result_state.get("draft_pos", [])
    return RunStateResponse(
        thread_id=thread_id,
        run_id=result_state.get("run_id", thread_id),
        status="COMPLETED",
        requires_hitl=bool(result_state.get("requires_hitl", False)),
        interrupt_payload=None,
        draft_pos=[DraftPOItem(**po) for po in raw_pos],
        audit_log=result_state.get("audit_log", []),
    )


@router.get("/orders", response_model=list[PurchaseOrderRecord])
async def list_purchase_orders(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[PurchaseOrderRecord]:
    """List persisted Purchase Orders ordered newest first."""
    rows = (
        await session.execute(
            select(PurchaseOrder).order_by(desc(PurchaseOrder.created_at)).limit(limit)
        )
    ).scalars().all()
    return [
        PurchaseOrderRecord(
            po_id=r.po_id,
            thread_id=r.thread_id,
            store_id=r.store_id,
            sku_id=r.sku_id,
            vendor_id=r.vendor_id,
            recommended_qty=r.recommended_qty,
            approved_qty=r.approved_qty,
            total_cost_inr=r.total_cost_inr,
            spoilage_risk_pct=r.spoilage_risk_pct,
            status=r.status,
            reasoning_trace=r.reasoning_trace,
            created_at=r.created_at,
            resolved_at=r.resolved_at,
        )
        for r in rows
    ]


@router.get("/incidents")
async def search_incidents(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    q: Annotated[str | None, Query(description="Semantic query for pgvector recall")] = None,
    store_id: Annotated[str | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=25)] = 8,
) -> list[dict[str, Any]]:
    """Retrieve historical incident postmortems (semantic pgvector search when q is supplied)."""
    if q:
        return await db_manager.search_similar_incidents(
            session=session, query_text=q, store_id=store_id, limit=limit
        )

    stmt = select(IncidentPostmortem).order_by(desc(IncidentPostmortem.event_date)).limit(limit)
    if store_id:
        stmt = stmt.where(IncidentPostmortem.store_id == store_id)
    rows = (await session.execute(stmt)).scalars().all()
    return [
        {
            "id": r.id,
            "store_id": r.store_id,
            "sku_id": r.sku_id,
            "event_date": r.event_date.isoformat(),
            "summary": r.summary,
            "root_cause": r.root_cause,
            "similarity": 1.0,
        }
        for r in rows
    ]
