from typing import Generator, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.schemas.simulator import (
    ScenarioRunRequest,
    ScenarioRunResponse,
    SimulatorActionTypeInfo,
    SimulatorMaterialOption,
    SimulatorPoLineOption,
)
from app.services.scenario_engine import run_simulation
from app.services.scenario_inputs import (
    SCENARIO_ACTION_TYPES,
    get_simulator_materials,
    get_simulator_po_lines,
)

router = APIRouter(prefix="/api/simulator", tags=["simulator"])


def get_db() -> Generator[Session, None, None]:
    with SessionLocal() as session:
        yield session


@router.get("/scenario-types", response_model=list[SimulatorActionTypeInfo])
def simulator_scenario_types():
    return SCENARIO_ACTION_TYPES


@router.get("/materials", response_model=list[SimulatorMaterialOption])
def simulator_materials(db: Session = Depends(get_db)):
    return get_simulator_materials(db)


@router.get("/purchase-orders", response_model=list[SimulatorPoLineOption])
def simulator_purchase_orders(
    material_code: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    return get_simulator_po_lines(db, material_code=material_code)


@router.post("/run", response_model=ScenarioRunResponse)
def simulator_run(
    payload: ScenarioRunRequest,
    db: Session = Depends(get_db),
):
    try:
        return run_simulation(db, payload)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
