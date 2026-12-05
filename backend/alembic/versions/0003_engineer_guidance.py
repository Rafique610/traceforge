"""engineer_guidance table; review decision changes_requested; several patches/reviews per incident

Hand-written; matches traceforge/guidance/models.py, traceforge/reviews/models.py and
traceforge/repair/models.py. `changes_requested` sends an incident back to CREATED, so a
re-investigation can freeze a new patch and get a new review: the per-incident unique constraints
on patches and reviews are dropped (the latest row is the current one).

Revision ID: 0003
Revises: 0002
"""

import sqlalchemy as sa

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

OLD_DECISIONS = "decision in ('approve','reject')"
NEW_DECISIONS = "decision in ('approve','reject','changes_requested')"


def upgrade() -> None:
    op.create_table(
        "engineer_guidance",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("incident_id", sa.Uuid(), sa.ForeignKey("incidents.id"), nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("consumed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("consumed_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "kind in ('hint','constraint','question','evidence','change_request')",
            name="ck_engineer_guidance_kind",
        ),
    )
    op.create_index("ix_engineer_guidance_incident_id", "engineer_guidance", ["incident_id"])
    # SQLite cannot alter constraints in place; its test databases are built from the models.
    if op.get_context().dialect.name == "postgresql":
        op.drop_constraint("uq_reviews_incident_id", "reviews", type_="unique")
        op.drop_constraint("ck_reviews_decision", "reviews", type_="check")
        op.create_check_constraint("ck_reviews_decision", "reviews", NEW_DECISIONS)
        op.drop_constraint("uq_patches_incident_id", "patches", type_="unique")


def downgrade() -> None:
    if op.get_context().dialect.name == "postgresql":
        op.create_unique_constraint("uq_patches_incident_id", "patches", ["incident_id"])
        op.drop_constraint("ck_reviews_decision", "reviews", type_="check")
        op.create_check_constraint("ck_reviews_decision", "reviews", OLD_DECISIONS)
        op.create_unique_constraint("uq_reviews_incident_id", "reviews", ["incident_id"])
    op.drop_index("ix_engineer_guidance_incident_id", table_name="engineer_guidance")
    op.drop_table("engineer_guidance")
