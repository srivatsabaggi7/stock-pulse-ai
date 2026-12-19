"""Bengaluru Quick-Commerce realistic dataset seeder for PostgreSQL 17 + pgvector / SQLite."""

from __future__ import annotations

import asyncio
import math
import sys
from datetime import UTC, date, datetime, timedelta
from typing import TypedDict

import numpy as np
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.db.models import (
    SKU,
    DarkStore,
    IncidentPostmortem,
    InventoryTimeseries,
    PurchaseOrder,
    VendorSLA,
)
from backend.app.db.session import db_manager, embed_text_384
from data.open_meteo import fetch_bengaluru_weather


class StoreSeed(TypedDict):
    store_id: str
    name: str
    zone: str
    latitude: float
    longitude: float
    cold_storage_capacity: int
    demand_multiplier: float


class VendorSeed(TypedDict):
    vendor_id: str
    vendor_name: str
    mean_lead_time_hrs: float
    lead_time_std_hrs: float
    min_order_qty: int
    reliability_score: float


class SKUSeed(TypedDict):
    sku_id: str
    name: str
    category: str
    shelf_life_hours: int
    unit_cost_inr: float
    selling_price_inr: float
    stockout_penalty_inr: float
    vendor_id: str
    base_hourly_velocity: float
    rain_elasticity: float
    match_elasticity: float


DARK_STORES: tuple[StoreSeed, ...] = (
    {
        "store_id": "BLR-KRM-01",
        "name": "Koramangala 4th Block",
        "zone": "South-East Bengaluru",
        "latitude": 12.9352,
        "longitude": 77.6245,
        "cold_storage_capacity": 2400,
        "demand_multiplier": 1.25,
    },
    {
        "store_id": "BLR-IND-02",
        "name": "Indiranagar 100ft Rd",
        "zone": "East-Central Bengaluru",
        "latitude": 12.9784,
        "longitude": 77.6408,
        "cold_storage_capacity": 2100,
        "demand_multiplier": 1.15,
    },
    {
        "store_id": "BLR-WFD-03",
        "name": "Whitefield ITPL",
        "zone": "East Tech Corridor",
        "latitude": 12.9698,
        "longitude": 77.7500,
        "cold_storage_capacity": 2800,
        "demand_multiplier": 1.10,
    },
    {
        "store_id": "BLR-HSR-04",
        "name": "HSR Layout Sector 2",
        "zone": "South Bengaluru",
        "latitude": 12.9121,
        "longitude": 77.6446,
        "cold_storage_capacity": 1950,
        "demand_multiplier": 1.00,
    },
)

VENDORS: tuple[VendorSeed, ...] = (
    {
        "vendor_id": "VND-NANDINI",
        "vendor_name": "Nandini Cold-Chain Express",
        "mean_lead_time_hrs": 4.5,
        "lead_time_std_hrs": 1.1,
        "min_order_qty": 40,
        "reliability_score": 0.96,
    },
    {
        "vendor_id": "VND-NILGIRIS",
        "vendor_name": "Nilgiris Fresh Logistics",
        "mean_lead_time_hrs": 6.0,
        "lead_time_std_hrs": 1.8,
        "min_order_qty": 30,
        "reliability_score": 0.91,
    },
    {
        "vendor_id": "VND-DECCAN",
        "vendor_name": "Deccan Agri-Hub",
        "mean_lead_time_hrs": 8.0,
        "lead_time_std_hrs": 2.4,
        "min_order_qty": 50,
        "reliability_score": 0.87,
    },
    {
        "vendor_id": "VND-KAVERI",
        "vendor_name": "Kaveri Beverage & Ice",
        "mean_lead_time_hrs": 5.0,
        "lead_time_std_hrs": 1.4,
        "min_order_qty": 60,
        "reliability_score": 0.93,
    },
)

