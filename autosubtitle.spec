# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller spec for AutoSubtitle.
Produces a one-folder build; on macOS also wraps it in a .app bundle.
"""

import os
import sys
from PyInstaller.utils.hooks import collect_all, collect_data_files

block_cipher = None

# ── Collect data files and hidden imports for heavy dependencies ──────────────

datas = []
binaries = []
hiddenimports = []

for pkg in (
    "faster_whisper",
    "ctranslate2",
    "huggingface_hub",
    "tokenizers",
    "argostranslate",
    "keyring",
    "truststore",
):
    pkg_datas, pkg_binaries, pkg_hidden = collect_all(pkg)
    datas += pkg_datas
    binaries += pkg_binaries
    hiddenimports += pkg_hidden

# keyring platform backends (only the relevant one is loaded at runtime,
# but all must be present in the bundle)
hiddenimports += [
    "keyring.backends.macOS",
    "keyring.backends.Windows",
    "keyring.backends.SecretService",
    "keyring.backends.kwallet",
    "keyring.backends.fail",
    "keyring.backends.null",
    # SQLAlchemy dialects
    "sqlalchemy.dialects.sqlite",
    # PyQt6 extras sometimes missed by the hook
    "PyQt6.QtSvg",
    "PyQt6.QtPrintSupport",
    "PyQt6.QtNetwork",
]

# ── Strip CUDA libraries ───────────────────────────────────────────────────────
# ctranslate2 bundles multi-GB CUDA runtime libraries. We exclude them so that
# GPU users rely on their system CUDA installation instead. CPU inference still
# works without any CUDA libraries present.
_CUDA_PREFIXES = (
    "libcuda",
    "libcublas",
    "libcurand",
    "libcusolver",
    "libcusparse",
    "libcufft",
    "libcufile",
    "libcudart",
    "libnvrtc",
    "libnccl",
    "libnvinfer",
    "libnvonnxparser",
    "libtorch_cuda",
    "libcudnn",
    "libcupti",
)

def _is_cuda_lib(entry):
    # entry[0] may be "ctranslate2/libcublas.so.11" — check filename only
    return os.path.basename(entry[0]).lower().startswith(_CUDA_PREFIXES)

binaries = [entry for entry in binaries if not _is_cuda_lib(entry)]

# ── Analysis ──────────────────────────────────────────────────────────────────

a = Analysis(
    ["src/autosubtitle/main.py"],
    pathex=["src"],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        # Dev / notebook tooling
        "pytest", "IPython", "jupyter", "matplotlib", "tkinter",
        # Unused scientific stack
        "scipy", "pandas", "sklearn", "skimage", "cv2", "PIL",
        # Unused stdlib modules
        "xmlrpc", "ftplib", "imaplib", "smtplib", "poplib",
        "telnetlib", "nntplib", "pydoc", "doctest",
        # Heavy Qt modules not used by this app
        "PyQt6.QtWebEngineWidgets", "PyQt6.QtWebEngineCore",
        "PyQt6.QtWebEngine", "PyQt6.QtBluetooth",
        "PyQt6.Qt3DCore", "PyQt6.Qt3DRender", "PyQt6.Qt3DInput",
        "PyQt6.Qt3DLogic", "PyQt6.Qt3DAnimation",
        "PyQt6.QtCharts", "PyQt6.QtDataVisualization",
        "PyQt6.QtMultimedia", "PyQt6.QtMultimediaWidgets",
        "PyQt6.QtLocation", "PyQt6.QtPositioning",
        "PyQt6.QtRemoteObjects", "PyQt6.QtSensors",
        "PyQt6.QtSerialPort", "PyQt6.QtQuick",
        "PyQt6.QtQml",
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

# Also strip CUDA libraries that slipped through via Analysis
a.binaries = [entry for entry in a.binaries if not _is_cuda_lib(entry)]

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

# Strip debug symbols on Linux to reduce bundle size
_strip = sys.platform == "linux"

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="AutoSubtitle",
    debug=False,
    bootloader_ignore_signals=False,
    strip=_strip,
    upx=True,
    console=False,           # no terminal window
    disable_windowed_traceback=False,
    argv_emulation=False,    # macOS: let Qt handle events
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,               # TODO: set to "assets/icon.icns" / "assets/icon.ico"
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=_strip,
    upx=True,
    upx_exclude=[],
    name="AutoSubtitle",
)

# macOS: wrap the COLLECT output in a proper .app bundle
if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name="AutoSubtitle.app",
        icon=None,           # TODO: set to "assets/icon.icns"
        bundle_identifier="com.autosubtitle.app",
        info_plist={
            "NSHighResolutionCapable": True,
            "NSMicrophoneUsageDescription": "AutoSubtitle does not use the microphone.",
            "CFBundleShortVersionString": "0.1.0",
        },
    )
