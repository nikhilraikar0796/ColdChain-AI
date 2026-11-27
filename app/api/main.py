from fastapi import FastAPI

from app.api.routes.chat import router as chat_router
from app.core.config import get_settings


settings = get_settings()

app = FastAPI(
    title="ColdChain-AI API",
    description=(
        "Backend API for the ColdChain-AI "
        "intelligent cold-chain monitoring system."
    ),
    version="1.0.0",
)

app.include_router(chat_router)


@app.get("/health", tags=["Health"])
def health_check():
    return {"status": "healthy", "service": settings.app_name}