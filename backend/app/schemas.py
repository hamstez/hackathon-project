from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ApiModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True)


class PeriodResponse(ApiModel):
    requested_shifts: int
    included_shifts: int
    from_: date | None = Field(alias="from")
    to: date | None


class TotalsResponse(ApiModel):
    planned_qty: int
    good_qty: int
    defect_qty: int
    plan_deviation_percent: float | None
    defect_rate_percent: float | None


class AreaMetricResponse(TotalsResponse):
    area: str


class InsightResponse(ApiModel):
    type: Literal["largest_plan_gap"]
    area: str
    plan_deviation_percent: float


class OverviewResponse(ApiModel):
    period: PeriodResponse
    totals: TotalsResponse
    areas: list[AreaMetricResponse]
    insight: InsightResponse | None
    data_source: Literal["demo", "postgresql"]


class HourlyPointResponse(ApiModel):
    work_date: date
    shift_number: int
    hour_start: datetime
    area: str
    planned_qty: int
    good_qty: int
    defect_qty: int


class HourlyTrendResponse(ApiModel):
    last_shifts: int
    area: str | None
    points: list[HourlyPointResponse]
