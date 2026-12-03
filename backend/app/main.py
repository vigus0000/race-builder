from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI

from app.api.errors import ERROR_RESPONSES, install_error_handlers
from app.api.openapi import install_openapi
from app.api.routes import router
from app.api.sim_routes import router as sim_router
from app.db.migrate import migrate
from app.db.seed import seed

DEFAULT_DB_PATH = Path(__file__).resolve().parents[1] / "data" / "racebuilder.db"


def create_app(db_path: Path = DEFAULT_DB_PATH) -> FastAPI:
    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        migrate(db_path)
        seed(db_path)
        yield

    app = FastAPI(title="racebuilder", lifespan=lifespan, responses=ERROR_RESPONSES)
    app.state.db_path = db_path

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(router)
    app.include_router(sim_router)
    install_error_handlers(app)
    install_openapi(app)
    return app


app = create_app()
