from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.api.v1.router import api_v1_router
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.core.storage import ensure_storage_root
from app.db.session import SessionLocal, get_db
from app.providers.base import ProviderError
from app.providers.registry import ensure_default_providers
from app.schemas.common import ErrorResponse, HealthResponse
from app.services import system_service
from app.services.workflow import WorkflowTransitionError

logger = configure_logging()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    ensure_storage_root()
    db = SessionLocal()
    try:
        ensure_default_providers(db)
    except Exception as exc:
        logger.warning("Skipped default provider seeding on startup (run migrations first): %s", exc)
    finally:
        db.close()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(ProviderError)
    async def handle_provider_error(_request: Request, exc: ProviderError) -> JSONResponse:
        body = ErrorResponse(
            code=exc.code,
            message=exc.message,
            detail=exc.detail,
            retryable=exc.retryable,
        )
        return JSONResponse(status_code=exc.status_code, content=body.model_dump())

    @app.exception_handler(WorkflowTransitionError)
    async def handle_workflow_error(_request: Request, exc: WorkflowTransitionError) -> JSONResponse:
        body = ErrorResponse(
            code="INVALID_STATE_TRANSITION",
            message=str(exc),
            retryable=False,
        )
        return JSONResponse(status_code=400, content=body.model_dump())

    @app.get("/health", response_model=HealthResponse, tags=["System"])
    def root_health(db: Session = Depends(get_db)) -> HealthResponse:
        return system_service.get_health_status(db)

    app.include_router(api_v1_router)
    return app


app = create_app()
