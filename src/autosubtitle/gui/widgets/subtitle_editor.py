"""
Subtitle editor widget — shows a table of translated subtitles for review/editing.
"""
from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QTableWidget, QTableWidgetItem,
    QLabel, QHeaderView,
)


class SubtitleEditor(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)

        lbl = QLabel("Subtitle Preview & Editor — double-click any cell to edit")
        lbl.setStyleSheet("font-size: 12px; color: #aaa; padding: 4px;")
        layout.addWidget(lbl)

        self._table = QTableWidget(0, 4)
        self._table.setHorizontalHeaderLabels(["#", "Start", "End", "Chinese Text"])
        self._table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self._table.setAlternatingRowColors(True)
        self._table.verticalHeader().setVisible(False)
        layout.addWidget(self._table)

    def load(self, rows: list[dict]):
        """Populate editor from a list of subtitle dicts."""
        self._table.setRowCount(0)
        for row in rows:
            r = self._table.rowCount()
            self._table.insertRow(r)

            idx_item = QTableWidgetItem(str(row["index"]))
            idx_item.setFlags(idx_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self._table.setItem(r, 0, idx_item)
            self._table.setItem(r, 1, QTableWidgetItem(row["start"]))
            self._table.setItem(r, 2, QTableWidgetItem(row["end"]))

            text_item = QTableWidgetItem(row["text"])
            # Flag low-confidence segments in red (confidence stored as attribute)
            if row.get("confidence", 0) < -1.0:
                text_item.setForeground(Qt.GlobalColor.red)
            self._table.setItem(r, 3, text_item)

    def get_rows(self) -> list[dict]:
        """Return current table contents as dicts."""
        rows = []
        for r in range(self._table.rowCount()):
            rows.append({
                "index": int(self._table.item(r, 0).text()),
                "start": self._table.item(r, 1).text(),
                "end": self._table.item(r, 2).text(),
                "text": self._table.item(r, 3).text(),
            })
        return rows
