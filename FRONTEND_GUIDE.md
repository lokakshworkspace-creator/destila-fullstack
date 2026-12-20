# Frontend Guide — Destila Plan Readiness Platform

## 1. Folder Structure (`frontend/src/`)
- `api/` — Centralized HTTP client (`client.ts`), Readiness API types & fetchers (`readiness.ts`), Chase API types, fetchers & status mutation (`chase.ts`).
- `components/ui/` — Reusable design-system components: `AppShell.tsx`, `Badge.tsx`, `Card.tsx`, `PrsGauge.tsx`, `StateFeedback.tsx`.
- `context/` — `DateFilterContext.tsx` (persists global `as_of`, `start_date`, and `end_date` across routes).
- `pages/` — `OverviewPage.tsx`, `DailyReadinessPage.tsx`, `OrdersPage.tsx`, `ProcurementPage.tsx`, `ChaseListPage.tsx`, `DeferredPage.tsx`.
- `utils/` — `format.ts` (INR currency, number, percentage, and blocker label formatters).
- `__tests__/` — Vitest + React Testing Library test suite (`App.test.tsx`).

## 2. Application Routes & Backend Mapping
| Route | Page | Backend Endpoints |
|---|---|---|
| `/` | Overview | `GET /api/readiness/overview`, `GET /api/readiness/monthly`, `GET /api/readiness/blockers` |
| `/daily` | Daily Readiness | `GET /api/readiness/daily` |
| `/orders` | Orders | `GET /api/readiness/orders` |
| `/procurement` | Procurement | `GET /api/chase/summary`, `GET /api/chase/recommendations` |
| `/chase` | Chase List | `GET /api/chase/summary`, `GET /api/chase/recommendations`, `GET /api/chase/recommendations/{chase_id}`, `PATCH /api/chase/recommendations/{chase_id}/status` |
| `/what-if`, `/backtest`, `/inbox` | Deferred | Marked as coming in later phases |

## 3. Environment & Running
- `VITE_API_URL` (default `http://localhost:8000`) configures the backend base URL.
- **Docker Compose:** `docker compose up --build` serves the frontend on `http://localhost:5173`.
- **Local Dev:** `cd frontend && npm install --legacy-peer-deps && npm run dev`.
- **Tests & Build:** `npm test` (Vitest) and `npm run build` (`tsc -b && vite build`).

## 4. Known Limitations
- What-if Simulator, Backtesting, and Value Chain Inbox are intentionally deferred to subsequent phases.
- On the Procurement page, only procurement-related blockers exposed by the readiness/chase APIs are shown; standalone PO line-item tables without blockers are not fetched separately.
