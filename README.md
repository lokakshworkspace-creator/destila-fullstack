# Destila — Plan Readiness Score (PRS) Platform

An end-to-end manufacturing operations and supply-chain readiness platform built with **FastAPI**, **PostgreSQL**, **SQLAlchemy 2.0**, **Alembic**, **React**, **TypeScript**, **Vite**, **Tailwind CSS**, **TanStack Query**, and **Recharts**.

> **Data Notice:** Source CSV datasets under `Destila_FullStack_Takehome/data/` are excluded from Git via `.gitignore` and remain unmodified.

---

## Architecture & Workflow

```mermaid
flowchart LR
    CSV["CSV Data (15 files)"] --> ETL["ETL & Validation (backend/app/data/)"]
    ETL --> PG["PostgreSQL 16 (19 tables)"]
    PG --> PRS["PRS Engine (Phase 2)"]
    PRS --> CHASE["Chase Engine (Phase 3)"]
    PRS --> SIM["What-if Simulator (Phase 5)"]
    PRS --> BT["Backtesting Engine (Phase 6)"]
    PG --> INBOX["Value Chain Inbox (Phase 7)"]
    CHASE --> INBOX
    PRS --> UI["React Dashboard (Phase 4–7)"]
    CHASE --> UI
    SIM --> UI
    BT --> UI
    INBOX --> UI
```

---

## Key Capabilities

1. **ETL & Data Quality (`ETL_GUIDE.md`, `DATA_NOTES.md`):** Idempotent ingestion of all 15 CSV files (25,115 rows), preserving 5 exact duplicate PO lines (`is_duplicate=True`), 39 repeated multi-batch `production_actuals` groups, and nullable fields with full audit logging (`import_report.json` / `import_report.md`).
2. **Plan Readiness Score Engine (`PRS_ENGINE.md`):** Computes `PRS = (Total Buildable FG Qty / Total Planned FG Qty) × 100` as of any `as_of` date, respecting finalized plans, approved BOMs, order-reserved vs. free inventory, incremental post-snapshot QC-passed receipts, and deterministic allocation.
3. **Chase Recommendation Engine (`CHASE_ENGINE.md`):** Consolidates readiness blockers into prioritized, actionable recommendations (`Critical` / `Warning` / `Watch`) with stable `chase_id`s and persistent workflow statuses (`Open`, `In Progress`, `Resolved`, `Dismissed`).
4. **Operational Dashboard (`FRONTEND_GUIDE.md`):** Overview, Daily Readiness, Sales Orders, Procurement Visibility, and Chase List with global `as_of` date filtering.
5. **What-if Simulator (`SIMULATOR_GUIDE.md`):** Stateless scenario evaluation (`expedite_po`, `delay_po`, `increase_po_qty`, `add_hypothetical_supply`, `adjust_inventory`) comparing baseline vs. scenario PRS and impacted orders without mutating source data.
6. **Backtesting & Historical Validation (`BACKTESTING_GUIDE.md`):** Reconstructs historical PRS at past cutoffs without future leakage and evaluates subsequent realized production outcomes.
7. **Value Chain Inbox (`VALUE_CHAIN_INBOX_GUIDE.md`):** Operational workspace over 518 imported supply-chain exceptions with separate persisted workflow state, owner validation, deduplicated financial exposure, and deterministic Chase Recommendation matching.

---

## Project Structure

```text
├── backend/
│   ├── alembic/                 # Database migrations (initial + chase + inbox)
│   ├── app/
│   │   ├── api/routes/          # readiness, chase, simulator, backtesting, inbox
│   │   ├── data/                # ETL importer, validator, cleaning, report
│   │   ├── schemas/             # Pydantic response & request models
│   │   ├── services/            # PRS, Chase, Simulator, Backtesting, Inbox engines
│   │   ├── db.py & models.py    # SQLAlchemy 2.0 ORM
│   │   └── main.py              # FastAPI app & /health, /api/health
│   └── tests/                   # 37 pytest tests
├── frontend/
│   └── src/
│       ├── api/                 # Centralized fetch client & typed endpoints
│       ├── components/ui/       # AppShell, Badge, Card, PrsGauge, StateFeedback
│       ├── context/             # Global as_of / date-range context
│       ├── pages/               # Overview, Daily, Orders, Procurement, Chase, Simulator, Backtest, Inbox
│       └── __tests__/           # 8 Vitest + React Testing Library tests
├── docker-compose.yml
├── .env.example
└── *.md                         # Phase guides & data audit docs
```

---

## Quick Start (Docker Compose)

### Prerequisites
- Docker & Docker Compose
- Local source CSVs placed at `Destila_FullStack_Takehome/data/`

### 1. Configure Environment
```bash
cp .env.example .env
# Edit .env with your local PostgreSQL password
```

### 2. Start Services
```bash
docker compose up --build -d
```

- **Frontend:** http://localhost:5173
- **Backend API:** http://localhost:8000
- **OpenAPI / Swagger Docs:** http://localhost:8000/docs
- **Health Check:** http://localhost:8000/health

### 3. Run Migrations & Import Data
```bash
docker compose exec backend alembic upgrade head
docker compose exec backend python -m app.data.importer
```

---

## Testing

```bash
# Backend tests (37 tests across ETL, PRS, Chase, Simulator, Backtesting, Inbox)
docker compose exec backend pytest -v

# Frontend tests & production build (8 tests + tsc + vite build)
cd frontend
npm test
npm run build
```

---

## Known Limitations
- `sales_orders` lacks a cancellation timestamp, so cancelled orders are excluded across all historical `as_of` dates.
- `purchase_orders` lacks post-approval status transition timestamps beyond `created_at` and `approved_at`.
- Backtest run history is stored in an in-memory cache (`max 25` runs) rather than persisted in PostgreSQL.
- `What-if` simulations are stateless and not saved across page reloads.
- The Procurement page surfaces procurement-related blockers from the Chase summary/recommendations (`top 100` by priority) rather than unblocked PO lines.
