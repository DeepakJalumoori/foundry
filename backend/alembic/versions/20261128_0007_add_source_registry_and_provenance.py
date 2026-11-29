"""add source_registry and real-world provenance columns

Revision ID: 20261128_0007
Revises: 20261127_0006
Create Date: 2026-11-28 00:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "20261128_0007"
down_revision: Union[str, Sequence[str], None] = "20261127_0006"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "source_registry",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("source_id", sa.String(length=64), nullable=False),
        sa.Column("source_name", sa.String(length=255), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("base_url", sa.String(length=500), nullable=False),
        sa.Column("access_method", sa.String(length=64), nullable=False),
        sa.Column("auth_required", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("is_configured", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("is_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("rate_limit_note", sa.Text(), nullable=True),
        sa.Column("terms_note", sa.Text(), nullable=True),
        sa.Column("last_success_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("health_status", sa.String(length=24), nullable=False, server_default="unknown"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "health_status IN ('healthy', 'degraded', 'blocked', 'unconfigured', 'unknown')",
            name="ck_source_registry_health_status",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("source_id"),
    )
    op.create_index("ix_source_registry_source_id", "source_registry", ["source_id"], unique=True)
    op.create_index("ix_source_registry_category", "source_registry", ["category"], unique=False)

    with op.batch_alter_table("source_evidence") as batch_op:
        batch_op.add_column(sa.Column("source_provider", sa.String(length=64), nullable=True))
        batch_op.create_index("ix_source_evidence_source_provider", ["source_provider"], unique=False)

    with op.batch_alter_table("funding_events") as batch_op:
        batch_op.add_column(
            sa.Column(
                "funding_state",
                sa.String(length=24),
                nullable=False,
                server_default="confirmed",
            )
        )
        batch_op.add_column(sa.Column("publication_date", sa.DateTime(timezone=True), nullable=True))
        batch_op.create_check_constraint(
            "ck_funding_events_funding_state",
            "funding_state IN ('confirmed', 'reported', 'unverified', 'rumor', 'fundraising_intent')",
        )

    with op.batch_alter_table("founders") as batch_op:
        batch_op.add_column(sa.Column("public_email", sa.String(length=255), nullable=True))
        batch_op.add_column(
            sa.Column(
                "contact_verification_status",
                sa.String(length=40),
                nullable=False,
                server_default="not_found",
            )
        )
        batch_op.create_check_constraint(
            "ck_founders_contact_verification_status",
            "contact_verification_status IN ('published_on_official_source', 'provider_verified', 'unverified', 'not_found')",
        )


def downgrade() -> None:
    with op.batch_alter_table("founders") as batch_op:
        batch_op.drop_constraint("ck_founders_contact_verification_status", type_="check")
        batch_op.drop_column("contact_verification_status")
        batch_op.drop_column("public_email")

    with op.batch_alter_table("funding_events") as batch_op:
        batch_op.drop_constraint("ck_funding_events_funding_state", type_="check")
        batch_op.drop_column("publication_date")
        batch_op.drop_column("funding_state")

    with op.batch_alter_table("source_evidence") as batch_op:
        batch_op.drop_index("ix_source_evidence_source_provider")
        batch_op.drop_column("source_provider")

    op.drop_index("ix_source_registry_category", table_name="source_registry")
    op.drop_index("ix_source_registry_source_id", table_name="source_registry")
    op.drop_table("source_registry")