SKUS: tuple[SKUSeed, ...] = (
    {
        "sku_id": "SKU-MILK-500",
        "name": "Nandini Blue Toned Milk 500ml",
        "category": "Chilled Dairy",
        "shelf_life_hours": 36,
        "unit_cost_inr": 23.0,
        "selling_price_inr": 26.0,
        "stockout_penalty_inr": 18.0,
        "vendor_id": "VND-NANDINI",
        "base_hourly_velocity": 28.0,
        "rain_elasticity": 0.28,
        "match_elasticity": 0.08,
    },
    {
        "sku_id": "SKU-CURD-400",
        "name": "Milky Mist Farm Fresh Curd 400g",
        "category": "Chilled Dairy",
        "shelf_life_hours": 48,
        "unit_cost_inr": 36.0,
        "selling_price_inr": 45.0,
        "stockout_penalty_inr": 24.0,
        "vendor_id": "VND-NANDINI",
        "base_hourly_velocity": 16.0,
        "rain_elasticity": 0.15,
        "match_elasticity": 0.10,
    },
    {
        "sku_id": "SKU-BREAD-BR",
        "name": "Modern Multigrain Sandwich Bread",
        "category": "Fresh Bakery",
        "shelf_life_hours": 42,
        "unit_cost_inr": 44.0,
        "selling_price_inr": 55.0,
        "stockout_penalty_inr": 28.0,
        "vendor_id": "VND-NILGIRIS",
        "base_hourly_velocity": 14.0,
        "rain_elasticity": 0.34,
        "match_elasticity": 0.12,
    },
    {
        "sku_id": "SKU-AVOCADO-2",
        "name": "Hass Avocado Pack (2 pcs)",
        "category": "Exotic Produce",
        "shelf_life_hours": 54,
        "unit_cost_inr": 165.0,
        "selling_price_inr": 219.0,
        "stockout_penalty_inr": 85.0,
        "vendor_id": "VND-DECCAN",
        "base_hourly_velocity": 6.5,
        "rain_elasticity": 0.10,
        "match_elasticity": 0.18,
    },
    {
        "sku_id": "SKU-CORIANDER",
        "name": "Hydroponic Coriander & Curry Leaves",
        "category": "Leafy Greens",
        "shelf_life_hours": 28,
        "unit_cost_inr": 14.0,
        "selling_price_inr": 22.0,
        "stockout_penalty_inr": 15.0,
        "vendor_id": "VND-DECCAN",
        "base_hourly_velocity": 20.0,
        "rain_elasticity": 0.22,
        "match_elasticity": 0.05,
    },
    {
        "sku_id": "SKU-COLA-ZERO",
        "name": "Coke Zero Can 6-Pack (300ml)",
        "category": "Match-Night Beverages",
        "shelf_life_hours": 720,
        "unit_cost_inr": 198.0,
        "selling_price_inr": 240.0,
        "stockout_penalty_inr": 95.0,
        "vendor_id": "VND-KAVERI",
        "base_hourly_velocity": 11.0,
        "rain_elasticity": -0.05,
        "match_elasticity": 0.72,
    },
    {
        "sku_id": "SKU-CHIPS-TRIO",
        "name": "Kettle Studio Peri-Peri Party Pack",
        "category": "Impulse Snacks",
        "shelf_life_hours": 360,
        "unit_cost_inr": 78.0,
        "selling_price_inr": 99.0,
        "stockout_penalty_inr": 42.0,
        "vendor_id": "VND-KAVERI",
        "base_hourly_velocity": 15.0,
        "rain_elasticity": 0.26,
        "match_elasticity": 0.65,
    },
    {
        "sku_id": "SKU-IDLI-BAT",
        "name": "iD Fresh Idli & Dosa Batter 1kg",
        "category": "Chilled Ready-to-Cook",
        "shelf_life_hours": 60,
        "unit_cost_inr": 72.0,
        "selling_price_inr": 95.0,
        "stockout_penalty_inr": 45.0,
        "vendor_id": "VND-NILGIRIS",
        "base_hourly_velocity": 19.0,
        "rain_elasticity": 0.31,
        "match_elasticity": 0.10,
    },
)

INCIDENTS: tuple[tuple[str, str, date, str, str], ...] = (
    (
        "BLR-KRM-01",
        "SKU-MILK-500",
        date(2026, 10, 14),
        "Heavy Koramangala evening cloudburst (14mm/hr) drove +38% dairy hoarding and delayed Nandini van on Inner Ring Rd.",
        "Monsoon waterlogging + unbuffered morning-evening replenishment gap caused 2.5h stockout.",
    ),
    (
        "BLR-IND-02",
        "SKU-COLA-ZERO",
        date(2026, 11, 2),
        "RCB vs CSK Chinnaswamy match night triggered 2.1x beverage velocity surge between 19:30 and 22:30 IST.",
        "Static moving-average forecast lacked match-night covariate flag; ROP breached 90 mins into match.",
    ),
    (
        "BLR-WFD-03",
        "SKU-CORIANDER",
        date(2026, 11, 18),
        "Over-ordered leafy greens during tech-park long weekend led to 24% cold-bin spoilage.",
        "EOQ ignored 28h shelf-life ceiling when weekend demand dropped 30%.",
    ),
    (
        "BLR-HSR-04",
        "SKU-IDLI-BAT",
        date(2026, 11, 28),
        "Payday weekend + light drizzle spiked breakfast batter orders by 44% across HSR Sector 2.",
        "Payday elasticity not applied to chilled ready-to-cook category.",
    ),
    (
        "BLR-KRM-01",
        "SKU-CHIPS-TRIO",
        date(2026, 12, 1),
        "Match night + 15% app flash promo drained party snacks shelf by 21:15 IST.",
        "Compound promo and match-night multiplier exceeded safety stock buffer.",
    ),
    (
        "BLR-IND-02",
        "SKU-AVOCADO-2",
        date(2026, 11, 22),
        "Chiller door seal drift in Indiranagar bay 2 accelerated avocado ripening and 19% spoilage waste.",
        "High unit-cost exotic produce over-buffered without perishability cap.",
    ),
    (
        "BLR-WFD-03",
        "SKU-BREAD-BR",
        date(2026, 12, 5),
        "Outer Ring Road monsoon traffic delayed Nilgiris truck by 3.2 hours past SLA.",
        "Lead-time variance sigma not inflated for heavy rain covariate.",
    ),
    (
        "BLR-HSR-04",
        "SKU-CURD-400",
        date(2026, 12, 8),
        "Sudden 10mm evening rain caused 32% spike in comfort-food staples across HSR Layout.",
        "Rain covariate threshold needed earlier pre-positioning.",
    ),
)


