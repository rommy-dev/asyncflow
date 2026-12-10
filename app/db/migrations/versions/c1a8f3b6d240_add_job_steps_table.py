"""add job_steps table

Revision ID: c1a8f3b6d240
Revises: b7e4d1a9c253
Create Date: 2026-12-10 17:00:00

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = "c1a8f3b6d240"
down_revision: Union[str, Sequence[str], None] = "b7e4d1a9c253"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # The "jobstatus" type already exists: the jobs table created it.
    status = postgresql.ENUM(
        "PENDING",
        "PROCESSING",
        "DONE",
        "FAILED",
        name="jobstatus",
        create_type=False,
    )
    op.create_table(
        "job_steps",
        sa.Column("job_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("status", status, nullable=False),
        sa.Column("result", sa.JSON(), nullable=True),
        sa.Column("error", sa.String(), nullable=True),
        sa.ForeignKeyConstraint(["job_id"], ["jobs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("job_id", "name"),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("job_steps")
