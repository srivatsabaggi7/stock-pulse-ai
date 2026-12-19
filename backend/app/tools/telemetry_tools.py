"""Database-backed telemetry query, rolling Z-score anomaly detection, and forecast prep."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import numpy as np
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.db.models import SKU, DarkStore, InventoryTimeseries, VendorSLA
from backend.app.db.session import db_manager
from backend.app.models.schemas import CovariateOverrides
from backend.app.services.forecast_service import (
    QuantileForecastResult,
    build_timesfm3_covariate_tensors,
    forecast_service,
)
from backend.app.services.optimizer_service import OptimizationOutput, PerishabilityOptimizer
from data.open_meteo import BengaluruWeatherSnapshot


async def load_store_sku_context(
    session: AsyncSession,
    store_id: str,
    sku_id: str,
    context_hours: int = 168,
) -> dict[str, Any]:
    """Load store, SKU, vendor SLA, and hourly timeseries for one (store, sku) pair."""
    store = (await session.execute(select(DarkStore).where(DarkStore.store_id == store_id))).scalar_one()
    sku = (await session.execute(select(SKU).where(SKU.sku_id == sku_id))).scalar_one()
    vendor = (
        await session.execute(select(VendorSLA).where(VendorSLA.vendor_id == sku.vendor_id))
    ).scalar_one()

    rows_desc = (
        await session.execute(
            select(InventoryTimeseries)
            .where(
                InventoryTimeseries.store_id == store_id,
                InventoryTimeseries.sku_id == sku_id,
            )
            .order_by(desc(InventoryTimeseries.timestamp))
            .limit(context_hours)
        )
    ).scalars().all()
    rows = list(reversed(rows_desc))
    return {
        "store": store,
        "sku": sku,
        "vendor": vendor,
        "timeseries": rows,
    }


def detect_rolling_zscore_anomaly(
    units_sold: list[float], z_threshold: float = 1.8
) -> dict[str, Any]:
    """Compute trailing rolling Z-score on recent hourly POS velocity."""
    if len(units_sold) < 12:
        return {"is_anomaly": False, "z_score": 0.0, "latest_units": 0.0, "baseline_mean": 0.0}

    baseline = np.asarray(units_sold[:-3], dtype=np.float64)
    recent = np.asarray(units_sold[-3:], dtype=np.float64)
    mean = float(np.mean(baseline))
    std = max(float(np.std(baseline)), 1.0)
    recent_peak = float(np.max(recent))
    z_score = round((recent_peak - mean) / std, 2)
    return {
        "is_anomaly": abs(z_score) >= z_threshold,
        "z_score": z_score,
        "latest_units": round(recent_peak, 1),
        "baseline_mean": round(mean, 1),
    }


def run_sku_forecast_and_optimize(
    ctx: dict[str, Any],
    weather: BengaluruWeatherSnapshot,
    horizon_hours: int = 24,
    overrides: CovariateOverrides | None = None,
) -> tuple[QuantileForecastResult, OptimizationOutput, list[str], list[str], dict[str, Any]]:
    """Build TimesFM 3.0 tensors, run quantile forecast, and compute perishability optimization."""
    sku: SKU = ctx["sku"]
    vendor: VendorSLA = ctx["vendor"]
    rows: list[InventoryTimeseries] = ctx["timeseries"]

    history_units = [float(r.units_sold) for r in rows]
    past_stock = [float(r.stock_on_hand) for r in rows]
    past_spoilage = [float(r.spoilage_waste_units) for r in rows]
    past_rain = [float(r.rain_mm) for r in rows]
    past_temp = [float(r.temp_c) for r in rows]
    past_match = [1.0 if r.is_match_night else 0.0 for r in rows]
    past_payday = [1.0 if r.is_payday else 0.0 for r in rows]
    past_promo = [float(r.promo_pct) for r in rows]

    last_ts = rows[-1].timestamp
    current_stock = float(rows[-1].stock_on_hand)

    hourly_weather = weather["hourly"]
    future_rain: list[float] = []
    future_temp: list[float] = []
    future_match: list[float] = []
    future_payday: list[float] = []
    future_promo: list[float] = []
    future_timestamps: list[str] = []
    future_hours_ist: list[int] = []

    ov = overrides or CovariateOverrides()
    for step in range(horizon_hours):
        fts = last_ts + timedelta(hours=step + 1)
        ist_hour = (fts.hour + 5) % 24
        future_hours_ist.append(ist_hour)
        future_timestamps.append(fts.isoformat())

        w_pt = hourly_weather[step % len(hourly_weather)] if hourly_weather else None
        rain_val = ov.rain_mm if ov.rain_mm is not None else (w_pt["rain_mm"] if w_pt else 0.0)
        temp_val = ov.temp_c if ov.temp_c is not None else (w_pt["temp_c"] if w_pt else 25.0)
        match_val = (
            1.0
            if (ov.is_match_night if ov.is_match_night is not None else (19 <= ist_hour <= 22 and fts.weekday() in (2, 5, 6)))
            else 0.0
        )
        payday_val = (
            1.0
            if (ov.is_payday if ov.is_payday is not None else fts.day in (1, 2, 14, 15, 30, 31))
            else 0.0
        )
        promo_val = ov.promo_pct if ov.promo_pct is not None else 0.0

        future_rain.append(float(rain_val))
        future_temp.append(float(temp_val))
        future_match.append(match_val)
        future_payday.append(payday_val)
        future_promo.append(float(promo_val))

    bundle = build_timesfm3_covariate_tensors(
        history_units=history_units,
        past_stock=past_stock,
        past_spoilage=past_spoilage,
        past_rain=past_rain,
        future_rain=future_rain,
        past_temp=past_temp,
        future_temp=future_temp,
        past_match=past_match,
        future_match=future_match,
        past_payday=past_payday,
        future_payday=future_payday,
        past_promo=past_promo,
        future_promo=future_promo,
        horizon=horizon_hours,
    )

    q_res = forecast_service.forecast_quantiles(
        bundle=bundle,
        future_hours_ist=future_hours_ist,
        category=sku.category,
    )

    avg_future_rain = sum(future_rain) / max(1, len(future_rain))
    opt = PerishabilityOptimizer.optimize(
        current_stock=current_stock,
        p10_hourly=q_res.p10,
        p50_hourly=q_res.p50,
        p90_hourly=q_res.p90,
        shelf_life_hours=sku.shelf_life_hours,
        mean_lead_time_hrs=vendor.mean_lead_time_hrs,
        lead_time_std_hrs=vendor.lead_time_std_hrs,
        min_order_qty=vendor.min_order_qty,
        unit_cost_inr=sku.unit_cost_inr,
        selling_price_inr=sku.selling_price_inr,
        stockout_penalty_inr=sku.stockout_penalty_inr,
        rain_mm=avg_future_rain,
    )

    hist_timestamps = [r.timestamp.isoformat() for r in rows[-48:]]
    applied_cov = {
        "rain_mm": round(avg_future_rain, 2),
        "temp_c": round(sum(future_temp) / max(1, len(future_temp)), 1),
        "is_match_night": any(v > 0.5 for v in future_match),
        "is_payday": any(v > 0.5 for v in future_payday),
        "promo_pct": round(max(future_promo), 1),
        "weather_source": weather["source"],
    }
    return q_res, opt, hist_timestamps, future_timestamps, applied_cov


async def find_pgvector_incidents(
    session: AsyncSession, store_id: str, rain_mm: float, is_match_night: bool, sku_id: str
) -> list[dict[str, Any]]:
    """Build contextual query string and search incident_postmortems via pgvector."""
    cues: list[str] = [store_id, sku_id]
    if rain_mm >= 3.0:
        cues.append("monsoon rain waterlogging traffic delay surge")
    if is_match_night:
        cues.append("IPL match night RCB cricket surge beverage snacks")
    cues.append("spoilage cold chain stockout ROP")
    return await db_manager.search_similar_incidents(
        session=session,
        query_text=" ".join(cues),
        store_id=store_id,
        limit=2,
    )
