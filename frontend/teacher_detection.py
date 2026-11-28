
import re
from collections import defaultdict
from typing import Any

TIMESTAMP_PATTERN = re.compile(
    r"^\s*(\d{2,}:\d{2}:\d{2}\.\d{3}|\d{2}:\d{2}\.\d{3})"
    r"\s*-->\s*"
    r"(\d{2,}:\d{2}:\d{2}\.\d{3}|\d{2}:\d{2}\.\d{3})"
)

SPEAKER_PATTERN = re.compile(
    r"^([^:]{1,100}):\s*(.+)$"
)

TEACHING_PATTERNS = [
    "let's learn",
    "let us learn",
    "today we will",
    "today we are going",
    "let's start",
    "let us start",
    "look at the",
    "listen carefully",
    "remember that",
    "you need to",
    "you have to",
    "try to solve",
    "can you explain",
    "why do you think",
    "what happens if",
    "let me explain",
    "the answer is",
    "for example",
    "well done",
    "very good",
    "excellent",
    "good job",
    "that's correct",
    "that is correct",
    "homework",
    "practice this",
    "any questions",
    "do you understand",
    "can you tell me",
    "who can answer",
]


def timestamp_to_seconds(value: str) -> float:
    parts = value.split(":")

    if len(parts) == 3:
        hours, minutes, seconds = parts
    else:
        hours = "0"
        minutes, seconds = parts

    return (
        int(hours) * 3600
        + int(minutes) * 60
        + float(seconds)
    )


def analyse_speakers(vtt_content: str) -> dict[str, Any]:
    """Estimate the most likely teacher from transcript behaviour."""

    stats: dict[str, dict[str, Any]] = defaultdict(
        lambda: {
            "speaker": "",
            "cue_count": 0,
            "word_count": 0,
            "speaking_time": 0.0,
            "question_count": 0,
            "teaching_phrase_count": 0,
            "instruction_count": 0,
            "feedback_count": 0,
        }
    )

    lines = vtt_content.replace("\ufeff", "").splitlines()
    index = 0

    while index < len(lines):
        timestamp = TIMESTAMP_PATTERN.match(lines[index])

        if not timestamp:
            index += 1
            continue

        start = timestamp_to_seconds(timestamp.group(1))
        end = timestamp_to_seconds(timestamp.group(2))

        index += 1
        cue_lines = []

        while index < len(lines) and lines[index].strip():
            cue_lines.append(lines[index].strip())
            index += 1

        if not cue_lines:
            continue

        speaker = None
        text = None

        for cue_line in cue_lines:
            voice_match = re.match(
                r"<v(?:\.[^ >]+)?\s+([^>]+)>(.*?)</v>",
                cue_line,
                flags=re.IGNORECASE,
            )

            if voice_match:
                speaker = voice_match.group(1).strip()
                text = voice_match.group(2).strip()
                break

            match = SPEAKER_PATTERN.match(cue_line)

            if match:
                speaker = match.group(1).strip()
                text = match.group(2).strip()
                break

        if not speaker or not text:
            continue

        # Ignore malformed labels and empty content.
        if len(speaker) > 100:
            continue

        key = speaker.casefold()
        item = stats[key]
        item["speaker"] = speaker
        item["cue_count"] += 1
        item["word_count"] += len(text.split())
        item["speaking_time"] += max(0.0, end - start)

        lowered = text.casefold()

        if "?" in text:
            item["question_count"] += 1

        matched = [
            phrase
            for phrase in TEACHING_PATTERNS
            if phrase in lowered
        ]

        if matched:
            item["teaching_phrase_count"] += len(matched)

        if any(
            phrase in lowered
            for phrase in (
                "you need to",
                "you have to",
                "let me explain",
                "listen carefully",
                "try to solve",
                "remember that",
                "for example",
                "today we will",
                "today we are going",
            )
        ):
            item["instruction_count"] += 1

        if any(
            phrase in lowered
            for phrase in (
                "well done",
                "very good",
                "excellent",
                "good job",
                "that's correct",
                "that is correct",
            )
        ):
            item["feedback_count"] += 1

    candidates = [
        item
        for item in stats.values()
        if item["cue_count"] >= 3
    ]

    if not candidates:
        return {
            "teacher": None,
            "confidence": "Low",
            "confidence_score": 0,
            "candidates": [],
            "reason": "Insufficient speaker-labelled transcript cues.",
        }

    total_words = max(
        1,
        sum(item["word_count"] for item in candidates),
    )
    total_time = max(
        1.0,
        sum(item["speaking_time"] for item in candidates),
    )
    total_cues = max(
        1,
        sum(item["cue_count"] for item in candidates),
    )

    for item in candidates:
        word_share = item["word_count"] / total_words
        time_share = item["speaking_time"] / total_time
        cue_share = item["cue_count"] / total_cues

        # Role evidence supplements speaking statistics.
        teaching_rate = (
            item["teaching_phrase_count"]
            / max(1, item["cue_count"])
        )

        instruction_rate = (
            item["instruction_count"]
            / max(1, item["cue_count"])
        )

        feedback_rate = (
            item["feedback_count"]
            / max(1, item["cue_count"])
        )

        item["score"] = round(
            (
                word_share * 30
                + time_share * 25
                + cue_share * 10
                + min(teaching_rate, 0.30) * 70
                + min(instruction_rate, 0.20) * 60
                + min(feedback_rate, 0.15) * 50
            ),
            2,
        )

    candidates.sort(
        key=lambda item: item["score"],
        reverse=True,
    )

    top = candidates[0]
    second_score = (
        candidates[1]["score"]
        if len(candidates) > 1
        else 0
    )

    score_gap = top["score"] - second_score
    time_share = top["speaking_time"] / total_time

    # This is a heuristic confidence indicator, not a probability.
    if (
        top["teaching_phrase_count"] >= 5
        and score_gap >= 15
        and time_share >= 0.30
    ):
        confidence = "High"
    elif (
        top["teaching_phrase_count"] >= 2
        and score_gap >= 7
        and time_share >= 0.20
    ):
        confidence = "Medium"
    else:
        confidence = "Low"

    return {
        "teacher": top["speaker"],
        "confidence": confidence,
        "confidence_score": top["score"],
        "candidates": candidates,
        "reason": (
            "Candidate ranked using speaking time, transcript volume, "
            "questions, instructional language and feedback indicators."
        ),
    }
