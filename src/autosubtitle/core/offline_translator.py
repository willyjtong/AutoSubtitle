"""
Offline translation using argostranslate (no API key required).

Language pairs handled:
  en → zh  (direct)
  es → zh  (direct if available, otherwise es → en → zh)
  ja → zh  (pivot via en: ja → en → zh)

Models are downloaded on first use (~80–150 MB per pair) and cached locally.
"""
from __future__ import annotations

from typing import Callable

import argostranslate.package
import argostranslate.translate

# Target is always Simplified Chinese
_TO = "zh"
# Pairs without a reliable direct model — route through English
_PIVOT_VIA_EN = {"ja"}


def ensure_packages(
    from_code: str,
    on_status: Callable[[str], None] | None = None,
) -> None:
    """
    Download and install the required argostranslate packages for from_code → zh.
    Safe to call multiple times — skips packages already installed.

    Args:
        from_code: Source language ISO code ("ja", "es", "en").
        on_status: Optional callback for status messages (shown in the GUI log).
    """
    pairs_needed: list[tuple[str, str]] = []

    if from_code in _PIVOT_VIA_EN and from_code != "en":
        pairs_needed = [(from_code, "en"), ("en", _TO)]
    else:
        pairs_needed = [(from_code, _TO)]

    installed = _installed_pairs()

    for src, tgt in pairs_needed:
        if (src, tgt) in installed:
            continue
        _download_pair(src, tgt, on_status)


def translate_texts(texts: list[str], from_code: str) -> list[str]:
    """
    Translate a list of strings from from_code to Simplified Chinese.
    ensure_packages() must be called before this.
    """
    if from_code in _PIVOT_VIA_EN and from_code != "en":
        # Two-step: src → en → zh
        en_texts = [_translate_one(t, from_code, "en") for t in texts]
        return [_translate_one(t, "en", _TO) for t in en_texts]
    else:
        return [_translate_one(t, from_code, _TO) for t in texts]


# ── Internals ─────────────────────────────────────────────────────────────────

def _translate_one(text: str, src: str, tgt: str) -> str:
    try:
        return argostranslate.translate.translate(text, src, tgt)
    except Exception:
        return text  # return original on any error


def _installed_pairs() -> set[tuple[str, str]]:
    pairs: set[tuple[str, str]] = set()
    for lang in argostranslate.translate.get_installed_languages():
        for translation in lang.translations_from:
            pairs.add((lang.code, translation.to_lang.code))
    return pairs


def _download_pair(
    src: str,
    tgt: str,
    on_status: Callable[[str], None] | None,
) -> None:
    if on_status:
        on_status(f"Downloading offline translation model: {src} → {tgt} …")

    argostranslate.package.update_package_index()
    available = argostranslate.package.get_available_packages()
    pkg = next(
        (p for p in available if p.from_code == src and p.to_code == tgt),
        None,
    )
    if pkg is None:
        raise RuntimeError(
            f"No argostranslate package found for {src} → {tgt}. "
            "Please check your internet connection."
        )

    if on_status:
        on_status(f"Installing {src} → {tgt} model (~{pkg.package_version} MB) …")

    argostranslate.package.install_from_path(pkg.download())

    if on_status:
        on_status(f"Offline model {src} → {tgt} ready.")
