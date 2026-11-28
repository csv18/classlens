from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.app.core.exception_handlers import (
    classlens_exception_handler,
)
from backend.app.core.exceptions import (
    ClassLensException,
    InvalidVideoException,
)

app = FastAPI()

app.add_exception_handler(
    ClassLensException,
    classlens_exception_handler,
)


@app.get("/test-error")
async def trigger_error() -> None:
    raise InvalidVideoException("Unsupported video format")


@app.get("/test-general-error")
async def trigger_general_error() -> None:
    raise ClassLensException(
        message="Something went wrong",
        error_code="GENERAL_ERROR",
    )


client = TestClient(app)


def test_invalid_video_exception() -> None:
    response = client.get("/test-error")

    assert response.status_code == 400
    assert response.json() == {
        "success": False,
        "error": {
            "code": "INVALID_VIDEO",
            "message": "Unsupported video format",
        },
    }


def test_general_exception() -> None:
    response = client.get("/test-general-error")

    assert response.status_code == 400
    assert response.json() == {
        "success": False,
        "error": {
            "code": "GENERAL_ERROR",
            "message": "Something went wrong",
        },
    }
