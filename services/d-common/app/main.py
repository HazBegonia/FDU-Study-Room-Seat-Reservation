from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response

from app.audit.router import router as audit_router
from app.catalog.router import router as catalog_router
from app.identity.router import router as identity_router
from app.notification.router import router as notification_router
from app.scheduler import build_scheduler
from app.shared.config import get_settings
from app.shared.errors import ApiError, api_error_handler, validation_error_handler

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    scheduler = None
    if settings.enable_scheduler:
        scheduler = build_scheduler()
        scheduler.start()
    try:
        yield
    finally:
        if scheduler is not None:
            scheduler.shutdown(wait=False)


app = FastAPI(
    title="校园资源服务平台 公共层 D",
    version=settings.version,
    description="身份与权限、空间与座位主数据、通知、审计。",
    lifespan=lifespan,
)


class RequestIdMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        request_id = request.headers.get("X-Request-Id") or uuid4().hex
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers["X-Request-Id"] = request_id
        return response


app.add_middleware(RequestIdMiddleware)
app.add_exception_handler(ApiError, api_error_handler)  # type: ignore[arg-type]
app.add_exception_handler(RequestValidationError, validation_error_handler)  # type: ignore[arg-type]
app.include_router(identity_router)
app.include_router(catalog_router)
app.include_router(notification_router)
app.include_router(audit_router)


@app.get("/health", tags=["system"])
def health() -> dict[str, str]:
    return {"status": "ok", "service": settings.service_name, "version": settings.version}


@app.get("/version", tags=["system"])
def version() -> dict[str, str]:
    return {"version": settings.version}
