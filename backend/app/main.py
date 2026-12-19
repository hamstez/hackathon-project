from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backend.app.analytics import build_overview, compare_periods
from backend.app.analytics_repository import (
    load_orders,
    load_downtime_report,
    load_equipment_report,
    load_hourly_trend,
    load_machine_defect_ranking,
    load_week_comparison,
    load_diagnostics,
    load_recent_production_records,
)
from backend.app.db import get_session
from backend.app.models import Area
from backend.app.llm import explain_result, parse_analytics_intent
from backend.app.schemas import (
    OrdersResponse,
    ChatQueryRequest,
    ChatQueryResponse,
    ComparisonResponse,
    MachineDefectRanking,
    WeekComparison,
    DiagnosticsResponse,
    DowntimeReportResponse,
    EquipmentReportResponse,
    HourlyTrendResponse,
    OverviewResponse,
)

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
    shift_type: Literal["day", "night"] | None = Query(default=None),
    last_shifts: int = Query(default=5, ge=1, le=30, description="Число последних смен"),
    line: str | None = Query(default=None, min_length=1, max_length=120),
    machine: str | None = Query(default=None, min_length=1, max_length=40),
    session: Session = Depends(get_session),
) -> dict:
    records = load_recent_production_records(session, last_shifts, shift_type=shift_type, line_name=line, machine_code=machine)
    return build_overview(records, last_shifts, data_source="postgresql")


@app.get("/api/v1/analytics/comparison", response_model=ComparisonResponse, tags=["Аналитика"])
def period_comparison(
    last_shifts: int = Query(default=5, ge=1, le=30),
    shift_type: Literal["day", "night"] | None = Query(default=None),
    line: str | None = Query(default=None, min_length=1, max_length=120),
    machine: str | None = Query(default=None, min_length=1, max_length=40),
    session: Session = Depends(get_session),
) -> dict:
    return compare_periods(load_recent_production_records(session, last_shifts * 2, shift_type=shift_type, line_name=line, machine_code=machine), last_shifts)


@app.get(
    "/api/v1/analytics/hourly-trend",
    response_model=HourlyTrendResponse,
    tags=["Аналитика"],
)
def hourly_trend(
    last_shifts: int = Query(default=5, ge=1, le=30, description="Число последних смен"),
    area: str | None = Query(default=None, min_length=1, max_length=120),
    shift_type: Literal["day", "night"] | None = Query(default=None),
    line: str | None = Query(default=None, min_length=1, max_length=120),
    machine: str | None = Query(default=None, min_length=1, max_length=40),
    session: Session = Depends(get_session),
) -> dict:
    return {
        "last_shifts": last_shifts,
        "area": area,
        "points": load_hourly_trend(session, last_shifts, area, shift_type, line, machine),
    }


@app.get(
    "/api/v1/analytics/downtime",
    response_model=DowntimeReportResponse,
    tags=["Аналитика"],
)
def downtime_report(
    last_shifts: int = Query(default=5, ge=1, le=30, description="Число последних смен"),
    area: str | None = Query(default=None, min_length=1, max_length=120),
    min_minutes: float = Query(default=0, ge=0),
    shift_type: Literal["day", "night"] | None = Query(default=None),
    line: str | None = Query(default=None, min_length=1, max_length=120),
    machine: str | None = Query(default=None, min_length=1, max_length=40),
    session: Session = Depends(get_session),
) -> dict:
    report = load_downtime_report(session, last_shifts, area, shift_type, line, machine)
    if min_minutes:
        report["events"] = [event for event in report["events"] if event["duration_minutes"] > min_minutes]
    return report


@app.get(
    "/api/v1/analytics/equipment",
    response_model=EquipmentReportResponse,
    tags=["Аналитика"],
)
def equipment_report(
    last_shifts: int = Query(default=5, ge=1, le=30, description="Число последних смен"),
    area: str | None = Query(default=None, min_length=1, max_length=120),
    shift_type: Literal["day", "night"] | None = Query(default=None),
    line: str | None = Query(default=None, min_length=1, max_length=120),
    machine: str | None = Query(default=None, min_length=1, max_length=40),
    session: Session = Depends(get_session),
) -> dict:
    return load_equipment_report(session, last_shifts, area, shift_type, line, machine)


@app.get("/api/v1/analytics/machine-defects", response_model=MachineDefectRanking, tags=["Аналитика"])
def machine_defects(
    last_shifts: int = Query(default=5, ge=1, le=30),
    area: str | None = Query(default=None, min_length=1, max_length=120),
    shift_type: Literal["day", "night"] | None = Query(default=None),
    line: str | None = Query(default=None, min_length=1, max_length=120),
    machine: str | None = Query(default=None, min_length=1, max_length=40),
    session: Session = Depends(get_session),
) -> dict:
    return load_machine_defect_ranking(session, last_shifts, area, shift_type, line, machine)


@app.get("/api/v1/analytics/week-comparison", response_model=WeekComparison, tags=["Аналитика"])
def week_comparison(
    shift_type: Literal["day", "night"] | None = Query(default=None),
    line: str | None = Query(default=None),
    machine: str | None = Query(default=None),
    session: Session = Depends(get_session),
) -> dict:
    return load_week_comparison(session, shift_type, line, machine)


