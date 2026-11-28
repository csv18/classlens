import json
import subprocess
from pathlib import Path

import cv2
import numpy as np

from backend.app.core.config import settings
from backend.app.core.exceptions import MediaProcessingException


class VideoProcessor:
    """Extracts video metadata, frames and visual quality evidence."""

    def _probe_video(self, video_path: Path) -> dict:
        command = [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration:stream=codec_type,width,height,avg_frame_rate",
            "-of",
            "json",
            str(video_path),
        ]

        try:
            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                check=True,
                timeout=60,
            )
            return json.loads(result.stdout)
        except (
            subprocess.SubprocessError,
            json.JSONDecodeError,
            FileNotFoundError,
        ) as exc:
            raise MediaProcessingException(
                "Unable to inspect the uploaded video"
            ) from exc

    @staticmethod
    def _parse_frame_rate(value: str) -> float:
        try:
            numerator, denominator = value.split("/")
            denominator = float(denominator)
            return float(numerator) / denominator if denominator else 0.0
        except (ValueError, ZeroDivisionError):
            return 0.0

    @staticmethod
    def _extract_audio(video_path: Path, audio_path: Path) -> bool:
        command = [
            "ffmpeg",
            "-y",
            "-i",
            str(video_path),
            "-vn",
            "-ac",
            "1",
            "-ar",
            "16000",
            "-c:a",
            "pcm_s16le",
            str(audio_path),
        ]

        try:
            subprocess.run(
                command,
                capture_output=True,
                text=True,
                check=True,
                timeout=300,
            )
            return audio_path.exists() and audio_path.stat().st_size > 44
        except (subprocess.SubprocessError, FileNotFoundError) as exc:
            raise MediaProcessingException("Unable to extract audio") from exc

    @staticmethod
    def _analyse_visual_frames(frames_dir: Path) -> dict:
        image_paths = sorted(frames_dir.glob("*.jpg"))

        if not image_paths:
            raise MediaProcessingException("No frames available for analysis")

        cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        face_detector = cv2.CascadeClassifier(cascade_path)

        brightness_values = []
        sharpness_values = []
        face_detected_count = 0
        analysed_count = 0

        for image_path in image_paths:
            image = cv2.imread(str(image_path))

            if image is None:
                continue

            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

            brightness_values.append(float(np.mean(gray)))
            sharpness_values.append(float(cv2.Laplacian(gray, cv2.CV_64F).var()))

            faces = face_detector.detectMultiScale(
                gray,
                scaleFactor=1.1,
                minNeighbors=5,
                minSize=(30, 30),
            )

            if len(faces) > 0:
                face_detected_count += 1

            analysed_count += 1

        if analysed_count == 0:
            raise MediaProcessingException("Unable to analyse extracted frames")

        face_ratio = face_detected_count / analysed_count
        brightness = float(np.mean(brightness_values))
        sharpness = float(np.mean(sharpness_values))

        observations = []

        if brightness < 60:
            observations.append("Sampled frames have low average brightness.")
        elif brightness > 200:
            observations.append("Sampled frames have high average brightness.")
        else:
            observations.append("Sampled frames have moderate average brightness.")

        if face_ratio >= 0.7:
            observations.append("A face was detected in most sampled frames.")
        elif face_ratio > 0:
            observations.append("A face was detected in some sampled frames.")
        else:
            observations.append("No face was detected in the sampled frames.")

        if sharpness < 50:
            observations.append("Sampled frames have relatively low image sharpness.")

        return {
            "sampled_frames": analysed_count,
            "face_detection_ratio": round(face_ratio, 3),
            "average_brightness": round(brightness, 2),
            "average_sharpness": round(sharpness, 2),
            "observations": observations,
            "limitations": [
                "Face detection is not identity recognition.",
                "A missed face detection does not prove the teacher was absent.",
                "Visual measurements describe sampled frames, not every moment.",
            ],
        }

    def process(self, video_path: Path, analysis_dir: Path) -> dict:
        probe = self._probe_video(video_path)
        streams = probe.get("streams", [])

        video_streams = [
            stream for stream in streams if stream.get("codec_type") == "video"
        ]
        has_audio = any(stream.get("codec_type") == "audio" for stream in streams)

        if not video_streams:
            raise MediaProcessingException("The uploaded file contains no video stream")

        stream = video_streams[0]

        try:
            duration = float(probe["format"]["duration"])
            width = int(stream["width"])
            height = int(stream["height"])
        except (KeyError, TypeError, ValueError) as exc:
            raise MediaProcessingException("Video metadata is incomplete") from exc

        if duration <= 0 or width <= 0 or height <= 0:
            raise MediaProcessingException("Video metadata contains invalid values")

        frame_rate = self._parse_frame_rate(stream.get("avg_frame_rate", "0/1"))

        frames_dir = analysis_dir / "frames"
        frames_dir.mkdir(parents=True, exist_ok=True)

        capture = cv2.VideoCapture(str(video_path))

        if not capture.isOpened():
            raise MediaProcessingException("Unable to open video")

        frame_count = 0
        interval = settings.frame_interval_seconds
        timestamps = list(range(0, max(1, int(duration)), interval))[
            : settings.max_extracted_frames
        ]

        try:
            for timestamp in timestamps:
                capture.set(cv2.CAP_PROP_POS_MSEC, timestamp * 1000)
                success, frame = capture.read()

                if not success:
                    continue

                output_path = frames_dir / f"frame_{frame_count + 1:03d}.jpg"

                if cv2.imwrite(str(output_path), frame):
                    frame_count += 1
        finally:
            capture.release()

        if frame_count == 0:
            raise MediaProcessingException("No video frames extracted")

        visual_evidence = self._analyse_visual_frames(frames_dir)

        audio_extracted = False

        if has_audio:
            audio_extracted = self._extract_audio(
                video_path,
                analysis_dir / "audio.wav",
            )

        return {
            "duration_seconds": round(duration, 2),
            "width": width,
            "height": height,
            "frame_rate": round(frame_rate, 2),
            "has_audio": has_audio,
            "extracted_frame_count": frame_count,
            "audio_extracted": audio_extracted,
            "visual_evidence": visual_evidence,
        }
