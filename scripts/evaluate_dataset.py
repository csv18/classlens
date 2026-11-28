
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.processors.vtt_processor import VTTProcessor
from backend.app.scoring.assessment_engine import AssessmentEngine
from backend.app.scoring.teacher_registry import get_verified_teacher

DATASET_DIR = PROJECT_ROOT / "dataset"
REPORT_DIR = PROJECT_ROOT / "reports"

REFERENCE_LABELS = {
    "excellent": "Excellent",
    "good": "Good",
    "average": "Average",
    "weak": "Poor",
}


def main() -> None:
    processor = VTTProcessor()
    engine = AssessmentEngine()

    results = []
    errors = []

    for transcript_path in sorted(DATASET_DIR.rglob("*.vtt")):
        category = transcript_path.parent.name.strip().casefold()
        reference_label = REFERENCE_LABELS.get(category)

        if reference_label is None:
            continue

        teacher = get_verified_teacher(transcript_path)

        if teacher is None:
            errors.append({
                "recording": transcript_path.name,
                "error": "No verified teacher identity in evaluation registry",
            })
            continue

        try:
            transcript = processor.process(transcript_path)
            assessment = engine.assess_transcript(transcript, teacher)

            result = {
                "recording": transcript_path.name,
                "reference_label": reference_label,
                "transcript_score": assessment.transcript_score,
                "evidence_coverage": assessment.evidence_coverage,
                "assessment": assessment.model_dump(),
            }

            results.append(result)

            print(
                f"[OK] {transcript_path.name} | "
                f"Reference: {reference_label} | "
                f"Score: {assessment.transcript_score} | "
                f"Coverage: {assessment.evidence_coverage} | "
                f"Confidence: {assessment.confidence}"
            )

        except (OSError, ValueError, KeyError) as exc:
            errors.append({
                "recording": transcript_path.name,
                "error": str(exc),
            })
            print(f"[ERROR] {transcript_path.name}: {exc}")

    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    report = {
        "evaluated_recordings": len(results),
        "errors": errors,
        "results": results,
    }

    json_path = REPORT_DIR / "dataset_evaluation.json"
    json_path.write_text(
        json.dumps(report, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print("\nEvaluation complete.")
    print(f"Evaluated recordings: {len(results)}")
    print(f"Errors: {len(errors)}")
    print(f"JSON report: {json_path}")


if __name__ == "__main__":
    main()
