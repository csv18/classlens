from typing import Annotated

from fastapi import APIRouter, File, Form, UploadFile, status

from backend.app.schemas.upload import UploadResponse
from backend.app.services.upload_service import UploadService

router = APIRouter()
upload_service = UploadService()


@router.post(
    "/recordings",
    response_model=UploadResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Recordings"],
    summary="Upload and analyse a class recording",
)
async def upload_recording(
    file: Annotated[UploadFile, File()],
    transcript_file: Annotated[UploadFile | None, File()] = None,
    teacher_speaker: Annotated[str | None, Form()] = None,
) -> UploadResponse:
    result = await upload_service.upload_recording(
        upload=file,
        transcript_upload=transcript_file,
        teacher_speaker=teacher_speaker,
    )

    return UploadResponse(**result)
