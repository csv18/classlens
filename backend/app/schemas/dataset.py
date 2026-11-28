from pathlib import Path

from pydantic import BaseModel, ConfigDict


class DatasetRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    recording_id: str
    category: str
    reference_label: str | None
    video_path: Path
    transcript_path: Path


class DatasetInventory(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dataset_available: bool
    total_recordings: int
    category_counts: dict[str, int]
    records: list[DatasetRecord]
    unmatched_videos: list[str]
    unmatched_transcripts: list[str]
