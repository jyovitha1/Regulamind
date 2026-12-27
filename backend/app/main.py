import logging
import hmac
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.api.routes import router
from app.core.config import settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(application: FastAPI):
    logger.info("RegulaMind API started")
    try:
        from app.api import routes

        routes.vector_index._ensure_backend()
        if routes.vector_index.collection_recreated:
            logger.info("Vector collection recreated; reprocessing uploaded documents")
            routes.reprocess_documents_for_startup(include_processed=True)
        else:
            routes.reprocess_documents_for_startup()
    except Exception as exc:
        logger.exception("Unable to reprocess documents after vector initialization: %s", exc)
    yield
    logger.info("RegulaMind API stopped")


app = FastAPI(
    title="RegulaMind API",
    description="AI-powered pharmaceutical regulatory intelligence platform",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(router)


class RoleAccessMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        if not settings.auth_enabled:
            return await call_next(request)
        if request.url.path in {"/api/health", "/docs", "/openapi.json", "/redoc"}:
            return await call_next(request)

        supplied = request.headers.get("X-RegulaMind-Key", "")
        role = None
        for candidate_role, configured_key in (
            ("viewer", settings.viewer_api_key),
            ("analyst", settings.analyst_api_key),
            ("admin", settings.admin_api_key),
        ):
            if configured_key and hmac.compare_digest(supplied, configured_key):
                role = candidate_role
                break
        if role is None:
            if supplied:
                return JSONResponse(status_code=401, content={"detail": "Invalid or expired API key"})
            return JSONResponse(status_code=401, content={"detail": "Authentication required"})

        write_method = request.method in {"POST", "PUT", "PATCH", "DELETE"}
        if write_method and role == "viewer":
            return JSONResponse(status_code=403, content={"detail": "Viewer role cannot modify resources"})
        if request.url.path == "/api/audit" and request.method == "GET" and role not in {"analyst", "admin"}:
            return JSONResponse(status_code=403, content={"detail": "Audit access requires analyst or admin role"})
        return await call_next(request)


app.add_middleware(RoleAccessMiddleware)
