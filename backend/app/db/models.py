"""SQLAlchemy 2.0 ORM models for StockPulse-AI (PostgreSQL 17 + pgvector & SQLite fallback)."""

from datetime import UTC, datetime
from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.engine import Dialect
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.types import TypeDecorator


class VectorEmbedding(TypeDecorator[list[float]]):
    """Stores 384-dim embeddings as pgvector VECTOR(384) on PostgreSQL and JSON on SQLite."""

    impl = JSON
    cache_ok = True

    def __init__(self, dim: int = 384) -> None:
        super().__init__()
        self.dim = dim

    def load_dialect_impl(self, dialect: Dialect) -> Any:
        if dialect.name == "postgresql":
            return dialect.type_descriptor(Vector(self.dim))
        return dialect.type_descriptor(JSON())

    def process_bind_param(
        self, value: list[float] | None, dialect: Dialect
    ) -> list[float] | None:
        if value is None:
            return None
        return [float(x) for x in value]

    def process_result_value(
        self, value: Any, dialect: Dialect
    ) -> list[float] | None:
        if value is None:
            return None
        return [float(x) for x in value]


class Base(DeclarativeBase):
    """Base ORM class."""


class DarkStore(Base):
    """Bengaluru dark-store node metadata."""

    __tablename__ = "dark_stores"

    store_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    zone: Mapped[str] = mapped_column(String(80), nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    cold_storage_capacity: Mapped[int] = mapped_column(Integer, nullable=False)


class VendorSLA(Base):
    """Vendor SLA metrics and lead-time uncertainty parameters."""

    __tablename__ = "vendor_slas"

    vendor_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    vendor_name: Mapped[str] = mapped_column(String(140), nullable=False)
    mean_lead_time_hrs: Mapped[float] = mapped_column(Float, nullable=False)
    lead_time_std_hrs: Mapped[float] = mapped_column(Float, nullable=False)
    min_order_qty: Mapped[int] = mapped_column(Integer, nullable=False)
    reliability_score: Mapped[float] = mapped_column(Float, nullable=False)


class SKU(Base):
    """Quick-commerce SKU catalog with perishability & financial economics."""

    __tablename__ = "skus"

    sku_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(140), nullable=False)
    category: Mapped[str] = mapped_column(String(80), nullable=False)
    shelf_life_hours: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_cost_inr: Mapped[float] = mapped_column(Float, nullable=False)
    selling_price_inr: Mapped[float] = mapped_column(Float, nullable=False)
    stockout_penalty_inr: Mapped[float] = mapped_column(Float, nullable=False)
    vendor_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("vendor_slas.vendor_id"), nullable=False
    )


class InventoryTimeseries(Base):
    """Hourly dark-store POS velocity, inventory state, spoilage, and weather/event covariates."""

    __tablename__ = "inventory_timeseries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    store_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("dark_stores.store_id"), index=True
    )
    sku_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("skus.sku_id"), index=True
    )
    units_sold: Mapped[float] = mapped_column(Float, nullable=False)
    stock_on_hand: Mapped[float] = mapped_column(Float, nullable=False)
    spoilage_waste_units: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    rain_mm: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    temp_c: Mapped[float] = mapped_column(Float, nullable=False, default=25.0)
    is_match_night: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_payday: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    promo_pct: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)


class IncidentPostmortem(Base):
    """Historical dark-store incident postmortems with 384-dim pgvector embeddings."""

    __tablename__ = "incident_postmortems"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    store_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("dark_stores.store_id"), index=True
    )
    sku_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("skus.sku_id"), index=True
    )
    event_date: Mapped[datetime] = mapped_column(Date, nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    root_cause: Mapped[str] = mapped_column(Text, nullable=False)
    embedding: Mapped[list[float]] = mapped_column(VectorEmbedding(384), nullable=False)


class PurchaseOrder(Base):
    """Autonomous & HITL-reviewed purchase orders persisted per LangGraph thread."""

    __tablename__ = "purchase_orders"

    po_id: Mapped[str] = mapped_column(String(48), primary_key=True)
    thread_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    store_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("dark_stores.store_id"), nullable=False
    )
    sku_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("skus.sku_id"), nullable=False
    )
    vendor_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("vendor_slas.vendor_id"), nullable=False
    )
    recommended_qty: Mapped[int] = mapped_column(Integer, nullable=False)
    approved_qty: Mapped[int | None] = mapped_column(Integer, nullable=True)
    total_cost_inr: Mapped[float] = mapped_column(Float, nullable=False)
    spoilage_risk_pct: Mapped[float] = mapped_column(Float, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="PENDING_HITL")
    reasoning_trace: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC)
    )
    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
