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
    # absolute() does not resolve symlinks or touch a network path.
    root = Path(models_dir).expanduser().absolute()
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
    stack: list[tuple[Path, int]] = [(root, 0)]

    while stack and not truncated:
        current, depth = stack.pop()
        try:
            with os.scandir(current) as listing:
                for entry in listing:
                    entries += 1
                    if entries > MAX_ENTRIES or time.monotonic() > deadline:
                        truncated = True
                        break
                    name = entry.name
                    try:
                        if entry.is_dir(follow_symlinks=False):
                            if depth < MAX_DEPTH and name.lower() not in _SKIP_DIRS:
                                stack.append((Path(entry.path), depth + 1))
                            continue
                        if not entry.is_file(follow_symlinks=False):
                            continue
                        if not name.lower().endswith(MODEL_SUFFIX):
                            continue
                        size = entry.stat(follow_symlinks=False).st_size
                    except OSError:
                        continue
                    relative = (Path(entry.path)).relative_to(root).as_posix()
                    models.append(
                        ModelInfo(
                            name=relative,
                            quantization=quantization_from_name(name),
                            size_bytes=size,
                            context_window=context_window,
                            capabilities=("chat", "json", "streaming"),
                        )
                    )
                    if len(models) >= MAX_MODELS:
                        truncated = True
                        break
        except OSError as exc:
            logger.warning("GGUF scan skipped %s: %s", current, exc)

    if truncated:
        logger.warning(
            "GGUF scan in %s stopped after %d entries and %d models",
            root,
            entries,
            len(models),
        )
    return sorted(models, key=lambda model: model.name)


def resolve_model_path(models_dir: str | Path | None, model: str) -> Path:
    root = resolve_models_dir(models_dir).resolve()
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
