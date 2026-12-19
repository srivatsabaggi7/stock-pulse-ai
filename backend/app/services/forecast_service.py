"""TimesFM 3.0 multivariate covariate forecasting service with clean statistical fallback."""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass
from typing import Any, TypedDict

import numpy as np
from numpy.typing import NDArray

from backend.app.core.config import get_settings

logger = logging.getLogger(__name__)


class TimesFM3TensorBundle(TypedDict):
    """Formatted NumPy tensors matching TimesFM 3.0 multivariate + covariate contract."""

    target: NDArray[np.float32]
    past_only_covariates: NDArray[np.float32]
    past_future_covariates: NDArray[np.float32]
    horizon: int


@dataclass(frozen=True)
class QuantileForecastResult:
    """Nine-decile quantile forecast (P10..P90) plus interpolated P25/P75."""

    engine: str
    p10: list[float]
    p25: list[float]
    p50: list[float]
    p75: list[float]
    p90: list[float]
    quantiles_matrix: list[list[float]]  # shape: (horizon, 9) for deciles 0.1..0.9


def build_timesfm3_covariate_tensors(
    history_units: list[float],
    past_stock: list[float],
    past_spoilage: list[float],
    past_rain: list[float],
    future_rain: list[float],
    past_temp: list[float],
    future_temp: list[float],
    past_match: list[float],
    future_match: list[float],
    past_payday: list[float],
    future_payday: list[float],
    past_promo: list[float],
    future_promo: list[float],
    horizon: int,
) -> TimesFM3TensorBundle:
    """Format context + dynamic covariates into TimesFM 3.0 multivariate tensors.

    Shapes:
    - `target`: (1, context_len)
    - `past_only_covariates`: (2, context_len)  [stock_on_hand, spoilage_waste]
    - `past_future_covariates`: (5, context_len + horizon) [rain, temp, match, payday, promo]
    """
    context_len = len(history_units)
    if context_len == 0:
        raise ValueError("history_units must be non-empty")

    def _pad_future(past: list[float], fut: list[float]) -> NDArray[np.float32]:
        arr_p = np.asarray(past, dtype=np.float32)
        arr_f = np.asarray(fut[:horizon], dtype=np.float32)
        if len(arr_f) < horizon:
            fill_val = float(arr_f[-1]) if len(arr_f) > 0 else float(arr_p[-1])
            arr_f = np.pad(arr_f, (0, horizon - len(arr_f)), constant_values=fill_val)
        return np.concatenate([arr_p, arr_f], axis=0)

    target = np.asarray(history_units, dtype=np.float32)[None, :]
    past_only = np.stack(
        [
            np.asarray(past_stock, dtype=np.float32),
            np.asarray(past_spoilage, dtype=np.float32),
        ],
        axis=0,
    )
    past_future = np.stack(
        [
            _pad_future(past_rain, future_rain),
            _pad_future(past_temp, future_temp),
            _pad_future(past_match, future_match),
            _pad_future(past_payday, future_payday),
            _pad_future(past_promo, future_promo),
        ],
        axis=0,
    )
    return {
        "target": target,
        "past_only_covariates": past_only,
        "past_future_covariates": past_future,
        "horizon": horizon,
    }


