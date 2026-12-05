"""Discovery and path safety for GGUF model files.

The renderer never receives filesystem access: it sends a relative model name
from the catalogue and this module resolves it inside the configured directory.
"""

from __future__ import annotations

import re
from pathlib import Path

from app.ai.errors import ProviderModelMissingError
from app.ai.providers.base import ModelInfo
from app.core.errors import ProviderUnavailableError

MODEL_SUFFIX = ".gguf"
MAX_MODELS = 500
_QUANTIZATION = re.compile(
    r"(IQ\d+_[A-Z0-9_]+|Q\d+_K_[A-Z]+|Q\d+_K|Q\d+_\d+|BF16|F16|F32)",
    re.IGNORECASE,
)


def quantization_from_name(name: str) -> str | None:
    match = _QUANTIZATION.search(Path(name).name)
    return match.group(1).upper() if match else None


def resolve_models_dir(models_dir: str | Path | None) -> Path:
    if not models_dir:
        raise ProviderUnavailableError(
            "Choose a folder that contains GGUF models.",
            details={"field": "local_models_dir"},
        )
    root = Path(models_dir).expanduser().resolve()
    if not root.is_dir():
        raise ProviderUnavailableError(
            "The configured GGUF models folder does not exist.",
            details={"models_dir": str(root)},
        )
    return root


def discover_gguf_models(
    models_dir: str | Path | None,
    *,
    context_window: int,
) -> list[ModelInfo]:
    root = resolve_models_dir(models_dir)
    models: list[ModelInfo] = []
    for path in sorted(root.rglob("*")):
        if len(models) >= MAX_MODELS:
            break
        if path.is_symlink() or not path.is_file() or path.suffix.lower() != MODEL_SUFFIX:
            continue
        try:
            relative = path.relative_to(root).as_posix()
            size = path.stat().st_size
        except OSError:
            continue
        models.append(
            ModelInfo(
                name=relative,
                quantization=quantization_from_name(relative),
                size_bytes=size,
                context_window=context_window,
                capabilities=("chat", "json", "streaming"),
            )
        )
    return models


def resolve_model_path(models_dir: str | Path | None, model: str) -> Path:
    root = resolve_models_dir(models_dir)
    normalized = model.replace("\\", "/").lstrip("/")
    candidate = (root / normalized).resolve()
    if root != candidate and root not in candidate.parents:
        raise ProviderModelMissingError(
            "The selected GGUF model is outside the configured models folder.",
            details={"model": model},
        )
    if candidate.suffix.lower() != MODEL_SUFFIX or not candidate.is_file():
        raise ProviderModelMissingError(
            "The selected GGUF model file does not exist.",
            details={"model": model},
        )
    return candidate
