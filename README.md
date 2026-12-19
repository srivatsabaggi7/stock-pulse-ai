# StockPulse AI

![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-116A52?style=flat-square)
![FastAPI](https://img.shields.io/badge/FastAPI-Async-116A52?style=flat-square)
![LangGraph](https://img.shields.io/badge/LangGraph-StateGraph%20%2B%20HITL-7A2E5D?style=flat-square)
![TimesFM 3.0](https://img.shields.io/badge/TimesFM-3.0-116A52?style=flat-square)
![PostgreSQL 17 + pgvector](https://img.shields.io/badge/PostgreSQL%2017-pgvector-162C25?style=flat-square)
![React 19](https://img.shields.io/badge/React-19%20%2B%20TypeScript-116A52?style=flat-square)
![Plotly.js](https://img.shields.io/badge/Plotly.js-P10--P90-7A2E5D?style=flat-square)
![Docker](https://img.shields.io/badge/Docker-Compose-162C25?style=flat-square)

Autonomous quick-commerce inventory intelligence and replenishment system that prevents 10-minute delivery stockouts and perishable dairy/produce spoilage across Bengaluru dark stores using live Open-Meteo weather covariates, Google TimesFM 3.0 quantile forecasting, LangGraph multi-agent orchestration, and human-in-the-loop purchase order approvals.

**Live Interactive Preview (GitHub Pages)**: https://srivatsabaggi7.github.io/stock-pulse-ai/

---

## The Problem & Why This Architecture

Quick-commerce micro-fulfillment hubs operate on tight unit-economics margins between two competing failure modes:
- **10-minute SLA stockout penalties**: Running out of high-velocity essentials (milk, curd, bread, match-night beverages) causes immediate basket abandonment and SLA breaches.
- **24–72 hour perishability write-offs**: Over-buffering short-shelf-life produce and chilled dairy triggers cold-bin spoilage write-offs.
- **Static historical models miss external shocks**: Simple moving averages ignore Bengaluru convective rain surges, RCB match-night spikes, payday weekends, and app flash promos—all of which are known *before* or *during* the forecast horizon.

StockPulse AI solves this by combining covariate-aware zero-shot quantile forecasting (`TimesFM 3.0`), `pgvector` historical incident recall, shelf-life-capped Newsvendor optimization, and durable LangGraph human-in-the-loop (`interrupt()` / `Command(resume=...)`) policy gates inside a single operational loop.

---

## Architecture Overview

```mermaid
flowchart LR
    subgraph L1["1. Data Ingestion & Unified Storage"]
        OM["Open-Meteo Live Weather API"] --> PG[("PostgreSQL 17 + pgvector<br/>AsyncPostgresSaver")]
        POS["Hourly Dark-Store POS & Events"] --> PG
    end

    subgraph L2["2. LangGraph Multi-Agent Orchestrator"]
        SR["1. supervisor_router"] -->|"Send() per dark store"| AMD["2. anomaly_memory_detective"]
        AMD --> TF["3. timesfm_forecaster"]
        TF --> PRO["4. perishability_risk_optimizer"]
        PRO --> DS["5. decision_synthesizer"]
        DS --> PGR{"6. policy_gate_router"}
        PGR -->|"PO > ₹50k or Spoilage > 15%"| HITL["7. hitl_approval_gate<br/>interrupt()"]
        PGR -->|"Auto-cleared"| CPO["8. commit_purchase_orders"]
        HITL -->|"Command(resume=...)"| CPO
    end

    subgraph L3["3. React 19 Dispatch Terminal"]
        UI["Dark-Store Pulse Matrix & Plotly P10-P90 Fan Chart"]
        SSE["Live SSE Execution Trace Stepper"]
        DRAWER["HITL Purchase Order Approval Drawer"]
    end

    PG <-->|"SQL + Vector Recall + Checkpoints"| L2
    L2 -->|"EventSource SSE"| SSE
    HITL -->|"Pause Payload"| DRAWER
    DRAWER -->|"POST /resume"| HITL
    UI <-->|"REST + Covariate Sim"| L2
```

### LangGraph 8-Node Walkthrough
1. **`supervisor_router`**: Validates dark-store and SKU scope (`BLR-KRM-01`, `BLR-IND-02`, `BLR-WFD-03`, `BLR-HSR-04`), pulls live Open-Meteo Bengaluru precipitation/temperature covariates, and fans out batches via `Send`.
2. **`anomaly_memory_detective`**: Runs rolling Z-score velocity spike detection against `inventory_timeseries` and performs cosine similarity lookup on `incident_postmortems.embedding` via `pgvector`.
3. **`timesfm_forecaster`**: Packs multivariate historical velocity, past-only inventory/spoilage covariates, and past-and-future dynamic covariates (`rain_mm`, `temp_c`, `is_match_night`, `is_payday`, `promo_pct`) into `TimesFM 3.0` tensors returning `P10–P90` quantile trajectories.
4. **`perishability_risk_optimizer`**: Computes stochastic Reorder Point (ROP) with rain-inflated vendor lead-time variance, Newsvendor critical fractiles, and shelf-life-capped Economic Order Quantity (EOQ).
5. **`decision_synthesizer`**: Classifies each store-SKU into `ORDER`, `WATCH`, or `HOLD` with natural-language audit reasoning and flags draft POs exceeding policy thresholds.
6. **`policy_gate_router`**: Conditional edge routing escalated drafts (`PO > ₹50,000` or `Spoilage Risk > 15%`) to human review and auto-clearing compliant orders.
7. **`hitl_approval_gate`**: Suspends the graph durably via `langgraph.types.interrupt(payload)` and streams the escalated PO card to the operator drawer.
8. **`commit_purchase_orders`**: Resumes via `Command(resume=...)`, persists approved/modified/rejected POs to PostgreSQL, updates stock-in-transit, and logs high-magnitude anomaly postmortem embeddings.

---

## Key Engineering Features
- **Zero-Shot Covariate Forecasting (`TimesFM 3.0`)**: Produces 9 native deciles (`P10–P90`) plus `P25/P75` interquartile bands with known future covariates (`rain_mm`, `temp_c`, `is_match_night`, `is_payday`, `promo_pct`), backed by a calibrated CPU statistical quantile fallback when model weights are not cached.
- **Single-Database PostgreSQL 17 Architecture**: Uses PostgreSQL 17 with `pgvector` (`VECTOR(384)` + HNSW cosine index) for incident memory recall and `langgraph-checkpoint-postgres` (`AsyncPostgresSaver`) for crash-safe HITL thread persistence—with automatic zero-config SQLite + `MemorySaver` fallback for local demos.
- **Stochastic ROP & Shelf-Life-Capped EOQ**: Combines demand spread (`P90 - P10`) and vendor lead-time variance (`sigma_L`) with Newsvendor critical fractiles (`c_u / (c_u + c_o)`), strictly capping cycle quantities by usable `shelf_life_hours`.
- **Real-Time SSE Tracing & Durable HITL**: Streams node start/complete events, latencies, and `pgvector` evidence over `sse-starlette` (`EventSource`), pausing and resuming exact graph checkpoints across `interrupt()` and `Command(resume=...)`.
- **Botanical Sage-Mist & Deep-Pine React 19 UI**: Built with custom design tokens (`#DCE5E0` Sage-Mist, `#EBF1ED` Pale Eucalyptus, `#162C25` Deep Forest Pine, `#116A52` Emerald, `#7A2E5D` Mulberry), `Space Grotesk` + `Plus Jakarta Sans` + `JetBrains Mono` (`tabular-nums`), and interactive Plotly.js quantile fan charts without generic blue AI dashboard clichés.

---

## Quickstart (Local & Docker)

### Option A: Docker Compose (PostgreSQL 17 + Backend + Frontend)
```bash
cp .env.example .env
docker compose up --build
```
- **Command Center UI**: `http://localhost:3000`
- **FastAPI OpenAPI Docs**: `http://localhost:8000/docs`
- **PostgreSQL 17 (`pgvector`)**: `localhost:5432`

### Option B: Local Development (`uv` + SQLite Fallback + `npm run dev`)
```bash
# 1. Install Python dependencies and seed Bengaluru dark-store telemetry
uv sync --dev
uv run python -m data.seed_qcom

# 2. Start FastAPI backend
uv run uvicorn backend.app.main:app --reload --port 8000

# 3. In a second terminal, start the React 19 frontend
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`.

### Environment Variables (`.env.example`)
| Variable | Default | Purpose |
|---|---|---|
| `APP_NAME` | `StockPulse AI` | Service display name |
| `DATABASE_URL` | `postgresql+psycopg://stockpulse:stockpulse@localhost:5432/stockpulse` | PostgreSQL 17 + `pgvector` DSN |
| `ALLOW_SQLITE_FALLBACK` | `true` | Enables local SQLite + `MemorySaver` if Postgres is offline |
| `SQLITE_URL` | `sqlite+aiosqlite:///./data/stockpulse_local.db` | Local fallback SQLite path |
| `TIMESFM_CHECKPOINT` | `google/timesfm-3.0-pytorch` | Hugging Face checkpoint for TimesFM 3.0 |
| `TIMESFM_ENABLE_MODEL` | `false` | Enables PyTorch model loading (`false` uses statistical fallback) |
| `TIMESFM_DEVICE` | `cpu` | Inference device (`cpu` or `cuda`) |
| `OPEN_METEO_URL` | `https://api.open-meteo.com/v1/forecast` | Live Bengaluru weather endpoint |
| `HITL_PO_THRESHOLD_INR` | `50000.0` | PO cost threshold triggering HITL interrupt |
| `HITL_SPOILAGE_THRESHOLD_PCT` | `15.0` | Predicted spoilage threshold triggering HITL interrupt |

---

## Project Structure

```text
stock-pulse-ai/
├── .agent/skills/
│   ├── frontend-design/                # Design anti-slop & typography guidelines
│   ├── web-artifacts-builder/          # Multi-component frontend reference skill
│   └── stock-pulse-ai-ui/              # StockPulse AI visual grammar & token system
├── backend/
│   ├── Dockerfile
│   └── app/
│       ├── api/                        # FastAPI v1 routes, SSE stream & legacy compat
│       ├── core/                       # pydantic-settings config
│       ├── db/                         # SQLAlchemy 2.0 ORM, schema.sql, pgvector, checkpointer
│       ├── graph/                      # StockPulseState & 8-node LangGraph workflow
│       ├── models/                     # Pydantic v2 request/response/SSE schemas
│       ├── services/                   # TimesFM 3.0 wrapper, PerishabilityOptimizer, RunEventBus
│       └── tools/                      # Rolling Z-score detector & telemetry loaders
├── data/
│   ├── open_meteo.py                   # Async Open-Meteo Bengaluru weather client
│   └── seed_qcom.py                    # 4 stores × 8 SKUs × 168h timeseries + 8 postmortems
├── frontend/
│   ├── Dockerfile & nginx.conf
│   └── src/
│       ├── components/                 # DarkStoreMatrix, QuantileFanChart, TraceSidebar, HITLDrawer
│       ├── hooks/                      # useLangGraphStream SSE + resume hook
│       ├── pages/                      # CommandCenter, OrderAuditPage
│       ├── services/                   # Typed stockpulseApi client
│       └── types/                      # Strict TypeScript domain contracts
├── tests/                              # pytest unit, HITL integration, API e2e & SSE smoke test
├── docker-compose.yml
└── pyproject.toml
```

---

## Verification & Tests

```bash
# Backend lint, strict type checking, and unit/integration tests
uv run ruff check backend data tests
uv run mypy backend data tests
uv run pytest -v

# Live FastAPI SSE + LangGraph HITL interrupt/resume smoke test
uv run python tests/smoke_sse_hitl.py

# Frontend lint, TypeScript strict check, and production bundle
cd frontend && npm run lint && npm run build
```

---

## API & SSE Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/v1/health` | Service status, active DB backend, TimesFM config, and seeded counts |
| `GET` | `/api/v1/weather` | Live & 24h Open-Meteo Bengaluru weather covariates |
| `GET` | `/api/v1/stores/health` | Store-level stock, spoilage burn rate, ROP breaches, and SLA risk |
| `GET` | `/api/v1/stores/{store_id}/skus` | Per-SKU velocity, stochastic ROP, capped EOQ, and vendor SLAs |
| `POST` | `/api/v1/forecast/simulate` | What-if `TimesFM 3.0` `P10–P90` quantile simulation with covariate overrides |
| `POST` | `/api/v1/runs/triage` | Start an autonomous LangGraph replenishment run (`alias: /api/v1/runs`) |
| `GET` | `/api/v1/runs/{thread_id}/stream` | Server-Sent Events (`EventSource`) stream of live LangGraph node updates |
| `GET` | `/api/v1/runs/{thread_id}` | Inspect durable checkpoint snapshot and pending `interrupt()` payload |
| `POST` | `/api/v1/runs/{thread_id}/resume` | Resume a paused HITL thread via `Command(resume=...)` |
| `GET` | `/api/v1/orders` | List persisted Purchase Orders ordered newest first |
| `GET` | `/api/v1/incidents` | Retrieve or semantically search (`?q=...`) `pgvector` incident postmortems |
