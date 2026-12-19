"""Async SQLAlchemy engine, pgvector similarity search, and LangGraph checkpointer."""

from __future__ import annotations

import hashlib
import logging
import math
import re
from collections.abc import AsyncGenerator
from pathlib import Path
from typing import Any, cast

import numpy as np
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import MemorySaver
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from psycopg_pool import AsyncConnectionPool
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from backend.app.core.config import get_settings
from backend.app.db.models import Base, IncidentPostmortem

logger = logging.getLogger(__name__)

EMBEDDING_DIM = 384
_DOMAIN_CONCEPTS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("monsoon_rain", ("rain", "monsoon", "waterlog", "flood", "storm", "wet", "downpour")),
    ("ipl_match", ("ipl", "match", "chinnaswamy", "rcb", "cricket", "night", "surge")),
    ("payday_spike", ("payday", "salary", "weekend", "month-end", "bonus")),
    ("cold_chain_spoilage", ("spoilage", "expiry", "chiller", "cold", "milk", "dairy", "waste")),
    ("traffic_lead_time", ("traffic", "jam", "silk board", "outer ring", "delay", "vendor", "sla")),
    ("promo_discount", ("promo", "discount", "flash", "sale", "offer")),
)


def embed_text_384(content: str) -> list[float]:
    """Produce a deterministic L2-normalized 384-dim semantic embedding for incident matching."""
    vec = np.zeros(EMBEDDING_DIM, dtype=np.float32)
    lowered = content.lower()
    tokens = re.findall(r"[a-z0-9_]+", lowered)

    # First 64 dimensions encode explicit operational concepts for strong semantic recall
    for idx, (_concept, keywords) in enumerate(_DOMAIN_CONCEPTS):
        hits = sum(1 for kw in keywords if kw in lowered)
        if hits > 0:
            base_slot = idx * 8
            vec[base_slot : base_slot + 8] += float(hits) * 1.5

    # Remaining 320 dimensions encode hashed token + bigram projections
    for token in tokens:
        digest = hashlib.sha256(token.encode("utf-8")).digest()
        bucket = 64 + (int.from_bytes(digest[:2], "big") % (EMBEDDING_DIM - 64))
        sign = 1.0 if (digest[2] % 2 == 0) else -1.0
        vec[bucket] += sign

    for i in range(max(0, len(tokens) - 1)):
        bigram = f"{tokens[i]}_{tokens[i + 1]}"
        digest = hashlib.blake2b(bigram.encode("utf-8"), digest_size=8).digest()
        bucket = 64 + (int.from_bytes(digest[:2], "big") % (EMBEDDING_DIM - 64))
        vec[bucket] += 0.75

    norm = float(np.linalg.norm(vec))
    if norm > 0.0:
        vec = vec / norm
    return [round(float(x), 6) for x in vec]


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=False))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


