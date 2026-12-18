from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_v1_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging
from app.core.middleware import ObservabilityAndSecurityMiddleware
from app.infrastructure.database.models import Base
from app.infrastructure.database.session import SessionLocal, engine
from app.modules.observability.router import prometheus_router
from app.modules.orchestration.ws_router import ws_router
from app.modules.questions.service import seed_questions_from_directory


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    configure_logging(settings.log_level)
    # In production, Alembic migrations are strictly authoritative (Phase 1.3)
    if settings.environment in {"development", "test"} and settings.auto_create_schema_in_dev:
        Base.metadata.create_all(bind=engine)
        if settings.auto_seed_questions:
            questions_dir = settings.datasets_dir / "questions"
            with SessionLocal() as db:
                seed_questions_from_directory(db, questions_dir)
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        description="MAITREYI — AI Technical Interview Intelligence Platform API",
        lifespan=lifespan,
    )

    register_exception_handlers(app)
    app.add_middleware(ObservabilityAndSecurityMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health", tags=["system"])
    def healthcheck() -> dict[str, str]:
        return {"status": "ok", "service": "maitreyi-api", "version": "1.0.0"}

    app.include_router(prometheus_router)
    app.include_router(ws_router)
    app.include_router(api_v1_router, prefix=settings.api_v1_prefix)
    return app


app = create_app()
