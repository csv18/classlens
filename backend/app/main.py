from fastapi import FastAPI

from backend.app.api.v1.router import api_router
from backend.app.core.config import settings
from backend.app.core.exception_handlers import (
    classlens_exception_handler,
)
from backend.app.core.exceptions import ClassLensException

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    debug=settings.debug,
)

app.add_exception_handler(
    ClassLensException,
    classlens_exception_handler,
)

app.include_router(
    api_router,
    prefix="/api/v1",
)
