
from contextlib import asynccontextmanager

from fastapi import FastAPI, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.database.connection import engine
from app.database.dependencies import get_db
from app.api.routes import ai, auth, images, users

from fastapi.staticfiles import StaticFiles
from pathlib import Path

STATIC_DIR = Path(__file__).resolve().parent / "static"

@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    await engine.dispose()

app = FastAPI(
    title=settings.APP_NAME,
    debug=settings.DEBUG,
    lifespan=lifespan
)

app.mount(
    "/static",
    StaticFiles(directory=STATIC_DIR),
    name="static"
)

app.include_router(auth.router)
app.include_router(users.router)
app.include_router(images.router)
app.include_router(ai.router)

@app.get("/")
async def root():
    return {
        "message": "Media Management API is running"
    }


@app.get("/health/db")
async def database_health(
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(text("SELECT 1"))

    return {
        "status": "success",
        "database": "connected",
        "result": result.scalar_one()
    }
