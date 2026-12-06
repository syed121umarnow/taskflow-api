
from collections.abc import Generator

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.repositories.task_repository import (
    SQLAlchemyTaskRepository,
    TaskRepository,
)
from app.services.task_services import TaskService


def get_db_session(request: Request) -> Generator[Session, None, None]:
    with request.app.state.session_factory() as session:
        yield session


def get_task_repository(
    session: Session = Depends(get_db_session),
) -> TaskRepository:
    return SQLAlchemyTaskRepository(session)


def get_task_service(
    repository: TaskRepository = Depends(get_task_repository),
) -> TaskService:
    return TaskService(repository)
