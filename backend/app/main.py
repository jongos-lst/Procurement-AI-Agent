from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.routes import chat, intake, export, charts


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield


app = FastAPI(
    title="Procurement AI Agent",
    description="AI-powered vendor comparison tool for procurement decisions",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_url, "http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(chat.router)
app.include_router(intake.router)
app.include_router(export.router)
app.include_router(charts.router)


@app.get("/api/health")
async def health():
    return {"status": "ok", "llm_provider": settings.llm_provider}
