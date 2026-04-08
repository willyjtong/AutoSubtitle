"""
Translate subtitle segments to Simplified Chinese.

Supports three providers:
  - "claude"      — Anthropic Claude API
  - "deepseek"    — DeepSeek API (OpenAI-compatible)
  - "openrouter"  — OpenRouter API (OpenAI-compatible, access to many models)

All API providers share the same batching / retry logic via _translate_batch().
"""
from __future__ import annotations

import json
import time
from typing import Callable, Literal

import anthropic
from openai import OpenAI

from autosubtitle.config import (
    ANTHROPIC_MODEL,
    DEEPSEEK_BASE_URL,
    DEEPSEEK_MODEL,
    OPENROUTER_BASE_URL,
    OPENROUTER_MODEL,
    TRANSLATION_BATCH_SIZE,
    TRANSLATION_TARGET_LANG,
)
from autosubtitle.core.transcriber import Segment
from autosubtitle.utils.secure_storage import load_api_key, load_deepseek_key, load_openrouter_key

Provider = Literal["claude", "deepseek", "openrouter", "offline"]

_SYSTEM_PROMPT = (
    "You are a professional subtitle translator. "
    "Translate the given subtitle lines into Simplified Chinese (简体中文). "
    "Preserve the meaning and natural spoken tone. "
    "Return ONLY a JSON array of translated strings in the same order as the input. "
    "Do not add explanations."
)


# ── Public entry point ────────────────────────────────────────────────────────

def translate_segments(
    segments: list[Segment],
    source_language: str,
    provider: Provider = "claude",
    on_progress: Callable[[int, int], None] | None = None,
) -> list[str]:
    """
    Translate all segments to Simplified Chinese.

    Args:
        segments: Transcribed subtitle segments.
        source_language: ISO language code of source ("ja", "es", "en").
        provider: "claude" or "deepseek".
        on_progress: Optional callback(translated_count, total_count).

    Returns:
        List of translated strings, same order and length as segments.
    """
    texts = [seg.text for seg in segments]
    translated: list[str] = [""] * len(texts)
    total = len(texts)

    if provider == "offline":
        return _translate_offline(texts, source_language, on_progress)

    batch_fn = {
        "claude": _batch_claude,
        "deepseek": _batch_deepseek,
        "openrouter": _batch_openrouter,
    }.get(provider, _batch_claude)

    for batch_start in range(0, total, TRANSLATION_BATCH_SIZE):
        batch = texts[batch_start: batch_start + TRANSLATION_BATCH_SIZE]
        result = _translate_batch(batch, source_language, batch_fn)
        for i, t in enumerate(result):
            translated[batch_start + i] = t
        if on_progress:
            on_progress(min(batch_start + TRANSLATION_BATCH_SIZE, total), total)

    return translated


# ── Shared batching + retry logic ─────────────────────────────────────────────

def _translate_batch(
    texts: list[str],
    source_language: str,
    batch_fn: Callable[[list[str], str], str],
    retries: int = 3,
) -> list[str]:
    """Run batch_fn with retry, parse the JSON response."""
    user_content = (
        f"Source language: {source_language}\n"
        f"Translate each line to {TRANSLATION_TARGET_LANG}:\n"
        + json.dumps(texts, ensure_ascii=False)
    )

    for attempt in range(retries):
        try:
            raw = batch_fn(texts, user_content).strip()
            result = json.loads(raw)
            if isinstance(result, list) and len(result) == len(texts):
                return result
            # Malformed response — retry
        except (json.JSONDecodeError, IndexError):
            pass
        except Exception as exc:
            if attempt == retries - 1:
                raise
            time.sleep(2 ** attempt)

    return texts  # last-resort: return originals unchanged


# ── Claude provider ───────────────────────────────────────────────────────────

def _batch_claude(texts: list[str], user_content: str) -> str:
    api_key = load_api_key()
    if not api_key:
        raise RuntimeError(
            "Anthropic API key not found. "
            "Please set it in File → Settings."
        )
    client = anthropic.Anthropic(api_key=api_key)
    response = client.messages.create(
        model=ANTHROPIC_MODEL,
        max_tokens=4096,
        system=_SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_content}],
    )
    return response.content[0].text


# ── Offline provider (argostranslate) ────────────────────────────────────────

def _translate_offline(
    texts: list[str],
    source_language: str,
    on_progress: Callable[[int, int], None] | None,
) -> list[str]:
    from autosubtitle.core.offline_translator import ensure_packages, translate_texts

    # Download models if needed (logged to progress panel via on_progress context)
    ensure_packages(source_language)
    result = translate_texts(texts, source_language)

    if on_progress:
        on_progress(len(texts), len(texts))
    return result


# ── OpenRouter provider ───────────────────────────────────────────────────────

def _batch_openrouter(texts: list[str], user_content: str) -> str:
    from PyQt6.QtCore import QSettings
    api_key = load_openrouter_key()
    if not api_key:
        raise RuntimeError(
            "OpenRouter API key not found. "
            "Please set it in File → Settings."
        )
    model = QSettings("AutoSubtitle", "App").value("openrouter_model", OPENROUTER_MODEL)
    client = OpenAI(
        api_key=api_key,
        base_url=OPENROUTER_BASE_URL,
        default_headers={"X-Title": "AutoSubtitle"},
    )
    response = client.chat.completions.create(
        model=model,
        max_tokens=4096,
        messages=[
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": user_content},
        ],
    )
    return response.choices[0].message.content


# ── DeepSeek provider ─────────────────────────────────────────────────────────

def _batch_deepseek(texts: list[str], user_content: str) -> str:
    api_key = load_deepseek_key()
    if not api_key:
        raise RuntimeError(
            "DeepSeek API key not found. "
            "Please set it in File → Settings."
        )
    client = OpenAI(api_key=api_key, base_url=DEEPSEEK_BASE_URL)
    response = client.chat.completions.create(
        model=DEEPSEEK_MODEL,
        max_tokens=4096,
        messages=[
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": user_content},
        ],
    )
    return response.choices[0].message.content
