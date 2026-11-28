from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.analytics import ProductionRecord
from backend.app.models import (
    Area,
    DefectFactHourly,
    Machine,
    ProductionFactHourly,
    ProductionLine,
    ProductionPlanHourly,
    Shift,
)


def load_recent_production_records(session: Session, last_shifts: int) -> list[ProductionRecord]:
    """Возвращает почасовые факты, сведённые к участку и смене.

    План, годный выпуск и брак предварительно агрегируются отдельно по станку и
    смене: так несколько причин брака не размножают суммы плана и выпуска при JOIN.
    """
    recent_shift_ids = list(
        session.scalars(
            select(Shift.id)
            .order_by(Shift.work_date.desc(), Shift.shift_number.desc())
            .limit(last_shifts)
        )
    )
    if not recent_shift_ids:
        return []

    plans = (
        select(
            ProductionPlanHourly.shift_id.label("shift_id"),
            ProductionPlanHourly.machine_id.label("machine_id"),
            func.sum(ProductionPlanHourly.planned_qty).label("planned_qty"),
        )
        .where(ProductionPlanHourly.shift_id.in_(recent_shift_ids))
        .group_by(ProductionPlanHourly.shift_id, ProductionPlanHourly.machine_id)
        .subquery("plans_by_machine_shift")
    )
    facts = (
        select(
            ProductionFactHourly.shift_id.label("shift_id"),
            ProductionFactHourly.machine_id.label("machine_id"),
            func.sum(ProductionFactHourly.good_qty).label("good_qty"),
        )
        .where(ProductionFactHourly.shift_id.in_(recent_shift_ids))
        .group_by(ProductionFactHourly.shift_id, ProductionFactHourly.machine_id)
        .subquery("facts_by_machine_shift")
    )
    defects = (
        select(
            DefectFactHourly.shift_id.label("shift_id"),
            DefectFactHourly.machine_id.label("machine_id"),
            func.sum(DefectFactHourly.defect_qty).label("defect_qty"),
        )
        .where(DefectFactHourly.shift_id.in_(recent_shift_ids))
        .group_by(DefectFactHourly.shift_id, DefectFactHourly.machine_id)
        .subquery("defects_by_machine_shift")
    )

    statement = (
        select(
            Shift.id,
            Shift.work_date,
            Shift.shift_number,
            Area.name,
            func.sum(plans.c.planned_qty),
            func.sum(func.coalesce(facts.c.good_qty, 0)),
            func.sum(func.coalesce(defects.c.defect_qty, 0)),
        )
        .select_from(plans)
        .join(Shift, Shift.id == plans.c.shift_id)
        .join(Machine, Machine.id == plans.c.machine_id)
        .join(ProductionLine, ProductionLine.id == Machine.line_id)
        .join(Area, Area.id == ProductionLine.area_id)
        .outerjoin(
            facts,
            (facts.c.shift_id == plans.c.shift_id)
            & (facts.c.machine_id == plans.c.machine_id),
        )
        .outerjoin(
            defects,
            (defects.c.shift_id == plans.c.shift_id)
            & (defects.c.machine_id == plans.c.machine_id),
        )
        .group_by(Shift.id, Shift.work_date, Shift.shift_number, Area.name)
        .order_by(Shift.work_date, Shift.shift_number, Area.name)
    )

    result = session.execute(statement).all()
    ordered_shifts = sorted({(row.work_date, row.shift_number) for row in result})
    shift_order = {shift_key: index + 1 for index, shift_key in enumerate(ordered_shifts)}
    return [
        ProductionRecord(
            shift=shift_order[(row.work_date, row.shift_number)],
            work_date=row.work_date.isoformat(),
            area=row.name,
            planned_qty=int(row[4]),
            good_qty=int(row[5]),
            defect_qty=int(row[6]),
        )
        for row in result
    ]


