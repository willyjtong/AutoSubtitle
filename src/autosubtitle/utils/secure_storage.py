"""
Secure API key storage using the OS keychain (keyring).
Falls back to .env file if keyring is unavailable.
"""
import os
import keyring
from dotenv import load_dotenv

load_dotenv()

_SERVICE = "video-subtitle"
_ANTHROPIC_KEY = "anthropic_api_key"
_DEEPSEEK_KEY = "deepseek_api_key"
_OPENROUTER_KEY = "openrouter_api_key"


# ── Anthropic ─────────────────────────────────────────────────────────────────

def save_api_key(key: str) -> None:
    keyring.set_password(_SERVICE, _ANTHROPIC_KEY, key)


def load_api_key() -> str | None:
    stored = keyring.get_password(_SERVICE, _ANTHROPIC_KEY)
    if stored:
        return stored
    return os.environ.get("ANTHROPIC_API_KEY")


def delete_api_key() -> None:
    try:
        keyring.delete_password(_SERVICE, _ANTHROPIC_KEY)
    except keyring.errors.PasswordDeleteError:
        pass


# ── DeepSeek ──────────────────────────────────────────────────────────────────

def save_deepseek_key(key: str) -> None:
    keyring.set_password(_SERVICE, _DEEPSEEK_KEY, key)


def load_deepseek_key() -> str | None:
    stored = keyring.get_password(_SERVICE, _DEEPSEEK_KEY)
    if stored:
        return stored
    return os.environ.get("DEEPSEEK_API_KEY")


def delete_deepseek_key() -> None:
    try:
        keyring.delete_password(_SERVICE, _DEEPSEEK_KEY)
    except keyring.errors.PasswordDeleteError:
        pass


# ── OpenRouter ─────────────────────────────────────────────────────────────────

def save_openrouter_key(key: str) -> None:
    keyring.set_password(_SERVICE, _OPENROUTER_KEY, key)


def load_openrouter_key() -> str | None:
    stored = keyring.get_password(_SERVICE, _OPENROUTER_KEY)
    if stored:
        return stored
    return os.environ.get("OPENROUTER_API_KEY")


def delete_openrouter_key() -> None:
    try:
        keyring.delete_password(_SERVICE, _OPENROUTER_KEY)
    except keyring.errors.PasswordDeleteError:
        pass
