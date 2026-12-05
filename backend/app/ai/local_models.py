"""Discovery and path safety for GGUF model files.

The renderer never receives filesystem access: it sends a relative model name
from the catalogue and this module resolves it inside the configured directory.
"""

from __future__ import annotations

import logging
import os
import re
import time
from pathlib import Path

from app.ai.errors import ProviderModelMissingError
from app.ai.providers.base import ModelInfo
from app.core.errors import ProviderUnavailableError

logger = logging.getLogger(__name__)

MODEL_SUFFIX = ".gguf"
MAX_MODELS = 500
MAX_DEPTH = 10
MAX_ENTRIES = 50_000
SCAN_BUDGET_SECONDS = 8.0
_SKIP_DIRS = frozenset(
    name.lower()
    for name in (
        "$RECYCLE.BIN",
        "System Volume Information",
        "AppData",
        "Windows",
        "Program Files",
        "Program Files (x86)",
        "node_modules",
        ".git",
        ".venv",
        "venv",
        "__pycache__",
        "site-packages",
    )
)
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
    """Find GGUF files without loading an unbounded directory tree into memory.

    A user can accidentally pick a drive root or a folder such as Documents.
    Walking and sorting every path there can exhaust memory or block long
    enough for the renderer to time out, so traversal is pruned and bounded.
    """
    root = resolve_models_dir(models_dir)
    deadline = time.monotonic() + SCAN_BUDGET_SECONDS
    models: list[ModelInfo] = []
    entries = 0
    truncated = False

    try:
        for current, dirs, files in os.walk(root, followlinks=False):
            if time.monotonic() > deadline:
                truncated = True
                break
            depth = len(Path(current).relative_to(root).parts)
            dirs[:] = [name for name in dirs if name.lower() not in _SKIP_DIRS]
            if depth >= MAX_DEPTH:
                dirs.clear()

            for name in files:
                entries += 1
                if entries > MAX_ENTRIES or time.monotonic() > deadline:
                    truncated = True
                    break
                if not name.lower().endswith(MODEL_SUFFIX):
                    continue
                path = Path(current) / name
                try:
                    if path.is_symlink() or not path.is_file():
                        continue
                    size = path.stat().st_size
                except OSError:
                    continue
                models.append(
                    ModelInfo(
                        name=path.relative_to(root).as_posix(),
                        quantization=quantization_from_name(name),
                        size_bytes=size,
                        context_window=context_window,
                        capabilities=("chat", "json", "streaming"),
                    )
                )
                if len(models) >= MAX_MODELS:
                    truncated = True
                    break
            if truncated:
                break
    except OSError as exc:
        logger.warning("GGUF scan stopped at %s: %s", root, exc)

    if truncated:
        logger.warning(
            "GGUF scan in %s stopped after %d entries and %d models",
            root,
            entries,
            len(models),
        )
    return sorted(models, key=lambda model: model.name)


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
