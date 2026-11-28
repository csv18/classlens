import json
from pathlib import Path

from backend.app.processors.vtt_processor import VTTProcessor

DATASET_DIR = Path("dataset")

REFERENCE_LABELS = {
    "excellent": "Excellent",
    "good": "Good",
    "average": "Average",
    "weak": "Poor",
}

processor = VTTProcessor()


def main() -> None:
    records = []

    for category_dir in sorted(DATASET_DIR.iterdir()):
        if not category_dir.is_dir():
            continue

        category = category_dir.name.strip().casefold()

        if category not in REFERENCE_LABELS:
            continue

        for transcript_path in sorted(category_dir.glob("*.vtt")):
            evidence = processor.process(transcript_path)
            cues = evidence["cues"]

            speakers = sorted(
                evidence["speakers"].items(),
                key=lambda item: item[1]["speaking_time_seconds"],
                reverse=True,
            )

            speaker_details = []

            for speaker_key, stats in speakers:
                samples = [
                    {
                        "time": round(cue["start_seconds"], 1),
                        "text": cue["text"],
                    }
                    for cue in cues
                    if cue["speaker_key"] == speaker_key
                    and len(cue["text"].split()) >= 5
                ][:5]

                speaker_details.append({
                    "speaker": stats["display_name"],
                    "speaker_key": speaker_key,
                    "cue_count": stats["cue_count"],
                    "word_count": stats["word_count"],
                    "speaking_time_seconds": round(
                        stats["speaking_time_seconds"], 2
                    ),
                    "sample_utterances": samples,
                })

            records.append({
                "recording": transcript_path.name,
                "category": category,
                "reference_label": REFERENCE_LABELS[category],
                "duration_minutes": round(
                    evidence["duration_seconds"] / 60, 2
                ),
                "speakers": speaker_details,
            })

    print(json.dumps(records, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()