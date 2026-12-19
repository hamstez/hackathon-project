from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP


@dataclass(frozen=True, slots=True)
class ProductionRecord:
    """Агрегированные показатели участка за одну смену."""

    shift: int
    work_date: str
    area: str
    planned_qty: int
    good_qty: int
    defect_qty: int


def _percentage(numerator: int, denominator: int) -> float | None:
    if denominator == 0:
        return None
    value = Decimal(numerator * 100) / Decimal(denominator)
    return float(value.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def build_overview(
    records: list[ProductionRecord], last_shifts: int, *, data_source: str = "demo"
) -> dict:
    """Считает показатели отдельно от API и от любой языковой модели."""
    shifts = sorted({record.shift for record in records})
    selected_shifts = set(shifts[-last_shifts:])
    selected = [record for record in records if record.shift in selected_shifts]

    grouped: dict[str, list[ProductionRecord]] = defaultdict(list)
    for record in selected:
        grouped[record.area].append(record)

    areas = []
    for area, rows in sorted(grouped.items()):
        planned = sum(row.planned_qty for row in rows)
        good = sum(row.good_qty for row in rows)
        defects = sum(row.defect_qty for row in rows)
        areas.append(
            {
                "area": area,
                "planned_qty": planned,
                "good_qty": good,
                "defect_qty": defects,
                "plan_deviation_percent": _percentage(good - planned, planned),
                "defect_rate_percent": _percentage(defects, good + defects),
            }
        )

    total_plan = sum(row.planned_qty for row in selected)
    total_good = sum(row.good_qty for row in selected)
    total_defects = sum(row.defect_qty for row in selected)
    weakest_area = min(
        (area for area in areas if area["plan_deviation_percent"] is not None),
        key=lambda area: area["plan_deviation_percent"],
        default=None,
    )

    return {
        "period": {
            "requested_shifts": last_shifts,
            "included_shifts": len(selected_shifts),
            "from": min((row.work_date for row in selected), default=None),
            "to": max((row.work_date for row in selected), default=None),
        },
        "totals": {
            "planned_qty": total_plan,
            "good_qty": total_good,
            "defect_qty": total_defects,
            "plan_deviation_percent": _percentage(total_good - total_plan, total_plan),
            "defect_rate_percent": _percentage(total_defects, total_good + total_defects),
        },
        "areas": areas,
        "shift_areas": sorted(
            (
                {
                    "shift": row.shift,
                    "work_date": row.work_date,
                    "area": row.area,
                    "planned_qty": row.planned_qty,
                    "good_qty": row.good_qty,
                    "defect_qty": row.defect_qty,
                    "plan_deviation_percent": _percentage(row.good_qty - row.planned_qty, row.planned_qty),
                    "defect_rate_percent": _percentage(row.defect_qty, row.good_qty + row.defect_qty),
                }
                for row in selected
            ),
            key=lambda row: (row["plan_deviation_percent"] is None, row["plan_deviation_percent"] or 0),
        ),
        "insight": (
            {
                "type": "largest_plan_gap",
                "area": weakest_area["area"],
                "plan_deviation_percent": weakest_area["plan_deviation_percent"],
            }
            if weakest_area
            else None
        ),
        "data_source": data_source,
    }
