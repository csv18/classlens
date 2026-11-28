import os
from typing import Any

import httpx
import streamlit as st

try:
    from teacher_detection import analyse_speakers
except ImportError:
    analyse_speakers = None


def setting(name: str, default: str = "") -> str:
    value = os.environ.get(name, "").strip()
    if value:
        return value
    try:
        value = str(st.secrets.get(name, default)).strip()
    except Exception:
        value = default
    return value


def required_env(name: str) -> str:
    value = setting(name)
    if not value:
        raise RuntimeError(f"Required environment setting is missing: {name}")
    return value


def positive_int_env(name: str) -> int:
    value = int(required_env(name))
    if value <= 0:
        raise RuntimeError(f"{name} must be greater than zero.")
    return value


def positive_float_env(name: str) -> float:
    value = float(required_env(name))
    if value <= 0:
        raise RuntimeError(f"{name} must be greater than zero.")
    return value


try:
    APP_NAME = required_env("APP_NAME")
    API_URL = required_env("CLASSLENS_API_URL").rstrip("/")
    UPLOAD_ENDPOINT = "/api/v1/recordings"  # Backend API route contract.
    MAX_UPLOAD_MB = positive_int_env("MAX_UPLOAD_SIZE_MB")
    # Optional settings inherit safe values from the existing upload configuration.
    MAX_TRANSCRIPT_MB = int(setting("MAX_TRANSCRIPT_SIZE_MB", str(MAX_UPLOAD_MB)))
    UPLOAD_TIMEOUT_SECONDS = float(setting("UPLOAD_TIMEOUT_SECONDS", "1800"))
    CONNECT_TIMEOUT_SECONDS = float(setting("CONNECT_TIMEOUT_SECONDS", "30"))
    VIDEO_EXTENSIONS = [
        item.strip().lower().lstrip(".")
        for item in setting("VIDEO_FILE_EXTENSIONS", "mp4,mov,avi,mkv,webm").split(",")
        if item.strip()
    ]
    TRANSCRIPT_EXTENSION = setting("TRANSCRIPT_FILE_EXTENSION", "vtt").lower().lstrip(".")
    PAGE_ICON = setting("CLASSLENS_PAGE_ICON", "🎓")
except (RuntimeError, ValueError) as exc:
    st.error(f"Application configuration error: {exc}")
    st.stop()


