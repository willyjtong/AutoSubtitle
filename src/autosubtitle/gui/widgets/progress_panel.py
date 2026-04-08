"""
Progress panel widget — shows stage pipeline, progress bar, ETA, and log console.
"""
from __future__ import annotations

import time

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QProgressBar, QTextEdit, QPushButton,
)

STAGES = [
    "Extracting audio",
    "Transcribing",
    "Translating",
    "Generating subtitles",
    "Embedding subtitles",
    "Done",
]


class ProgressPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._start_time: float | None = None
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)

        # Stage indicators
        stage_row = QHBoxLayout()
        self._stage_labels: dict[str, QLabel] = {}
        for stage in STAGES:
            lbl = QLabel(stage)
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl.setStyleSheet("color: #888; font-size: 11px; padding: 4px;")
            stage_row.addWidget(lbl)
            self._stage_labels[stage] = lbl
        layout.addLayout(stage_row)

        # Progress bar + ETA
        bar_row = QHBoxLayout()
        self._bar = QProgressBar()
        self._bar.setRange(0, 100)
        self._bar.setValue(0)
        bar_row.addWidget(self._bar)

        self._eta_label = QLabel("ETA: —")
        self._eta_label.setFixedWidth(120)
        bar_row.addWidget(self._eta_label)
        layout.addLayout(bar_row)

        # Log console
        self._log = QTextEdit()
        self._log.setReadOnly(True)
        self._log.setStyleSheet("font-family: Menlo, Monaco, monospace; font-size: 12px;")
        layout.addWidget(self._log)

    # ------------------------------------------------------------------
    def reset(self):
        self._start_time = time.time()
        self._bar.setValue(0)
        self._eta_label.setText("ETA: —")
        self._log.clear()
        for lbl in self._stage_labels.values():
            lbl.setStyleSheet("color: #888; font-size: 11px; padding: 4px;")

    def set_stage(self, stage: str):
        for name, lbl in self._stage_labels.items():
            if name == stage:
                lbl.setStyleSheet(
                    "color: #fff; font-weight: bold; "
                    "background: #0066cc; border-radius: 4px; "
                    "font-size: 11px; padding: 4px;"
                )
            elif STAGES.index(name) < STAGES.index(stage) if stage in STAGES else False:
                lbl.setStyleSheet(
                    "color: #4caf50; font-size: 11px; padding: 4px;"
                )

    def set_progress(self, current: int, total: int):
        if total > 0:
            pct = int(current / total * 100)
            self._bar.setValue(pct)
            self._update_eta(pct)

    def _update_eta(self, pct: int):
        if self._start_time is None or pct <= 0:
            return
        elapsed = time.time() - self._start_time
        if pct >= 100:
            self._eta_label.setText("ETA: done")
            return
        remaining = elapsed / pct * (100 - pct)
        mins, secs = divmod(int(remaining), 60)
        hours, mins = divmod(mins, 60)
        if hours:
            self._eta_label.setText(f"ETA: {hours}h {mins}m")
        elif mins:
            self._eta_label.setText(f"ETA: {mins}m {secs}s")
        else:
            self._eta_label.setText(f"ETA: {secs}s")

    def append_log(self, text: str):
        self._log.append(text)
        self._log.verticalScrollBar().setValue(
            self._log.verticalScrollBar().maximum()
        )
