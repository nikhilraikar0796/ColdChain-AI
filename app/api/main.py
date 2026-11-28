
import logging
import time
from contextlib import asynccontextmanager
from uuid import UUID, uuid4

from fastapi import FastAPI, Request

from app.api.routes.chat import router as chat_router
from app.api.routes.dashboard import router as dashboard_router
from app.agents.graph import initialize_mcp_agent_graph
from app.core.config import get_settings
from app.mcp.client import load_mcp_tools


logger = logging.getLogger(__name__)

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize the MCP-backed agent graph during API startup."""
    tools = await load_mcp_tools()
    initialize_mcp_agent_graph(tools)
    yield


app = FastAPI(
    title="ColdChain-AI API",
    description=(
        "Backend API for the ColdChain-AI "
        "intelligent cold-chain monitoring system."
    ),
    version="1.0.0",
    lifespan=lifespan,
)


@app.middleware("http")
async def request_observability(request: Request, call_next):
    """Attach a request ID and log HTTP request performance."""

    incoming_id = request.headers.get("X-Request-ID")

    try:
        request_id = str(UUID(incoming_id)) if incoming_id else str(uuid4())
    except (ValueError, AttributeError, TypeError):
        request_id = str(uuid4())

    request.state.request_id = request_id
    start_time = time.perf_counter()

    try:
        response = await call_next(request)

        duration_ms = (
            time.perf_counter() - start_time
        ) * 1000

        response.headers["X-Request-ID"] = request_id

        logger.info(
            "HTTP request completed",
            extra={
                "request_id": request_id,
                "http_method": request.method,
                "http_path": request.url.path,
                "http_status_code": response.status_code,
                "duration_ms": round(duration_ms, 2),
            },
        )

        return response

    except Exception:
        duration_ms = (
            time.perf_counter() - start_time
        ) * 1000

        logger.exception(
            "HTTP request failed",
            extra={
                "request_id": request_id,
                "http_method": request.method,
                "http_path": request.url.path,
                "duration_ms": round(duration_ms, 2),
            },
        )

        raise


app.include_router(chat_router)
app.include_router(dashboard_router)


@app.get("/health", tags=["Health"])
def health_check():
    return {"status": "healthy", "service": settings.app_name}
