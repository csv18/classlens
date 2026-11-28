import re
from pathlib import Path

from backend.app.schemas.dataset import DatasetRecord

CATEGORY_LABELS = {
    "excellent": "Excellent",
    "good": "Good",
    "average": "Average",
    "weak": "Poor",
    "quality issue": None,
    "demo": None,
}


class DatasetRepository:
    """Discover and pair local video recordings with VTT transcripts."""

    def __init__(self, dataset_dir: Path | None = None) -> None:
        project_root = Path(__file__).resolve().parents[3]

        self.dataset_dir = (
            dataset_dir if dataset_dir is not None else project_root / "dataset"
        )

    def discover_records(
        self,
    ) -> tuple[
        list[DatasetRecord],
        list[str],
        list[str],
    ]:
        if not self.dataset_dir.is_dir():
            return [], [], []

        records: list[DatasetRecord] = []
        unmatched_videos: list[str] = []
        unmatched_transcripts: list[str] = []

        for category_dir in sorted(self.dataset_dir.iterdir()):
            if not category_dir.is_dir():
                continue

            category = category_dir.name.strip().casefold()

            if category not in CATEGORY_LABELS:
                continue

            videos = sorted(
                path
                for path in category_dir.iterdir()
                if path.is_file() and path.suffix.casefold() == ".mp4"
            )

            transcripts = sorted(
                path
                for path in category_dir.iterdir()
                if path.is_file() and path.suffix.casefold() == ".vtt"
            )

            pairs, remaining_videos, remaining_transcripts = self._pair_files(
                videos, transcripts
            )

            for video, transcript in pairs:
                records.append(
                    DatasetRecord(
                        recording_id=self._recording_id(transcript),
                        category=category,
                        reference_label=CATEGORY_LABELS[category],
                        video_path=video.resolve(),
                        transcript_path=transcript.resolve(),
                    )
                )

            unmatched_videos.extend(str(path) for path in remaining_videos)
            unmatched_transcripts.extend(str(path) for path in remaining_transcripts)

        return records, unmatched_videos, unmatched_transcripts

    def _pair_files(
        self,
        videos: list[Path],
        transcripts: list[Path],
    ) -> tuple[
        list[tuple[Path, Path]],
        list[Path],
        list[Path],
    ]:
        remaining_videos = list(videos)
        remaining_transcripts = list(transcripts)
        pairs: list[tuple[Path, Path]] = []

        for transcript in transcripts:
            transcript_id = self._recording_number(transcript.name)

            candidates = []

            for video in remaining_videos:
                video_id = self._recording_number(video.name)

                if transcript_id and video_id == transcript_id:
                    candidates.append(video)

            if len(candidates) == 1:
                video = candidates[0]
            elif not transcript_id:
                transcript_key = self._normalize_name(transcript.stem)

                candidates = [
                    video
                    for video in remaining_videos
                    if self._normalize_name(video.stem) == transcript_key
                ]

                if len(candidates) != 1:
                    continue

                video = candidates[0]
            else:
                continue

            pairs.append((video, transcript))
            remaining_videos.remove(video)
            remaining_transcripts.remove(transcript)

        return pairs, remaining_videos, remaining_transcripts

    @staticmethod
    def _recording_number(filename: str) -> str | None:
        match = re.search(r"\b(B\d+)\b", filename, re.IGNORECASE)
        return match.group(1).upper() if match else None

    @staticmethod
    def _normalize_name(filename: str) -> str:
        normalized = filename.casefold()

        normalized = re.sub(
            r"\btranscript\b|\bpart\b|\b1\.1\b",
            " ",
            normalized,
        )
        normalized = re.sub(
            r"\b20\d{2}-\d{2}-\d{2}\b",
            " ",
            normalized,
        )
        normalized = re.sub(r"[^a-z0-9]+", " ", normalized)

        return " ".join(normalized.split())

    def _recording_id(self, transcript: Path) -> str:
        recording_number = self._recording_number(transcript.name)

        if recording_number:
            return recording_number

        return self._normalize_name(transcript.stem).replace(" ", "-")
