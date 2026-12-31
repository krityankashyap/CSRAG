import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.routers.documents import router as documents_router
from app.api.routers.health import router as health_router
from app.config.settings import Settings
from app.db.migrate import upgrade_database


@asynccontextmanager
async def _lifespan(application: FastAPI) -> AsyncIterator[None]:
    if application.state.migrate:
        await asyncio.to_thread(upgrade_database, application.state.settings.database_url)
    yield


def create_app(settings: Settings | None = None, *, migrate: bool = True) -> FastAPI:
    config = settings if settings is not None else Settings()
    application = FastAPI(title=config.app_name, lifespan=_lifespan)
    application.state.settings = config
    application.state.migrate = migrate
    application.include_router(health_router)
    application.include_router(documents_router)
    return application


app = create_app()
