"""
Application entry point.
"""
import os
import sys
import warnings

# Suppress noisy version-mismatch warning from the requests library
warnings.filterwarnings("ignore", category=Warning, module="requests")

# ── Corporate proxy / Zscaler fix ────────────────────────────────────────────
# truststore makes Python use the OS system keychain (which already contains
# the Zscaler / corporate CA), so HTTPS verification works without disabling it.
try:
    import truststore
    truststore.inject_into_ssl()
except Exception:
    # truststore unavailable or failed — fall back to disabling HF SSL check.
    # This env var must be set before huggingface_hub is imported anywhere.
    os.environ.setdefault("HF_HUB_DISABLE_SSL_VERIFY", "1")
# ─────────────────────────────────────────────────────────────────────────────

from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import Qt

from autosubtitle.gui.main_window import MainWindow


def main():
    # Enable high-DPI scaling
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setApplicationName("AutoSubtitle")
    app.setOrganizationName("AutoSubtitle")

    # Follow system dark/light mode
    app.setStyle("Fusion")

    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
