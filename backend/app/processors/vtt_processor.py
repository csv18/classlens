import re
from pathlib import Path
from typing import Any

TIMESTAMP_PATTERN = re.compile(
    r"(?P<start>\d{2,}:\d{2}:\d{2}\.\d{3})"
    r"\s*-->\s*"
    r"(?P<end>\d{2,}:\d{2}:\d{2}\.\d{3})"
)

SPEAKER_PATTERN = re.compile(r"^(?P<speaker>[^:]{1,80}):\s*(?P<text>.*)$")
HTML_TAG_PATTERN = re.compile(r"<[^>]+>")
SPACE_PATTERN = re.compile(r"\s+")

POSITIVE_PHRASES = (
    "very good",
    "well done",
    "excellent",
    "great job",
    "good job",
    "correct",
    "that's right",
    "congratulations",
    "congrats",
    "perfect",
)

GREETING_PHRASES = (
    "hello",
    "hi",
    "good morning",
    "good afternoon",
    "good evening",
    "welcome",
)

LESSON_TRANSITION_PHRASES = (
    "let's start",
    "start the class",
    "today we are going to learn",
    "today we will learn",
    "let's begin",
)

HOMEWORK_PHRASES = (
    "homework",
    "assignment",
    "practice before the next class",
    "complete this for next class",
)


def normalize_speaker(speaker: str) -> str:
    """Normalize speaker labels without changing their displayed names."""
    return SPACE_PATTERN.sub(" ", speaker).strip().casefold()


def contains_phrase(text: str, phrase: str) -> bool:
    """Match complete words and phrases rather than arbitrary substrings."""
    pattern = r"(?<!\w)" + re.escape(phrase) + r"(?!\w)"
    return re.search(pattern, text, flags=re.IGNORECASE) is not None


class VTTProcessor:
    """Parse WebVTT transcripts and extract timestamped classroom evidence."""

    def process(self, file_path: str | Path) -> dict[str, Any]:
        path = Path(file_path)

        if not path.exists() or not path.is_file():
            raise FileNotFoundError(f"Transcript not found: {path}")

        if path.suffix.lower() != ".vtt":
            raise ValueError("Only .vtt transcript files are supported.")

        content = path.read_text(encoding="utf-8-sig")
        cues = self._parse_cues(content)

        if not cues:
            raise ValueError("The VTT file contains no readable transcript cues.")

        return self._build_evidence(cues)

    def _parse_cues(self, content: str) -> list[dict[str, Any]]:
        lines = content.replace("\r\n", "\n").replace("\r", "\n").split("\n")
        cues: list[dict[str, Any]] = []
        index = 0

        while index < len(lines):
            timestamp_match = TIMESTAMP_PATTERN.search(lines[index].strip())

            if not timestamp_match:
                index += 1
                continue

            start = self._timestamp_to_seconds(timestamp_match.group("start"))
            end = self._timestamp_to_seconds(timestamp_match.group("end"))

            index += 1
            text_lines: list[str] = []

            while index < len(lines) and lines[index].strip():
                text_lines.append(lines[index].strip())
                index += 1

            raw_text = " ".join(text_lines)
            raw_text = HTML_TAG_PATTERN.sub("", raw_text)
            raw_text = SPACE_PATTERN.sub(" ", raw_text).strip()

            if not raw_text or end < start:
                continue

            speaker_match = SPEAKER_PATTERN.match(raw_text)

            if speaker_match:
                speaker = speaker_match.group("speaker").strip()
                spoken_text = speaker_match.group("text").strip()
            else:
                speaker = "Unknown"
                spoken_text = raw_text

            if spoken_text:
                cues.append(
                    {
                        "start_seconds": start,
                        "end_seconds": end,
                        "speaker": speaker,
                        "speaker_key": normalize_speaker(speaker),
                        "text": spoken_text,
                    }
                )

        return cues

    @staticmethod
    def _timestamp_to_seconds(timestamp: str) -> float:
        hours, minutes, seconds = timestamp.split(":")
        return int(hours) * 3600 + int(minutes) * 60 + float(seconds)

    def _build_evidence(
        self,
        cues: list[dict[str, Any]],
    ) -> dict[str, Any]:
        speaker_stats: dict[str, dict[str, Any]] = {}

        for cue in cues:
            speaker_key = cue["speaker_key"]

            if speaker_key not in speaker_stats:
                speaker_stats[speaker_key] = {
                    "display_name": cue["speaker"],
                    "cue_count": 0,
                    "word_count": 0,
                    "speaking_time_seconds": 0.0,
                }

            stats = speaker_stats[speaker_key]
            stats["cue_count"] += 1
            stats["word_count"] += len(cue["text"].split())
            stats["speaking_time_seconds"] += max(
                0.0,
                cue["end_seconds"] - cue["start_seconds"],
            )

        questions = [cue for cue in cues if "?" in cue["text"]]
        positive = self._find_phrase_evidence(cues, POSITIVE_PHRASES)
        greetings = self._find_phrase_evidence(cues, GREETING_PHRASES)
        transitions = self._find_phrase_evidence(
            cues,
            LESSON_TRANSITION_PHRASES,
        )
        homework = self._find_phrase_evidence(cues, HOMEWORK_PHRASES)

        return {
            "transcript_available": True,
            "cue_count": len(cues),
            "duration_seconds": max(cue["end_seconds"] for cue in cues),
            "speaker_count": len(speaker_stats),
            "speakers": speaker_stats,
            "cues": cues,
            "interaction_evidence": {
                "question_count": len(questions),
                "questions": questions,
                "positive_reinforcement_count": len(positive),
                "positive_reinforcement": positive,
                "greeting_count": len(greetings),
                "greetings": greetings,
                "lesson_transition_count": len(transitions),
                "lesson_transitions": transitions,
                "homework_reference_count": len(homework),
                "homework_references": homework,
            },
            "limitations": [
                "Speaker labels are taken from transcript data and may be inaccurate.",
                "A question mark does not prove a question was directed to a student.",
                "Keyword matches are evidence candidates, not proof of teaching quality.",
                "Speech recognition may contain transcription errors.",
                "The transcript cannot establish visual behaviour or camera visibility.",
            ],
        }

    @staticmethod
    def _find_phrase_evidence(
        cues: list[dict[str, Any]],
        phrases: tuple[str, ...],
    ) -> list[dict[str, Any]]:
        matches = []

        for cue in cues:
            matched_phrases = [
                phrase for phrase in phrases if contains_phrase(cue["text"], phrase)
            ]

            if matched_phrases:
                matches.append(
                    {
                        **cue,
                        "matched_phrases": matched_phrases,
                    }
                )

        return matches
