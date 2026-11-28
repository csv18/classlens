
from pathlib import Path

# Manually verified using transcript speaker samples.
# These identities are independent of the reference quality labels.

TEACHER_REGISTRY: dict[str, str] = {
    "B435 Intermediate-transcript-1.1.vtt": "Sumit Ranjan",
    "B516 Beginner-transcript-1.1.vtt": "Reshma P M",
    "B472 intermediate -transcript-1.1.vtt": "Mayuri",
    "B491 Beginner -transcript-1.1.vtt": "Ayswarya Joseph",
    "B435 intermediate Part  -transcript-1.1.vtt": "Aleena Ann Biby",
    "B552 Beginner -transcript-1.1.vtt": "Bleson Bastian Chiramal",
    "B482 Intermediate -transcript-1.1.vtt": "TSP Abhishek",
    "B558 Beginner -transcript-1.1.vtt": "Pranav Kumar",
}


def get_verified_teacher(transcript_path: Path) -> str | None:
    return TEACHER_REGISTRY.get(transcript_path.name)
