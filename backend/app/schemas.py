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


class ShiftAreaResponse(AreaMetricResponse):
    shift: int
    work_date: date


class InsightResponse(ApiModel):
    type: Literal["largest_plan_gap"]
    area: str
    plan_deviation_percent: float


class RecommendationResponse(ApiModel):
    area: str
    metric: Literal["plan_deviation_percent", "defect_rate_percent"]
    value: float
    action: str


class OverviewResponse(ApiModel):
    period: PeriodResponse
    totals: TotalsResponse
    areas: list[AreaMetricResponse]
    shift_areas: list[ShiftAreaResponse] = Field(default_factory=list)
    recommendations: list[RecommendationResponse] = Field(default_factory=list)
    insight: InsightResponse | None
    data_source: Literal["demo", "postgresql"]


class ComparisonPeriod(PeriodResponse):
    totals: TotalsResponse


class ComparisonResponse(ApiModel):
    current: ComparisonPeriod
    previous: ComparisonPeriod
    comparable: bool
    changes: dict[str, float | None]


class WeekPeriod(ApiModel):
    from_: date = Field(alias="from")
    to: date
    included_shifts: int
    totals: TotalsResponse


class WeekComparison(ApiModel):
    current: WeekPeriod | None
    previous: WeekPeriod | None
    changes: dict[str, float | None]


class HourlyPointResponse(ApiModel):
    work_date: date
    shift_number: int
    hour_start: datetime
    cumulative_good_qty: int = 0
    area: str
    planned_qty: int
    good_qty: int
    defect_qty: int


class HourlyTrendResponse(ApiModel):
    last_shifts: int
    area: str | None
    points: list[HourlyPointResponse]


class AreaDowntimeResponse(ApiModel):
    area: str
    downtime_minutes: float
    event_count: int


class DowntimeEventResponse(ApiModel):
    line: str
    work_date: date
    shift_number: int
    area: str
    machine_code: str
    machine_name: str
    reason: str
    starts_at: datetime
    ends_at: datetime
    duration_minutes: float


class DowntimeTotalsResponse(ApiModel):
    downtime_minutes: float
    event_count: int


class DowntimeReportResponse(ApiModel):
    period: PeriodResponse
    totals: DowntimeTotalsResponse
    areas: list[AreaDowntimeResponse]
    events: list[DowntimeEventResponse]


class EquipmentMetricResponse(ApiModel):
    line: str
    area: str
    machine_code: str
    machine_name: str
    available_minutes: int
    runtime_minutes: int
    downtime_minutes: float
    load_percent: float | None
    availability_percent: float | None


class EquipmentReportResponse(ApiModel):
    period: PeriodResponse
    equipment: list[EquipmentMetricResponse]


class MachineDefectMetric(ApiModel):
    machine_code: str
    machine_name: str
    area: str
    good_qty: int
    defect_qty: int
    defect_rate_percent: float


class MachineDefectRanking(ApiModel):
    requested_shifts: int
    machines: list[MachineDefectMetric]


class DowntimeReasonMetric(ApiModel):
    reason: str
    minutes: float


class DefectReasonMetric(ApiModel):
    reason: str
    quantity: int


class AreaDiagnostic(ApiModel):
    area: str
    plan_deviation_percent: float
    downtime_reasons: list[DowntimeReasonMetric]
    defect_reasons: list[DefectReasonMetric]
    defect_rate_percent: float | None
    action: str


class DiagnosticsResponse(ApiModel):
    diagnostics: list[AreaDiagnostic]


class OrderMetric(ApiModel):
    order_number: str
    status: str
    good_qty: int


class OrdersResponse(ApiModel):
    orders: list[OrderMetric]


class AnalyticsIntent(ApiModel):
    kind: Literal["overview", "hourly_trend", "downtime", "equipment", "comparison", "machine_defects", "week_comparison", "diagnostics", "orders", "unsupported"]
    date_from: date | None = None
    date_to: date | None = None
    order_status: str | None = Field(default=None, max_length=30)
    last_shifts: int = Field(default=5, ge=1, le=30)
    area: str | None = Field(default=None, min_length=1, max_length=120)
    line: str | None = Field(default=None, min_length=1, max_length=120)
    machine: str | None = Field(default=None, min_length=1, max_length=40)
    shift_type: Literal["day", "night"] | None = None
    min_downtime_minutes: float = Field(default=0, ge=0, le=10080)
    needs_clarification: bool = False
    clarification_question: str | None = Field(default=None, max_length=300)


class ChatQueryRequest(ApiModel):
    message: str = Field(min_length=1, max_length=1000)
    previous_intent: AnalyticsIntent | None = None


class ChatQueryResponse(ApiModel):
    answer: str
    intent: AnalyticsIntent | None
    result: OrdersResponse | OverviewResponse | HourlyTrendResponse | DowntimeReportResponse | EquipmentReportResponse | ComparisonResponse | MachineDefectRanking | WeekComparison | DiagnosticsResponse | None
