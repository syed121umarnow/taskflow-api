"""Add task ownership.

Revision ID: 2f3a8b7c9d10
Revises: d1d6998195b0
"""
from typing import Sequence, Union
from uuid import UUID

from alembic import context, op
import sqlalchemy as sa


revision: str = "2f3a8b7c9d10"
down_revision: Union[str, Sequence[str], None] = "d1d6998195b0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("tasks", sa.Column("user_id", sa.Uuid(), nullable=True))

    tasks = sa.table("tasks", sa.column("user_id", sa.Uuid()))
    bind = op.get_bind()
    unowned_tasks = bind.scalar(
        sa.select(sa.func.count())
        .select_from(tasks)
        .where(tasks.c.user_id.is_(None))
    )

    if unowned_tasks:
        owner_id = context.get_x_argument(as_dictionary=True).get("owner_uuid")
        if owner_id is None:
            raise RuntimeError(
                f"{unowned_tasks} existing task(s) have no owner. Rerun with "
                "`alembic -x owner_uuid=YOUR_SUPABASE_USER_UUID upgrade head` "
                "to assign them to their actual owner."
            )

        try:
            owner_uuid = UUID(owner_id)
        except ValueError as exc:
            raise RuntimeError(
                "The migration option owner_uuid must be a valid UUID."
            ) from exc

        op.execute(
            sa.update(tasks)
            .where(tasks.c.user_id.is_(None))
            .values(user_id=owner_uuid)
        )

    op.alter_column("tasks", "user_id", existing_type=sa.Uuid(), nullable=False)
    op.create_index(op.f("ix_tasks_user_id"), "tasks", ["user_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_tasks_user_id"), table_name="tasks")
    op.drop_column("tasks", "user_id")