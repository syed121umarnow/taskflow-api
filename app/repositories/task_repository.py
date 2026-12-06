
from typing import Protocol
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import TaskRecord
from app.models.task import Task, TaskStatus


class TaskRepository(Protocol):

    def create(self, task: Task) -> Task:
        ...

    def get_by_id(self, task_id: UUID, user_id: UUID) -> Task | None:
        ...

    def get_all(self, user_id: UUID) -> list[Task]:
        ...

    def update(self, task: Task) -> Task | None:
        ...

    def delete(self, task_id: UUID, user_id: UUID) -> bool:
        ...


class InMemoryTaskRepository:

    def __init__(self) -> None:
        self._tasks: dict[UUID, Task] = {}

    def create(self, task: Task) -> Task:
        self._tasks[task.id] = task
        return task

    def get_by_id(self, task_id: UUID, user_id: UUID) -> Task | None:
        task = self._tasks.get(task_id)
        return task if task is not None and task.user_id == user_id else None

    def get_all(self, user_id: UUID) -> list[Task]:
        return [task for task in self._tasks.values() if task.user_id == user_id]

    def update(self, task: Task) -> Task | None:
        existing_task = self._tasks.get(task.id)
        if existing_task is None or existing_task.user_id != task.user_id:
            return None

        self._tasks[task.id] = task
        return task

    def delete(self, task_id: UUID, user_id: UUID) -> bool:
        task = self._tasks.get(task_id)
        if task is None or task.user_id != user_id:
            return False

        del self._tasks[task_id]
        return True


class SQLAlchemyTaskRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, task: Task) -> Task:
        record = TaskRecord(
            id=task.id,
            user_id=task.user_id,
            title=task.title,
            description=task.description,
            status=task.status.value,
            created_at=task.created_at,
            updated_at=task.updated_at,
        )
        self._session.add(record)
        self._session.commit()
        self._session.refresh(record)
        return self._to_task(record)
#getting the task by id from the database using sqlalchemy session
    def get_by_id(self, task_id: UUID, user_id: UUID) -> Task | None:
        record = self._session.scalar(
            select(TaskRecord).where(
                TaskRecord.id == task_id,
                TaskRecord.user_id == user_id,
            )
        )
        return self._to_task(record) if record is not None else None

    def get_all(self, user_id: UUID) -> list[Task]:
        records = self._session.scalars(
            select(TaskRecord)
            .where(TaskRecord.user_id == user_id)
            .order_by(TaskRecord.created_at, TaskRecord.id)
        )
        return [self._to_task(record) for record in records]

    def update(self, task: Task) -> Task | None:
        record = self._session.scalar(
            select(TaskRecord).where(
                TaskRecord.id == task.id,
                TaskRecord.user_id == task.user_id,
            )
        )
        if record is None:
            return None

        record.title = task.title
        record.description = task.description
        record.status = task.status.value
        record.updated_at = task.updated_at
        self._session.commit()
        self._session.refresh(record)
        return self._to_task(record)

    def delete(self, task_id: UUID, user_id: UUID) -> bool:
        record = self._session.scalar(
            select(TaskRecord).where(
                TaskRecord.id == task_id,
                TaskRecord.user_id == user_id,
            )
        )
        if record is None:
            return False

        self._session.delete(record)
        self._session.commit()
        return True

    @staticmethod
    def _to_task(record: TaskRecord) -> Task:
        return Task(
            id=record.id,
            user_id=record.user_id,
            title=record.title,
            description=record.description,
            status=TaskStatus(record.status),
            created_at=record.created_at,
            updated_at=record.updated_at,
        )
