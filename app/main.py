
import logfire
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

logfire.configure()
logfire.instrument_system_metrics()
logfire.instrument_fastapi(app)

# Compatibility shim: FastAPI's lifespan passes request=None to solve_dependencies,
# which triggers AttributeError in logfire 6.2.0 when reading request.scope.
import fastapi.dependencies.utils
import fastapi.routing

_logfire_solve_dependencies = fastapi.routing.solve_dependencies


async def _safe_solve_dependencies(*, request=None, **kwargs):
    if request is None:
        return await fastapi.dependencies.utils.solve_dependencies(
            request=request, **kwargs
        )
    return await _logfire_solve_dependencies(request=request, **kwargs)


fastapi.routing.solve_dependencies = _safe_solve_dependencies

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

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app)