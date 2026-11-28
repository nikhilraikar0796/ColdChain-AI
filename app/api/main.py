
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.routes.chat import router as chat_router
from app.api.routes.dashboard import router as dashboard_router
from app.agents.graph import initialize_mcp_agent_graph
from app.core.config import get_settings
from app.mcp.client import load_mcp_tools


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

app.include_router(chat_router)
app.include_router(dashboard_router)


@app.get("/health", tags=["Health"])
def health_check():
    return {"status": "healthy", "service": settings.app_name}
