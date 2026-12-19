"""Unit tests for TimesFM 3.0 multivariate covariate tensor formatting & quantile output."""

from __future__ import annotations

import numpy as np

from backend.app.services.forecast_service import (
    TimesFMForecastService,
    build_timesfm3_covariate_tensors,
)


def test_timesfm3_covariate_tensor_shapes() -> None:
    """Tensors must match TimesFM 3.0 past-only (2, C) and past-future (5, C + H) shapes."""
    ctx_len = 48
    horizon = 24
    history = [20.0 + (i % 6) for i in range(ctx_len)]

    bundle = build_timesfm3_covariate_tensors(
        history_units=history,
        past_stock=[150.0] * ctx_len,
        past_spoilage=[0.5] * ctx_len,
        past_rain=[0.0] * ctx_len,
        future_rain=[8.0] * horizon,
        past_temp=[25.0] * ctx_len,
        future_temp=[22.0] * horizon,
        past_match=[0.0] * ctx_len,
        future_match=[1.0] * horizon,
        past_payday=[0.0] * ctx_len,
        future_payday=[0.0] * horizon,
        past_promo=[0.0] * ctx_len,
        future_promo=[15.0] * horizon,
        horizon=horizon,
    )

    assert bundle["target"].shape == (1, ctx_len)
    assert bundle["target"].dtype == np.float32
    assert bundle["past_only_covariates"].shape == (2, ctx_len)
    assert bundle["past_future_covariates"].shape == (5, ctx_len + horizon)


def test_quantile_monotonicity_and_covariate_sensitivity() -> None:
    """P10 <= P25 <= P50 <= P75 <= P90 across horizon, and match-night lifts beverage demand."""
    svc = TimesFMForecastService()
    ctx_len = 72
    horizon = 24
    history = [15.0 + float(i % 5) for i in range(ctx_len)]
    hours_ist = [(18 + i) % 24 for i in range(horizon)]

    baseline_bundle = build_timesfm3_covariate_tensors(
        history_units=history,
        past_stock=[200.0] * ctx_len,
        past_spoilage=[0.1] * ctx_len,
        past_rain=[0.0] * ctx_len,
        future_rain=[0.0] * horizon,
        past_temp=[26.0] * ctx_len,
        future_temp=[26.0] * horizon,
        past_match=[0.0] * ctx_len,
        future_match=[0.0] * horizon,
        past_payday=[0.0] * ctx_len,
        future_payday=[0.0] * horizon,
        past_promo=[0.0] * ctx_len,
        future_promo=[0.0] * horizon,
        horizon=horizon,
    )
    match_bundle = build_timesfm3_covariate_tensors(
        history_units=history,
        past_stock=[200.0] * ctx_len,
        past_spoilage=[0.1] * ctx_len,
        past_rain=[0.0] * ctx_len,
        future_rain=[0.0] * horizon,
        past_temp=[26.0] * ctx_len,
        future_temp=[26.0] * horizon,
        past_match=[0.0] * ctx_len,
        future_match=[1.0] * horizon,
        past_payday=[0.0] * ctx_len,
        future_payday=[1.0] * horizon,
        past_promo=[0.0] * ctx_len,
        future_promo=[20.0] * horizon,
        horizon=horizon,
    )

    base_res = svc.forecast_quantiles(baseline_bundle, hours_ist, "Match-Night Beverages")
    match_res = svc.forecast_quantiles(match_bundle, hours_ist, "Match-Night Beverages")

    assert len(base_res.quantiles_matrix) == horizon
    assert len(base_res.quantiles_matrix[0]) == 9
    for idx in range(horizon):
        assert (
            base_res.p10[idx]
            <= base_res.p25[idx]
            <= base_res.p50[idx]
            <= base_res.p75[idx]
            <= base_res.p90[idx]
        )
        assert match_res.p50[idx] > base_res.p50[idx]
