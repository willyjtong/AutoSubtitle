# AutoSubtitle

Automatically detect the spoken language of a video (Japanese, Spanish, or English) and add Simplified Chinese subtitles — powered by Whisper for transcription and Claude / DeepSeek for translation.

---

## Features

- **Automatic language detection** — no need to tell the app what language the video is in
- **Simplified Chinese subtitles** — high-quality translation via Claude (Anthropic), DeepSeek, or fully offline (argostranslate, no API key required)
- **Long-video ready** — chunked processing with VAD filtering handles files of any length; checkpoint system resumes automatically after a crash
- **GPU acceleration** — uses CUDA (NVIDIA), Apple Silicon (CPU int8), or CPU fallback automatically
- **Soft or hard subtitles** — soft subtitles keep the original video untouched; hard subtitles burn text into the picture for universal compatibility
- **Subtitle editor** — review and edit every translated line before the final video is written
- **Drag-and-drop** — drop a video file directly onto the window
- **Corporate proxy support** — automatic Zscaler / SSL-inspection handling via system keychain

---

## Supported Formats

| Input | Output |
|---|---|
| MP4, MKV, MOV, AVI, WebM, FLV | Same container as input |

Subtitle codec is chosen automatically:
- MP4 / MOV / M4V → `mov_text` (QuickTime compatible)
- MKV → `srt` (Matroska native)

---

## Requirements