st.set_page_config(
    page_title=APP_NAME,
    page_icon=PAGE_ICON,
    layout="wide",
    initial_sidebar_state="collapsed",
    menu_items={},
)

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&display=swap');
    html, body, [class*="css"] { font-family: 'DM Sans', sans-serif; }
    .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {
        background: #f5f7fc; color: #172541;
    }
    [data-testid="stMainBlockContainer"] {
        max-width: 1050px; padding-top: 2rem; padding-bottom: 3rem;
    }
    [data-testid="stHeader"] { background: #f5f7fc; }
    [data-testid="stToolbar"] { visibility: hidden; height: 0; }
    .brand {
        color: #5368d5; font-size: 12px; font-weight: 800;
        letter-spacing: 2px; text-transform: uppercase;
    }
    .hero {
        background: linear-gradient(115deg, #142442, #344e91 65%, #6579df);
        border-radius: 20px; padding: 30px 34px; margin: 12px 0 24px;
    }
    .hero h1 { color: #fff !important; font-size: 34px; font-weight: 800; margin: 0 0 8px; }
    .hero p { color: #e4eaff !important; font-size: 15px; margin: 0; }
    [data-testid="stVerticalBlockBorderWrapper"] {
        background: #fff; border: 1px solid #e3e8f1; border-radius: 15px;
    }
    h1, h2, h3 { color: #182642 !important; }
    p, label { color: #52617a; }
    [data-testid="stFileUploader"], [data-testid="stFileUploaderDropzone"] {
        background: #fff; border-radius: 12px;
    }
    .stButton > button {
        background: #5368d5; color: white; border: 0;
        border-radius: 10px; min-height: 44px; font-weight: 700;
    }
    .stButton > button p { color: white; }
    .grade {
        background: linear-gradient(125deg, #17294d, #5368d5);
        border-radius: 15px; padding: 22px; text-align: center; color: #fff;
        min-height: 125px; display: flex; flex-direction: column;
        justify-content: center;
    }
    .grade small {
        color: #dbe3ff; letter-spacing: 1.5px; font-weight: 700;
        text-transform: uppercase;
    }
    .grade strong { display: block; color: white; font-size: 27px; margin-top: 8px; }
    .footer { color: #8995aa; text-align: center; font-size: 11px; margin-top: 30px; }
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    f'<div class="brand">{APP_NAME}</div>',
    unsafe_allow_html=True,
)
st.markdown(
    '<div class="hero"><h1>Classroom quality assessment</h1>'
    '<p>Upload a class recording to assess teaching quality.</p></div>',
    unsafe_allow_html=True,
)

if "assessment_result" not in st.session_state:
    st.session_state.assessment_result = None


def choose_teacher(vtt_content: str) -> str | None:
    """Choose the top non-prerecorded speaker candidate from the transcript."""
    if analyse_speakers is None:
        return None

    try:
        result: Any = analyse_speakers(vtt_content)
    except (ValueError, TypeError, KeyError, OSError):
        return None

    if not isinstance(result, dict):
        return None

    ranking = result.get("candidates") or result.get("ranking") or []
    candidates: list[str] = []

    if isinstance(ranking, list):
        for item in ranking:
            if isinstance(item, str):
                name = item.strip()
            elif isinstance(item, dict):
                name = str(
                    item.get("speaker")
                    or item.get("name")
                    or item.get("speaker_name")
                    or item.get("teacher")
                    or ""
                ).strip()
            else:
                continue

            if (
                name
                and not name.casefold().startswith("audio shared by ")
                and all(
                    existing.casefold() != name.casefold()
                    for existing in candidates
                )
            ):
                candidates.append(name)

    suggested = (
        result.get("teacher")
        or result.get("candidate")
        or result.get("suggested_teacher")
        or result.get("teacher_speaker")
    )
    if suggested:
        suggested = str(suggested).strip()
        if (
            suggested
            and not suggested.casefold().startswith("audio shared by ")
            and all(existing.casefold() != suggested.casefold() for existing in candidates)
        ):
            candidates.insert(0, suggested)

    return candidates[0] if candidates else None


with st.container(border=True):
    st.markdown("### Upload class recording")
    video_file = st.file_uploader(
        "Class recording · Required",
        type=VIDEO_EXTENSIONS,
        help=f"Maximum file size: {MAX_UPLOAD_MB} MB.",
        key="class_video",
    )
    transcript_file = st.file_uploader(
        "WebVTT transcript · Optional",
        type=[TRANSCRIPT_EXTENSION],
        help=(
            "Optional. If omitted, ClassLens searches the private dataset "
            "for a matching transcript using the recording ID in the filename."
        ),
        key="class_transcript",
    )

    video_valid = bool(video_file and video_file.size <= MAX_UPLOAD_MB * 1024 * 1024)
    transcript_valid = bool(
        not transcript_file
        or transcript_file.size <= MAX_TRANSCRIPT_MB * 1024 * 1024
    )

    if video_file and not video_valid:
        st.error(f"The recording exceeds the configured {MAX_UPLOAD_MB} MB limit.")
    if transcript_file and not transcript_valid:
        st.error(f"The transcript exceeds the configured {MAX_TRANSCRIPT_MB} MB limit.")

    if st.button(
        "Assess class",
        type="primary",
        use_container_width=True,
        disabled=not video_valid or not transcript_valid,
    ):
        progress = st.progress(0, text="Preparing recording...")
        try:
            files = {
                "file": (
                    video_file.name,
                    video_file.getvalue(),
                    video_file.type or "application/octet-stream",
                )
            }
            form_data = {}

            if transcript_file:
                vtt_bytes = transcript_file.getvalue()
                vtt_text = vtt_bytes.decode("utf-8-sig", errors="replace")
                detected_teacher = choose_teacher(vtt_text)

                files["transcript_file"] = (
                    transcript_file.name,
                    vtt_bytes,
                    "text/vtt",
                )
                if detected_teacher:
                    form_data["teacher_speaker"] = detected_teacher

            progress.progress(20, text="Uploading recording...")
            timeout = httpx.Timeout(
                connect=CONNECT_TIMEOUT_SECONDS,
                read=UPLOAD_TIMEOUT_SECONDS,
                write=UPLOAD_TIMEOUT_SECONDS,
                pool=CONNECT_TIMEOUT_SECONDS,
            )
            with httpx.Client(timeout=timeout) as client:
                response = client.post(
                    f"{API_URL}/{UPLOAD_ENDPOINT.lstrip('/')}",
                    files=files,
                    data=form_data,
                )

            response.raise_for_status()
            progress.progress(100, text="Assessment complete")
            st.session_state.assessment_result = response.json()
            st.rerun()

        except httpx.HTTPStatusError as exc:
            progress.empty()
            try:
                details = exc.response.json()
            except ValueError:
                details = exc.response.text
            st.error(f"Assessment failed (HTTP {exc.response.status_code}): {details}")
        except httpx.TimeoutException:
            progress.empty()
            st.error("Assessment timed out. Check the backend terminal and try again.")
        except httpx.RequestError as exc:
            progress.empty()
            st.error(f"Cannot connect to the assessment service: {exc}")

result = st.session_state.assessment_result
if result:
    assessment = result.get("full_assessment") or {}
    grade = assessment.get("teaching_grade")

    if grade not in {"Poor", "Average", "Good", "Excellent"}:
        grade = None

    st.markdown("## Assessment result")
    if grade:
        st.markdown(
            f'<div class="grade"><small>Class quality</small>'
            f'<strong>{grade}</strong></div>',
            unsafe_allow_html=True,
        )
    else:
        st.error(
            "The recording could not be classified because the assessment "
            "did not produce a usable teaching score."
        )


st.markdown(
    f'<div class="footer">{APP_NAME} · Class recording assessment</div>',
    unsafe_allow_html=True,
)
