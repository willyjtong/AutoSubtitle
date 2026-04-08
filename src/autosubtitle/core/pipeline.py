"""
Main processing pipeline — runs in a QThread to keep the GUI responsive.
Emits Qt signals for progress updates, stage changes, and completion.
"""
from __future__ import annotations

import tempfile
import uuid
from pathlib import Path

from PyQt6.QtCore import QThread, pyqtSignal

from autosubtitle.config import (
    DEFAULT_WHISPER_MODEL,
    DEFAULT_PROVIDER,
    CHECKPOINT_DIR,
)
from autosubtitle.core import checkpoint as ckpt
from autosubtitle.core.extractor import (
    extract_audio,
    embed_subtitle_soft,
    burn_subtitle_hard,
    get_video_duration,
)
from autosubtitle.core.transcriber import load_model, transcribe
from autosubtitle.core.translator import translate_segments
from autosubtitle.core.subtitle import segments_to_srt


class PipelineWorker(QThread):
    """
    Background worker that runs the full pipeline.

    Signals:
        stage_changed(stage_name)           — current processing stage
        progress_updated(current, total)    — progress within current stage
        log_message(text)                   — log line for the GUI console
        language_detected(lang_code)        — detected source language
        finished_ok(output_path)            — success, path to output file
        finished_error(error_message)       — failure
    """

    stage_changed = pyqtSignal(str)
    progress_updated = pyqtSignal(int, int)
    log_message = pyqtSignal(str)
    language_detected = pyqtSignal(str)
    finished_ok = pyqtSignal(str)
    finished_error = pyqtSignal(str)

    def __init__(
        self,
        video_path: str,
        output_path: str,
        whisper_model: str = DEFAULT_WHISPER_MODEL,
        hard_sub: bool = False,
        subtitle_offset: float = 0.0,
        translation_provider: str = DEFAULT_PROVIDER,
        job_id: str | None = None,
    ):
        super().__init__()
        self.video_path = Path(video_path)
        self.output_path = Path(output_path)
        self.whisper_model = whisper_model
        self.hard_sub = hard_sub
        self.subtitle_offset = subtitle_offset
        self.translation_provider = translation_provider
        self.job_id = job_id or str(uuid.uuid4())
        self._cancelled = False

    def cancel(self) -> None:
        self._cancelled = True

    # ------------------------------------------------------------------
    def run(self) -> None:
        try:
            self._run_pipeline()
        except Exception as exc:
            ckpt.update_job(self.job_id, status="failed", error_message=str(exc))
            self.finished_error.emit(str(exc))

    def _run_pipeline(self) -> None:
        job = ckpt.get_job(self.job_id)
        if not job:
            ckpt.create_job(self.job_id, str(self.video_path), self.whisper_model)

        tmp_dir = Path(tempfile.mkdtemp(prefix="vsub_"))
        wav_path = tmp_dir / "audio.wav"
        srt_path = tmp_dir / "subtitles.srt"

        # ── Stage 1: Extract audio ────────────────────────────────────
        self._check_cancel()
        self.stage_changed.emit("Extracting audio")
        ckpt.update_job(self.job_id, status="extracting")
        self.log("Extracting audio track with FFmpeg...")
        extract_audio(self.video_path, wav_path)
        self.log(f"Audio extracted → {wav_path}")

        # ── Stage 2: Transcribe ───────────────────────────────────────
        self._check_cancel()
        segments = ckpt.load_transcription(self.job_id)

        if segments is None:
            self.stage_changed.emit("Transcribing")
            ckpt.update_job(self.job_id, status="transcribing")
            self.log(
                f"Loading Whisper model '{self.whisper_model}' "
                f"(first run downloads ~1–3 GB — this may take a few minutes)…"
            )
            model = load_model(self.whisper_model)

            raw_segments, lang = transcribe(
                wav_path,
                model,
                on_progress=self._on_transcribe_progress,
            )
            self.language_detected.emit(lang)
            self.log(f"Detected language: {lang}  ({len(raw_segments)} segments)")

            seg_dicts = [
                {
                    "index": s.index,
                    "start": s.start,
                    "end": s.end,
                    "text": s.text,
                    "language": s.language,
                    "confidence": s.confidence,
                }
                for s in raw_segments
            ]
            ckpt.save_transcription(self.job_id, seg_dicts)
            segments = seg_dicts
        else:
            lang = segments[0]["language"] if segments else "unknown"
            self.log(f"Resuming: loaded {len(segments)} transcribed segments from checkpoint.")
            self.language_detected.emit(lang)

        # ── Stage 3: Translate ────────────────────────────────────────
        self._check_cancel()
        translations = ckpt.load_translation(self.job_id)

        if translations is None:
            self.stage_changed.emit("Translating")
            ckpt.update_job(self.job_id, status="translating")
            self.log(f"Sending segments to {self.translation_provider} for translation...")

            from autosubtitle.core.transcriber import Segment as Seg
            seg_objs = [
                Seg(
                    index=s["index"], start=s["start"], end=s["end"],
                    text=s["text"], language=s["language"], confidence=s["confidence"]
                )
                for s in segments
            ]
            translations_list = translate_segments(
                seg_objs,
                source_language=lang,
                provider=self.translation_provider,
                on_progress=self._on_translate_progress,
            )
            ckpt.save_translation(self.job_id, translations_list)
            translations = translations_list
            self.log(f"Translation complete ({len(translations)} segments)")
        else:
            self.log(f"Resuming: loaded {len(translations)} translations from checkpoint.")

        # ── Stage 4: Generate SRT ─────────────────────────────────────
        self._check_cancel()
        self.stage_changed.emit("Generating subtitles")
        self.log("Writing SRT file...")

        from autosubtitle.core.transcriber import Segment as Seg
        seg_objs = [
            Seg(
                index=s["index"], start=s["start"], end=s["end"],
                text=s["text"], language=s["language"], confidence=s["confidence"]
            )
            for s in segments
        ]
        segments_to_srt(seg_objs, translations, srt_path, offset_seconds=self.subtitle_offset)
        self.log(f"SRT written → {srt_path}")

        # ── Stage 5: Embed subtitles ──────────────────────────────────
        self._check_cancel()
        self.stage_changed.emit("Embedding subtitles")
        ckpt.update_job(self.job_id, status="encoding")
        self.log("Embedding subtitles into video...")

        if self.hard_sub:
            burn_subtitle_hard(self.video_path, srt_path, self.output_path)
        else:
            embed_subtitle_soft(self.video_path, srt_path, self.output_path)

        self.log(f"Done! Output → {self.output_path}")
        ckpt.update_job(self.job_id, status="done")
        self.stage_changed.emit("Done")
        self.finished_ok.emit(str(self.output_path))

    # ------------------------------------------------------------------
    def _check_cancel(self) -> None:
        if self._cancelled:
            raise InterruptedError("Job cancelled by user.")

    def log(self, msg: str) -> None:
        self.log_message.emit(msg)

    def _on_transcribe_progress(self, done: int, total: int, text: str) -> None:
        self.progress_updated.emit(done, total if total > 0 else done + 1)
        self.log(text)

    def _on_translate_progress(self, done: int, total: int) -> None:
        self.progress_updated.emit(done, total)
        self.log(f"Translated {done}/{total} segments")
