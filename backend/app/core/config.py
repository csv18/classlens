from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "ClassLens AI"
    app_version: str = "1.0.0"
    debug: bool = True

    max_upload_size_mb: int = 200
    max_transcript_size_mb: int = 10

    upload_storage_dir: Path = Path("storage/uploads")
    analysis_storage_dir: Path = Path("storage/analysis")

    dataset_dir: Path = Path("dataset")

    allowed_video_extensions: tuple[str, ...] = (
        ".mp4",
        ".mov",
        ".mkv",
        ".avi",
    )

    allowed_transcript_extensions: tuple[str, ...] = (".vtt",)

    max_extracted_frames: int = 20
    frame_interval_seconds: int = 30

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