- macOS, Windows, or Linux
- [FFmpeg](https://ffmpeg.org/) on your system `PATH`
- An API key from [Anthropic](https://console.anthropic.com/) or [DeepSeek](https://platform.deepseek.com/) — **or** use the built-in offline translation mode (no key needed)

---

## Pre-built Binaries

Download the latest release from the [Releases](../../releases) page. No Python installation required — FFmpeg must still be installed separately.

To build from source, follow the Setup section below.

---

## Setup

### 1. Clone the repository

```bash
git clone <repo-url>
cd AutoSubtitle
```

### 2. Install FFmpeg

**macOS:**
```bash
brew install ffmpeg
```

**Windows:** Download from https://ffmpeg.org/download.html and add `ffmpeg.exe` to your `PATH`.

**Linux:**
```bash
sudo apt install ffmpeg   # Debian / Ubuntu
sudo dnf install ffmpeg   # Fedora
```

### 3. Create the conda environment

```bash
conda env create -f environment.yml
conda activate autosubtitle
```

### 4. Install the package

```bash
pip install -e .
```

### 5. Configure API keys (optional)

Copy `.env.example` to `.env` and fill in your keys — or leave it empty and use the GUI Settings dialog instead:

```bash
cp .env.example .env
```

```
ANTHROPIC_API_KEY=sk-ant-...
DEEPSEEK_API_KEY=sk-...
```

API keys entered via the GUI are stored in the OS system keychain (more secure than a `.env` file).

### 6. Launch the app

```bash
conda activate autosubtitle
python -m autosubtitle.main
```

---

## First Run

On first launch the app checks for a configured API key. If none is found, an orange warning banner appears — open **Settings** to add a key or switch to **Offline** mode.

The Whisper speech recognition model (`large-v3`, ~3 GB) is downloaded automatically on the first video you process. You can also trigger the download manually from **Settings → Download**.

If you choose **Offline (argostranslate)**, translation model files (~80–150 MB per language pair) are downloaded once on first use.

---

## Usage

1. Launch the app
2. Drag a video onto the window, or click **Browse…**
3. Choose a Whisper model size and subtitle type (soft / hard)
4. Click **Start**
5. When processing completes, the **Subtitle Editor** tab opens — review and edit translations, then the output video is saved alongside the original

### Viewing soft subtitles in QuickTime Player

Soft subtitles are a hidden track — enable them via:

> **View → Subtitles → Chinese**

For subtitles that are always visible in any player, tick **Hard subtitles (burn-in)** before processing.

---

## Translation Providers

| Provider | Quality | Requires |
|---|---|---|
| **Claude (Anthropic)** `claude-opus-4-6` | Best — especially for Japanese | Anthropic API key |
| **DeepSeek** `deepseek-chat` | Very good, lower cost | DeepSeek API key |
| **Offline (argostranslate)** | Good — works with no internet | Nothing |

Switch provider at any time from **Settings → Translation provider**. Both API keys can be stored simultaneously; only the active provider's key is used.

Translations are sent in batches of 50 segments per API call.

---

## Project Structure

```
AutoSubtitle/
├── .env.example                  # API key template
├── environment.yml               # conda environment (autosubtitle)
├── pyproject.toml
├── autosubtitle.spec             # PyInstaller build spec
└── src/autosubtitle/
    ├── main.py                   # entry point
    ├── config.py                 # paths, model names, defaults
    ├── core/
    │   ├── pipeline.py           # QThread orchestrator (5-stage pipeline)
    │   ├── extractor.py          # FFmpeg: audio extraction, subtitle embedding
    │   ├── transcriber.py        # Faster-Whisper: transcription + language detection
    │   ├── translator.py         # Claude / DeepSeek translation
    │   ├── offline_translator.py # argostranslate wrapper with auto-download
    │   ├── subtitle.py           # SRT generation and editing helpers
    │   └── checkpoint.py         # SQLite resume system
    ├── gui/
    │   ├── main_window.py        # main window
    │   ├── dialogs/
    │   │   └── settings_dialog.py  # API keys, provider, model download
    │   └── widgets/
    │       ├── progress_panel.py   # stage tracker + ETA + log
    │       └── subtitle_editor.py  # editable subtitle table
    └── utils/
        ├── gpu_detect.py         # auto-detect CUDA / Apple Silicon / CPU
        └── secure_storage.py     # OS keychain API key storage
```

App data is stored in `~/.autosubtitle/`:

| Path | Contents |
|---|---|
| `~/.autosubtitle/checkpoints/` | Job state (SQLite) for crash recovery |
| `~/.autosubtitle/models/` | Whisper model cache |
| `~/.autosubtitle/logs/` | Application logs |

---

## Performance

Approximate processing time for a 1-hour video:

| Hardware | Transcription (`large-v3`) |
|---|---|
| Apple M-series (CPU int8) | ~20–40 min |
| NVIDIA GPU (CUDA float16) | ~5–10 min |
| Generic CPU (int8) | ~60–90 min |

Other stages (audio extraction, translation, subtitle embedding) typically add less than 5 minutes total.

---

## Data & Privacy

- **API keys** are stored in the OS system keychain (macOS Keychain, Windows Credential Manager, Linux Secret Service) — never written to disk in plain text
- **Translation** sends only subtitle text segments to the API — no video or audio data is uploaded
- **Transcription** runs entirely on-device via Faster-Whisper
- **Job checkpoints** are stored locally in `~/.autosubtitle/`

---

## Building from Source

Pre-built binaries for all three platforms are produced automatically by GitHub Actions on every `v*` tag push. To build locally:

```bash
conda activate autosubtitle
pip install pyinstaller
pyinstaller autosubtitle.spec --noconfirm
```

Output is in `dist/AutoSubtitle/` (one-folder bundle) and `dist/AutoSubtitle.app` on macOS.

---

## Troubleshooting

### `ffmpeg` not found
Install FFmpeg and ensure it is on your `PATH`. On macOS the app also searches `/opt/homebrew/bin` and `/usr/local/bin` automatically.

### SSL / certificate errors (Zscaler or corporate proxy)
The app automatically uses your system keychain to trust corporate CAs. If you still see SSL errors, ensure Zscaler's root certificate is installed in your system keychain and restart the app.

### Subtitles not visible in QuickTime
Go to **View → Subtitles → Chinese**. If the menu item is missing, re-process with **Hard subtitles (burn-in)** checked.

### Whisper model download fails
Check your internet connection and try again. The app retries with SSL verification adjusted automatically. You can also trigger the download manually from **Settings → Download**.

### Job failed partway through a long video
Re-open the same video and click **Start** again — the app resumes from the last checkpoint and skips stages already completed.
