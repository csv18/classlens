
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

TeachingGrade = Literal[
    "Poor",
    "Average",
    "Good",
    "Excellent",
    "Insufficient evidence",
]

EvidenceStatus = Literal[
    "assessed",
    "not_assessed",
]

ConfidenceLevel = Literal[
    "Low",
    "Medium",
    "High",
]


class AssessmentCriterion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    status: EvidenceStatus
    score: float | None = None
    weight: float
    evidence: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)


class TranscriptAssessment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    teacher_speaker: str
    duration_minutes: float
    transcript_score: float | None = None
    evidence_coverage: float
    confidence: ConfidenceLevel = "Low"
    criteria: list[AssessmentCriterion]
    strengths: list[str] = Field(default_factory=list)
    improvement_areas: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)

    assessment_type: Literal["provisional_transcript_assessment"] = (
        "provisional_transcript_assessment"
    )


class FullAssessment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    recording_id: str
    teaching_score: float | None = None
    teaching_grade: TeachingGrade = "Insufficient evidence"
    confidence: ConfidenceLevel = "Low"
    media_quality: Literal[
        "Suitable",
        "Review recommended",
        "Insufficient media evidence",
    ] = "Insufficient media evidence"

    transcript_assessment: TranscriptAssessment | None = None
    visual_evidence: dict[str, Any] | None = None
    audio_evidence: dict[str, Any] | None = None

    overall_observations: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
