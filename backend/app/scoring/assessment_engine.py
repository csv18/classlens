
import re
from typing import Any, ClassVar

from backend.app.schemas.assessment import (
    AssessmentCriterion,
    TranscriptAssessment,
)


class AssessmentEngine:
    """Generate a conservative, evidence-based transcript assessment."""

    CRITERIA: ClassVar[dict[str, dict[str, Any]]] = {
        "interaction": {
            "name": "Teacher-student interaction",
            "weight": 25.0,
        },
        "explanation": {
            "name": "Explanation and clarification",
            "weight": 20.0,
        },
        "participation": {
            "name": "Student participation",
            "weight": 15.0,
        },
        "reinforcement": {
            "name": "Positive reinforcement",
            "weight": 15.0,
        },
        "structure": {
            "name": "Lesson structure",
            "weight": 15.0,
        },
        "homework": {
            "name": "Homework and follow-up",
            "weight": 10.0,
        },
    }

    SMALL_TALK: ClassVar[tuple[str, ...]] = (
        "how are you",
        "how are you doing",
        "good morning",
        "good afternoon",
        "good evening",
        "hello",
        "hi everyone",
        "who else is joining",
        "can you hear me",
        "am i audible",
        "am i visible",
        "is everyone there",
        "are you there",
        "shall we start",
    )

    FILLER_RESPONSES: ClassVar[tuple[str, ...]] = (
        "yes",
        "no",
        "okay",
        "ok",
        "yeah",
        "yep",
        "hmm",
        "mm",
        "right",
        "good evening",
        "good morning",
        "thank you",
        "thank you sir",
        "thank you ma'am",
    )

    EXPLANATION_PHRASES: ClassVar[tuple[str, ...]] = (
        "for example",
        "that means",
        "this means",
        "because",
        "let me explain",
        "in other words",
        "the reason is",
        "suppose that",
        "imagine that",
        "you can see that",
        "the reason why",
        "step by step",
        "first we",
        "then we",
        "therefore",
    )

    POSITIVE_PHRASES: ClassVar[tuple[str, ...]] = (
        "very good",
        "well done",
        "excellent",
        "great job",
        "good job",
        "that's right",
        "perfect",
        "correct",
        "congratulations",
        "congrats",
    )

    TRANSITION_PHRASES: ClassVar[tuple[str, ...]] = (
        "today we are going to learn",
        "today we will learn",
        "today we are learning",
        "let's begin",
        "let's start",
        "in today's class",
        "first, let's",
        "next, we will",
        "moving on to",
        "our topic today",
        "today's topic",
        "we are going to discuss",
    )

    CLOSING_PHRASES: ClassVar[tuple[str, ...]] = (
        "thank you everyone",
        "thank you all",
        "see you next class",
        "see you in the next class",
        "we will continue next class",
        "that's all for today",
        "that is all for today",
        "let's stop here",
        "before we finish",
        "to summarize",
        "let's recap",
    )

    HOMEWORK_PHRASES: ClassVar[tuple[str, ...]] = (
        "homework",
        "assignment",
        "practice before the next class",
        "complete this for next class",
        "for next class",
        "do this at home",
    )

    HOMEWORK_ACTIONS: ClassVar[tuple[str, ...]] = (
        "complete",
        "solve",
        "write",
        "read",
        "practice",
        "prepare",
        "submit",
        "finish",
        "try",
        "attempt",
        "review",
        "study",
    )

    FOLLOW_UP_PHRASES: ClassVar[tuple[str, ...]] = (
        "why",
        "how did you",
        "can you explain",
        "tell me more",
        "what makes you think",
        "are you sure",
        "what happens if",
        "can you show",
        "let's check",
        "let us check",
        "exactly",
        "not quite",
        "let's try again",
        "let us try again",
    )

    @staticmethod
    def _normalize(value: str) -> str:
        return " ".join(value.casefold().split())

    @staticmethod
    def _timestamp(seconds: float) -> str:
        total = max(0, int(seconds))
        hours, remainder = divmod(total, 3600)
        minutes, seconds = divmod(remainder, 60)
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"

    @classmethod
    def _evidence_line(cls, cue: dict[str, Any]) -> str:
        timestamp = cls._timestamp(float(cue.get("start_seconds", 0)))
        speaker = cue.get("speaker", "Unknown")
        text = str(cue.get("text", "")).strip()
        return f"[{timestamp}] {speaker}: {text[:220]}"

    @staticmethod
    def _is_shared_audio(cue: dict[str, Any]) -> bool:
        speaker = str(cue.get("speaker", "")).strip().casefold()
        return speaker.startswith("audio shared by ")

    @staticmethod
    def _is_unknown(cue: dict[str, Any]) -> bool:
        return str(cue.get("speaker", "")).strip().casefold() in {
            "",
            "unknown",
        }

    @classmethod
    def _matches_teacher(
        cls,
        cue: dict[str, Any],
        teacher_key: str,
    ) -> bool:
        speaker_key = cue.get("speaker_key")

        if speaker_key is None:
            speaker_key = cls._normalize(str(cue.get("speaker", "")))

        return cls._normalize(str(speaker_key)) == teacher_key

    @staticmethod
    def _contains_any(text: str, phrases: tuple[str, ...]) -> bool:
        normalized = text.casefold()

        for phrase in phrases:
            pattern = r"(?<!\w)" + re.escape(phrase) + r"(?!\w)"
            if re.search(pattern, normalized):
                return True

        return False

    @classmethod
    def _is_small_talk(cls, text: str) -> bool:
        return cls._contains_any(text, cls.SMALL_TALK)

    @classmethod
    def _is_meaningful_response(cls, cue: dict[str, Any]) -> bool:
        text = cls._normalize(str(cue.get("text", "")))
        words = text.split()

        if not text or cls._is_small_talk(text):
            return False

        if text.rstrip(" .!?") in cls.FILLER_RESPONSES:
            return False

        return len(words) >= 2

    @classmethod
    def _is_learning_question(cls, cue: dict[str, Any]) -> bool:
        text = str(cue.get("text", "")).strip()

        if "?" not in text:
            return False

        if cls._is_small_talk(text):
            return False

        return len(text.split()) >= 3

    @staticmethod
    def _criterion(
        name: str,
        weight: float,
        score: float | None,
        evidence: list[str],
        limitation: str,
    ) -> AssessmentCriterion:
        return AssessmentCriterion(
            name=name,
            status="assessed" if score is not None else "not_assessed",
            score=score,
            weight=weight,
            evidence=evidence or [
                "No reliable matching evidence was identified."
            ],
            limitations=[limitation],
        )

    @staticmethod
    def _score_from_levels(
        low: int,
        medium: int,
        high: int,
        count: int,
    ) -> float:
        if count < low:
            return 25.0
        if count < medium:
            return 50.0
        if count < high:
            return 75.0
        return 100.0

    @staticmethod
    def _sorted_cues(cues: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return sorted(
            cues,
            key=lambda cue: float(cue.get("start_seconds", 0)),
        )

    def _find_interaction_sequences(
        self,
        teacher_questions: list[dict[str, Any]],
        cues: list[dict[str, Any]],
        teacher_key: str,
    ) -> list[dict[str, Any]]:
        """Find question, meaningful student response and teacher follow-up."""
        ordered_cues = self._sorted_cues(
            [
                cue for cue in cues
                if not self._is_shared_audio(cue)
                and not self._is_unknown(cue)
                and str(cue.get("text", "")).strip()
            ]
        )

        sequences = []

        for question in teacher_questions:
            question_end = float(question.get("end_seconds", 0))

            response = next(
                (
                    cue for cue in ordered_cues
                    if float(cue.get("start_seconds", 0)) >= question_end
                    and not self._matches_teacher(cue, teacher_key)
                    and self._is_meaningful_response(cue)
                    and (
                        float(cue.get("start_seconds", 0)) - question_end
                    ) <= 20
                ),
                None,
            )

            if response is None:
                continue

            response_end = float(response.get("end_seconds", 0))

            follow_up = next(
                (
                    cue for cue in ordered_cues
                    if float(cue.get("start_seconds", 0)) >= response_end
                    and self._matches_teacher(cue, teacher_key)
                    and (
                        float(cue.get("start_seconds", 0)) - response_end
                    ) <= 30
                    and self._contains_any(
                        str(cue.get("text", "")),
                        self.FOLLOW_UP_PHRASES,
                    )
                ),
                None,
            )

            sequences.append(
                {
                    "question": question,
                    "response": response,
                    "follow_up": follow_up,
                }
            )

        return sequences

    def assess_transcript(
        self,
        transcript_evidence: dict[str, Any],
        teacher_speaker: str,
    ) -> TranscriptAssessment:
        if not teacher_speaker.strip():
            raise ValueError("Teacher speaker must be selected.")

        teacher_key = self._normalize(teacher_speaker)
        cues = transcript_evidence.get("cues", [])

        if not cues:
            raise ValueError(
                "The transcript does not contain the cue sequence required "
                "for contextual assessment. Reprocess the VTT file."
            )

        duration_seconds = float(
            transcript_evidence.get("duration_seconds", 0)
        )
        duration_minutes = duration_seconds / 60

        if duration_minutes <= 0:
            raise ValueError("Transcript duration is invalid.")

        teacher_cues = [
            cue for cue in cues
            if self._matches_teacher(cue, teacher_key)
            and not self._is_shared_audio(cue)
        ]

        if not teacher_cues:
            raise ValueError(
                "No transcript cues were found for the selected teacher speaker."
            )

        student_cues = [
            cue for cue in cues
            if not self._matches_teacher(cue, teacher_key)
            and not self._is_shared_audio(cue)
            and not self._is_unknown(cue)
            and str(cue.get("text", "")).strip()
        ]

        teacher_questions = [
            cue for cue in teacher_cues
            if self._is_learning_question(cue)
        ]

        interaction_sequences = self._find_interaction_sequences(
            teacher_questions,
            cues,
            teacher_key,
        )

        interaction_evidence = []

        for sequence in interaction_sequences[:5]:
            interaction_evidence.append(
                "Teacher question: "
                + self._evidence_line(sequence["question"])
            )
            interaction_evidence.append(
                "Possible meaningful student response: "
                + self._evidence_line(sequence["response"])
            )

            if sequence["follow_up"] is not None:
                interaction_evidence.append(
                    "Possible teacher follow-up: "
                    + self._evidence_line(sequence["follow_up"])
                )

        follow_up_count = sum(
            sequence["follow_up"] is not None
            for sequence in interaction_sequences
        )

        interaction_score = None

        if teacher_questions:
            if not interaction_sequences:
                interaction_score = 25.0
            elif follow_up_count == 0:
                interaction_score = self._score_from_levels(
                    1, 3, 6, len(interaction_sequences)
                )
                interaction_score = min(interaction_score, 50.0)
            else:
                interaction_score = self._score_from_levels(
                    1, 3, 6, follow_up_count
                )

        explanation_cues = [
            cue for cue in teacher_cues
            if self._contains_any(
                str(cue.get("text", "")),
                self.EXPLANATION_PHRASES,
            )
            and len(str(cue.get("text", "")).split()) >= 8
        ]

        explanation_evidence = [
            self._evidence_line(cue)
            for cue in explanation_cues[:5]
        ]

        explanation_score = None

        if explanation_cues:
            explanation_score = self._score_from_levels(
                1, 3, 6, len(explanation_cues)
            )

        meaningful_student_cues = [
            cue for cue in student_cues
            if self._is_meaningful_response(cue)
        ]

        participating_students = {
            self._normalize(str(cue.get("speaker", "")))
            for cue in meaningful_student_cues
        }

        participation_evidence = [
            self._evidence_line(cue)
            for cue in meaningful_student_cues[:5]
        ]

        participation_score = None

        if meaningful_student_cues:
            participation_score = self._score_from_levels(
                1, 4, 10, len(meaningful_student_cues)
            )

        positive_cues = [
            cue for cue in teacher_cues
            if self._contains_any(
                str(cue.get("text", "")),
                self.POSITIVE_PHRASES,
            )
        ]

        reinforcement_evidence = [
            self._evidence_line(cue)
            for cue in positive_cues[:5]
        ]

        reinforcement_score = None

        if positive_cues:
            # Phrase detection alone is weak evidence of useful feedback.
            reinforcement_score = min(
                self._score_from_levels(1, 3, 6, len(positive_cues)),
                50.0,
            )

        transition_cues = [
            cue for cue in teacher_cues
            if self._contains_any(
                str(cue.get("text", "")),
                self.TRANSITION_PHRASES,
            )
        ]

        closing_cues = [
            cue for cue in teacher_cues
            if self._contains_any(
                str(cue.get("text", "")),
                self.CLOSING_PHRASES,
            )
        ]

        structure_evidence = [
            self._evidence_line(cue)
            for cue in (transition_cues + closing_cues)[:6]
        ]

        structure_score = None

        if transition_cues or closing_cues:
            structure_score = min(
                50.0 * bool(transition_cues)
                + 50.0 * bool(closing_cues),
                100.0,
            )

        homework_cues = [
            cue for cue in teacher_cues
            if self._contains_any(
                str(cue.get("text", "")),
                self.HOMEWORK_PHRASES,
            )
        ]

        actionable_homework = [
            cue for cue in homework_cues
            if self._contains_any(
                str(cue.get("text", "")),
                self.HOMEWORK_ACTIONS,
            )
            and len(str(cue.get("text", "")).split()) >= 6
        ]

        homework_evidence = [
            self._evidence_line(cue)
            for cue in actionable_homework[:5]
        ]

        homework_score = None

        if homework_cues:
            homework_score = (
                75.0 if actionable_homework else 25.0
            )

        scores: dict[str, float | None] = {
            "interaction": interaction_score,
            "explanation": explanation_score,
            "participation": participation_score,
            "reinforcement": reinforcement_score,
            "structure": structure_score,
            "homework": homework_score,
        }

        evidence_by_key = {
            "interaction": interaction_evidence,
            "explanation": explanation_evidence,
            "participation": participation_evidence,
            "reinforcement": reinforcement_evidence,
            "structure": structure_evidence,
            "homework": homework_evidence,
        }

        limitations_by_key = {
            "interaction": (
                "Nearby student speech is only a possible response. "
                "The system cannot verify answer correctness or teaching intent."
            ),
            "explanation": (
                "Phrase and sentence patterns cannot establish factual accuracy, "
                "clarity, depth or student understanding."
            ),
            "participation": (
                "Transcript contributions do not prove attention, equal "
                "participation or learning."
            ),
            "reinforcement": (
                "Praise phrases are weak evidence. Their context and usefulness "
                "cannot be established by phrase matching alone."
            ),
            "structure": (
                "Opening and closing phrases do not prove a coherent lesson plan "
                "or successful learning objectives."
            ),
            "homework": (
                "An actionable phrase candidate does not prove that students "
                "understood or completed the task."
            ),
        }

        criteria = []
        weighted_total = 0.0
        assessed_weight = 0.0
        strengths = []
        improvement_areas = []

        for key, definition in self.CRITERIA.items():
            score = scores[key]

            criteria.append(
                self._criterion(
                    name=definition["name"],
                    weight=definition["weight"],
                    score=score,
                    evidence=evidence_by_key[key],
                    limitation=limitations_by_key[key],
                )
            )

            if score is None:
                continue

            assessed_weight += definition["weight"]
            weighted_total += score * definition["weight"]

            if score >= 75:
                strengths.append(
                    f"{definition['name']}: positive transcript indicators "
                    "were detected. Human review is recommended."
                )
            elif score <= 25:
                improvement_areas.append(
                    f"{definition['name']}: limited positive indicators "
                    "were detected. Review the recording for context."
                )

        transcript_score = None

        if assessed_weight >= 60:
            transcript_score = round(
                weighted_total / assessed_weight,
                2,
            )

        # This confidence describes evidence quantity, not grading accuracy.
        if assessed_weight >= 80 and len(cues) >= 100:
            confidence = "Medium"
        else:
            confidence = "Low"

        limitations = list(
            transcript_evidence.get("limitations", [])
        )

        limitations.extend(
            [
                (
                    "This is a provisional rule-based assessment, not a trained "
                    "machine-learning judgement."
                ),
                (
                    "Numerical scores measure detected transcript patterns, "
                    "not teaching effectiveness itself."
                ),
                (
                    "Confidence describes the quantity of available evidence, "
                    "not the probability that the assessment is correct."
                ),
                "The selected teacher speaker must be verified by a reviewer.",
                "Possible student responses are not verified answers.",
                (
                    "Shared audio is excluded from teacher and student interaction "
                    "counts. Its instructional content is not evaluated."
                ),
                (
                    "Transcription errors, speaker diarization errors and "
                    "language differences can affect the results."
                ),
                (
                    "Transcript evidence cannot establish camera visibility, "
                    "lighting, background, student attention or understanding."
                ),
                (
                    "Missing transcript evidence does not prove that a teaching "
                    "behaviour did not occur."
                ),
                (
                    "The small reference dataset is insufficient to establish "
                    "reliable grading accuracy."
                ),
            ]
        )

        if participating_students:
            strengths.append(
                f"Meaningful transcript contributions were detected from "
                f"{len(participating_students)} non-teacher speaker(s)."
            )

        return TranscriptAssessment(
            teacher_speaker=teacher_speaker,
            duration_minutes=round(duration_minutes, 2),
            transcript_score=transcript_score,
            evidence_coverage=round(assessed_weight, 2),
            confidence=confidence,
            criteria=criteria,
            strengths=strengths,
            improvement_areas=improvement_areas,
            limitations=list(dict.fromkeys(limitations)),
        )
