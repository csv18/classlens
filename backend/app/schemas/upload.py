
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from backend.app.schemas.assessment import (
    FullAssessment,
    TranscriptAssessment,
)


class MediaMetadata(BaseModel):
    duration_seconds: float
    width: int
    height: int
    frame_rate: float
    has_audio: bool


class UploadResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    success: bool
    recording_id: str
    filename: str
    file_size_bytes: int
    metadata: MediaMetadata
    extracted_frame_count: int
    audio_extracted: bool
    visual_evidence: dict[str, Any]
    audio_evidence: dict[str, Any] | None

    transcript_filename: str | None = None
    available_speakers: list[str] = Field(default_factory=list)
    selected_teacher: str | None = None
    transcript_evidence: dict[str, Any] | None = None
    transcript_assessment: TranscriptAssessment | None = None
    full_assessment: FullAssessment

    message: str
