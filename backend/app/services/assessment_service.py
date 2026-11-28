
from typing import Any

from backend.app.schemas.assessment import (
    FullAssessment,
    TranscriptAssessment,
)


class AssessmentService:
    """Combine teaching indicators and media evidence into one report."""

    @staticmethod
    def _get_grade(
        score: float | None,
        evidence_coverage: float,
    ) -> str:
        """Return a provisional grade whenever a numeric score was produced.

        Evidence coverage remains a confidence/quality indicator; it must not
        silently erase a score that the assessment engine actually calculated.
        """
        if score is None:
            return "Insufficient evidence"

        if score < 40:
            return "Poor"

        if score < 60:
            return "Average"

        if score < 80:
            return "Good"

        return "Excellent"

    @staticmethod
    def _get_media_quality(
        visual_evidence: dict[str, Any] | None,
        audio_evidence: dict[str, Any] | None,
    ) -> str:
        if not visual_evidence:
            return "Insufficient media evidence"

        # These measurements are indicators, not proof of recording quality.
        if audio_evidence is None:
            return "Review recommended"

        return "Review recommended"

    def build_assessment(
        self,
        recording_id: str,
        transcript_assessment: TranscriptAssessment | None,
        visual_evidence: dict[str, Any] | None,
        audio_evidence: dict[str, Any] | None,
    ) -> FullAssessment:
        """Build a complete report without mixing media quality into pedagogy."""

        teaching_score = None
        teaching_grade = "Insufficient evidence"
        confidence = "Low"

        observations = [
            "Media quality and teaching quality are assessed separately.",
            (
                "The current teaching assessment uses provisional transcript "
                "indicators and requires human review."
            ),
        ]

        limitations = [
            (
                "Teaching grades are provisional and have not been validated "
                "against a sufficiently large labelled dataset."
            ),
            (
                "Transcript indicators cannot independently establish "
                "teaching effectiveness or student learning."
            ),
            (
                "Visual and audio measurements must not be interpreted as "
                "proof of teaching quality."
            ),
        ]

        if transcript_assessment is not None:
            teaching_score = transcript_assessment.transcript_score

            teaching_grade = self._get_grade(
                score=teaching_score,
                evidence_coverage=transcript_assessment.evidence_coverage,
            )

            confidence = transcript_assessment.confidence

            observations.append(
                f"Transcript evidence coverage: "
                f"{transcript_assessment.evidence_coverage:.1f}%."
            )

            if teaching_grade == "Insufficient evidence":
                observations.append(
                    "A final teaching grade was withheld because the "
                    "available evidence is insufficient."
                )
            else:
                observations.append(
                    f"Provisional teaching grade: {teaching_grade}. "
                    "This is not a validated quality prediction."
                )

            limitations.extend(transcript_assessment.limitations)

        else:
            observations.append(
                "No teacher transcript assessment was generated. "
                "Upload a transcript and select the teacher speaker "
                "to assess transcript-based teaching indicators."
            )

        media_quality = self._get_media_quality(
            visual_evidence,
            audio_evidence,
        )

        if visual_evidence:
            observations.append(
                "Video analysis produced visual recording indicators."
            )

        if audio_evidence:
            observations.append(
                "Audio analysis produced sound-level and silence indicators."
            )

        return FullAssessment(
            recording_id=recording_id,
            teaching_score=teaching_score,
            teaching_grade=teaching_grade,
            confidence=confidence,
            media_quality=media_quality,
            transcript_assessment=transcript_assessment,
            visual_evidence=visual_evidence,
            audio_evidence=audio_evidence,
            overall_observations=observations,
            limitations=list(dict.fromkeys(limitations)),
        )
