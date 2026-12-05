"""A deterministic llama-cpp-python stand-in for backend tests.

The real package needs a multi-gigabyte GGUF file and a native build. Tests
exercise the adapter's real control flow while the native completion call is
replaced by this small in-process module.
"""

from __future__ import annotations

import sys
import time
import types
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.domain.schemas.ai import AIProviderUpdate, AISettingsUpdate
from app.services.ai import AIService
from fastapi.testclient import TestClient


@dataclass
class Reply:
    text: str = ""
    delay: float = 0.0
    error: Exception | None = None
    reasoning_content: str | None = None
    finish_reason: str = "stop"
    stream_delay: float = 0.0


class NativeLlama:
    def __init__(self, models_dir: Path) -> None:
        self.models_dir = models_dir
        self.models_dir.mkdir(parents=True, exist_ok=True)
        self.replies: deque[Reply] = deque()
        self.requests: list[dict[str, Any]] = []
        self.loaded: list[dict[str, Any]] = []
        self.reject_response_format = False

    def add_model(self, name: str = "test-model.gguf", payload: bytes = b"GGUF") -> Path:
        path = self.models_dir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(payload)
        return path

    def respond(self, text: str, *, delay: float = 0.0, stream_delay: float = 0.0) -> None:
        self.replies.append(Reply(text=text, delay=delay, stream_delay=stream_delay))

    def fail(self, error: Exception | None = None, *, delay: float = 0.0) -> None:
        self.replies.append(Reply(delay=delay, error=error or RuntimeError("native failure")))

    def respond_reasoning_only(self, reasoning: str = "thinking", *, finish_reason: str = "length"):
        self.replies.append(Reply(reasoning_content=reasoning, finish_reason=finish_reason))

    def install(self, monkeypatch: Any) -> None:
        native = self

        class FakeLlama:
            def __init__(self, **kwargs: Any) -> None:
                self.kwargs = kwargs
                native.loaded.append(kwargs)

            def create_chat_completion(
                self,
                *,
                messages: list[dict[str, str]],
                temperature: float,
                max_tokens: int,
                stream: bool = False,
                response_format: dict[str, Any] | None = None,
            ) -> Any:
                native.requests.append(
                    {
                        "messages": messages,
                        "temperature": temperature,
                        "max_tokens": max_tokens,
                        "stream": stream,
                        "response_format": response_format,
                        "model_path": self.kwargs.get("model_path"),
                    }
                )
                if response_format is not None and native.reject_response_format:
                    native.reject_response_format = False
                    raise ValueError("response_format is not supported by this runtime")
                reply = native.replies.popleft() if native.replies else Reply("test response")
                if reply.delay:
                    time.sleep(reply.delay)
                if reply.error is not None:
                    raise reply.error
                if stream:
                    return self._stream(reply)
                message: dict[str, Any] = {"role": "assistant", "content": reply.text}
                if reply.reasoning_content is not None:
                    message["reasoning_content"] = reply.reasoning_content
                return {
                    "model": Path(str(self.kwargs.get("model_path", ""))).name,
                    "choices": [{"message": message, "finish_reason": reply.finish_reason}],
                    "usage": {
                        "prompt_tokens": 12,
                        "completion_tokens": 34,
                        "total_tokens": 46,
                    },
                }

            def create_completion(
                self,
                *,
                prompt: str,
                temperature: float,
                max_tokens: int,
                stream: bool = False,
            ) -> Any:
                native.requests.append(
                    {
                        "prompt": prompt,
                        "temperature": temperature,
                        "max_tokens": max_tokens,
                        "stream": stream,
                        "plain": True,
                    }
                )
                reply = native.replies.popleft() if native.replies else Reply("test response")
                if reply.delay:
                    time.sleep(reply.delay)
                if reply.error is not None:
                    raise reply.error
                if stream:
                    return self._stream_plain(reply)
                return {
                    "choices": [{"text": reply.text, "finish_reason": reply.finish_reason}],
                    "usage": {
                        "prompt_tokens": 12,
                        "completion_tokens": 34,
                        "total_tokens": 46,
                    },
                }

            def _stream(self, reply: Reply) -> Any:
                words = reply.text.split(" ")
                for index, word in enumerate(words):
                    if reply.stream_delay:
                        time.sleep(reply.stream_delay)
                    if word:
                        suffix = " " if index < len(words) - 1 else ""
                        yield {"choices": [{"delta": {"content": f"{word}{suffix}"}}]}
                if reply.reasoning_content:
                    yield {"choices": [{"delta": {"reasoning_content": reply.reasoning_content}}]}
                yield {
                    "choices": [{"delta": {}, "finish_reason": reply.finish_reason}],
                    "usage": {
                        "prompt_tokens": 12,
                        "completion_tokens": 34,
                        "total_tokens": 46,
                    },
                }

            def _stream_plain(self, reply: Reply) -> Any:
                words = reply.text.split(" ")
                for index, word in enumerate(words):
                    if reply.stream_delay:
                        time.sleep(reply.stream_delay)
                    if word:
                        suffix = " " if index < len(words) - 1 else ""
                        yield {"choices": [{"text": f"{word}{suffix}"}]}
                yield {
                    "choices": [{"text": "", "finish_reason": reply.finish_reason}],
                    "usage": {
                        "prompt_tokens": 12,
                        "completion_tokens": 34,
                        "total_tokens": 46,
                    },
                }

            def close(self) -> None:
                return None

        module = types.ModuleType("llama_cpp")
        module.__version__ = "test"
        module.Llama = FakeLlama
        monkeypatch.setitem(sys.modules, "llama_cpp", module)


def local_provider_id(api: TestClient) -> str:
    providers = api.get("/api/v1/ai/providers").json()["items"]
    return next(item["id"] for item in providers if item["kind"] == "llama_cpp")


def configure_native_api(
    api: TestClient,
    native: NativeLlama,
    *,
    model: str = "test-model.gguf",
    max_retries: int = 0,
) -> str:
    response = api.put(
        "/api/v1/ai/settings",
        json={"local_models_dir": str(native.models_dir)},
    )
    assert response.status_code == 200, response.text
    scanned = api.post("/api/v1/ai/local/refresh")
    assert scanned.status_code == 200, scanned.text
    provider_id = local_provider_id(api)
    response = api.put(
        f"/api/v1/ai/providers/{provider_id}",
        json={"default_model": model, "max_retries": max_retries},
    )
    assert response.status_code == 200, response.text
    return provider_id


def configure_native_service(
    service: AIService,
    native: NativeLlama,
    *,
    model: str = "test-model.gguf",
    max_retries: int = 0,
) -> str:
    service.update_settings(AISettingsUpdate(local_models_dir=str(native.models_dir)))
    service._refresh_local_models()
    provider = next(item for item in service.list_providers().items if item.kind == "llama_cpp")
    service.update_provider(
        provider.id,
        AIProviderUpdate(default_model=model, max_retries=max_retries),
    )
    return provider.id
