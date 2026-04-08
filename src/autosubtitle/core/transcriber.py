"""
Speech transcription + language detection using Faster-Whisper.
Supports chunked processing for long audio files with VAD filtering.
"""
from __future__ import annotations

import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from faster_whisper import WhisperModel
from PyQt6.QtCore import QThread, pyqtSignal

from autosubtitle.config import (
    DEFAULT_WHISPER_MODEL,
    SUPPORTED_LANGUAGES,
    VAD_FILTER,
    MODELS_DIR,
)
from autosubtitle.utils.gpu_detect import detect_device


def is_model_downloaded(model_size: str) -> bool:
    """Return True if the model is already cached in MODELS_DIR."""
    snapshots = MODELS_DIR / f"models--Systran--faster-whisper-{model_size}" / "snapshots"
    return snapshots.exists() and any(snapshots.iterdir())


class ModelDownloader(QThread):
    """
    Background thread that downloads a Faster-Whisper model from HuggingFace Hub.

    Signals:
        status_changed(message)   — human-readable status line
        finished_ok()             — download completed successfully
        finished_error(message)   — download failed
    """

    status_changed = pyqtSignal(str)
    finished_ok = pyqtSignal()
    finished_error = pyqtSignal(str)

    def __init__(self, model_size: str):
        super().__init__()
        self._model_size = model_size

    def run(self):
        try:
            # Ensure system keychain is used (covers Zscaler / corporate CAs).
            # HF_HUB_DISABLE_SSL_VERIFY is a belt-and-suspenders fallback.
            try:
                import truststore
                truststore.inject_into_ssl()
            except Exception:
                os.environ["HF_HUB_DISABLE_SSL_VERIFY"] = "1"

            from huggingface_hub import snapshot_download

            self.status_changed.emit(
                f"Downloading faster-whisper-{self._model_size} "
                f"from HuggingFace Hub… (may take several minutes)"
            )
            snapshot_download(
                repo_id=f"Systran/faster-whisper-{self._model_size}",
                cache_dir=str(MODELS_DIR),
            )
            self.finished_ok.emit()
        except Exception as exc:
            self.finished_error.emit(str(exc))


@dataclass
class Segment:
    index: int
    start: float   # seconds
    end: float     # seconds
    text: str
    language: str
    confidence: float


def load_model(model_size: str = DEFAULT_WHISPER_MODEL) -> WhisperModel:
    """
    Load (and if necessary download) a Faster-Whisper model.

    Retries once with SSL verification disabled when the first attempt fails
    due to corporate proxies or self-signed certificates.
    """
    device, compute_type = detect_device()

    def _try_load(ssl_verify: bool) -> WhisperModel:
        if not ssl_verify:
            try:
                import truststore
                truststore.inject_into_ssl()
            except Exception:
                pass
            os.environ["HF_HUB_DISABLE_SSL_VERIFY"] = "1"
        else:
            os.environ.pop("HF_HUB_DISABLE_SSL_VERIFY", None)
        return WhisperModel(
            model_size,
            device=device,
            compute_type=compute_type,
            download_root=str(MODELS_DIR),
        )

    # First attempt — normal SSL
    try:
        return _try_load(ssl_verify=True)
    except Exception as first_exc:
        msg = str(first_exc).lower()
        is_hub_error = any(k in msg for k in ("hub", "snapshot", "internet", "ssl", "certificate"))
        if not is_hub_error:
            raise  # unrelated error — don't retry

    # Second attempt — SSL verification disabled (corporate proxy / self-signed cert)
    try:
        return _try_load(ssl_verify=False)
    except Exception as second_exc:
        msg = str(second_exc)
        raise RuntimeError(
            f"Could not download Whisper model '{model_size}'.\n\n"
            f"Please check your internet connection, then retry.\n"
            f"Alternatively, pre-download the model manually:\n\n"
            f"  conda activate video-subtitle\n"
            f"  huggingface-cli download Systran/faster-whisper-{model_size} "
            f"--cache-dir {MODELS_DIR}\n\n"
            f"Error: {second_exc}"
        ) from second_exc


def transcribe(
    audio_path: str | Path,
    model: WhisperModel,
    on_progress: Callable[[int, int, str], None] | None = None,
) -> tuple[list[Segment], str]:
    """
    Transcribe audio and return (segments, detected_language).

    Args:
        audio_path: Path to 16kHz mono WAV.
        model: Loaded WhisperModel instance.
        on_progress: Optional callback(segments_done, total_estimate, status_text).

    Returns:
        (list[Segment], language_code)  e.g. ("ja", "es", "en")
    """
    segments_raw, info = model.transcribe(
        str(audio_path),
        language=None,               # auto-detect
        vad_filter=VAD_FILTER,
        vad_parameters=dict(
            min_silence_duration_ms=500,
        ),
        word_timestamps=False,
        beam_size=5,
    )

    detected_lang = info.language
    segments: list[Segment] = []

    for i, seg in enumerate(segments_raw):
        segments.append(Segment(
            index=i,
            start=seg.start,
            end=seg.end,
            text=seg.text.strip(),
            language=detected_lang,
            confidence=seg.avg_logprob,  # log-probability; closer to 0 = higher confidence
        ))
        if on_progress:
            on_progress(i + 1, -1, f"Transcribed segment {i + 1}")

    return segments, detected_lang


def language_display_name(code: str) -> str:
    return SUPPORTED_LANGUAGES.get(code, code)
