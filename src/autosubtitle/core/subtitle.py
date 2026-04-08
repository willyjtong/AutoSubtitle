"""
SRT subtitle file generation and editing helpers.
"""
from __future__ import annotations

from pathlib import Path

import pysrt

from autosubtitle.core.transcriber import Segment


def segments_to_srt(
    segments: list[Segment],
    translations: list[str],
    output_path: str | Path,
    offset_seconds: float = 0.0,
) -> Path:
    """
    Write an SRT file from transcribed segments and their translations.

    Args:
        segments: Transcribed segments (for timing).
        translations: Translated texts, same length as segments.
        output_path: Destination .srt file path.
        offset_seconds: Shift all timestamps by this many seconds (positive = later).

    Returns:
        Path to generated SRT file.
    """
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    subs = pysrt.SubRipFile()
    for i, (seg, text) in enumerate(zip(segments, translations), start=1):
        start_ms = int((seg.start + offset_seconds) * 1000)
        end_ms = int((seg.end + offset_seconds) * 1000)
        start_ms = max(0, start_ms)
        end_ms = max(start_ms + 100, end_ms)

        item = pysrt.SubRipItem(
            index=i,
            start=pysrt.SubRipTime(milliseconds=start_ms),
            end=pysrt.SubRipTime(milliseconds=end_ms),
            text=text or seg.text,
        )
        subs.append(item)

    subs.save(str(output_path), encoding="utf-8")
    return output_path


def load_srt(path: str | Path) -> pysrt.SubRipFile:
    return pysrt.open(str(path), encoding="utf-8")


def srt_to_dicts(subs: pysrt.SubRipFile) -> list[dict]:
    """Convert SRT to a list of dicts for the GUI subtitle editor."""
    return [
        {
            "index": s.index,
            "start": str(s.start),
            "end": str(s.end),
            "text": s.text,
        }
        for s in subs
    ]


def dicts_to_srt(rows: list[dict], output_path: str | Path) -> Path:
    """Save edited subtitle rows back to an SRT file."""
    output_path = Path(output_path)
    subs = pysrt.SubRipFile()
    for row in rows:
        subs.append(pysrt.SubRipItem(
            index=row["index"],
            start=pysrt.SubRipTime.from_string(row["start"]),
            end=pysrt.SubRipTime.from_string(row["end"]),
            text=row["text"],
        ))
    subs.save(str(output_path), encoding="utf-8")
    return output_path