def _diurnal_factor(ist_hour: int, category: str) -> float:
    """Quick-commerce Bengaluru hourly shape: 8-10am breakfast + 7-10pm evening rush."""
    morning_peak = math.exp(-((ist_hour - 8.5) ** 2) / 5.5)
    evening_peak = math.exp(-((ist_hour - 20.0) ** 2) / 7.5)
    if category in ("Match-Night Beverages", "Impulse Snacks"):
        return 0.35 + 0.35 * morning_peak + 1.45 * evening_peak
    if category in ("Chilled Dairy", "Fresh Bakery", "Chilled Ready-to-Cook"):
        return 0.32 + 1.25 * morning_peak + 0.85 * evening_peak
    return 0.35 + 0.85 * morning_peak + 0.95 * evening_peak


async def seed_database(session: AsyncSession, force: bool = False) -> dict[str, int]:
    """Populate PostgreSQL 17 / SQLite with Bengaluru dark-store operational data."""
    existing_stores = (await session.execute(select(func.count()).select_from(DarkStore))).scalar_one()
    if existing_stores > 0 and not force:
        return {"status_already_seeded": 1, "stores": int(existing_stores)}

    if force:
        await session.execute(delete(PurchaseOrder))
        await session.execute(delete(IncidentPostmortem))
        await session.execute(delete(InventoryTimeseries))
        await session.execute(delete(SKU))
        await session.execute(delete(VendorSLA))
        await session.execute(delete(DarkStore))
        await session.commit()

    for store in DARK_STORES:
        session.add(
            DarkStore(
                store_id=store["store_id"],
                name=store["name"],
                zone=store["zone"],
                latitude=store["latitude"],
                longitude=store["longitude"],
                cold_storage_capacity=store["cold_storage_capacity"],
            )
        )

    for vendor in VENDORS:
        session.add(VendorSLA(**vendor))

    for sku in SKUS:
        session.add(
            SKU(
                sku_id=sku["sku_id"],
                name=sku["name"],
                category=sku["category"],
                shelf_life_hours=sku["shelf_life_hours"],
                unit_cost_inr=sku["unit_cost_inr"],
                selling_price_inr=sku["selling_price_inr"],
                stockout_penalty_inr=sku["stockout_penalty_inr"],
                vendor_id=sku["vendor_id"],
            )
        )

    await session.flush()

    weather = await fetch_bengaluru_weather()
    live_rain = weather["current_rain_mm"]
    live_temp = weather["current_temp_c"]

    rng = np.random.default_rng(seed=202612)
    end_ts = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
    hours_history = 168  # 7 days hourly telemetry
    ts_rows: list[InventoryTimeseries] = []

    # Craft realistic starting stock conditions across stores & SKUs:
    # Some critically low (triggers ORDER / HITL > 50k), some near ROP (WATCH), some healthy (HOLD)
    stock_hours_cover: dict[tuple[str, str], float] = {
        ("BLR-KRM-01", "SKU-MILK-500"): 3.2,      # Critically low -> high-volume ORDER
        ("BLR-KRM-01", "SKU-COLA-ZERO"): 2.5,     # High-cost beverage -> triggers >₹50k HITL
        ("BLR-KRM-01", "SKU-CORIANDER"): 14.0,    # Short shelf-life -> spoilage test
        ("BLR-IND-02", "SKU-AVOCADO-2"): 2.2,     # High unit-cost -> >₹50k or >15% spoilage HITL
        ("BLR-IND-02", "SKU-CHIPS-TRIO"): 3.8,
        ("BLR-WFD-03", "SKU-IDLI-BAT"): 4.0,
        ("BLR-HSR-04", "SKU-BREAD-BR"): 5.5,
    }

    for store in DARK_STORES:
        for sku in SKUS:
            target_cover_hrs = stock_hours_cover.get(
                (store["store_id"], sku["sku_id"]),
                float(rng.uniform(8.5, 22.0)),
            )
            # Simulate backward from end_ts, or forward and set final stock_on_hand cleanly
            series_units: list[float] = []
            for h in range(hours_history):
                ts = end_ts - timedelta(hours=(hours_history - 1 - h))
                ist_hour = (ts.hour + 5) % 24
                is_weekend = ts.weekday() >= 4
                is_match_night = (ts.weekday() in (2, 5, 6)) and (19 <= ist_hour <= 22)
                is_payday = ts.day in (1, 2, 14, 15, 30, 31)
                promo_pct = 15.0 if (is_weekend and sku["category"] in ("Impulse Snacks", "Match-Night Beverages")) else 0.0

                # Evening monsoon squalls on recent days
                rain_mm = live_rain if h >= hours_history - 3 else (
                    round(float(rng.uniform(4.0, 14.0)), 1)
                    if (17 <= ist_hour <= 21 and (h // 24) in (2, 5, 6))
                    else 0.0
                )
                temp_c = live_temp if h >= hours_history - 3 else round(23.0 + 4.5 * math.sin(ist_hour / 24.0 * math.pi), 1)

                base = sku["base_hourly_velocity"] * store["demand_multiplier"]
                demand = base * _diurnal_factor(ist_hour, sku["category"])
                demand *= 1.0 + sku["rain_elasticity"] * min(rain_mm / 10.0, 1.5)
                if is_match_night:
                    demand *= 1.0 + sku["match_elasticity"]
                if is_payday:
                    demand *= 1.18
                if promo_pct > 0:
                    demand *= 1.0 + (promo_pct / 100.0) * 1.4
                noisy_demand = max(1.0, round(float(demand * rng.normal(1.0, 0.11)), 1))
                series_units.append(noisy_demand)

                # Spoilage rises for short-shelf-life items during low-velocity hours
                spoilage_rate = 0.04 if sku["shelf_life_hours"] <= 48 else 0.008
                spoilage_units = round(noisy_demand * spoilage_rate * float(rng.uniform(0.5, 1.6)), 2)

                recent_avg = float(np.mean(series_units[-12:]))
                if h == hours_history - 1:
                    stock_on_hand = round(recent_avg * target_cover_hrs, 1)
                else:
                    stock_on_hand = round(recent_avg * float(rng.uniform(10.0, 26.0)), 1)

                ts_rows.append(
                    InventoryTimeseries(
                        timestamp=ts,
                        store_id=store["store_id"],
                        sku_id=sku["sku_id"],
                        units_sold=noisy_demand,
                        stock_on_hand=stock_on_hand,
                        spoilage_waste_units=spoilage_units,
                        rain_mm=rain_mm,
                        temp_c=temp_c,
                        is_match_night=is_match_night,
                        is_payday=is_payday,
                        promo_pct=promo_pct,
                    )
                )

    session.add_all(ts_rows)

    for store_id, sku_id, ev_date, summary, root_cause in INCIDENTS:
        session.add(
            IncidentPostmortem(
                store_id=store_id,
                sku_id=sku_id,
                event_date=ev_date,
                summary=summary,
                root_cause=root_cause,
                embedding=embed_text_384(f"{store_id} {sku_id} {summary} {root_cause}"),
            )
        )

    # Seed one resolved audit PO for history timeline
    session.add(
        PurchaseOrder(
            po_id="PO-BLR-SEED-001",
            thread_id="seed-thread-001",
            store_id="BLR-KRM-01",
            sku_id="SKU-IDLI-BAT",
            vendor_id="VND-NILGIRIS",
            recommended_qty=240,
            approved_qty=240,
            total_cost_inr=17280.0,
            spoilage_risk_pct=4.2,
            status="AUTO_APPROVED",
            reasoning_trace="Autonomously cleared policy gate (< ₹50,000 and spoilage risk 4.2% <= 15%).",
            created_at=end_ts - timedelta(hours=6),
            resolved_at=end_ts - timedelta(hours=6),
        )
    )

    await session.commit()
    return {
        "stores": len(DARK_STORES),
        "vendors": len(VENDORS),
        "skus": len(SKUS),
        "timeseries_rows": len(ts_rows),
        "incidents": len(INCIDENTS),
    }


async def _cli_seed() -> None:
    await db_manager.initialize()
    try:
        if db_manager.session_factory is None:
            raise RuntimeError("Session factory unavailable")
        async with db_manager.session_factory() as session:
            counts = await seed_database(session, force=True)
            print("Seeded StockPulse-AI database:", counts)
    finally:
        await db_manager.close()


if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(_cli_seed())
