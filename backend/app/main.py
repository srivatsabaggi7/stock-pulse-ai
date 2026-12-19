"""FastAPI application entrypoint with async lifespan, DB initialization, and seeding."""

from __future__ import annotations

import asyncio
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.api.legacy_routes import legacy_router
from backend.app.api.routes import reset_graph_cache
from backend.app.api.routes import router as v1_router
from backend.app.core.config import get_settings
from backend.app.db.session import db_manager
from data.seed_qcom import seed_database

# psycopg async requires SelectorEventLoop on Windows
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Manage PostgreSQL 17 / SQLite + AsyncPostgresSaver lifecycle and initial seed."""
    await db_manager.initialize()
    reset_graph_cache()
    if db_manager.session_factory is not None:
        async with db_manager.session_factory() as session:
            await seed_database(session, force=False)
    try:
        yield
    finally:
        await db_manager.close()


def create_app() -> FastAPI:
    """Construct configured FastAPI instance."""
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="2.0.0",
        description="Quick Commerce Dark-Store Inventory Intelligence & Autonomous Replenishment System",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(v1_router)
    app.include_router(legacy_router)
    return app


app = create_app()
