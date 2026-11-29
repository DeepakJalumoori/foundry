"""add company_contact_email and clear generic support emails from founders

Revision ID: 20261128_0008
Revises: 20261128_0007
Create Date: 2026-11-28 00:55:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "20261128_0008"
down_revision: Union[str, Sequence[str], None] = "20261128_0007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_GENERIC_PREFIXES = (
    "support@",
    "info@",
    "hello@",
    "contact@",
    "sales@",
    "careers@",
    "team@",
    "press@",
    "help@",
    "admin@",
    "hr@",
    "jobs@",
    "billing@",
    "legal@",
    "privacy@",
    "security@",
    "noreply@",
    "no-reply@",
)


def upgrade() -> None:
    with op.batch_alter_table("companies") as batch_op:
        batch_op.add_column(sa.Column("company_contact_email", sa.String(length=255), nullable=True))

    # Clear any generic company support/info emails mistakenly attributed to individual founders
    conditions = " OR ".join(f"lower(public_email) LIKE '{prefix}%'" for prefix in _GENERIC_PREFIXES)
    op.execute(
        sa.text(
            f"UPDATE founders SET public_email = NULL, contact_verification_status = 'not_found' "
            f"WHERE public_email IS NOT NULL AND ({conditions})"
        )
    )


def downgrade() -> None:
    with op.batch_alter_table("companies") as batch_op:
        batch_op.drop_column("company_contact_email")

