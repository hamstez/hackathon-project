from fastapi import Depends, FastAPI, HTTPException, Query
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backend.app.analytics import build_overview
from backend.app.analytics_repository import load_hourly_trend, load_recent_production_records
from backend.app.db import get_session
from backend.app.schemas import HourlyTrendResponse, OverviewResponse

app = FastAPI(
    title="BI-система производственной эффективности",
    version="0.1.0",
    description="Расчёт выпуска, выполнения плана и доли брака по данным PostgreSQL.",
)


@app.get("/api/v1/health", tags=["Служебное"])
def health_check(session: Session = Depends(get_session)) -> dict[str, str]:
    try:
        session.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail="База данных недоступна") from exc
    return {"status": "ok", "database": "ok"}


@app.get("/api/v1/analytics/overview", response_model=OverviewResponse, tags=["Аналитика"])
def analytics_overview(
    last_shifts: int = Query(default=5, ge=1, le=30, description="Число последних смен"),
    session: Session = Depends(get_session),
) -> dict:
    records = load_recent_production_records(session, last_shifts)
    return build_overview(records, last_shifts, data_source="postgresql")


@app.get(
    "/api/v1/analytics/hourly-trend",
    response_model=HourlyTrendResponse,
    tags=["Аналитика"],
)
def hourly_trend(
    last_shifts: int = Query(default=5, ge=1, le=30, description="Число последних смен"),
    area: str | None = Query(default=None, min_length=1, max_length=120),
    session: Session = Depends(get_session),
) -> dict:
    return {
        "last_shifts": last_shifts,
        "area": area,
        "points": load_hourly_trend(session, last_shifts, area),
    }
