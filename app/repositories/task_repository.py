
from typing import Protocol
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import TaskRecord
from app.models.task import Task, TaskStatus


class TaskRepository(Protocol):

    def create(self, task: Task) -> Task:
        ...

    def get_by_id(self, task_id: UUID) -> Task | None:
        ...

    def get_all(self) -> list[Task]:
        ...

    def update(self, task: Task) -> Task | None:
        ...

    def delete(self, task_id: UUID) -> bool:
        ...


class InMemoryTaskRepository:

    def __init__(self) -> None:
        self._tasks: dict[UUID, Task] = {}

    def create(self, task: Task) -> Task:
        self._tasks[task.id] = task
        return task

    def get_by_id(self, task_id: UUID) -> Task | None:
        return self._tasks.get(task_id)

    def get_all(self) -> list[Task]:
        return list(self._tasks.values())

    def update(self, task: Task) -> Task:
        self._tasks[task.id] = task
        return task

    def delete(self, task_id: UUID) -> bool:
        return self._tasks.pop(task_id, None) is not None


class SQLAlchemyTaskRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def create(self, task: Task) -> Task:
        record = TaskRecord(
            id=task.id,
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
    def get_by_id(self, task_id: UUID) -> Task | None:
        record = self._session.get(TaskRecord, task_id)
        return self._to_task(record) if record is not None else None

    def get_all(self) -> list[Task]:
        records = self._session.scalars(
            select(TaskRecord).order_by(TaskRecord.created_at, TaskRecord.id)
        )
        return [self._to_task(record) for record in records]

    def update(self, task: Task) -> Task | None:
        record = self._session.get(TaskRecord, task.id)
        if record is None:
            return None

        record.title = task.title
        record.description = task.description
        record.status = task.status.value
        record.updated_at = task.updated_at
        self._session.commit()
        self._session.refresh(record)
        return self._to_task(record)

    def delete(self, task_id: UUID) -> bool:
        record = self._session.get(TaskRecord, task_id)
        if record is None:
            return False

        self._session.delete(record)
        self._session.commit()
        return True

    @staticmethod
    def _to_task(record: TaskRecord) -> Task:
        return Task(
            id=record.id,
            title=record.title,
            description=record.description,
            status=TaskStatus(record.status),
            created_at=record.created_at,
            updated_at=record.updated_at,
        )
