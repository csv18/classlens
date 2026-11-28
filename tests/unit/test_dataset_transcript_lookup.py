from pathlib import Path

from backend.app.services.upload_service import UploadService


def test_find_dataset_transcript_by_recording_code(tmp_path, monkeypatch):
    category = tmp_path / "average"
    category.mkdir()
    transcript = category / "B516 Beginner-transcript-1.1.vtt"
    transcript.write_text("WEBVTT\\n", encoding="utf-8")

    monkeypatch.setattr(
        "backend.app.services.upload_service.settings.dataset_dir",
        tmp_path,
    )

    assert UploadService._find_dataset_transcript(
        "B516 Be-09-03.mp4"
    ) == transcript


def test_ambiguous_dataset_transcripts_are_not_guessed(tmp_path, monkeypatch):
    category = tmp_path / "average"
    category.mkdir()
    (category / "B516 Beginner-transcript-1.1.vtt").write_text(
        "WEBVTT\\n", encoding="utf-8"
    )
    (category / "B516 Beginner-part2-transcript-1.1.vtt").write_text(
        "WEBVTT\\n", encoding="utf-8"
    )

    monkeypatch.setattr(
        "backend.app.services.upload_service.settings.dataset_dir",
        tmp_path,
    )

    assert UploadService._find_dataset_transcript(
        "B516 Be-09-03.mp4"
    ) is None
