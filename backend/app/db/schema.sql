-- StockPulse-AI PostgreSQL 17 + pgvector Schema
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS dark_stores (
    store_id VARCHAR(32) PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    zone VARCHAR(80) NOT NULL,
    latitude DOUBLE PRECISION NOT NULL,
    longitude DOUBLE PRECISION NOT NULL,
    cold_storage_capacity INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS vendor_slas (
    vendor_id VARCHAR(32) PRIMARY KEY,
    vendor_name VARCHAR(140) NOT NULL,
    mean_lead_time_hrs DOUBLE PRECISION NOT NULL,
    lead_time_std_hrs DOUBLE PRECISION NOT NULL,
    min_order_qty INTEGER NOT NULL,
    reliability_score DOUBLE PRECISION NOT NULL
);

CREATE TABLE IF NOT EXISTS skus (
    sku_id VARCHAR(32) PRIMARY KEY,
    name VARCHAR(140) NOT NULL,
    category VARCHAR(80) NOT NULL,
    shelf_life_hours INTEGER NOT NULL,
    unit_cost_inr DOUBLE PRECISION NOT NULL,
    selling_price_inr DOUBLE PRECISION NOT NULL,
    stockout_penalty_inr DOUBLE PRECISION NOT NULL,
    vendor_id VARCHAR(32) NOT NULL REFERENCES vendor_slas(vendor_id)
);

CREATE TABLE IF NOT EXISTS inventory_timeseries (
    id SERIAL PRIMARY KEY,
    timestamp TIMESTAMPTZ NOT NULL,
    store_id VARCHAR(32) NOT NULL REFERENCES dark_stores(store_id),
    sku_id VARCHAR(32) NOT NULL REFERENCES skus(sku_id),
    units_sold DOUBLE PRECISION NOT NULL,
    stock_on_hand DOUBLE PRECISION NOT NULL,
    spoilage_waste_units DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    rain_mm DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    temp_c DOUBLE PRECISION NOT NULL DEFAULT 25.0,
    is_match_night BOOLEAN NOT NULL DEFAULT FALSE,
    is_payday BOOLEAN NOT NULL DEFAULT FALSE,
    promo_pct DOUBLE PRECISION NOT NULL DEFAULT 0.0
);

CREATE INDEX IF NOT EXISTS ix_inventory_timeseries_ts ON inventory_timeseries(timestamp);
CREATE INDEX IF NOT EXISTS ix_inventory_timeseries_store_sku ON inventory_timeseries(store_id, sku_id);

CREATE TABLE IF NOT EXISTS incident_postmortems (
    id SERIAL PRIMARY KEY,
    store_id VARCHAR(32) NOT NULL REFERENCES dark_stores(store_id),
    sku_id VARCHAR(32) NOT NULL REFERENCES skus(sku_id),
    event_date DATE NOT NULL,
    summary TEXT NOT NULL,
    root_cause TEXT NOT NULL,
    embedding VECTOR(384) NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_incident_postmortems_embedding
    ON incident_postmortems USING hnsw (embedding vector_cosine_ops);

CREATE TABLE IF NOT EXISTS purchase_orders (
    po_id VARCHAR(48) PRIMARY KEY,
    thread_id VARCHAR(64) NOT NULL,
    store_id VARCHAR(32) NOT NULL REFERENCES dark_stores(store_id),
    sku_id VARCHAR(32) NOT NULL REFERENCES skus(sku_id),
    vendor_id VARCHAR(32) NOT NULL REFERENCES vendor_slas(vendor_id),
    recommended_qty INTEGER NOT NULL,
    approved_qty INTEGER,
    total_cost_inr DOUBLE PRECISION NOT NULL,
    spoilage_risk_pct DOUBLE PRECISION NOT NULL,
    status VARCHAR(32) NOT NULL DEFAULT 'PENDING_HITL',
    reasoning_trace TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    resolved_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS ix_purchase_orders_thread_id ON purchase_orders(thread_id);
