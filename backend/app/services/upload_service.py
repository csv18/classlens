import re
import shutil
from difflib import SequenceMatcher
from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile
from starlette.concurrency import run_in_threadpool

from backend.app.core.config import settings
from backend.app.core.exceptions import (
    EmptyUploadException,
    FileTooLargeException,
    InvalidTranscriptException,
    InvalidVideoException,
    StorageException,
    UnsupportedFormatException,
)
from backend.app.processors.audio_processor import AudioProcessor
from backend.app.processors.video_processor import VideoProcessor
from backend.app.processors.vtt_processor import VTTProcessor
from backend.app.scoring.assessment_engine import AssessmentEngine
from backend.app.scoring.teacher_registry import get_verified_teacher
from backend.app.services.assessment_service import AssessmentService


class UploadService:
    """Coordinate recording storage, evidence extraction and assessment."""

    def __init__(self) -> None:
        self.video_processor = VideoProcessor()
        self.audio_processor = AudioProcessor()
        self.vtt_processor = VTTProcessor()
        self.assessment_engine = AssessmentEngine()
        self.assessment_service = AssessmentService()

    @staticmethod
    def _recording_code(filename: str) -> str | None:
        match = re.search(r"\b(B\d+)\b", filename, re.IGNORECASE)
        return match.group(1).upper() if match else None

    @classmethod
    def _find_dataset_transcript(cls, video_filename: str) -> Path | None:
        """Find the matching private dataset VTT using its recording code.

        Example: B516 recording.mp4 -> dataset/**/B516 ... .vtt
        Only a unique match is accepted; ambiguous matches are never guessed.
        """
        recording_code = cls._recording_code(video_filename)
        dataset_dir = settings.dataset_dir

        if not recording_code or not dataset_dir.is_dir():
            return None

        matches = sorted(
            path for path in dataset_dir.rglob("*.vtt")
            if cls._recording_code(path.name) == recording_code
        )
        if not matches:
            return None
        if len(matches) == 1:
            return matches[0]

        def normalize(value: str) -> str:
            value = Path(value).stem.casefold()
            value = re.sub(r"\btranscript\b", " ", value)
            value = re.sub(r"\b\d{4}-\d{2}-\d{2}\b", " ", value)
            value = re.sub(r"\bpart\s*[-_]?\s*(\d+)\b", r"part \1", value)
            value = re.sub(r"\b\d+(?:\.\d+)*\b", " ", value)
            value = re.sub(r"[^a-z0-9]+", " ", value)
            return " ".join(value.split())

        video_title = normalize(video_filename)
        ranked = sorted(
            (
                SequenceMatcher(None, video_title, normalize(path.name)).ratio(),
                path,
            )
            for path in matches
        )
        best_score, best_path = ranked[-1]
        second_score = ranked[-2][0] if len(ranked) > 1 else 0.0

        # Require a clear title match; never select solely on the shared B-code.
        if best_score >= 0.72 and best_score - second_score >= 0.08:
            return best_path
        return None

    @staticmethod
    def _infer_teacher_speaker(transcript_evidence: dict) -> str | None:
        """Choose a provisional dominant speaker when no teacher was supplied.

        Shared screen/audio tracks and unknown labels are excluded. This is a
        fallback, not a verified identity; the result remains provisional.
        """
        speakers = transcript_evidence.get("speakers", {})
        if not isinstance(speakers, dict):
            return None

        candidates = []
        for speaker_key, info in speakers.items():
            if not isinstance(info, dict):
                continue
            name = str(info.get("display_name") or speaker_key).strip()
            normalized = name.casefold()
            if (
                not name
                or normalized == "unknown"
                or normalized.startswith("audio shared by ")
            ):
                continue
            word_count = int(info.get("word_count") or 0)
            speaking_time = float(info.get("speaking_time_seconds") or 0)
            cue_count = int(info.get("cue_count") or 0)
            if word_count:
                candidates.append(
                    (word_count, speaking_time, cue_count, str(speaker_key), name)
                )

        if not candidates:
            return None

        candidates.sort(reverse=True)
        return candidates[0][4]

    @staticmethod
    def _resolve_teacher_speaker(
        transcript_evidence: dict,
        requested_teacher: str,
    ) -> tuple[str | None, str | None]:
        """Resolve the UI display name to the canonical VTT speaker key.

        The assessment engine matches cue['speaker_key']. The UI submits the
        display name. These values are not guaranteed to be identical.
        """
        requested = " ".join(requested_teacher.casefold().split())
        speakers = transcript_evidence.get("speakers", {})

        if isinstance(speakers, dict):
            for speaker_key, speaker_info in speakers.items():
                if isinstance(speaker_info, dict):
                    display_name = str(
                        speaker_info.get("display_name")
                        or speaker_info.get("speaker")
                        or speaker_key
                    )
                else:
                    display_name = str(speaker_info)

                normalized_name = " ".join(
                    display_name.casefold().split()
                )
                normalized_key = " ".join(
                    str(speaker_key).casefold().split()
                )

                if requested in {normalized_name, normalized_key}:
                    return str(speaker_key), display_name

        # Fallback for processors whose speaker map is not a dictionary.
        for cue in transcript_evidence.get("cues", []):
            display_name = str(cue.get("speaker", "")).strip()
            speaker_key = str(
                cue.get("speaker_key") or display_name
            ).strip()

            if requested in {
                " ".join(display_name.casefold().split()),
                " ".join(speaker_key.casefold().split()),
            }:
                return speaker_key, display_name or speaker_key

        return None, None

    async def upload_recording(
        self,
        upload: UploadFile,
        transcript_upload: UploadFile | None = None,
        teacher_speaker: str | None = None,
    ) -> dict:
        original_filename = Path(upload.filename or "").name
        extension = Path(original_filename).suffix.lower()

        if not original_filename:
            raise InvalidVideoException("A video filename is required")

        if extension not in settings.allowed_video_extensions:
            raise UnsupportedFormatException(
                f"Allowed video formats: {', '.join(settings.allowed_video_extensions)}"
            )

        transcript_filename = None
        matched_dataset_transcript = None

        if transcript_upload is not None:
            transcript_filename = Path(transcript_upload.filename or "").name
            transcript_extension = Path(transcript_filename).suffix.lower()

            if not transcript_filename:
                raise InvalidTranscriptException(
                    "A transcript filename is required"
                )

            if transcript_extension not in settings.allowed_transcript_extensions:
                raise UnsupportedFormatException(
                    "Only .vtt transcript files are supported"
                )
        else:
            matched_dataset_transcript = self._find_dataset_transcript(
                original_filename
            )
            if matched_dataset_transcript is not None:
                transcript_filename = matched_dataset_transcript.name

        recording_id = str(uuid4())
        stored_filename = f"{recording_id}{extension}"

        upload_dir = settings.upload_storage_dir
        analysis_dir = settings.analysis_storage_dir / recording_id
        video_path = upload_dir / stored_filename

        transcript_path = (
            analysis_dir / "transcript.vtt"
            if transcript_upload is not None or matched_dataset_transcript is not None
            else None
        )

        max_video_size = settings.max_upload_size_mb * 1024 * 1024
        max_transcript_size = (
            settings.max_transcript_size_mb * 1024 * 1024
        )

        video_size = 0

        try:
            upload_dir.mkdir(parents=True, exist_ok=True)
            analysis_dir.mkdir(parents=True, exist_ok=True)

            video_size = await self._save_upload(
                upload,
                video_path,
                max_video_size,
            )

            if video_size == 0:
                raise EmptyUploadException("Uploaded video is empty")

            video_result = await run_in_threadpool(
                self.video_processor.process,
                video_path,
                analysis_dir,
            )

            audio_evidence = None

            if video_result["audio_extracted"]:
                audio_evidence = await run_in_threadpool(
                    self.audio_processor.process,
                    analysis_dir / "audio.wav",
                )

            transcript_evidence = None
            available_speakers: list[str] = []
            transcript_assessment = None
            assessment_warning = None
            selected_teacher_name = None

            if transcript_path is not None:
                if transcript_upload is not None:
                    transcript_size = await self._save_upload(
                        transcript_upload,
                        transcript_path,
                        max_transcript_size,
                    )
                    if transcript_size == 0:
                        raise EmptyUploadException(
                            "Uploaded transcript is empty"
                        )
                elif matched_dataset_transcript is not None:
                    shutil.copy2(matched_dataset_transcript, transcript_path)

                try:
                    transcript_evidence = await run_in_threadpool(
                        self.vtt_processor.process,
                        transcript_path,
                    )
                except (ValueError, FileNotFoundError) as exc:
                    raise InvalidTranscriptException(str(exc)) from exc

                if teacher_speaker is None:
                    # Registry lookup must use the original transcript filename:
                    # the working copy is always named transcript.vtt.
                    teacher_speaker = get_verified_teacher(
                        Path(transcript_filename or "")
                    )

                if teacher_speaker is None:
                    teacher_speaker = self._infer_teacher_speaker(
                        transcript_evidence
                    )

                speakers = transcript_evidence.get("speakers", {})
                if isinstance(speakers, dict):
                    available_speakers = [
                        str(
                            speaker_info.get("display_name", speaker_key)
                            if isinstance(speaker_info, dict)
                            else speaker_info
                        )
                        for speaker_key, speaker_info in speakers.items()
                    ]

                if teacher_speaker:
                    canonical_key, selected_teacher_name = (
                        self._resolve_teacher_speaker(
                            transcript_evidence,
                            teacher_speaker,
                        )
                    )

                    if canonical_key is None:
                        assessment_warning = (
                            f"Selected teacher '{teacher_speaker}' was not "
                            "found in the transcript speaker list. Video and "
                            "audio analysis completed, but transcript "
                            "assessment was skipped."
                        )
                    else:
                        try:
                            transcript_assessment = await run_in_threadpool(
                                self.assessment_engine.assess_transcript,
                                transcript_evidence,
                                canonical_key,
                            )
                            # Preserve the human-readable name in the report.
                            transcript_assessment.teacher_speaker = (
                                selected_teacher_name or teacher_speaker
                            )
                        except ValueError as exc:
                            # A transcript/speaker mismatch must not fail the
                            # entire video and audio analysis request.
                            assessment_warning = (
                                "Transcript assessment was skipped: "
                                f"{exc}. Video and audio analysis completed. "
                                "Please verify the selected teacher speaker."
                            )
                elif transcript_evidence:
                    assessment_warning = (
                        "Transcript uploaded, but no teacher speaker was "
                        "selected. Video and audio analysis completed; "
                        "teacher-specific transcript assessment was skipped."
                    )

            full_assessment = self.assessment_service.build_assessment(
                recording_id=recording_id,
                transcript_assessment=transcript_assessment,
                visual_evidence=video_result["visual_evidence"],
                audio_evidence=audio_evidence,
            )

            if assessment_warning:
                full_assessment.overall_observations.append(
                    assessment_warning
                )
                full_assessment.limitations.append(
                    "Teacher-specific transcript assessment was unavailable "
                    "because the selected speaker could not be matched "
                    "reliably to transcript cues."
                )

            return {
                "success": True,
                "recording_id": recording_id,
                "filename": original_filename,
                "file_size_bytes": video_size,
                "metadata": {
                    "duration_seconds": video_result["duration_seconds"],
                    "width": video_result["width"],
                    "height": video_result["height"],
                    "frame_rate": video_result["frame_rate"],
                    "has_audio": video_result["has_audio"],
                },
                "extracted_frame_count": video_result[
                    "extracted_frame_count"
                ],
                "audio_extracted": video_result["audio_extracted"],
                "visual_evidence": video_result["visual_evidence"],
                "audio_evidence": audio_evidence,
                "transcript_filename": transcript_filename,
                "available_speakers": available_speakers,
                "selected_teacher": (
                    transcript_assessment.teacher_speaker
                    if transcript_assessment
                    else selected_teacher_name
                ),
                "transcript_evidence": transcript_evidence,
                "transcript_assessment": transcript_assessment,
                "full_assessment": full_assessment,
                "message": (
                    "Recording uploaded and analysed successfully"
                    if not assessment_warning
                    else (
                        "Recording uploaded. Video/audio analysis completed; "
                        "teacher transcript assessment needs review."
                    )
                ),
            }

        except Exception:
            self._cleanup(video_path, analysis_dir)
            raise
        finally:
            await upload.close()

            if transcript_upload is not None:
                await transcript_upload.close()

    @staticmethod
    async def _save_upload(
        upload: UploadFile,
        destination_path: Path,
        max_size: int,
    ) -> int:
        file_size = 0

        with destination_path.open("wb") as destination:
            while chunk := await upload.read(1024 * 1024):
                file_size += len(chunk)

                if file_size > max_size:
                    raise FileTooLargeException(
                        "Uploaded file exceeds the configured size limit"
                    )

                destination.write(chunk)

        return file_size

    @staticmethod
    def _cleanup(video_path: Path, analysis_dir: Path) -> None:
        try:
            video_path.unlink(missing_ok=True)

            if analysis_dir.exists():
                shutil.rmtree(analysis_dir)

        except OSError as exc:
            raise StorageException(
                "Unable to clean up temporary recording files"
            ) from exc
