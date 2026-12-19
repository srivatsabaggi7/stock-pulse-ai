"""Perishability-aware stochastic ROP, EOQ, and Newsvendor critical-fractile optimizer."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class OptimizationOutput:
    """Computed replenishment plan for a single dark-store SKU."""

    rop: float
    safety_stock: float
    eoq: int
    recommended_qty: int
    spoilage_risk_pct: float
    stockout_risk_pct: float
    critical_fractile: float
    decision: Literal["ORDER", "WATCH", "HOLD"]
    reasoning: str


class PerishabilityOptimizer:
    """Computes stochastic ROP/EOQ capped by SKU shelf-life and vendor lead-time variance."""

    @staticmethod
    def optimize(
        current_stock: float,
        p10_hourly: list[float],
        p50_hourly: list[float],
        p90_hourly: list[float],
        shelf_life_hours: int,
        mean_lead_time_hrs: float,
        lead_time_std_hrs: float,
        min_order_qty: int,
        unit_cost_inr: float,
        selling_price_inr: float,
        stockout_penalty_inr: float,
        rain_mm: float = 0.0,
    ) -> OptimizationOutput:
        """Compute perishability-capped EOQ, stochastic ROP, and spoilage/stockout tradeoffs."""
        if not p50_hourly:
            raise ValueError("p50_hourly forecast must be non-empty")

        avg_hourly_demand = max(0.5, sum(p50_hourly) / len(p50_hourly))
        # Derive hourly demand std from P90 - P10 spread (~2.563 * sigma)
        spreads = [max(0.2, hi - lo) for hi, lo in zip(p90_hourly, p10_hourly, strict=True)]
        hourly_sigma = (sum(spreads) / len(spreads)) / 2.5632

        # Rain inflates Bengaluru courier lead-time variance
        effective_lt_mean = mean_lead_time_hrs * (1.0 + 0.15 * min(rain_mm / 10.0, 1.5))
        effective_lt_std = lead_time_std_hrs * (1.0 + 0.25 * min(rain_mm / 10.0, 1.5))

        # Newsvendor critical fractile: c_u / (c_u + c_o)
        margin = max(1.0, selling_price_inr - unit_cost_inr)
        understock_cost = margin + max(0.0, stockout_penalty_inr)
        overstock_cost = max(1.0, unit_cost_inr)
        critical_fractile = round(understock_cost / (understock_cost + overstock_cost), 3)

        # Map critical fractile to z-score smoothly
        if critical_fractile >= 0.85:
            z_service = 1.65
        elif critical_fractile >= 0.70:
            z_service = 1.28
        else:
            z_service = 0.84

        # Stochastic demand during lead time std: sqrt(L * sigma_d^2 + d^2 * sigma_L^2)
        dl_variance = (
            effective_lt_mean * (hourly_sigma**2)
            + (avg_hourly_demand**2) * (effective_lt_std**2)
        )
        safety_stock = z_service * math.sqrt(max(0.0, dl_variance))
        rop = round(avg_hourly_demand * effective_lt_mean + safety_stock, 1)

        # Target cycle stock: 24h replenishment cycle, capped strictly by usable shelf life
        usable_shelf_hrs = max(6.0, float(shelf_life_hours) * 0.82)
        max_shelf_capacity = avg_hourly_demand * usable_shelf_hrs

        # Wilson-inspired quick-commerce EOQ (fixed ordering cost proxy ₹420, holding/spoilage rate)
        daily_demand = avg_hourly_demand * 24.0
        holding_cost_per_day = max(0.5, unit_cost_inr * (0.04 + 1.0 / max(12, shelf_life_hours)))
        raw_eoq = math.sqrt((2.0 * daily_demand * 420.0) / holding_cost_per_day)

        # Cap raw EOQ by shelf-life sellable capacity (and enforce MOQ if ordering)
        shelf_capped_eoq = min(raw_eoq, max_shelf_capacity)
        net_need = max(0.0, (rop + shelf_capped_eoq * 0.65) - current_stock)

        if current_stock < rop:
            decision: Literal["ORDER", "WATCH", "HOLD"] = "ORDER"
            # Cap order so stock at arrival + order <= shelf-life capacity (unless MOQ forces floor)
            expected_stock_on_arrival = max(0.0, current_stock - avg_hourly_demand * effective_lt_mean)
            max_safe_order = max(0.0, max_shelf_capacity - expected_stock_on_arrival)
            order_float = max(float(min_order_qty), min(net_need, max(float(min_order_qty), max_safe_order)))
            recommended_qty = int(round(order_float))
        elif current_stock < rop * 1.22:
            decision = "WATCH"
            recommended_qty = 0
        else:
            decision = "HOLD"
            recommended_qty = 0

        eoq_int = max(min_order_qty, int(round(shelf_capped_eoq)))

        # Compute spoilage risk % against low-demand P10 trajectory over shelf life
        p10_hourly_mean = max(0.3, sum(p10_hourly) / len(p10_hourly))
        p10_sellable_over_shelf = p10_hourly_mean * float(shelf_life_hours)
        projected_post_delivery = max(0.0, current_stock - avg_hourly_demand * effective_lt_mean) + recommended_qty
        if projected_post_delivery > p10_sellable_over_shelf and projected_post_delivery > 0:
            excess = projected_post_delivery - p10_sellable_over_shelf
            spoilage_risk_pct = round(min(95.0, (excess / projected_post_delivery) * 100.0), 1)
        else:
            spoilage_risk_pct = round(max(1.2, (12.0 / max(24, shelf_life_hours)) * 10.0), 1)

        # Stockout risk % if we do NOT order
        if current_stock < rop:
            deficit_ratio = (rop - current_stock) / max(1.0, rop)
            stockout_risk_pct = round(min(98.0, 22.0 + deficit_ratio * 75.0), 1)
        elif current_stock < rop * 1.22:
            stockout_risk_pct = 18.5
        else:
            stockout_risk_pct = 4.0

        reasoning = (
            f"Stock {current_stock:.0f} vs ROP {rop:.1f} (LT {effective_lt_mean:.1f}h ± {effective_lt_std:.1f}h, "
            f"critical fractile {critical_fractile:.2f}). Shelf life {shelf_life_hours}h caps EOQ at {eoq_int}. "
            f"Projected spoilage risk {spoilage_risk_pct:.1f}% vs stockout risk {stockout_risk_pct:.1f}%."
        )

        return OptimizationOutput(
            rop=rop,
            safety_stock=round(safety_stock, 1),
            eoq=eoq_int,
            recommended_qty=recommended_qty,
            spoilage_risk_pct=spoilage_risk_pct,
            stockout_risk_pct=stockout_risk_pct,
            critical_fractile=critical_fractile,
            decision=decision,
            reasoning=reasoning,
        )
