"""
Audio extraction from video using FFmpeg.
Streams the conversion — no full video loaded into RAM.
"""
import shutil
import subprocess
from pathlib import Path

# Common install locations on macOS (Homebrew Intel / Apple Silicon) and Linux.
# When running as a packaged .app the shell PATH is stripped down, so we probe
# these directories explicitly before falling back to whatever PATH contains.
_EXTRA_SEARCH_DIRS = [
    "/opt/homebrew/bin",   # Homebrew on Apple Silicon
    "/usr/local/bin",      # Homebrew on Intel Mac, typical Linux prefix
    "/usr/bin",
]


def _find_binary(name: str) -> str:
    """Return the full path to *name* (e.g. 'ffmpeg'), or raise FileNotFoundError."""
    path = shutil.which(name)
    if path:
        return path
    for directory in _EXTRA_SEARCH_DIRS:
        candidate = Path(directory) / name
        if candidate.is_file():
            return str(candidate)
    raise FileNotFoundError(
        f"'{name}' not found. Install it with: brew install ffmpeg"
    )


def extract_audio(video_path: str | Path, output_wav: str | Path) -> Path:
    """
    Extract audio track from video as 16kHz mono WAV.
    16kHz mono is the format expected by Whisper.

    Args:
        video_path: Source video file (any FFmpeg-supported format).
        output_wav: Destination .wav path.

    Returns:
        Path to the generated WAV file.
    """
    output_wav = Path(output_wav)
    output_wav.parent.mkdir(parents=True, exist_ok=True)

    cmd = [
        _find_binary("ffmpeg"), "-y",
        "-i", str(video_path),
        "-vn",                   # drop video stream
        "-acodec", "pcm_s16le",  # 16-bit PCM
        "-ar", "16000",          # 16 kHz sample rate
        "-ac", "1",              # mono
        str(output_wav),
    ]

    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"FFmpeg audio extraction failed:\n{result.stderr}")

    return output_wav


def get_video_duration(video_path: str | Path) -> float:
    """Return video duration in seconds using ffprobe."""
    cmd = [
        _find_binary("ffprobe"), "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(video_path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"ffprobe failed:\n{result.stderr}")
    return float(result.stdout.strip())


def embed_subtitle_soft(
    video_path: str | Path,
    srt_path: str | Path,
    output_path: str | Path,
) -> Path:
    """
    Attach .srt as a soft subtitle track — stream-copy video/audio,
    extremely fast, no quality loss.

    Subtitle codec is chosen automatically based on the output container:
      MP4 / MOV / M4V  →  mov_text   (QuickTime compatible)
      MKV              →  srt        (Matroska native)
      other            →  srt        (safe fallback)
    """
    output_path = Path(output_path)
    suffix = output_path.suffix.lower()

    if suffix in (".mp4", ".m4v", ".mov"):
        sub_codec = "mov_text"
    else:
        sub_codec = "srt"

    cmd = [
        _find_binary("ffmpeg"), "-y",
        "-i", str(video_path),
        "-i", str(srt_path),
        "-c", "copy",
        "-c:s", sub_codec,
        "-metadata:s:s:0", "language=chi",
        "-metadata:s:s:0", "title=Chinese",
        str(output_path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"FFmpeg subtitle embedding failed:\n{result.stderr}")
    return output_path


def burn_subtitle_hard(
    video_path: str | Path,
    srt_path: str | Path,
    output_path: str | Path,
    font_name: str = "Noto Sans SC",
    font_size: int = 24,
) -> Path:
    """
    Burn subtitles permanently into video frames (hard sub).
    Requires re-encoding — slower but universally compatible.
    """
    output_path = Path(output_path)
    vf = (
        f"subtitles={str(srt_path)}:"
        f"force_style='FontName={font_name},FontSize={font_size}'"
    )
    cmd = [
        _find_binary("ffmpeg"), "-y",
        "-i", str(video_path),
        "-vf", vf,
        "-c:v", "libx264", "-crf", "18", "-preset", "fast",
        "-c:a", "copy",
        str(output_path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"FFmpeg hard subtitle burn failed:\n{result.stderr}")
    return output_path
