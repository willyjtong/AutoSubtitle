"""
Main application window.
"""
from __future__ import annotations

import platform
from pathlib import Path

from PyQt6.QtCore import Qt, QSettings
from PyQt6.QtGui import QAction
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QFileDialog, QComboBox,
    QCheckBox, QDoubleSpinBox, QTabWidget, QMessageBox,
    QFrame,
)

from autosubtitle.config import SUPPORTED_WHISPER_MODELS, DEFAULT_WHISPER_MODEL
from autosubtitle.core.pipeline import PipelineWorker
from autosubtitle.core.checkpoint import load_translation, load_transcription
from autosubtitle.core.transcriber import is_model_downloaded, ModelDownloader
from autosubtitle.gui.dialogs.settings_dialog import SettingsDialog
from autosubtitle.gui.widgets.progress_panel import ProgressPanel
from autosubtitle.gui.widgets.subtitle_editor import SubtitleEditor
from autosubtitle.utils.gpu_detect import get_device_label
from autosubtitle.utils.secure_storage import load_api_key, load_deepseek_key, load_openrouter_key


def _needs_api_key(settings: QSettings) -> bool:
    """Return True if the current provider requires a key that is not set."""
    provider = settings.value("translation_provider", "claude")
    if provider == "offline":
        return False
    if provider == "deepseek":
        return not load_deepseek_key()
    if provider == "openrouter":
        return not load_openrouter_key()
    return not load_api_key()  # claude


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("AutoSubtitle — Auto Chinese Subtitles")
        self.setMinimumSize(900, 680)
        self._worker: PipelineWorker | None = None
        self._job_id: str | None = None
        self._settings = QSettings("AutoSubtitle", "App")

        self._setup_menu()
        self._setup_ui()
        self._refresh_banner()

        self.setAcceptDrops(True)

    # ── Menu ──────────────────────────────────────────────────────────
    def _setup_menu(self):
        menu = self.menuBar()
        file_menu = menu.addMenu("File")

        open_act = QAction("Open Video…", self)
        open_act.setShortcut("Ctrl+O")
        open_act.triggered.connect(self._browse_video)
        file_menu.addAction(open_act)

        settings_act = QAction("Settings…", self)
        settings_act.setMenuRole(QAction.MenuRole.NoRole)
        settings_act.triggered.connect(self._open_settings)
        file_menu.addAction(settings_act)

    # ── Central UI ────────────────────────────────────────────────────
    def _setup_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setSpacing(8)

        # ── Warning banner (hidden until needed) ──────────────────────
        self._banner = QFrame()
        self._banner.setStyleSheet(
            "QFrame { background: #7a4500; border-radius: 6px; padding: 2px; }"
        )
        banner_layout = QHBoxLayout(self._banner)
        banner_layout.setContentsMargins(12, 8, 12, 8)

        self._banner_label = QLabel()
        self._banner_label.setStyleSheet("color: #ffd580; font-size: 12px;")
        self._banner_label.setWordWrap(True)
        banner_layout.addWidget(self._banner_label, stretch=1)

        banner_settings_btn = QPushButton("Open Settings")
        banner_settings_btn.setStyleSheet(
            "background: #e07800; color: white; font-weight: bold; "
            "padding: 4px 14px; border-radius: 4px;"
        )
        banner_settings_btn.clicked.connect(self._open_settings)
        banner_layout.addWidget(banner_settings_btn)

        self._banner.setVisible(False)
        root.addWidget(self._banner)

        # ── Top bar: file picker + Settings button ────────────────────
        top = QHBoxLayout()

        self._file_label = QLabel("No video selected — drag a file here or click Browse")
        self._file_label.setStyleSheet("color: #aaa;")
        top.addWidget(self._file_label, stretch=1)

        browse_btn = QPushButton("Browse…")
        browse_btn.clicked.connect(self._browse_video)
        top.addWidget(browse_btn)

        self._settings_btn = QPushButton("⚙  Settings")
        self._settings_btn.setToolTip("Configure API keys, translation provider, and Whisper model")
        self._settings_btn.setStyleSheet(
            "QPushButton {"
            "  background: #2a2a2a; color: #e0e0e0;"
            "  border: 1px solid #555; border-radius: 5px;"
            "  font-size: 13px; padding: 5px 16px;"
            "}"
            "QPushButton:hover { background: #3a3a3a; border-color: #888; }"
            "QPushButton:pressed { background: #1a1a1a; }"
        )
        self._settings_btn.clicked.connect(self._open_settings)
        top.addWidget(self._settings_btn)

        root.addLayout(top)

        # ── Options row ───────────────────────────────────────────────
        opts = QHBoxLayout()

        opts.addWidget(QLabel("Whisper model:"))
        self._model_combo = QComboBox()
        self._model_combo.addItems(SUPPORTED_WHISPER_MODELS)
        self._model_combo.setCurrentText(DEFAULT_WHISPER_MODEL)
        opts.addWidget(self._model_combo)

        self._hard_sub_check = QCheckBox("Hard subtitles (burn-in)")
        opts.addWidget(self._hard_sub_check)

        opts.addWidget(QLabel("Time offset (s):"))
        self._offset_spin = QDoubleSpinBox()
        self._offset_spin.setRange(-60.0, 60.0)
        self._offset_spin.setSingleStep(0.5)
        self._offset_spin.setValue(0.0)
        opts.addWidget(self._offset_spin)

        opts.addStretch()

        device_lbl = QLabel(f"  {get_device_label()}")
        device_lbl.setStyleSheet("color: #4caf50; font-size: 11px;")
        opts.addWidget(device_lbl)

        root.addLayout(opts)

        # ── Tabs: Progress / Subtitle Editor ─────────────────────────
        self._tabs = QTabWidget()
        self._progress_panel = ProgressPanel()
        self._tabs.addTab(self._progress_panel, "Progress")

        self._subtitle_editor = SubtitleEditor()
        self._tabs.addTab(self._subtitle_editor, "Subtitle Editor")

        root.addWidget(self._tabs)

        # ── Bottom buttons ────────────────────────────────────────────
        btn_row = QHBoxLayout()

        self._start_btn = QPushButton("Start")
        self._start_btn.setStyleSheet(
            "background: #0066cc; color: white; font-weight: bold; padding: 8px 24px;"
        )
        self._start_btn.clicked.connect(self._start_processing)
        btn_row.addWidget(self._start_btn)

        self._cancel_btn = QPushButton("Cancel")
        self._cancel_btn.setEnabled(False)
        self._cancel_btn.clicked.connect(self._cancel_processing)
        btn_row.addWidget(self._cancel_btn)

        self._save_srt_btn = QPushButton("Export SRT…")
        self._save_srt_btn.setEnabled(False)
        self._save_srt_btn.clicked.connect(self._export_srt)
        btn_row.addWidget(self._save_srt_btn)

        btn_row.addStretch()

        self._status_label = QLabel("Ready")
        self._status_label.setStyleSheet("color: #aaa; font-size: 11px;")
        btn_row.addWidget(self._status_label)

        root.addLayout(btn_row)

    # ── Banner ────────────────────────────────────────────────────────
    def _refresh_banner(self):
        """Show or hide the warning banner based on whether a key is needed."""
        if _needs_api_key(self._settings):
            provider = self._settings.value("translation_provider", "claude")
            provider_name = {
                "claude": "Anthropic (Claude)",
                "deepseek": "DeepSeek",
                "openrouter": "OpenRouter",
            }.get(provider, provider)
            self._banner_label.setText(
                f"No API key configured for {provider_name}. "
                "Add your key in Settings to start processing."
            )
            self._banner.setVisible(True)
            # Pulse the Settings button border to draw attention
            self._settings_btn.setStyleSheet(
                "QPushButton {"
                "  background: #2a2a2a; color: #ffd580;"
                "  border: 2px solid #e07800; border-radius: 5px;"
                "  font-size: 13px; padding: 5px 16px; font-weight: bold;"
                "}"
                "QPushButton:hover { background: #3a3a3a; }"
                "QPushButton:pressed { background: #1a1a1a; }"
            )
        else:
            self._banner.setVisible(False)
            self._settings_btn.setStyleSheet(
                "QPushButton {"
                "  background: #2a2a2a; color: #e0e0e0;"
                "  border: 1px solid #555; border-radius: 5px;"
                "  font-size: 13px; padding: 5px 16px;"
                "}"
                "QPushButton:hover { background: #3a3a3a; border-color: #888; }"
                "QPushButton:pressed { background: #1a1a1a; }"
            )

    # ── Drag & drop ───────────────────────────────────────────────────
    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        urls = event.mimeData().urls()
        if urls:
            self._set_video(urls[0].toLocalFile())

    # ── Slots ─────────────────────────────────────────────────────────
    def _browse_video(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select Video",
            self._settings.value("last_dir", ""),
            "Video Files (*.mp4 *.mkv *.mov *.avi *.webm *.flv);;All Files (*)"
        )
        if path:
            self._set_video(path)

    def _set_video(self, path: str):
        self._video_path = path
        self._file_label.setText(Path(path).name)
        self._file_label.setStyleSheet("color: #fff;")
        self._settings.setValue("last_dir", str(Path(path).parent))

    def _open_settings(self):
        dlg = SettingsDialog(self)
        if dlg.exec():
            self._model_combo.setCurrentText(dlg.whisper_model)
        self._refresh_banner()  # update banner regardless of whether Save was clicked

    def _start_processing(self):
        if not hasattr(self, "_video_path") or not self._video_path:
            QMessageBox.warning(self, "No Video", "Please select a video file first.")
            return

        if _needs_api_key(self._settings):
            QMessageBox.warning(
                self, "API Key Required",
                "No API key is configured for the selected translation provider.\n"
                "Please open Settings and add your key before starting."
            )
            self._open_settings()
            return

        video = Path(self._video_path)
        output = video.parent / f"{video.stem}_subtitled{video.suffix}"
        model = self._model_combo.currentText()

        # ── Auto-download Whisper model if missing ────────────────────
        if not is_model_downloaded(model):
            self._progress_panel.reset()
            self._tabs.setCurrentIndex(0)
            self._start_btn.setEnabled(False)
            self._cancel_btn.setEnabled(False)
            self._status_label.setText(f"Downloading model '{model}'…")
            self._progress_panel.set_stage("Transcribing")
            self._progress_panel.append_log(
                f"Whisper model '{model}' not found locally — downloading now…"
            )

            dl = ModelDownloader(model)
            dl.status_changed.connect(self._progress_panel.append_log)
            dl.finished_ok.connect(lambda: self._after_model_ready(video, output, model))
            dl.finished_error.connect(self._on_model_download_error)
            dl.start()
            self._active_downloader = dl
            return  # pipeline starts inside _after_model_ready

        self._launch_pipeline(video, output, model)

    def _on_model_download_error(self, msg: str):
        self._reset_buttons()
        self._status_label.setText("Download failed")
        QMessageBox.critical(
            self, "Model Download Failed",
            f"Could not download the Whisper model.\n\n"
            f"Please check your internet connection and try again.\n\n{msg}"
        )

    def _after_model_ready(self, video: Path, output: Path, model: str):
        self._progress_panel.append_log("Model download complete. Starting pipeline…")
        self._launch_pipeline(video, output, model)

    def _launch_pipeline(self, video: Path, output: Path, model: str):
        """Spin up the PipelineWorker — called after confirming the model exists."""
        self._progress_panel.reset()
        self._tabs.setCurrentIndex(0)
        self._start_btn.setEnabled(False)
        self._cancel_btn.setEnabled(True)
        self._save_srt_btn.setEnabled(False)
        self._status_label.setText("Processing…")

        provider = self._settings.value("translation_provider", "claude")
        self._worker = PipelineWorker(
            video_path=str(video),
            output_path=str(output),
            whisper_model=model,
            hard_sub=self._hard_sub_check.isChecked(),
            subtitle_offset=self._offset_spin.value(),
            translation_provider=provider,
            job_id=self._job_id,
        )
        self._worker.stage_changed.connect(self._on_stage)
        self._worker.progress_updated.connect(self._on_progress)
        self._worker.log_message.connect(self._progress_panel.append_log)
        self._worker.language_detected.connect(self._on_language)
        self._worker.finished_ok.connect(self._on_done)
        self._worker.finished_error.connect(self._on_error)
        self._worker.start()

    def _cancel_processing(self):
        if self._worker:
            self._worker.cancel()
            self._worker.wait()
        self._reset_buttons()
        self._status_label.setText("Cancelled")

    def _on_stage(self, stage: str):
        self._progress_panel.set_stage(stage)
        self._status_label.setText(stage)

    def _on_progress(self, current: int, total: int):
        self._progress_panel.set_progress(current, total)

    def _on_language(self, lang: str):
        self._progress_panel.append_log(f"Source language detected: {lang}")

    def _on_done(self, output_path: str):
        self._reset_buttons()
        self._save_srt_btn.setEnabled(True)
        self._status_label.setText(f"Done → {Path(output_path).name}")
        self._output_path = output_path
        self._load_subtitle_editor()

        suffix = Path(output_path).suffix.lower()
        if self._hard_sub_check.isChecked():
            sub_note = "Subtitles are burned into the video — visible in all players."
        elif suffix in (".mp4", ".m4v", ".mov"):
            sub_note = (
                "Soft subtitles embedded.\n\n"
                "To show subtitles in QuickTime:\n"
                "  View → Subtitles → Chinese\n\n"
                "For subtitles that are always visible, enable\n"
                "'Hard subtitles (burn-in)' before processing."
            )
        else:
            sub_note = (
                "Soft subtitles embedded (SRT track).\n"
                "Use VLC or another player that supports external subtitle tracks.\n"
                "QuickTime does not support subtitles in this format."
            )

        QMessageBox.information(
            self, "Complete",
            f"Subtitles added successfully!\n\nOutput:\n{output_path}\n\n{sub_note}"
        )

        if platform.system() == "Darwin":
            try:
                import subprocess
                subprocess.run([
                    "osascript", "-e",
                    'display notification "Subtitle processing complete" '
                    'with title "Video Subtitle"'
                ], check=False)
            except Exception:
                pass

    def _on_error(self, msg: str):
        self._reset_buttons()
        self._status_label.setText("Error")
        QMessageBox.critical(self, "Processing Error", msg)

    def _reset_buttons(self):
        self._start_btn.setEnabled(True)
        self._cancel_btn.setEnabled(False)

    def _load_subtitle_editor(self):
        if not self._worker:
            return
        segs = load_transcription(self._worker.job_id)
        trans = load_translation(self._worker.job_id)
        if segs and trans:
            rows = [
                {
                    "index": s["index"] + 1,
                    "start": _seconds_to_ts(s["start"]),
                    "end": _seconds_to_ts(s["end"]),
                    "text": t,
                    "confidence": s.get("confidence", 0),
                }
                for s, t in zip(segs, trans)
            ]
            self._subtitle_editor.load(rows)
            self._tabs.setCurrentIndex(1)

    def _export_srt(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Export SRT",
            str(Path(getattr(self, "_video_path", "~")).parent),
            "SRT Files (*.srt)"
        )
        if path:
            from autosubtitle.core.subtitle import dicts_to_srt
            dicts_to_srt(self._subtitle_editor.get_rows(), path)
            QMessageBox.information(self, "Exported", f"SRT saved to:\n{path}")


def _seconds_to_ts(seconds: float) -> str:
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    ms = int((seconds % 1) * 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"
