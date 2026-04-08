"""
Detect available compute backend for Faster-Whisper.
Priority: CUDA > CPU-int8 (Apple Silicon / Intel fallback)
"""
import platform
import subprocess


def detect_device() -> tuple[str, str]:
    """
    Returns (device, compute_type) for faster-whisper.

    On Apple Silicon macOS, faster-whisper runs on CPU with int8
    quantization — still very fast thanks to the M-series Neural Engine.
    CUDA is used automatically when an NVIDIA GPU is present (Linux/Windows).
    """
    # Check for CUDA
    try:
        import torch
        if torch.cuda.is_available():
            return "cuda", "float16"
    except ImportError:
        pass

    # Apple Silicon — cpu + int8 is the recommended path
    if platform.system() == "Darwin" and platform.machine() == "arm64":
        return "cpu", "int8"

    # Intel / generic CPU fallback
    return "cpu", "int8"


def get_device_label() -> str:
    """Human-readable label for display in the GUI."""
    device, compute_type = detect_device()
    if device == "cuda":
        try:
            import torch
            name = torch.cuda.get_device_name(0)
            return f"CUDA — {name} ({compute_type})"
        except Exception:
            return f"CUDA ({compute_type})"
    if platform.system() == "Darwin" and platform.machine() == "arm64":
        chip = _get_apple_chip_name()
        return f"Apple Silicon ({chip}) — CPU int8"
    return "CPU — int8"


def _get_apple_chip_name() -> str:
    try:
        result = subprocess.run(
            ["sysctl", "-n", "machdep.cpu.brand_string"],
            capture_output=True, text=True, timeout=3
        )
        return result.stdout.strip() or "M-series"
    except Exception:
        return "M-series"