@app.get("/api/v1/analytics/diagnostics", response_model=DiagnosticsResponse, tags=["Аналитика"])
def diagnostics(
    last_shifts: int = Query(default=5, ge=1, le=30),
    shift_type: Literal["day", "night"] | None = Query(default=None),
    line: str | None = Query(default=None),
    machine: str | None = Query(default=None),
    session: Session = Depends(get_session),
) -> dict:
    return {"diagnostics": load_diagnostics(session, last_shifts, shift_type, line, machine)}


@app.get("/api/v1/analytics/orders", response_model=OrdersResponse, tags=["Аналитика"])
def orders(last_shifts: int = Query(default=5, ge=1, le=30),
           status: Literal["active", "completed", "cancelled"] | None = None,
           shift_type: Literal["day", "night"] | None = None,
           line: str | None = None, machine: str | None = None,
           session: Session = Depends(get_session)) -> dict:
    return {"orders": load_orders(session, last_shifts, status, shift_type, line, machine)}


@app.post(
    "/api/v1/chat/query",
    response_model=ChatQueryResponse,
    tags=["Чат"],
)
async def chat_query(
    request: ChatQueryRequest,
    session: Session = Depends(get_session),
) -> dict:
    intent = await parse_analytics_intent(request.message, request.previous_intent)
    if intent.needs_clarification:
        return {
            "answer": intent.clarification_question or "Уточните, пожалуйста, период или участок.",
            "intent": intent,
            "result": None,
        }
    if intent.area:
        def normalize_area(value: str) -> str:
            return " ".join(value.casefold().strip().replace("участка ", "участок ").replace("участке ", "участок ").split()).translate(
                str.maketrans({"а": "a", "в": "b", "с": "c"})
            )

        names = list(session.scalars(select(Area.name)))
        requested = normalize_area(intent.area)
        matches = [name for name in names if normalize_area(name) == requested
                   or normalize_area(name).removeprefix("участок ") == requested]
        if len(matches) != 1:
            return {"answer": "Уточните участок. Доступные участки: " + ", ".join(names),
                    "intent": intent, "result": None}
        intent.area = matches[0]
    if intent.kind == "unsupported":
        return {
            "answer": "Пока я отвечаю только на вопросы о выпуске, плане и браке в цехе.",
            "intent": intent,
            "result": None,
        }

    if intent.date_from and intent.date_to and intent.date_from > intent.date_to:
        return {"answer": "Начальная дата должна быть раньше конечной.", "intent": intent, "result": None}
    if intent.date_from or intent.date_to:
        if intent.kind in ("comparison", "week_comparison"):
            return {"answer": "Уточните сравнение периодов. Для сравнения недель или смен задайте вопрос без диапазона дат.", "intent": intent, "result": None}
        session.info["date_range"] = (intent.date_from, intent.date_to)
    if intent.shift_type and intent.kind not in ("overview", "hourly_trend", "downtime", "equipment", "machine_defects", "diagnostics", "comparison", "week_comparison"):
        return {"answer": "Для этого отчёта фильтр типа смены пока недоступен.", "intent": intent, "result": None}
    if intent.kind == "orders":
        result = {"orders": load_orders(session, intent.last_shifts, intent.order_status, intent.shift_type, intent.line, intent.machine)}
    elif intent.kind == "diagnostics":
        result = {"diagnostics": load_diagnostics(session, intent.last_shifts, intent.shift_type, intent.line, intent.machine)}
        if intent.area:
            result["diagnostics"] = [row for row in result["diagnostics"] if row["area"] == intent.area]
    elif intent.kind == "week_comparison":
        result = load_week_comparison(session, intent.shift_type, intent.line, intent.machine)
    elif intent.kind == "machine_defects":
        result = load_machine_defect_ranking(session, intent.last_shifts, intent.area, intent.shift_type, intent.line, intent.machine)
    elif intent.kind == "comparison":
        result = compare_periods(load_recent_production_records(session, intent.last_shifts * 2, shift_type=intent.shift_type, line_name=intent.line, machine_code=intent.machine), intent.last_shifts)
    elif intent.kind == "hourly_trend":
        result = {
            "last_shifts": intent.last_shifts,
            "area": intent.area,
            "points": load_hourly_trend(session, intent.last_shifts, intent.area, intent.shift_type, intent.line, intent.machine),
        }
    elif intent.kind == "downtime":
        result = load_downtime_report(session, intent.last_shifts, intent.area, intent.shift_type, intent.line, intent.machine)
        if intent.min_downtime_minutes:
            result["events"] = [
                event for event in result["events"]
                if event["duration_minutes"] > intent.min_downtime_minutes
            ]
    elif intent.kind == "equipment":
        result = load_equipment_report(session, intent.last_shifts, intent.area, intent.shift_type, intent.line, intent.machine)
    else:
        records = load_recent_production_records(session, intent.last_shifts, shift_type=intent.shift_type, line_name=intent.line, machine_code=intent.machine)
        if intent.area:
            records = [record for record in records if record.area == intent.area]
        result = build_overview(records, len({r.shift for r in records}) if session.info.get("date_range") and records else intent.last_shifts, data_source="postgresql")

    answer = await explain_result(request.message, result)
    return {"answer": answer, "intent": intent, "result": result}


frontend_dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if frontend_dist.is_dir():
    app.mount("/", StaticFiles(directory=frontend_dist, html=True), name="frontend")
