
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request, status
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import URL
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker

from app.api.v1.tasks import router as tasks_router
from app.core.config import settings
from app.core.logging import setup_logging


logger = logging.getLogger(__name__)


def create_app(
    database_url: URL | str | None = None,
    db_engine: Engine | None = None,
) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        setup_logging()
        engine = (
            db_engine
            if db_engine is not None
            else create_engine(
                database_url or settings.database_url,
                pool_pre_ping=True,
            )
        )
        app.state.engine = engine
        app.state.session_factory = sessionmaker(engine, expire_on_commit=False)

        try:
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))

            logger.info(
                "Starting %s in %s mode",
                settings.APP_NAME,
                settings.ENVIRONMENT,
            )
            yield
        finally:
            if db_engine is None:
                engine.dispose()
            logger.info("Shutting down %s", settings.APP_NAME)

    app = FastAPI(
        title=settings.APP_NAME,
        description=settings.APP_DESCRIPTION,
        version=settings.APP_VERSION,
        debug=settings.DEBUG,
        lifespan=lifespan,
    )

    app.include_router(
        tasks_router,
        prefix="/api/v1",
    )

    @app.get("/health", tags=["Health"])
    def health_check():
        return {
            "status": "healthy",
            "application": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "environment": settings.ENVIRONMENT,
        }

    @app.get("/ready", tags=["Health"])
    def readiness_check(request: Request):
        engine: Engine = request.app.state.engine
        try:
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))
        except SQLAlchemyError as exc:
            logger.exception("Database readiness check failed")
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Database unavailable",
            ) from exc

        return {"status": "ready"}

    return app


app = create_app()
