"""Initial platform persistence tables (consent, audit, feedback, pricing workflow).

Revision ID: 0001_initial_tables
Revises:
Create Date: 2026-12-15 10:36:00
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0001_initial_tables"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "consent_records",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("patient_id", sa.String(length=64), nullable=False),
        sa.Column("purpose", sa.String(length=64), nullable=False),
        sa.Column("granted", sa.Boolean(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_consent_records_patient_id", "consent_records", ["patient_id"])

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("actor_id", sa.String(length=64), nullable=False),
        sa.Column("actor_role", sa.String(length=32), nullable=False),
        sa.Column("product", sa.String(length=32), nullable=False),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("resource_id", sa.String(length=64), nullable=False),
        sa.Column("details", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "doctor_feedback",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("patient_id", sa.String(length=64), nullable=False),
        sa.Column("doctor_id", sa.String(length=64), nullable=False),
        sa.Column("model_risk", sa.Float(), nullable=False),
        sa.Column("override_triage", sa.String(length=32), nullable=False),
        sa.Column("notes", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_doctor_feedback_patient_id", "doctor_feedback", ["patient_id"])

    op.create_table(
        "pricing_approvals",
        sa.Column("proposal_id", sa.String(length=64), nullable=False),
        sa.Column("sku_id", sa.String(length=64), nullable=False),
        sa.Column("current_price", sa.Float(), nullable=False),
        sa.Column("proposed_price", sa.Float(), nullable=False),
        sa.Column("pct_change", sa.Float(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("reviewer", sa.String(length=64), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("proposal_id"),
    )
    op.create_index("ix_pricing_approvals_sku_id", "pricing_approvals", ["sku_id"])

    op.create_table(
        "shadow_logs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("event_id", sa.String(length=64), nullable=False),
        sa.Column("sku_id", sa.String(length=64), nullable=False),
        sa.Column("champion_price", sa.Float(), nullable=False),
        sa.Column("shadow_safe_price", sa.Float(), nullable=False),
        sa.Column("price_delta_pct", sa.Float(), nullable=False),
        sa.Column("triggered_rules", sa.Text(), nullable=False),
        sa.Column("logged_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_shadow_logs_sku_id", "shadow_logs", ["sku_id"])


def downgrade() -> None:
    op.drop_index("ix_shadow_logs_sku_id", table_name="shadow_logs")
    op.drop_table("shadow_logs")
    op.drop_index("ix_pricing_approvals_sku_id", table_name="pricing_approvals")
    op.drop_table("pricing_approvals")
    op.drop_index("ix_doctor_feedback_patient_id", table_name="doctor_feedback")
    op.drop_table("doctor_feedback")
    op.drop_table("audit_logs")
    op.drop_index("ix_consent_records_patient_id", table_name="consent_records")
    op.drop_table("consent_records")
