from collections import defaultdict

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.analytics import ProductionRecord
from backend.app.models import (
    Area,
    DefectFactHourly,
    DefectReason,
    DowntimeEvent,
    DowntimeReason,
    Machine,
    ProductionFactHourly,
    ProductionLine,
    ProductionPlanHourly,
    Shift,
)


def load_recent_production_records(
    session: Session, last_shifts: int, *, shift_ids: list[int] | None = None, shift_type: str | None = None, line_name: str | None = None, machine_code: str | None = None
) -> list[ProductionRecord]:
    """Возвращает почасовые факты, сведённые к участку и смене.

    План, годный выпуск и брак предварительно агрегируются отдельно по станку и
    смене: так несколько причин брака не размножают суммы плана и выпуска при JOIN.
    """
    if shift_ids is None and session.info.get("date_range"):
        recent_shift_ids = [s.id for s in _latest_shifts(session, last_shifts, shift_type)]
    elif shift_ids is not None:
        recent_shift_ids = shift_ids
    elif shift_type:
        from zoneinfo import ZoneInfo
        local_zone = ZoneInfo("Europe/Moscow")
        ordered = session.scalars(select(Shift).order_by(Shift.work_date.desc(), Shift.shift_number.desc()))
        recent_shift_ids = []
        for shift in ordered:
            hour = shift.starts_at.astimezone(local_zone).hour
            is_night = hour >= 22 or hour < 6
            if is_night == (shift_type == "night"):
                recent_shift_ids.append(shift.id)
                if len(recent_shift_ids) >= last_shifts:
                    break
    else:
        recent_shift_ids = list(session.scalars(
            select(Shift.id).order_by(Shift.work_date.desc(), Shift.shift_number.desc()).limit(last_shifts)
        ))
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

    if line_name:
        statement = statement.where(ProductionLine.name == line_name)
    if machine_code:
        statement = statement.where(Machine.code == machine_code)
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
    session: Session, last_shifts: int, area_name: str | None = None, shift_type: str | None = None, line_name: str | None = None, machine_code: str | None = None
) -> list[dict]:
    recent_shift_ids = [shift.id for shift in _latest_shifts(session, last_shifts, shift_type)]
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

    if line_name:
        statement = statement.where(ProductionLine.name == line_name)
    if machine_code:
        statement = statement.where(Machine.code == machine_code)
    hourly = statement.order_by(None).subquery("hourly_totals")
    running = func.sum(hourly.c.good_qty).over(
        partition_by=hourly.c.name, order_by=(hourly.c.work_date, hourly.c.hour_start),
        rows=(None, 0)
    ).label("cumulative_good_qty")
    rows = session.execute(select(hourly, running).order_by(
        hourly.c.work_date, hourly.c.hour_start, hourly.c.name
    )).all()
    return [
        {
            "cumulative_good_qty": int(row.cumulative_good_qty),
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


def _latest_shifts(session: Session, last_shifts: int, shift_type: str | None = None) -> list[Shift]:
    statement = select(Shift).order_by(Shift.work_date.desc(), Shift.shift_number.desc())
    date_range = session.info.get("date_range")
    if date_range:
        start, end = date_range
        if start:
            statement = statement.where(Shift.work_date >= start)
        if end:
            statement = statement.where(Shift.work_date <= end)
        last_shifts = None
    if not shift_type:
        return list(reversed(list(session.scalars(statement.limit(last_shifts)))))
    from zoneinfo import ZoneInfo
    zone = ZoneInfo("Europe/Moscow")
    selected = []
    for shift in session.scalars(statement):
        hour = shift.starts_at.astimezone(zone).hour
        if (hour >= 22 or hour < 6) == (shift_type == "night"):
            selected.append(shift)
            if last_shifts is not None and len(selected) == last_shifts:
                break
    return list(reversed(selected))


def _union_seconds(intervals: list[tuple]) -> float:
    if not intervals:
        return 0.0
    ordered = sorted(intervals, key=lambda interval: interval[0])
    start, end = ordered[0]
    total_seconds = 0.0
    for next_start, next_end in ordered[1:]:
        if next_start <= end:
            end = max(end, next_end)
        else:
            total_seconds += (end - start).total_seconds()
            start, end = next_start, next_end
    return total_seconds + (end - start).total_seconds()


def _downtime_for_shifts(
    session: Session, shifts: list[Shift], area_name: str | None = None, line_name: str | None = None, machine_code: str | None = None
) -> tuple[list[dict], dict[tuple[int, int], float]]:
    if not shifts:
        return [], {}

    statement = (
        select(
            DowntimeEvent.id,
            DowntimeEvent.machine_id,
            Area.name.label("area"),
            Machine.code.label("machine_code"),
            Machine.name.label("machine_name"),
            ProductionLine.name.label("line"),
            DowntimeReason.name.label("reason"),
            DowntimeEvent.starts_at,
            DowntimeEvent.ends_at,
        )
        .join(Machine, Machine.id == DowntimeEvent.machine_id)
        .join(ProductionLine, ProductionLine.id == Machine.line_id)
        .join(Area, Area.id == ProductionLine.area_id)
        .join(DowntimeReason, DowntimeReason.id == DowntimeEvent.reason_id)
        .where(
            DowntimeEvent.starts_at < max(shift.ends_at for shift in shifts),
            DowntimeEvent.ends_at > min(shift.starts_at for shift in shifts),
        )
        .order_by(DowntimeEvent.starts_at)
    )
    if area_name:
        statement = statement.where(Area.name == area_name)

    if line_name:
        statement = statement.where(ProductionLine.name == line_name)
    if machine_code:
        statement = statement.where(Machine.code == machine_code)
    raw_events = session.execute(statement).all()
    intervals_by_machine_shift: dict[tuple[int, int], list[tuple]] = defaultdict(list)
    event_rows = []
    for shift in shifts:
        for event in raw_events:
            clipped_start = max(event.starts_at, shift.starts_at)
            clipped_end = min(event.ends_at, shift.ends_at)
            if clipped_start >= clipped_end:
                continue
            key = (shift.id, event.machine_id)
            intervals_by_machine_shift[key].append((clipped_start, clipped_end))
            event_rows.append(
                {
                    "shift_id": shift.id,
                    "work_date": shift.work_date.isoformat(),
                    "shift_number": shift.shift_number,
                    "area": event.area,
                    "machine_id": event.machine_id,
                    "machine_code": event.machine_code,
                    "machine_name": event.machine_name,
                    "line": event.line,
                    "reason": event.reason,
                    "starts_at": clipped_start,
                    "ends_at": clipped_end,
                    "duration_seconds": (clipped_end - clipped_start).total_seconds(),
                }
            )

    unique_seconds = {
        key: _union_seconds(intervals)
        for key, intervals in intervals_by_machine_shift.items()
    }
    return event_rows, unique_seconds


def load_downtime_report(
    session: Session, last_shifts: int, area_name: str | None = None, shift_type: str | None = None, line_name: str | None = None, machine_code: str | None = None
) -> dict:
    shifts = _latest_shifts(session, last_shifts, shift_type)
    event_rows, unique_seconds = _downtime_for_shifts(session, shifts, area_name, line_name, machine_code)
    area_seconds: dict[str, float] = defaultdict(float)
    machine_area = {}
    for event in event_rows:
        machine_area[event["machine_id"]] = event["area"]
    for (_, machine_id), seconds in unique_seconds.items():
        area_seconds[machine_area[machine_id]] += seconds

    events = [
        {
            **{key: value for key, value in event.items() if key != "shift_id" and key != "duration_seconds"},
            "duration_minutes": round(event["duration_seconds"] / 60, 1),
        }
        for event in event_rows
    ]
    return {
        "period": {
            "requested_shifts": last_shifts,
            "included_shifts": len(shifts),
            "from": shifts[0].work_date.isoformat() if shifts else None,
            "to": shifts[-1].work_date.isoformat() if shifts else None,
        },
        "totals": {
            "downtime_minutes": round(sum(unique_seconds.values()) / 60, 1),
            "event_count": len(event_rows),
        },
        "areas": [
            {
                "area": area,
                "downtime_minutes": round(seconds / 60, 1),
                "event_count": sum(event["area"] == area for event in event_rows),
            }
            for area, seconds in sorted(area_seconds.items())
        ],
        "events": events,
    }


def load_equipment_report(session: Session, last_shifts: int, area_name: str | None = None, shift_type: str | None = None, line_name: str | None = None, machine_code: str | None = None) -> dict:
    shifts = _latest_shifts(session, last_shifts, shift_type)
    shift_ids = [shift.id for shift in shifts]
    downtime_rows, downtime_seconds = _downtime_for_shifts(session, shifts, area_name, line_name, machine_code)
    if not shift_ids:
        return {
            "period": {"requested_shifts": last_shifts, "included_shifts": 0, "from": None, "to": None},
            "equipment": [],
        }

    planned = (
        select(
            ProductionPlanHourly.shift_id.label("shift_id"),
            ProductionPlanHourly.machine_id.label("machine_id"),
            func.count(ProductionPlanHourly.id).label("planned_hours"),
        )
        .where(ProductionPlanHourly.shift_id.in_(shift_ids))
        .group_by(ProductionPlanHourly.shift_id, ProductionPlanHourly.machine_id)
        .subquery("planned_hours_by_machine_shift")
    )
    runtime = (
        select(
            ProductionFactHourly.shift_id.label("shift_id"),
            ProductionFactHourly.machine_id.label("machine_id"),
            func.sum(ProductionFactHourly.runtime_minutes).label("runtime_minutes"),
        )
        .where(ProductionFactHourly.shift_id.in_(shift_ids))
        .group_by(ProductionFactHourly.shift_id, ProductionFactHourly.machine_id)
        .subquery("runtime_by_machine_shift")
    )
    statement = (
        select(
            Area.name.label("area"),
            Machine.id.label("machine_id"),
            Machine.code.label("machine_code"),
            Machine.name.label("machine_name"),
            ProductionLine.name.label("line"),
            func.sum(planned.c.planned_hours).label("planned_hours"),
            func.sum(func.coalesce(runtime.c.runtime_minutes, 0)).label("runtime_minutes"),
        )
        .select_from(planned)
        .join(Machine, Machine.id == planned.c.machine_id)
        .join(ProductionLine, ProductionLine.id == Machine.line_id)
        .join(Area, Area.id == ProductionLine.area_id)
        .outerjoin(
            runtime,
            (runtime.c.shift_id == planned.c.shift_id)
            & (runtime.c.machine_id == planned.c.machine_id),
        )
        .group_by(Area.name, Machine.id, Machine.code, Machine.name, ProductionLine.name)
        .order_by(Area.name, Machine.code)
    )
    if area_name:
        statement = statement.where(Area.name == area_name)

    if line_name:
        statement = statement.where(ProductionLine.name == line_name)
    if machine_code:
        statement = statement.where(Machine.code == machine_code)
    rows = session.execute(statement).all()
    available_minutes: dict[tuple[str, str], int] = defaultdict(int)
    runtime_minutes: dict[tuple[str, str], int] = defaultdict(int)
    machine_ids: dict[tuple[str, str], int] = {}
    machine_names: dict[tuple[str, str], str] = {}
    machine_lines: dict[tuple[str, str], str] = {}
    for row in rows:
        key = (row.area, row.machine_code)
        available_minutes[key] += int(row.planned_hours) * 60
        runtime_minutes[key] += int(row.runtime_minutes)
        machine_ids[key] = row.machine_id
        machine_names[key] = row.machine_name
        machine_lines[key] = row.line

    downtime_by_machine: dict[int, float] = defaultdict(float)
    for (_, machine_id), seconds in downtime_seconds.items():
        downtime_by_machine[machine_id] += seconds

    equipment = []
    for key in sorted(available_minutes):
        available = available_minutes[key]
        runtime_value = runtime_minutes[key]
        downtime = round(downtime_by_machine[machine_ids[key]] / 60, 1)
        equipment.append(
            {
                "area": key[0],
                "machine_code": key[1],
                "machine_name": machine_names[key],
                "line": machine_lines[key],
                "available_minutes": available,
                "runtime_minutes": runtime_value,
                "downtime_minutes": downtime,
                "load_percent": round(runtime_value / available * 100, 1) if available else None,
                "availability_percent": round(max(0, available - downtime) / available * 100, 1)
                if available
                else None,
            }
        )

    return {
        "period": {
            "requested_shifts": last_shifts,
            "included_shifts": len(shifts),
            "from": shifts[0].work_date.isoformat(),
            "to": shifts[-1].work_date.isoformat(),
        },
        "equipment": equipment,
    }


def load_machine_defect_ranking(session: Session, last_shifts: int, area_name: str | None = None, shift_type: str | None = None, line_name: str | None = None, machine_code: str | None = None) -> dict:
    shifts = _latest_shifts(session, last_shifts, shift_type)
    shift_ids = [shift.id for shift in shifts]
    facts = (
        select(ProductionFactHourly.machine_id.label("machine_id"),
               func.sum(ProductionFactHourly.good_qty).label("good_qty"))
        .where(ProductionFactHourly.shift_id.in_(shift_ids))
        .group_by(ProductionFactHourly.machine_id).subquery()
    )
    defects = (
        select(DefectFactHourly.machine_id.label("machine_id"),
               func.sum(DefectFactHourly.defect_qty).label("defect_qty"))
        .where(DefectFactHourly.shift_id.in_(shift_ids))
        .group_by(DefectFactHourly.machine_id).subquery()
    )
    statement = (
        select(Machine.code, Machine.name, Area.name.label("area"),
               func.coalesce(facts.c.good_qty, 0).label("good_qty"),
               func.coalesce(defects.c.defect_qty, 0).label("defect_qty"))
        .select_from(Machine)
        .join(ProductionLine, ProductionLine.id == Machine.line_id)
        .join(Area, Area.id == ProductionLine.area_id)
        .outerjoin(facts, facts.c.machine_id == Machine.id)
        .outerjoin(defects, defects.c.machine_id == Machine.id)
        .where((facts.c.machine_id.is_not(None)) | (defects.c.machine_id.is_not(None)))
    )
    if area_name:
        statement = statement.where(Area.name == area_name)
    if line_name:
        statement = statement.where(ProductionLine.name == line_name)
    if machine_code:
        statement = statement.where(Machine.code == machine_code)
    rows = []
    for row in session.execute(statement):
        total = row.good_qty + row.defect_qty
        if total:
            rows.append({"machine_code": row.code, "machine_name": row.name, "area": row.area,
                         "good_qty": int(row.good_qty), "defect_qty": int(row.defect_qty),
                         "defect_rate_percent": round(row.defect_qty * 100 / total, 1)})
    rows.sort(key=lambda row: (-row["defect_rate_percent"], row["machine_code"]))
    return {"requested_shifts": last_shifts, "machines": rows[:3]}


def load_week_comparison(session: Session, shift_type: str | None = None, line_name: str | None = None, machine_code: str | None = None) -> dict:
    from datetime import timedelta
    latest = session.scalar(select(func.max(Shift.work_date)))
    if latest is None:
        return {"current": None, "previous": None, "changes": {}}
    monday = latest - timedelta(days=latest.weekday())
    previous_monday = monday - timedelta(days=7)
    shifts = list(session.scalars(
        select(Shift).where(Shift.work_date >= previous_monday, Shift.work_date <= latest)
    ))
    if shift_type:
        from zoneinfo import ZoneInfo
        zone = ZoneInfo("Europe/Moscow")
        shifts = [shift for shift in shifts if
                  (shift.starts_at.astimezone(zone).hour >= 22 or shift.starts_at.astimezone(zone).hour < 6) == (shift_type == "night")]
    current_ids = [shift.id for shift in shifts if shift.work_date >= monday]
    previous_ids = [shift.id for shift in shifts if shift.work_date < monday]

    def summarize(ids: list[int], start, end) -> dict:
        from backend.app.analytics import build_overview
        records = load_recent_production_records(session, len(ids), shift_ids=ids, line_name=line_name, machine_code=machine_code)
        totals = build_overview(records, max(1, len(ids)))["totals"]
        return {"from": start.isoformat(), "to": end.isoformat(),
                "included_shifts": len(ids), "totals": totals}

    current = summarize(current_ids, monday, latest)
    previous = summarize(previous_ids, previous_monday, monday - timedelta(days=1))
    changes = {}
    for key in ("planned_qty", "good_qty", "defect_qty"):
        before = previous["totals"][key]
        after = current["totals"][key]
        changes[key] = round((after - before) * 100 / before, 1) if before and current_ids else None
    for key in ("plan_deviation_percent", "defect_rate_percent"):
        before, after = previous["totals"][key], current["totals"][key]
        changes[key] = round(after - before, 1) if before is not None and after is not None else None
    return {"current": current, "previous": previous, "changes": changes}


def load_diagnostics(session: Session, last_shifts: int, shift_type: str | None = None, line_name: str | None = None, machine_code: str | None = None) -> list[dict]:
    from backend.app.analytics import build_overview
    overview = build_overview(load_recent_production_records(session, last_shifts, shift_type=shift_type, line_name=line_name, machine_code=machine_code), last_shifts)
    downtime = load_downtime_report(session, last_shifts, shift_type=shift_type, line_name=line_name, machine_code=machine_code)
    shift_ids = [shift.id for shift in _latest_shifts(session, last_shifts, shift_type)]
    defect_statement = (
        select(Area.name.label("area"), DefectReason.name.label("reason"),
               func.sum(DefectFactHourly.defect_qty).label("quantity"))
        .select_from(DefectFactHourly)
        .join(Machine, Machine.id == DefectFactHourly.machine_id)
        .join(ProductionLine, ProductionLine.id == Machine.line_id)
        .join(Area, Area.id == ProductionLine.area_id)
        .join(DefectReason, DefectReason.id == DefectFactHourly.reason_id)
        .where(DefectFactHourly.shift_id.in_(shift_ids))
        .group_by(Area.name, DefectReason.name)
        .order_by(func.sum(DefectFactHourly.defect_qty).desc())
    )
    if line_name:
        defect_statement = defect_statement.where(ProductionLine.name == line_name)
    if machine_code:
        defect_statement = defect_statement.where(Machine.code == machine_code)
    defect_rows = session.execute(defect_statement).all()
    defects_by_area = defaultdict(list)
    for row in defect_rows:
        if row.quantity:
            defects_by_area[row.area].append({"reason": row.reason, "quantity": int(row.quantity)})
    results = []
    for area in overview["areas"]:
        deviation = area["plan_deviation_percent"]
        if deviation is None or deviation >= 0:
            continue
        reasons = defaultdict(float)
        for event in downtime["events"]:
            if event["area"] == area["area"]:
                reasons[event["reason"]] += event["duration_minutes"]
        ranked = [{"reason": reason, "minutes": round(minutes, 1)}
                  for reason, minutes in sorted(reasons.items(), key=lambda pair: -pair[1])]
        results.append({"area": area["area"], "plan_deviation_percent": deviation,
                        "downtime_reasons": ranked, "defect_reasons": defects_by_area[area["area"]],
                        "defect_rate_percent": area["defect_rate_percent"],
                        "action": "Проверьте события простоя за этот период." if ranked
                        else "Проверьте журнал производства: зарегистрированных простоев нет."})
    return sorted(results, key=lambda row: row["plan_deviation_percent"])


def load_orders(session: Session, last_shifts: int, status: str | None = None,
                shift_type: str | None = None, line_name: str | None = None,
                machine_code: str | None = None) -> list[dict]:
    from backend.app.models import Order
    ids = [shift.id for shift in _latest_shifts(session, last_shifts, shift_type)]
    statement = (
        select(Order.order_number, Order.status, func.sum(ProductionFactHourly.good_qty))
        .join(ProductionFactHourly, ProductionFactHourly.order_id == Order.id)
        .join(Machine, Machine.id == ProductionFactHourly.machine_id)
        .join(ProductionLine, ProductionLine.id == Machine.line_id)
        .where(ProductionFactHourly.shift_id.in_(ids))
        .group_by(Order.order_number, Order.status).order_by(Order.order_number)
    )
    if status:
        statement = statement.where(Order.status == status)
    if line_name:
        statement = statement.where(ProductionLine.name == line_name)
    if machine_code:
        statement = statement.where(Machine.code == machine_code)
    return [{"order_number": row[0], "status": row[1], "good_qty": int(row[2])}
            for row in session.execute(statement)]
