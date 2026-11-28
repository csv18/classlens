# ClassLens AI

ClassLens AI is a prototype that analyses a classroom recording and returns a teaching-quality grade with supporting observations.

## Features

- Upload a classroom video (`.mp4`, `.mov`, `.mkv`, or `.avi`).
- Optionally upload a WebVTT (`.vtt`) transcript.
- Process video/audio signals and transcript evidence.
- Return a teaching-quality grade: **Poor**, **Average**, **Good**, or **Excellent**, when the available evidence supports a grade.
- Display the result in a Streamlit interface.
- Expose the backend through a FastAPI REST API.

## Project structure

```text
classlens-ai/
├── backend/                 # FastAPI application, processing and assessment logic
├── frontend/                # Streamlit user interface
├── scripts/                 # Dataset inspection/evaluation utilities
├── tests/                   # Automated tests
├── reports/                 # Evaluation reports (if included in your copy)
├── .env.example             # Example environment configuration
├── .gitignore
└── README.md
```

## Requirements

- Linux (the commands below are for Ubuntu)
- Python 3.12 recommended
- FFmpeg and FFprobe
- Python packages: `fastapi`, `uvicorn`, `pydantic`, `pydantic-settings`, `python-multipart`, `streamlit`, `httpx`, `numpy`, `librosa`, `opencv-python-headless`, and `pytest`

Install the system tools:

```bash
sudo apt update
sudo apt install -y ffmpeg
```

Confirm they are available:

```bash
ffmpeg -version
ffprobe -version
```

## Setup

Run these commands from the project root (`classlens-ai/`):

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install fastapi uvicorn pydantic pydantic-settings python-multipart streamlit httpx numpy librosa opencv-python-headless pytest
```

Create your local environment file:

```bash
cp .env.example .env
```

Edit `.env` and set the upload limits and API URL for your machine. Example:

```dotenv
APP_NAME="ClassLens AI"
APP_VERSION="1.0.0"
DEBUG=true
MAX_UPLOAD_SIZE_MB=500
MAX_TRANSCRIPT_SIZE_MB=10
CLASSLENS_API_URL="http://localhost:8001"
```

Do not commit or share `.env`. It is intended for local configuration. Keep private recordings and datasets out of the submission unless the organiser explicitly requests them and you have permission to share them.

## Run the application

Open **Terminal 1** for the backend:

```bash
cd ~/projects/classlens-ai
source .venv/bin/activate
set -a
source .env
set +a
uvicorn backend.app.main:app --host 0.0.0.0 --port 8001
```

Open **Terminal 2** for the Streamlit frontend:

```bash
cd ~/projects/classlens-ai
source .venv/bin/activate
set -a
source .env
set +a
streamlit run frontend/app.py --server.port 8501 --server.maxUploadSize "$MAX_UPLOAD_SIZE_MB"
```

Open the application at:

- Frontend: <http://localhost:8501>
- Backend API documentation: <http://localhost:8001/docs>
- Backend health endpoint: <http://localhost:8001/api/v1/health>

Keep both terminal processes running while using the application.

## Using ClassLens AI

1. Start the backend and frontend.
2. Open <http://localhost:8501>.
3. Select a classroom recording.
4. Add its matching WebVTT transcript when available.
5. Select **Assess class** and review the returned grade and observations.

The transcript upload is shown as optional in the interface. However, the current prototype does **not** include an automatic speech-recognition (ASR) service to transcribe arbitrary video recordings. A matching transcript is therefore important for transcript-based teaching assessment. Video-only uploads may not contain enough information to produce a teaching grade.

## Run tests

From the project root, with the virtual environment activated:

```bash
pytest -q
```

## Important limitations

- This is a challenge prototype, not a validated or production-ready educational assessment system.
- The current teaching assessment is primarily rule-based and heuristic; it is not a trained model that has demonstrated reliable generalisation to unseen classrooms.
- Teacher-speaker identification may use transcript metadata or heuristics and can be incorrect. Review the result rather than assuming speaker identity is guaranteed.
- Automatic transcription of arbitrary recordings is not implemented.
- Grades should be treated as prototype outputs, not definitive judgments of a teacher's performance.
- Do not upload identifiable recordings of children unless you have the required consent and authority. Store recordings securely and delete them when no longer needed.

## Privacy and submission notes

Do not include `.env`, virtual environments, private classroom recordings, private datasets, or generated storage folders in a public repository or submission ZIP. Include `.env.example` so reviewers can see which configuration values are expected. Follow the challenge organiser's instructions for handling recordings and AI interaction history.