class DatabaseManager:
    """Manages async SQLAlchemy sessions and LangGraph durable checkpointer."""

    def __init__(self) -> None:
        self.engine: AsyncEngine | None = None
        self.session_factory: async_sessionmaker[AsyncSession] | None = None
        self.backend_kind: str = "uninitialized"
        self._pg_pool: AsyncConnectionPool[Any] | None = None
        self.checkpointer: BaseCheckpointSaver[Any] = MemorySaver()

    async def initialize(self, database_url: str | None = None) -> None:
        """Initialize PostgreSQL 17 + pgvector or fall back cleanly to local SQLite."""
        settings = get_settings()
        target_url = database_url or settings.database_url

        if target_url.startswith("postgresql"):
            engine = None
            pool: AsyncConnectionPool[Any] | None = None
            try:
                import asyncio

                engine = create_async_engine(
                    target_url,
                    echo=False,
                    pool_pre_ping=True,
                    connect_args={"connect_timeout": 2},
                )

                async def _probe_and_setup() -> AsyncConnectionPool[Any]:
                    assert engine is not None
                    async with engine.begin() as conn:
                        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
                        await conn.run_sync(Base.metadata.create_all)

                    pg_dsn = target_url.replace("postgresql+psycopg://", "postgresql://")
                    pg_pool: AsyncConnectionPool[Any] = AsyncConnectionPool(
                        conninfo=pg_dsn,
                        max_size=10,
                        kwargs={"autocommit": True, "connect_timeout": 2},
                        open=False,
                    )
                    await pg_pool.open()
                    pg_saver = AsyncPostgresSaver(pg_pool)
                    await pg_saver.setup()
                    return pg_pool

                pool = await asyncio.wait_for(_probe_and_setup(), timeout=4.0)
                pg_saver = AsyncPostgresSaver(pool)

                self.engine = engine
                self.session_factory = async_sessionmaker(engine, expire_on_commit=False)
                self._pg_pool = pool
                self.checkpointer = pg_saver
                self.backend_kind = "postgresql+pgvector"
                logger.info("Connected to PostgreSQL 17 + pgvector with AsyncPostgresSaver.")
                return
            except Exception as exc:
                if pool is not None:
                    await pool.close()
                if engine is not None:
                    await engine.dispose()
                if not settings.allow_sqlite_fallback:
                    raise
                logger.warning(
                    "PostgreSQL unreachable (%s); activating local-first SQLite fallback.",
                    exc,
                )
                target_url = settings.sqlite_url

        # SQLite local-first fallback (used for zero-infra dev/tests when Postgres isn't running)
        if target_url.startswith("sqlite") and ":///" in target_url:
            db_file = target_url.split(":///", 1)[1]
            if db_file != ":memory:":
                Path(db_file).parent.mkdir(parents=True, exist_ok=True)

        engine = create_async_engine(target_url, echo=False)
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        self.engine = engine
        self.session_factory = async_sessionmaker(engine, expire_on_commit=False)
        self.checkpointer = MemorySaver()
        self.backend_kind = "sqlite+memorysaver"
        logger.info("Initialized local SQLite store (%s) with MemorySaver.", target_url)

    async def close(self) -> None:
        """Dispose connection pools cleanly."""
        if self._pg_pool is not None:
            await self._pg_pool.close()
            self._pg_pool = None
        if self.engine is not None:
            await self.engine.dispose()
            self.engine = None

    async def search_similar_incidents(
        self,
        session: AsyncSession,
        query_text: str,
        store_id: str | None = None,
        limit: int = 3,
    ) -> list[dict[str, Any]]:
        """Query incident_postmortems via pgvector cosine distance or Python fallback."""
        query_vec = embed_text_384(query_text)

        if self.backend_kind == "postgresql+pgvector":
            distance_expr = IncidentPostmortem.embedding.cosine_distance(query_vec)
            stmt = select(IncidentPostmortem, distance_expr.label("distance"))
            if store_id:
                stmt = stmt.where(IncidentPostmortem.store_id == store_id)
            stmt = stmt.order_by(distance_expr).limit(limit)
            rows = (await session.execute(stmt)).all()
            return [
                {
                    "id": row[0].id,
                    "store_id": row[0].store_id,
                    "sku_id": row[0].sku_id,
                    "event_date": row[0].event_date.isoformat(),
                    "summary": row[0].summary,
                    "root_cause": row[0].root_cause,
                    "similarity": round(max(0.0, 1.0 - float(row[1])), 4),
                }
                for row in rows
            ]

        stmt_all = select(IncidentPostmortem)
        if store_id:
            stmt_all = stmt_all.where(IncidentPostmortem.store_id == store_id)
        incidents = (await session.execute(stmt_all)).scalars().all()
        scored: list[dict[str, Any]] = [
            {
                "id": inc.id,
                "store_id": inc.store_id,
                "sku_id": inc.sku_id,
                "event_date": inc.event_date.isoformat(),
                "summary": inc.summary,
                "root_cause": inc.root_cause,
                "similarity": round(_cosine_similarity(query_vec, inc.embedding), 4),
            }
            for inc in incidents
        ]
        scored.sort(key=lambda item: cast(float, item["similarity"]), reverse=True)
        return scored[:limit]


db_manager = DatabaseManager()


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency yielding an async SQLAlchemy session."""
    if db_manager.session_factory is None:
        raise RuntimeError("DatabaseManager is not initialized")
    async with db_manager.session_factory() as session:
        yield session