class TimesFMForecastService:
    """Wrapper around Google TimesFM 3.0 with automatic CPU-friendly statistical fallback."""

    def __init__(self) -> None:
        self._forecaster: Any | None = None
        self._model_attempted: bool = False
        self._engine_name: str = "timesfm3-statistical-fallback"

    def _ensure_model(self) -> Any | None:
        if self._model_attempted:
            return self._forecaster
        self._model_attempted = True

        settings = get_settings()
        if not settings.timesfm_enable_model:
            return None

        try:
            import torch  # noqa: F401
            from timesfm3 import ModelConfig, TimesFM3Evaluator

            cfg = ModelConfig(
                checkpoint_path=settings.timesfm_checkpoint,
                per_core_batch_size=8,
                device=settings.timesfm_device,
            )
            self._forecaster = TimesFM3Evaluator(cfg)
            self._engine_name = "timesfm-3.0-pytorch"
            logger.info("Loaded TimesFM 3.0 checkpoint %s", settings.timesfm_checkpoint)
        except Exception as exc:
            logger.warning("TimesFM 3.0 weights unavailable (%s); using statistical fallback.", exc)
            self._forecaster = None
            self._engine_name = "timesfm3-statistical-fallback"
        return self._forecaster

    def forecast_quantiles(
        self,
        bundle: TimesFM3TensorBundle,
        future_hours_ist: list[int],
        category: str,
    ) -> QuantileForecastResult:
        """Run TimesFM 3.0 multivariate covariate inference or calibrated statistical fallback."""
        horizon = bundle["horizon"]
        forecaster = self._ensure_model()

        if forecaster is not None:
            try:
                outputs = list(
                    forecaster.predict_batch(
                        contexts=[bundle["target"]],
                        horizon=horizon,
                        past_only_covariates=[bundle["past_only_covariates"]],
                        past_future_covariates=[bundle["past_future_covariates"]],
                        return_quantiles=True,
                        use_symmetric_averaging=False,
                    )
                )
                q_raw = np.asarray(outputs[0].quantiles[0], dtype=np.float32)  # (horizon, 9)
                q_raw = np.clip(q_raw, 0.2, None)
                return self._pack_quantiles(q_raw, engine=self._engine_name)
            except Exception as exc:
                logger.warning("TimesFM 3.0 runtime inference error (%s); falling back.", exc)

        # Statistical Covariate-Aware Quantile Engine (matches exact 9-decile TimesFM 3.0 shape)
        y = bundle["target"][0]
        pf = bundle["past_future_covariates"]
        context_len = len(y)

        # Estimate diurnal baseline from trailing 72h (or available window)
        tail = y[-min(72, context_len) :]
        base_level = float(np.median(tail))
        mad = float(np.median(np.abs(tail - base_level))) * 1.4826
        sigma_base = max(mad, base_level * 0.14, 1.0)

        # Category elasticities aligned with Bengaluru quick-commerce behavior
        rain_sens = 0.28 if category in ("Chilled Dairy", "Fresh Bakery", "Chilled Ready-to-Cook") else 0.16
        match_sens = 0.70 if category in ("Match-Night Beverages", "Impulse Snacks") else 0.12

        # Compute recent 24h vs prior 24h momentum ratio (bounded)
        if context_len >= 48:
            recent_24 = float(np.mean(y[-24:]))
            prev_24 = float(np.mean(y[-48:-24])) + 1e-6
            trend_mult = max(0.85, min(1.20, recent_24 / prev_24))
        else:
            trend_mult = 1.0

        # Normal decile z-scores for P10..P90
        z_deciles = np.array(
            [-1.2816, -0.8416, -0.5244, -0.2533, 0.0, 0.2533, 0.5244, 0.8416, 1.2816],
            dtype=np.float32,
        )

        q_matrix = np.zeros((horizon, 9), dtype=np.float32)
        for step in range(horizon):
            idx = context_len + step
            rain_mm = float(pf[0, idx])
            temp_c = float(pf[1, idx])
            is_match = float(pf[2, idx])
            is_payday = float(pf[3, idx])
            promo_pct = float(pf[4, idx])

            ist_hr = future_hours_ist[step] if step < len(future_hours_ist) else (step % 24)
            morning = math.exp(-((ist_hr - 8.5) ** 2) / 5.5)
            evening = math.exp(-((ist_hr - 20.0) ** 2) / 7.5)
            if category in ("Match-Night Beverages", "Impulse Snacks"):
                diurnal = 0.42 + 0.32 * morning + 1.38 * evening
            elif category in ("Chilled Dairy", "Fresh Bakery", "Chilled Ready-to-Cook"):
                diurnal = 0.38 + 1.20 * morning + 0.85 * evening
            else:
                diurnal = 0.40 + 0.82 * morning + 0.92 * evening

            cov_mult = 1.0
            cov_mult += rain_sens * min(rain_mm / 10.0, 1.8)
            cov_mult += 0.015 * max(0.0, temp_c - 28.0)
            cov_mult += match_sens * (1.0 if is_match > 0.5 else 0.0)
            cov_mult += 0.18 * (1.0 if is_payday > 0.5 else 0.0)
            cov_mult += (promo_pct / 100.0) * 1.35

            point = max(1.0, base_level * (0.72 + 0.28 * diurnal) * trend_mult * cov_mult)
            horizon_spread = 1.0 + 0.018 * step
            step_sigma = sigma_base * horizon_spread * (1.0 + 0.15 * min(rain_mm / 10.0, 1.0))
            q_matrix[step, :] = np.clip(point + z_deciles * step_sigma, 0.5, None)

        return self._pack_quantiles(q_matrix, engine="timesfm3-statistical-fallback")

    @staticmethod
    def _pack_quantiles(q_matrix: NDArray[np.float32], engine: str) -> QuantileForecastResult:
        p10 = [round(float(v), 2) for v in q_matrix[:, 0]]
        p20 = q_matrix[:, 1]
        p30 = q_matrix[:, 2]
        p50 = [round(float(v), 2) for v in q_matrix[:, 4]]
        p70 = q_matrix[:, 6]
        p80 = q_matrix[:, 7]
        p90 = [round(float(v), 2) for v in q_matrix[:, 8]]
        p25 = [round(float(0.5 * (a + b)), 2) for a, b in zip(p20, p30, strict=True)]
        p75 = [round(float(0.5 * (a + b)), 2) for a, b in zip(p70, p80, strict=True)]
        matrix_list = [[round(float(val), 2) for val in row] for row in q_matrix]

        return QuantileForecastResult(
            engine=engine,
            p10=p10,
            p25=p25,
            p50=p50,
            p75=p75,
            p90=p90,
            quantiles_matrix=matrix_list,
        )


forecast_service = TimesFMForecastService()
