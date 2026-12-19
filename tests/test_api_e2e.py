"""End-to-end FastAPI API integration tests using httpx ASGITransport."""

from __future__ import annotations

from pathlib import Path

from httpx import ASGITransport, AsyncClient

from backend.app.api.routes import reset_graph_cache
from backend.app.db.session import db_manager
from backend.app.main import create_app
from data.seed_qcom import seed_database


async def test_api_endpoints_end_to_end(tmp_path: Path) -> None:
    """Verify health, store matrix, SKU ledger, TimesFM simulation, and pgvector incident search."""
    db_path = tmp_path / "api_e2e.db"
    await db_manager.initialize(f"sqlite+aiosqlite:///{db_path}")
    reset_graph_cache()
    try:
        assert db_manager.session_factory is not None
        async with db_manager.session_factory() as session:
            await seed_database(session, force=True)

        app = create_app()
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://testserver") as client:
            health = await client.get("/api/v1/health")
            assert health.status_code == 200
            assert health.json()["stores_count"] == 4
            assert health.json()["skus_count"] == 8

            stores_resp = await client.get("/api/v1/stores/health")
            assert stores_resp.status_code == 200
            stores = stores_resp.json()
            assert len(stores) == 4

            skus_resp = await client.get("/api/v1/stores/BLR-KRM-01/skus")
            assert skus_resp.status_code == 200
            assert len(skus_resp.json()) == 8

            sim_resp = await client.post(
                "/api/v1/forecast/simulate",
                json={
                    "store_id": "BLR-KRM-01",
                    "sku_id": "SKU-COLA-ZERO",
                    "horizon_hours": 24,
                    "covariates": {"is_match_night": True, "rain_mm": 5.0, "promo_pct": 15.0},
                },
            )
            assert sim_resp.status_code == 200
            sim_data = sim_resp.json()
            assert len(sim_data["p50"]) == 24
            assert len(sim_data["quantiles_matrix"]) == 24

            inc_resp = await client.get("/api/v1/incidents", params={"q": "monsoon cloudburst"})
            assert inc_resp.status_code == 200
            assert len(inc_resp.json()) >= 1
    finally:
        await db_manager.close()
