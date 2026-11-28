from fastapi import Request
from fastapi.responses import JSONResponse

from backend.app.core.exceptions import ClassLensException


async def classlens_exception_handler(
    request: Request,
    exc: ClassLensException,
) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "success": False,
            "error": {
                "code": exc.error_code,
                "message": exc.message,
            },
        },
    )
