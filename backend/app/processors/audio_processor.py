from pathlib import Path

import librosa
import numpy as np

from backend.app.core.exceptions import AudioProcessingException


class AudioProcessor:
    """Extracts measurable audio quality signals."""

    def process(self, audio_path: Path) -> dict:
        try:
            audio, sample_rate = librosa.load(
                str(audio_path),
                sr=16000,
                mono=True,
            )

            if audio.size == 0:
                raise AudioProcessingException("Audio file is empty")

            duration = len(audio) / sample_rate

            frame_length = 2048
            hop_length = 512

            rms = librosa.feature.rms(
                y=audio,
                frame_length=frame_length,
                hop_length=hop_length,
            )[0]

            rms_db = librosa.amplitude_to_db(
                rms + 1e-10,
                ref=1.0,
            )

            silence_threshold_db = -45
            silence_ratio = float(np.mean(rms_db < silence_threshold_db))

            clipping_ratio = float(np.mean(np.abs(audio) >= 0.99))

            mean_rms = float(np.sqrt(np.mean(audio**2)))
            mean_db = float(
                librosa.amplitude_to_db(
                    np.array([mean_rms + 1e-10]),
                    ref=1.0,
                )[0]
            )

            observations = []

            if silence_ratio > 0.5:
                observations.append(
                    "A high proportion of the recording contains low-energy audio."
                )
            elif silence_ratio > 0.2:
                observations.append(
                    "Some portions of the recording contain low-energy audio."
                )
            else:
                observations.append(
                    "Most sampled audio contains measurable signal energy."
                )

            if clipping_ratio > 0.01:
                observations.append("Potential audio clipping was detected.")

            if mean_db < -35:
                observations.append("Average audio signal level is low.")

            return {
                "duration_seconds": round(duration, 2),
                "sample_rate": sample_rate,
                "average_signal_level_db": round(mean_db, 2),
                "silence_ratio": round(silence_ratio, 3),
                "clipping_ratio": round(clipping_ratio, 5),
                "observations": observations,
                "limitations": [
                    "Low-energy audio is not necessarily silence.",
                    "This analysis does not identify who is speaking.",
                    "Audio energy alone cannot measure teaching quality.",
                ],
            }

        except AudioProcessingException:
            raise
        except Exception as exc:
            raise AudioProcessingException("Unable to analyse extracted audio") from exc
