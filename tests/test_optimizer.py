"""Unit tests for perishability-capped EOQ, stochastic ROP, and Newsvendor critical fractile."""

from __future__ import annotations

from backend.app.services.optimizer_service import PerishabilityOptimizer


def test_perishability_caps_eoq_for_short_shelf_life() -> None:
    """Short shelf-life leafy greens (28h) must cap EOQ below 28h * velocity * 0.82."""
    p50 = [10.0] * 24
    p10 = [7.0] * 24
    p90 = [13.0] * 24

    opt = PerishabilityOptimizer.optimize(
        current_stock=25.0,
        p10_hourly=p10,
        p50_hourly=p50,
        p90_hourly=p90,
        shelf_life_hours=28,
        mean_lead_time_hrs=6.0,
        lead_time_std_hrs=1.5,
        min_order_qty=30,
        unit_cost_inr=14.0,
        selling_price_inr=22.0,
        stockout_penalty_inr=15.0,
        rain_mm=0.0,
    )

    assert opt.decision == "ORDER"
    max_shelf_cap = int(round(10.0 * 28 * 0.82))
    assert opt.eoq <= max_shelf_cap + 1
    assert opt.recommended_qty <= max_shelf_cap + 10
    assert 0.0 < opt.critical_fractile < 1.0


def test_rain_inflates_stochastic_rop_and_lead_time_buffer() -> None:
    """Heavy rain covariate increases effective lead-time variance and raises ROP."""
    p50 = [20.0] * 24
    p10 = [15.0] * 24
    p90 = [25.0] * 24

    dry = PerishabilityOptimizer.optimize(
        current_stock=120.0,
        p10_hourly=p10,
        p50_hourly=p50,
        p90_hourly=p90,
        shelf_life_hours=48,
        mean_lead_time_hrs=5.0,
        lead_time_std_hrs=1.2,
        min_order_qty=40,
        unit_cost_inr=23.0,
        selling_price_inr=26.0,
        stockout_penalty_inr=18.0,
        rain_mm=0.0,
    )
    monsoon = PerishabilityOptimizer.optimize(
        current_stock=120.0,
        p10_hourly=p10,
        p50_hourly=p50,
        p90_hourly=p90,
        shelf_life_hours=48,
        mean_lead_time_hrs=5.0,
        lead_time_std_hrs=1.2,
        min_order_qty=40,
        unit_cost_inr=23.0,
        selling_price_inr=26.0,
        stockout_penalty_inr=18.0,
        rain_mm=12.0,
    )

    assert monsoon.rop > dry.rop
    assert monsoon.safety_stock > dry.safety_stock


def test_decision_watch_and_hold_thresholds() -> None:
    """Inventory above 1.22x ROP yields HOLD; between 1.0x and 1.22x ROP yields WATCH."""
    p50 = [10.0] * 24
    p10 = [8.0] * 24
    p90 = [12.0] * 24

    probe = PerishabilityOptimizer.optimize(
        current_stock=10.0,
        p10_hourly=p10,
        p50_hourly=p50,
        p90_hourly=p90,
        shelf_life_hours=72,
        mean_lead_time_hrs=4.0,
        lead_time_std_hrs=1.0,
        min_order_qty=20,
        unit_cost_inr=50.0,
        selling_price_inr=70.0,
        stockout_penalty_inr=30.0,
    )

    watch = PerishabilityOptimizer.optimize(
        current_stock=probe.rop * 1.10,
        p10_hourly=p10,
        p50_hourly=p50,
        p90_hourly=p90,
        shelf_life_hours=72,
        mean_lead_time_hrs=4.0,
        lead_time_std_hrs=1.0,
        min_order_qty=20,
        unit_cost_inr=50.0,
        selling_price_inr=70.0,
        stockout_penalty_inr=30.0,
    )
    hold = PerishabilityOptimizer.optimize(
        current_stock=probe.rop * 1.50,
        p10_hourly=p10,
        p50_hourly=p50,
        p90_hourly=p90,
        shelf_life_hours=72,
        mean_lead_time_hrs=4.0,
        lead_time_std_hrs=1.0,
        min_order_qty=20,
        unit_cost_inr=50.0,
        selling_price_inr=70.0,
        stockout_penalty_inr=30.0,
    )

    assert watch.decision == "WATCH"
    assert watch.recommended_qty == 0
    assert hold.decision == "HOLD"
    assert hold.recommended_qty == 0
