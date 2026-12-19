"""Ported legacy API endpoints on FastAPI for backwards compatibility."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.db.models import SKU, InventoryTimeseries, PurchaseOrder, VendorSLA
from backend.app.db.session import get_db_session
from backend.app.models.schemas import LegacyDecisionRunRequest
from backend.app.tools.telemetry_tools import (
    load_store_sku_context,
    run_sku_forecast_and_optimize,
)
from data.open_meteo import fetch_bengaluru_weather

legacy_router = APIRouter(prefix="/api", tags=["legacy-compat"])


@legacy_router.get("/health")
async def legacy_health() -> dict[str, str]:
    return {"status": "StockPulse AI FastAPI backend running"}


@legacy_router.get("/products")
async def legacy_products(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> dict[str, Any]:
    skus = (await session.execute(select(SKU))).scalars().all()
    return {
        s.sku_id: {
            "name": s.name,
            "unit_price": s.selling_price_inr,
            "unit_cost": s.unit_cost_inr,
            "category": s.category,
            "shelf_life_hours": s.shelf_life_hours,
        }
        for s in skus
    }


@legacy_router.get("/suppliers")
async def legacy_suppliers(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> dict[str, Any]:
    vendors = (await session.execute(select(VendorSLA))).scalars().all()
    return {
        v.vendor_id: {
            "name": v.vendor_name,
            "lead_time_hrs": v.mean_lead_time_hrs,
            "lead_time_std_hrs": v.lead_time_std_hrs,
            "reliability_score": v.reliability_score,
        }
        for v in vendors
    }


@legacy_router.post("/decision/run")
async def legacy_decision_run(
    req: LegacyDecisionRunRequest,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> dict[str, Any]:
    try:
        ctx = await load_store_sku_context(session, store_id=req.store_id, sku_id=req.sku, context_hours=72)
    except Exception as exc:
        raise HTTPException(status_code=404, detail=f"Unknown store/SKU {req.store_id}/{req.sku}") from exc
    weather = await fetch_bengaluru_weather(forecast_hours=24)
    q_res, opt, _, _, _ = run_sku_forecast_and_optimize(ctx=ctx, weather=weather, horizon_hours=24)
    return {
        "sku": req.sku,
        "store_id": req.store_id,
        "decision": opt.decision,
        "order_quantity": opt.recommended_qty,
        "reorder_point": opt.rop,
        "eoq": opt.eoq,
        "spoilage_risk_pct": opt.spoilage_risk_pct,
        "reasoning": opt.reasoning,
        "forecast_p50": q_res.p50,
    }


@legacy_router.get("/admin/logs")
async def legacy_admin_logs(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> list[dict[str, Any]]:
    pos = (
        await session.execute(
            select(PurchaseOrder).order_by(desc(PurchaseOrder.created_at)).limit(30)
        )
    ).scalars().all()
    return [
        {
            "event_type": f"PO_{po.status}",
            "message": f"{po.po_id}: {po.approved_qty or po.recommended_qty} units of {po.sku_id} @ {po.store_id}",
            "timestamp": po.created_at.isoformat() if po.created_at else datetime.now(UTC).isoformat(),
        }
        for po in pos
    ]


@legacy_router.get("/admin/agents")
async def legacy_admin_agents() -> dict[str, dict[str, bool]]:
    return {
        "SupervisorRouter": {"enabled": True},
        "AnomalyMemoryDetective": {"enabled": True},
        "TimesFM3Forecaster": {"enabled": True},
        "PerishabilityRiskOptimizer": {"enabled": True},
        "DecisionSynthesizer": {"enabled": True},
    }


@legacy_router.get("/inventory/latest")
async def legacy_inventory_latest(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> list[dict[str, Any]]:
    rows = (
        await session.execute(
            select(InventoryTimeseries).order_by(desc(InventoryTimeseries.timestamp)).limit(32)
        )
    ).scalars().all()
    return [
        {
            "store_id": r.store_id,
            "sku_id": r.sku_id,
            "stock_on_hand": r.stock_on_hand,
            "units_sold": r.units_sold,
            "timestamp": r.timestamp.isoformat(),
        }
        for r in rows
    ]
