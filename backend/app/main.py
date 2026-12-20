from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.api.routes.backtesting import router as backtesting_router
from app.api.routes.chase import router as chase_router
from app.api.routes.inbox import router as inbox_router
from app.api.routes.readiness import router as readiness_router
from app.api.routes.simulator import router as simulator_router
from app.db import engine

app = FastAPI(title="Destila API", version="0.6.0")
app.include_router(readiness_router)
app.include_router(chase_router)
app.include_router(simulator_router)
app.include_router(backtesting_router)
app.include_router(inbox_router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def check_db_connection() -> str:
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    return "connected"


@app.get("/health")
def health():
    try:
        db_status = check_db_connection()
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Database unavailable: {exc}")
    return {"status": "ok", "database": db_status}


@app.get("/api/health")
def api_health():
    return health()
