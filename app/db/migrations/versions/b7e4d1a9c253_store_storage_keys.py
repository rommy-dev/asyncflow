"""store storage keys instead of disk paths

Revision ID: b7e4d1a9c253
Revises: 9ae0168531ab
Create Date: 2026-12-10 15:00:00

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "b7e4d1a9c253"
down_revision: Union[str, Sequence[str], None] = "9ae0168531ab"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

jobs = sa.table("jobs", sa.column("id", sa.Uuid()), sa.column("result", sa.JSON()))


def _rename_result_field(old: str, new: str) -> None:
    """Rename a field inside the JSON result of the jobs that have it."""
    connection = op.get_bind()
    rows = connection.execute(sa.select(jobs.c.id, jobs.c.result)).fetchall()
    for job_id, result in rows:
        if result and old in result:
            renamed = {
                new if key == old else key: value for key, value in result.items()
            }
            connection.execute(
                jobs.update().where(jobs.c.id == job_id).values(result=renamed)
            )


def upgrade() -> None:
    """Upgrade schema."""
    # The old relative paths ("uploads/<name>") are already valid storage keys.
    op.alter_column("files", "storage_path", new_column_name="storage_key")
    _rename_result_field("output_path", "output_key")


def downgrade() -> None:
    """Downgrade schema."""
    _rename_result_field("output_key", "output_path")
    op.alter_column("files", "storage_key", new_column_name="storage_path")
