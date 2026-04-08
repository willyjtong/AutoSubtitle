"""
Settings dialog — API keys, provider selection, Whisper model + download.
"""
from __future__ import annotations

from PyQt6.QtCore import QSettings
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QFormLayout, QHBoxLayout,
    QLineEdit, QComboBox, QLabel, QDialogButtonBox,
    QSpinBox, QPushButton, QProgressBar, QSizePolicy,
)

from autosubtitle.config import (
    SUPPORTED_WHISPER_MODELS, DEFAULT_WHISPER_MODEL,
    SUPPORTED_PROVIDERS, DEFAULT_PROVIDER,
    OPENROUTER_MODELS, OPENROUTER_MODEL,
)
from autosubtitle.core.transcriber import is_model_downloaded, ModelDownloader
from autosubtitle.utils.gpu_detect import get_device_label
from autosubtitle.utils.secure_storage import (
    save_api_key, load_api_key,
    save_deepseek_key, load_deepseek_key,
    save_openrouter_key, load_openrouter_key,
)

_PROVIDER_LABELS = {
    "claude": "Claude (Anthropic)",
    "deepseek": "DeepSeek",
    "openrouter": "OpenRouter",
    "offline": "Offline (argostranslate) — no API key needed",
}
_LABEL_TO_PROVIDER = {v: k for k, v in _PROVIDER_LABELS.items()}


class SettingsDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Settings")
        self.setMinimumWidth(520)
        self._downloader: ModelDownloader | None = None
        self._setup_ui()
        self._load_values()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        form = QFormLayout()

        # ── Compute device (read-only) ────────────────────────────────
        device_lbl = QLabel(get_device_label())
        device_lbl.setStyleSheet("color: #4caf50; font-weight: bold;")
        form.addRow("Compute device:", device_lbl)

        # ── Translation provider ──────────────────────────────────────
        self._provider_combo = QComboBox()
        self._provider_combo.addItems(list(_PROVIDER_LABELS.values()))
        self._provider_combo.currentTextChanged.connect(self._on_provider_changed)
        form.addRow("Translation provider:", self._provider_combo)

        # ── Anthropic API key ─────────────────────────────────────────
        self._anthropic_key_edit = QLineEdit()
        self._anthropic_key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self._anthropic_key_edit.setPlaceholderText("sk-ant-…")
        form.addRow("Anthropic API key:", self._anthropic_key_edit)

        # ── DeepSeek API key ──────────────────────────────────────────
        self._deepseek_key_edit = QLineEdit()
        self._deepseek_key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self._deepseek_key_edit.setPlaceholderText("sk-…")
        form.addRow("DeepSeek API key:", self._deepseek_key_edit)

        # ── OpenRouter API key ────────────────────────────────────────
        self._openrouter_key_edit = QLineEdit()
        self._openrouter_key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self._openrouter_key_edit.setPlaceholderText("sk-or-…")
        self._openrouter_key_label = QLabel("OpenRouter API key:")
        form.addRow(self._openrouter_key_label, self._openrouter_key_edit)

        # ── OpenRouter model selection ────────────────────────────────
        self._openrouter_model_combo = QComboBox()
        self._openrouter_model_combo.addItems(OPENROUTER_MODELS)
        self._openrouter_model_label = QLabel("OpenRouter model:")
        form.addRow(self._openrouter_model_label, self._openrouter_model_combo)

        # ── Whisper model + download ──────────────────────────────────
        model_row = QHBoxLayout()

        self._model_combo = QComboBox()
        self._model_combo.addItems(SUPPORTED_WHISPER_MODELS)
        self._model_combo.setCurrentText(DEFAULT_WHISPER_MODEL)
        self._model_combo.currentTextChanged.connect(self._on_model_changed)
        model_row.addWidget(self._model_combo)

        self._model_status_lbl = QLabel()
        self._model_status_lbl.setFixedWidth(130)
        model_row.addWidget(self._model_status_lbl)

        self._download_btn = QPushButton("Download")
        self._download_btn.setFixedWidth(100)
        self._download_btn.clicked.connect(self._start_download)
        model_row.addWidget(self._download_btn)

        model_widget = QHBoxLayout()
        model_widget.addLayout(model_row)
        form.addRow("Whisper model:", model_widget)

        # Progress bar (hidden until a download starts)
        self._progress_bar = QProgressBar()
        self._progress_bar.setRange(0, 0)   # indeterminate / pulsing
        self._progress_bar.setVisible(False)
        self._progress_bar.setFixedHeight(10)
        form.addRow("", self._progress_bar)

        self._download_status_lbl = QLabel("")
        self._download_status_lbl.setWordWrap(True)
        self._download_status_lbl.setStyleSheet("color: #aaa; font-size: 11px;")
        self._download_status_lbl.setVisible(False)
        form.addRow("", self._download_status_lbl)

        # ── Subtitle font size ────────────────────────────────────────
        self._font_size_spin = QSpinBox()
        self._font_size_spin.setRange(12, 72)
        self._font_size_spin.setValue(24)
        form.addRow("Subtitle font size:", self._font_size_spin)

        layout.addLayout(form)

        # ── Dialog buttons ────────────────────────────────────────────
        self._dialog_buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save |
            QDialogButtonBox.StandardButton.Cancel
        )
        self._dialog_buttons.accepted.connect(self._save)
        self._dialog_buttons.rejected.connect(self.reject)
        layout.addWidget(self._dialog_buttons)

    # ── Load saved values ─────────────────────────────────────────────
    def _load_values(self):
        settings = QSettings("AutoSubtitle", "App")
        saved_provider = settings.value("translation_provider", DEFAULT_PROVIDER)
        self._provider_combo.setCurrentText(
            _PROVIDER_LABELS.get(saved_provider, _PROVIDER_LABELS[DEFAULT_PROVIDER])
        )

        key = load_api_key()
        if key:
            self._anthropic_key_edit.setText(key)

        ds_key = load_deepseek_key()
        if ds_key:
            self._deepseek_key_edit.setText(ds_key)

        or_key = load_openrouter_key()
        if or_key:
            self._openrouter_key_edit.setText(or_key)

        saved_or_model = settings.value("openrouter_model", OPENROUTER_MODEL)
        if saved_or_model in OPENROUTER_MODELS:
            self._openrouter_model_combo.setCurrentText(saved_or_model)

        self._on_provider_changed(self._provider_combo.currentText())
        self._refresh_model_status()

    # ── Provider change ───────────────────────────────────────────────
    def _on_provider_changed(self, label: str):
        is_openrouter = _LABEL_TO_PROVIDER.get(label) == "openrouter"
        self._openrouter_key_label.setVisible(is_openrouter)
        self._openrouter_key_edit.setVisible(is_openrouter)
        self._openrouter_model_label.setVisible(is_openrouter)
        self._openrouter_model_combo.setVisible(is_openrouter)

    # ── Model status ──────────────────────────────────────────────────
    def _refresh_model_status(self):
        model = self._model_combo.currentText()
        if is_model_downloaded(model):
            self._model_status_lbl.setText("✓  Ready")
            self._model_status_lbl.setStyleSheet("color: #4caf50; font-size: 11px;")
            self._download_btn.setText("Re-download")
            self._download_btn.setEnabled(True)
        else:
            self._model_status_lbl.setText("○  Not downloaded")
            self._model_status_lbl.setStyleSheet("color: #f0a030; font-size: 11px;")
            self._download_btn.setText("Download")
            self._download_btn.setEnabled(True)

    def _on_model_changed(self, _model: str):
        self._refresh_model_status()

    # ── Download ──────────────────────────────────────────────────────
    def _start_download(self):
        model = self._model_combo.currentText()

        self._download_btn.setEnabled(False)
        self._model_combo.setEnabled(False)
        self._dialog_buttons.setEnabled(False)
        self._progress_bar.setVisible(True)
        self._download_status_lbl.setVisible(True)
        self._download_status_lbl.setStyleSheet("color: #aaa; font-size: 11px;")
        self._model_status_lbl.setText("Downloading…")
        self._model_status_lbl.setStyleSheet("color: #aaa; font-size: 11px;")

        self._downloader = ModelDownloader(model)
        self._downloader.status_changed.connect(self._on_download_status)
        self._downloader.finished_ok.connect(self._on_download_ok)
        self._downloader.finished_error.connect(self._on_download_error)
        self._downloader.start()

    def _on_download_status(self, msg: str):
        self._download_status_lbl.setText(msg)

    def _on_download_ok(self):
        self._progress_bar.setVisible(False)
        self._download_status_lbl.setStyleSheet("color: #4caf50; font-size: 11px;")
        self._download_status_lbl.setText("Download complete.")
        self._model_combo.setEnabled(True)
        self._dialog_buttons.setEnabled(True)
        self._refresh_model_status()

    def _on_download_error(self, msg: str):
        self._progress_bar.setVisible(False)
        self._download_status_lbl.setStyleSheet("color: #f44336; font-size: 11px;")
        self._download_status_lbl.setText(f"Download failed: {msg}")
        self._model_combo.setEnabled(True)
        self._download_btn.setEnabled(True)
        self._dialog_buttons.setEnabled(True)
        self._model_status_lbl.setText("○  Not downloaded")
        self._model_status_lbl.setStyleSheet("color: #f0a030; font-size: 11px;")

    # ── Save ──────────────────────────────────────────────────────────
    def _save(self):
        settings = QSettings("AutoSubtitle", "App")
        provider = _LABEL_TO_PROVIDER.get(
            self._provider_combo.currentText(), DEFAULT_PROVIDER
        )
        settings.setValue("translation_provider", provider)

        anthropic_key = self._anthropic_key_edit.text().strip()
        if anthropic_key:
            save_api_key(anthropic_key)

        deepseek_key = self._deepseek_key_edit.text().strip()
        if deepseek_key:
            save_deepseek_key(deepseek_key)

        openrouter_key = self._openrouter_key_edit.text().strip()
        if openrouter_key:
            save_openrouter_key(openrouter_key)

        settings.setValue("openrouter_model", self._openrouter_model_combo.currentText())

        self.accept()

    def closeEvent(self, event):
        """Stop any running download if dialog is closed."""
        if self._downloader and self._downloader.isRunning():
            self._downloader.terminate()
            self._downloader.wait()
        super().closeEvent(event)

    # ── Properties ────────────────────────────────────────────────────
    @property
    def whisper_model(self) -> str:
        return self._model_combo.currentText()

    @property
    def translation_provider(self) -> str:
        return _LABEL_TO_PROVIDER.get(
            self._provider_combo.currentText(), DEFAULT_PROVIDER
        )

    @property
    def font_size(self) -> int:
        return self._font_size_spin.value()
