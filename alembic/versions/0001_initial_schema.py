"""Initial production data schema."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "areas",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=120), nullable=False, unique=True),
    )
    op.create_table(
        "production_lines",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("area_id", sa.Integer(), sa.ForeignKey("areas.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.UniqueConstraint("area_id", "name", name="uq_line_area_name"),
    )
    op.create_table(
        "machines",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("line_id", sa.Integer(), sa.ForeignKey("production_lines.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("code", sa.String(length=40), nullable=False, unique=True),
        sa.Column("name", sa.String(length=120), nullable=False),
    )
    op.create_table(
        "shifts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("work_date", sa.Date(), nullable=False),
        sa.Column("shift_number", sa.SmallInteger(), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("work_date", "shift_number", name="uq_shift_date_number"),
        sa.CheckConstraint("shift_number > 0", name="ck_shift_number_positive"),
        sa.CheckConstraint("ends_at > starts_at", name="ck_shift_time_order"),
    )
    op.create_table(
        "orders",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("order_number", sa.String(length=60), nullable=False, unique=True),
        sa.Column("status", sa.String(length=30), nullable=False),
    )
    op.create_table(
        "defect_reasons",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=120), nullable=False, unique=True),
    )
    op.create_table(
        "downtime_reasons",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=120), nullable=False, unique=True),
    )
    op.create_table(
        "production_plan_hourly",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("shift_id", sa.Integer(), sa.ForeignKey("shifts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("machine_id", sa.Integer(), sa.ForeignKey("machines.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("hour_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("planned_qty", sa.Integer(), nullable=False),
        sa.UniqueConstraint("shift_id", "machine_id", "hour_start", name="uq_plan_shift_machine_hour"),
        sa.CheckConstraint("planned_qty >= 0", name="ck_plan_qty_nonnegative"),
    )
    op.create_table(
        "production_fact_hourly",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("shift_id", sa.Integer(), sa.ForeignKey("shifts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("machine_id", sa.Integer(), sa.ForeignKey("machines.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("hour_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("order_id", sa.Integer(), sa.ForeignKey("orders.id", ondelete="SET NULL")),
        sa.Column("good_qty", sa.Integer(), nullable=False),
        sa.Column("runtime_minutes", sa.SmallInteger(), nullable=False),
        sa.UniqueConstraint("shift_id", "machine_id", "hour_start", name="uq_fact_shift_machine_hour"),
        sa.CheckConstraint("good_qty >= 0", name="ck_fact_good_qty_nonnegative"),
        sa.CheckConstraint("runtime_minutes >= 0 AND runtime_minutes <= 60", name="ck_runtime_minutes_range"),
    )
    op.create_table(
        "defect_fact_hourly",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("shift_id", sa.Integer(), sa.ForeignKey("shifts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("machine_id", sa.Integer(), sa.ForeignKey("machines.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("hour_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reason_id", sa.Integer(), sa.ForeignKey("defect_reasons.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("defect_qty", sa.Integer(), nullable=False),
        sa.UniqueConstraint("shift_id", "machine_id", "hour_start", "reason_id", name="uq_defect_shift_machine_hour_reason"),
        sa.CheckConstraint("defect_qty >= 0", name="ck_defect_qty_nonnegative"),
    )
    op.create_table(
        "downtime_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("machine_id", sa.Integer(), sa.ForeignKey("machines.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reason_id", sa.Integer(), sa.ForeignKey("downtime_reasons.id", ondelete="RESTRICT"), nullable=False),
        sa.CheckConstraint("ends_at > starts_at", name="ck_downtime_time_order"),
    )
    op.create_index("ix_plan_shift_hour", "production_plan_hourly", ["shift_id", "hour_start"])
    op.create_index("ix_fact_shift_hour", "production_fact_hourly", ["shift_id", "hour_start"])
    op.create_index("ix_defect_shift_hour", "defect_fact_hourly", ["shift_id", "hour_start"])
    op.create_index("ix_downtime_machine_start", "downtime_events", ["machine_id", "starts_at"])


def downgrade() -> None:
    op.drop_index("ix_downtime_machine_start", table_name="downtime_events")
    op.drop_index("ix_defect_shift_hour", table_name="defect_fact_hourly")
    op.drop_index("ix_fact_shift_hour", table_name="production_fact_hourly")
    op.drop_index("ix_plan_shift_hour", table_name="production_plan_hourly")
    for table in (
        "downtime_events",
        "defect_fact_hourly",
        "production_fact_hourly",
        "production_plan_hourly",
        "downtime_reasons",
        "defect_reasons",
        "orders",
        "shifts",
        "machines",
        "production_lines",
        "areas",
    ):
        op.drop_table(table)
