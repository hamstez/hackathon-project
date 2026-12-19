from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select

from backend.app.db import SessionLocal
from backend.app.models import (
    Area,
    DefectFactHourly,
    DefectReason,
    DowntimeEvent,
    DowntimeReason,
    Machine,
    Order,
    ProductionFactHourly,
    ProductionLine,
    ProductionPlanHourly,
    Shift,
)

MOSCOW = ZoneInfo("Europe/Moscow")
AREA_PATTERNS = {
    "Участок A": (1000, (960, 980, 940, 990, 970), (40, 35, 45, 30, 38)),
    "Участок B": (900, (850, 830, 870, 860, 820), (50, 55, 45, 50, 60)),
    "Участок C": (800, (720, 700, 680, 690, 650), (80, 90, 100, 95, 110)),
}
HOUR_WEIGHTS = (8, 9, 10, 11, 12, 11, 10, 9)


def _distribute_by_hour(total: int, shift_index: int, area_index: int) -> list[int]:
    weights = [
        HOUR_WEIGHTS[(hour + shift_index + area_index) % len(HOUR_WEIGHTS)]
        for hour in range(8)
    ]
    weight_sum = sum(weights)
    hourly_values = [total * weight // weight_sum for weight in weights]
    remainder = total - sum(hourly_values)
    for hour in range(remainder):
        hourly_values[hour] += 1
    return hourly_values


def _get_or_create(session, model, criteria: dict, **values):
    instance = session.scalar(select(model).filter_by(**criteria))
    if instance is None:
        instance = model(**criteria, **values)
        session.add(instance)
        session.flush()
    else:
        for key, value in values.items():
            setattr(instance, key, value)
    return instance


def seed_demo_data() -> None:
    with SessionLocal.begin() as session:
        defect_setup = _get_or_create(session, DefectReason, {"name": "Нарушение настройки"})
        defect_wear = _get_or_create(session, DefectReason, {"name": "Износ инструмента"})
        downtime_material = _get_or_create(session, DowntimeReason, {"name": "Ожидание материала"})
        downtime_setup = _get_or_create(session, DowntimeReason, {"name": "Переналадка"})
        order = _get_or_create(
            session,
            Order,
            {"order_number": "DEMO-2026-001"},
            status="active",
        )

        machines = {}
        for letter in ("A", "B", "C"):
            area = _get_or_create(session, Area, {"name": f"Участок {letter}"})
            line = _get_or_create(
                session,
                ProductionLine,
                {"area_id": area.id, "name": f"Линия {letter}-1"},
            )
            machines[area.name] = _get_or_create(
                session,
                Machine,
                {"code": f"M-{letter}01"},
                line_id=line.id,
                name=f"Станок {letter}-01",
            )

        for shift_index in range(30):
            work_date = date(2026, 10, 30) + timedelta(days=shift_index)
            for shift_number, start_time in ((1, time(8)), (2, time(22))):
                start_at = datetime.combine(work_date, start_time, tzinfo=MOSCOW)
                end_at = start_at + timedelta(hours=8)
                shift = _get_or_create(
                    session,
                    Shift,
                    {"work_date": work_date, "shift_number": shift_number},
                    starts_at=start_at,
                    ends_at=end_at,
                )

                cycle = shift_index // 5
                pattern_index = shift_index % 5
                for area_index, area_name in enumerate(machines):
                    machine = machines[area_name]
                    planned, good_pattern, defect_pattern = AREA_PATTERNS[area_name]
                    adjustment = (cycle * 7 + area_index * 3) % 17 - 8
                    defect_adjustment = (cycle * 5 + area_index * 2) % 11 - 5
                    good = max(0, good_pattern[pattern_index] + adjustment)
                    defective = max(0, defect_pattern[pattern_index] + defect_adjustment)
                    defect_reason = defect_setup if area_name == "Участок C" else defect_wear
                    hourly_plan = _distribute_by_hour(planned, shift_index, area_index)
                    hourly_good = _distribute_by_hour(good, shift_index, area_index)
                    hourly_defects = _distribute_by_hour(defective, shift_index, area_index)
                    for hour_index, hour_start in enumerate(
                        start_at + timedelta(hours=index) for index in range(8)
                    ):
                        _get_or_create(
                            session,
                            ProductionPlanHourly,
                            {
                                "shift_id": shift.id,
                                "machine_id": machine.id,
                                "hour_start": hour_start,
                            },
                            planned_qty=hourly_plan[hour_index],
                        )
                        _get_or_create(
                            session,
                            ProductionFactHourly,
                            {
                                "shift_id": shift.id,
                                "machine_id": machine.id,
                                "hour_start": hour_start,
                            },
                            order_id=order.id,
                            good_qty=hourly_good[hour_index],
                            runtime_minutes=52 if area_name != "Участок C" else 43,
                        )
                        _get_or_create(
                            session,
                            DefectFactHourly,
                            {
                                "shift_id": shift.id,
                                "machine_id": machine.id,
                                "hour_start": hour_start,
                                "reason_id": defect_reason.id,
                            },
                            defect_qty=hourly_defects[hour_index],
                        )

                machine_c = machines["Участок C"]
                downtime_start = start_at + timedelta(hours=3, minutes=10)
                reason = downtime_material if shift_index in (1, 3, 4) else downtime_setup
                _get_or_create(
                    session,
                    DowntimeEvent,
                    {"machine_id": machine_c.id, "starts_at": downtime_start},
                    ends_at=downtime_start + timedelta(minutes=35 + shift_index * 5),
                    reason_id=reason.id,
                )


def main() -> None:
    seed_demo_data()
    print("Демонстрационные производственные данные загружены.")


if __name__ == "__main__":
    main()
