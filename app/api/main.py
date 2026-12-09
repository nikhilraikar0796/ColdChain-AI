
import asyncio
import logging
import sys
import time
from contextlib import asynccontextmanager
from uuid import UUID, uuid4

from fastapi import FastAPI, Request
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from psycopg_pool import AsyncConnectionPool

from app.agents.graph import initialize_mcp_agent_graph
from app.api.routes.chat import router as chat_router
from app.api.routes.dashboard import router as dashboard_router
from app.core.config import (
    get_postgres_runtime_settings,
    get_settings,
)
from app.mcp.client import load_mcp_tools
from app.api.routes.auth_broker import router as auth_broker_router

if sys.platform == "win32":
    asyncio.set_event_loop_policy(
        asyncio.WindowsSelectorEventLoopPolicy()
    )


logger = logging.getLogger(__name__)

settings = get_settings()
runtime_settings = get_postgres_runtime_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize and release application resources safely."""

    pool = AsyncConnectionPool(
        conninfo=runtime_settings.connection_string,
        min_size=1,
        max_size=10,
        open=False,
        kwargs={
            "autocommit": True,
            "prepare_threshold": 0,
        },
    )

    try:
        logger.info(
            "Opening PostgreSQL checkpoint pool using runtime credentials."
        )

        await pool.open(wait=True)

        checkpointer = AsyncPostgresSaver(pool)

        tools = await load_mcp_tools()

        initialize_mcp_agent_graph(
            tools,
            checkpointer=checkpointer,
        )

        app.state.checkpoint_pool = pool
        app.state.checkpointer = checkpointer

        logger.info(
            "ColdChain-AI API startup completed successfully."
        )

        yield

    finally:
        logger.info("Closing PostgreSQL checkpoint connection pool.")

        await pool.close()

        logger.info("PostgreSQL checkpoint connection pool closed.")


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

app.include_router(auth_broker_router)
app.include_router(chat_router)
app.include_router(dashboard_router)


@app.get("/health", tags=["Health"])
def health_check():
    return {"status": "healthy", "service": settings.app_name}