def load_hourly_trend(
    session: Session, last_shifts: int, area_name: str | None = None
) -> list[dict]:
    """Готовит почасовые точки для графика, не размножая суммы при JOIN причин брака."""
    recent_shift_ids = list(
        session.scalars(
            select(Shift.id)
            .order_by(Shift.work_date.desc(), Shift.shift_number.desc())
            .limit(last_shifts)
        )
    )
    if not recent_shift_ids:
        return []

    plans = (
        select(
            ProductionPlanHourly.shift_id.label("shift_id"),
            ProductionPlanHourly.machine_id.label("machine_id"),
            ProductionPlanHourly.hour_start.label("hour_start"),
            func.sum(ProductionPlanHourly.planned_qty).label("planned_qty"),
        )
        .where(ProductionPlanHourly.shift_id.in_(recent_shift_ids))
        .group_by(
            ProductionPlanHourly.shift_id,
            ProductionPlanHourly.machine_id,
            ProductionPlanHourly.hour_start,
        )
        .subquery("plans_by_machine_hour")
    )
    facts = (
        select(
            ProductionFactHourly.shift_id.label("shift_id"),
            ProductionFactHourly.machine_id.label("machine_id"),
            ProductionFactHourly.hour_start.label("hour_start"),
            func.sum(ProductionFactHourly.good_qty).label("good_qty"),
        )
        .where(ProductionFactHourly.shift_id.in_(recent_shift_ids))
        .group_by(
            ProductionFactHourly.shift_id,
            ProductionFactHourly.machine_id,
            ProductionFactHourly.hour_start,
        )
        .subquery("facts_by_machine_hour")
    )
    defects = (
        select(
            DefectFactHourly.shift_id.label("shift_id"),
            DefectFactHourly.machine_id.label("machine_id"),
            DefectFactHourly.hour_start.label("hour_start"),
            func.sum(DefectFactHourly.defect_qty).label("defect_qty"),
        )
        .where(DefectFactHourly.shift_id.in_(recent_shift_ids))
        .group_by(
            DefectFactHourly.shift_id,
            DefectFactHourly.machine_id,
            DefectFactHourly.hour_start,
        )
        .subquery("defects_by_machine_hour")
    )

    statement = (
        select(
            Shift.work_date,
            Shift.shift_number,
            plans.c.hour_start,
            Area.name,
            func.sum(plans.c.planned_qty).label("planned_qty"),
            func.sum(func.coalesce(facts.c.good_qty, 0)).label("good_qty"),
            func.sum(func.coalesce(defects.c.defect_qty, 0)).label("defect_qty"),
        )
        .select_from(plans)
        .join(Shift, Shift.id == plans.c.shift_id)
        .join(Machine, Machine.id == plans.c.machine_id)
        .join(ProductionLine, ProductionLine.id == Machine.line_id)
        .join(Area, Area.id == ProductionLine.area_id)
        .outerjoin(
            facts,
            (facts.c.shift_id == plans.c.shift_id)
            & (facts.c.machine_id == plans.c.machine_id)
            & (facts.c.hour_start == plans.c.hour_start),
        )
        .outerjoin(
            defects,
            (defects.c.shift_id == plans.c.shift_id)
            & (defects.c.machine_id == plans.c.machine_id)
            & (defects.c.hour_start == plans.c.hour_start),
        )
        .group_by(Shift.work_date, Shift.shift_number, plans.c.hour_start, Area.name)
        .order_by(Shift.work_date, Shift.shift_number, plans.c.hour_start, Area.name)
    )
    if area_name:
        statement = statement.where(Area.name == area_name)

    rows = session.execute(statement).all()
    return [
        {
            "work_date": row.work_date.isoformat(),
            "shift_number": row.shift_number,
            "hour_start": row.hour_start.isoformat(),
            "area": row.name,
            "planned_qty": int(row.planned_qty),
            "good_qty": int(row.good_qty),
            "defect_qty": int(row.defect_qty),
        }
        for row in rows
    ]
