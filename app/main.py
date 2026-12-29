from fastapi import FastAPI

from app import __version__
from app.api.v1 import ask, documents, health
from app.core.config import Settings, get_settings
from app.core.errors import register_error_handlers
from app.core.logging import setup_logging
from app.core.middleware import RequestIdMiddleware, UploadLimitMiddleware


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    setup_logging(settings.log_level)

    app = FastAPI(
        title="P4 LMS Knowledge Assistant",
        version=__version__,
        docs_url="/docs" if settings.docs_enabled else None,
        redoc_url=None,
        openapi_url="/openapi.json" if settings.docs_enabled else None,
    )
    # The last one added runs first, so every answer gets a request ID.
    app.add_middleware(UploadLimitMiddleware, max_bytes=settings.max_upload_mb * 1024 * 1024)
    app.add_middleware(RequestIdMiddleware)
    register_error_handlers(app)
    app.dependency_overrides[get_settings] = lambda: settings

    # Add your router here.
    app.include_router(health.router)
    app.include_router(documents.router, prefix="/api/v1")
    app.include_router(ask.router, prefix="/api/v1")
    return app


app = create_app()
