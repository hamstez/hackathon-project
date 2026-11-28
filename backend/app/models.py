from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.db import Base


class Area(Base):
    __tablename__ = "areas"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)


class ProductionLine(Base):
    __tablename__ = "production_lines"
    __table_args__ = (UniqueConstraint("area_id", "name", name="uq_line_area_name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    area_id: Mapped[int] = mapped_column(ForeignKey("areas.id", ondelete="RESTRICT"))
    name: Mapped[str] = mapped_column(String(120))


class Machine(Base):
    __tablename__ = "machines"

    id: Mapped[int] = mapped_column(primary_key=True)
    line_id: Mapped[int] = mapped_column(ForeignKey("production_lines.id", ondelete="RESTRICT"))
    code: Mapped[str] = mapped_column(String(40), unique=True)
    name: Mapped[str] = mapped_column(String(120))


class Shift(Base):
    __tablename__ = "shifts"
    __table_args__ = (
        UniqueConstraint("work_date", "shift_number", name="uq_shift_date_number"),
        CheckConstraint("shift_number > 0", name="ck_shift_number_positive"),
        CheckConstraint("ends_at > starts_at", name="ck_shift_time_order"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    work_date: Mapped[date] = mapped_column(Date)
    shift_number: Mapped[int] = mapped_column(SmallInteger)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Order(Base):
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(primary_key=True)
    order_number: Mapped[str] = mapped_column(String(60), unique=True)
    status: Mapped[str] = mapped_column(String(30))


class DefectReason(Base):
    __tablename__ = "defect_reasons"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)


class DowntimeReason(Base):
    __tablename__ = "downtime_reasons"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)


class ProductionPlanHourly(Base):
    __tablename__ = "production_plan_hourly"
    __table_args__ = (
        UniqueConstraint("shift_id", "machine_id", "hour_start", name="uq_plan_shift_machine_hour"),
        CheckConstraint("planned_qty >= 0", name="ck_plan_qty_nonnegative"),
        Index("ix_plan_shift_hour", "shift_id", "hour_start"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    shift_id: Mapped[int] = mapped_column(ForeignKey("shifts.id", ondelete="CASCADE"))
    machine_id: Mapped[int] = mapped_column(ForeignKey("machines.id", ondelete="RESTRICT"))
    hour_start: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    planned_qty: Mapped[int] = mapped_column(Integer)


class ProductionFactHourly(Base):
    __tablename__ = "production_fact_hourly"
    __table_args__ = (
        UniqueConstraint("shift_id", "machine_id", "hour_start", name="uq_fact_shift_machine_hour"),
        CheckConstraint("good_qty >= 0", name="ck_fact_good_qty_nonnegative"),
        CheckConstraint("runtime_minutes >= 0 AND runtime_minutes <= 60", name="ck_runtime_minutes_range"),
        Index("ix_fact_shift_hour", "shift_id", "hour_start"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    shift_id: Mapped[int] = mapped_column(ForeignKey("shifts.id", ondelete="CASCADE"))
    machine_id: Mapped[int] = mapped_column(ForeignKey("machines.id", ondelete="RESTRICT"))
    hour_start: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    order_id: Mapped[int | None] = mapped_column(ForeignKey("orders.id", ondelete="SET NULL"))
    good_qty: Mapped[int] = mapped_column(Integer)
    runtime_minutes: Mapped[int] = mapped_column(SmallInteger)


class DefectFactHourly(Base):
    __tablename__ = "defect_fact_hourly"
    __table_args__ = (
        UniqueConstraint(
            "shift_id", "machine_id", "hour_start", "reason_id",
            name="uq_defect_shift_machine_hour_reason",
        ),
        CheckConstraint("defect_qty >= 0", name="ck_defect_qty_nonnegative"),
        Index("ix_defect_shift_hour", "shift_id", "hour_start"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    shift_id: Mapped[int] = mapped_column(ForeignKey("shifts.id", ondelete="CASCADE"))
    machine_id: Mapped[int] = mapped_column(ForeignKey("machines.id", ondelete="RESTRICT"))
    hour_start: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    reason_id: Mapped[int] = mapped_column(ForeignKey("defect_reasons.id", ondelete="RESTRICT"))
    defect_qty: Mapped[int] = mapped_column(Integer)


class DowntimeEvent(Base):
    __tablename__ = "downtime_events"
    __table_args__ = (
        CheckConstraint("ends_at > starts_at", name="ck_downtime_time_order"),
        Index("ix_downtime_machine_start", "machine_id", "starts_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    machine_id: Mapped[int] = mapped_column(ForeignKey("machines.id", ondelete="RESTRICT"))
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    reason_id: Mapped[int] = mapped_column(ForeignKey("downtime_reasons.id", ondelete="RESTRICT"))
