"""Windows CUDA DLL injection, strict CUDA enforcement, and VRAM telemetry."""

from __future__ import annotations

import gc
import os
import site
import sys
from typing import Any

_DLL_INJECTED = False


def ensure_cuda_dlls() -> list[str]:
    """Register torch/lib and nvidia/*/bin on Windows before importing ctranslate2/faster_whisper."""
    global _DLL_INJECTED
    added: list[str] = []
    if sys.platform != "win32" or _DLL_INJECTED:
        return added

    packages_dirs = list(site.getsitepackages())
    if site.ENABLE_USER_SITE:
        packages_dirs.append(site.getusersitepackages())

    try:
        import torch

        if torch.cuda.is_available():
            # Warm up PyTorch's cu130 cuDNN DLLs before injecting cu12 nvidia/*/bin for ctranslate2.
            _ = torch.nn.functional.conv2d(
                torch.zeros(1, 1, 8, 8, device="cuda"),
                torch.zeros(1, 1, 3, 3, device="cuda"),
            )
        torch_lib_path = os.path.join(os.path.dirname(torch.__file__), "lib")
        if os.path.exists(torch_lib_path):
            os.add_dll_directory(torch_lib_path)
            if torch_lib_path not in os.environ.get("PATH", ""):
                os.environ["PATH"] = torch_lib_path + os.pathsep + os.environ.get("PATH", "")
            added.append(torch_lib_path)
    except Exception:
        pass

    for base in set(packages_dirs):
        if not base or not os.path.exists(base):
            continue
        nvidia_path = os.path.join(base, "nvidia")
        if os.path.exists(nvidia_path):
            for subfolder in os.listdir(nvidia_path):
                bin_path = os.path.join(nvidia_path, subfolder, "bin")
                if os.path.exists(bin_path):
                    try:
                        os.add_dll_directory(bin_path)
                        if bin_path not in os.environ.get("PATH", ""):
                            os.environ["PATH"] = bin_path + os.pathsep + os.environ.get("PATH", "")
                        added.append(bin_path)
                    except Exception:
                        pass

    _DLL_INJECTED = True
    return added


def require_cuda() -> dict[str, Any]:
    """Ensure CUDA is available; never silently fall back to CPU."""
    ensure_cuda_dlls()
    import torch

    if not torch.cuda.is_available():
        raise RuntimeError(
            "CUDA is required for ASR inference but torch.cuda.is_available() is False. "
            "No silent CPU fallback is permitted."
        )
    props = torch.cuda.get_device_properties(0)
    return {
        "device": "cuda:0",
        "gpu_name": torch.cuda.get_device_name(0),
        "total_vram_mb": round(props.total_memory / (1024 * 1024), 2),
        "torch_version": torch.__version__,
    }


def reset_peak_vram() -> None:
    """Reset CUDA peak memory stats if CUDA is available."""
    import torch

    if torch.cuda.is_available():
        torch.cuda.reset_peak_memory_stats(0)


def get_vram_stats() -> dict[str, float]:
    """Return current and peak VRAM usage in MB."""
    import torch

    if not torch.cuda.is_available():
        return {"allocated_mb": 0.0, "peak_mb": 0.0}
    return {
        "allocated_mb": round(torch.cuda.memory_allocated(0) / (1024 * 1024), 2),
        "peak_mb": round(torch.cuda.max_memory_allocated(0) / (1024 * 1024), 2),
    }


def free_cuda_memory() -> None:
    """Release cached CUDA memory between sequential model loads."""
    gc.collect()
    try:
        import torch

        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    except Exception:
        pass
