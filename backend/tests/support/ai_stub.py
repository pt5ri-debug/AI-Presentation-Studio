"""A real loopback HTTP server used by the AI adapter tests.

The tests exercise the adapters over actual sockets instead of monkeypatching
``httpx``: request bodies, headers, status codes, delays and streaming chunks all
behave the way a provider would.
"""

from __future__ import annotations

import json
import threading
import time
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any


@dataclass
class StubResponse:
    status: int = 200
    body: Any = None
    raw: str | None = None
    headers: dict[str, str] = field(default_factory=dict)
    delay: float = 0.0
    lines: list[str] | None = None
    line_delay: float = 0.0


@dataclass
class RecordedRequest:
    method: str
    path: str
    headers: dict[str, str]
    body: Any


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args: object) -> None:  # silence stderr noise
        return

    def _dispatch(self) -> None:
        stub: StubServer = self.server.stub  # type: ignore[attr-defined]
        length = int(self.headers.get("content-length") or 0)
        raw_body = self.rfile.read(length) if length else b""
        try:
            body: Any = json.loads(raw_body) if raw_body else None
        except json.JSONDecodeError:
            body = raw_body.decode("utf-8", "replace")
        stub.requests.append(
            RecordedRequest(
                method=self.command,
                path=self.path,
                headers={key.lower(): value for key, value in self.headers.items()},
                body=body,
            )
        )
        response = stub.lookup(self.command, self.path)
        if response.delay:
            time.sleep(response.delay)

        if response.lines is not None:
            self.send_response(response.status)
            self.send_header("content-type", "application/x-ndjson")
            self.send_header("connection", "close")
            self.end_headers()
            for line in response.lines:
                self.wfile.write((line + "\n").encode("utf-8"))
                self.wfile.flush()
                if response.line_delay:
                    time.sleep(response.line_delay)
            self.close_connection = True
            return

        payload = response.raw if response.raw is not None else json.dumps(response.body or {})
        encoded = payload.encode("utf-8")
        self.send_response(response.status)
        self.send_header(
            "content-type",
            response.headers.get("content-type", "application/json"),
        )
        for key, value in response.headers.items():
            if key.lower() != "content-type":
                self.send_header(key, value)
        self.send_header("content-length", str(len(encoded)))
        self.send_header("connection", "close")
        self.end_headers()
        self.wfile.write(encoded)
        self.close_connection = True

    do_GET = _dispatch
    do_POST = _dispatch
    do_PUT = _dispatch
    do_DELETE = _dispatch


class _Sequence:
    def __init__(self, responses: list[StubResponse]) -> None:
        self.responses = responses
        self.index = 0

    def next(self) -> StubResponse:
        response = self.responses[min(self.index, len(self.responses) - 1)]
        self.index += 1
        return response


class StubServer:
    def __init__(self) -> None:
        self.routes: dict[tuple[str, str], StubResponse] = {}
        self.requests: list[RecordedRequest] = []
        self._server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        self._server.stub = self  # type: ignore[attr-defined]
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()

    @property
    def base_url(self) -> str:
        host, port = self._server.server_address[:2]
        return f"http://{host}:{port}"

    def add(
        self, method: str, path: str, response: StubResponse | None = None, **kwargs: Any
    ) -> None:
        self.routes[(method.upper(), path)] = response or StubResponse(**kwargs)

    def add_sequence(self, method: str, path: str, responses: list[StubResponse]) -> None:
        """Queue responses; the last one repeats once the queue is drained."""
        self.routes[(method.upper(), path)] = _Sequence(responses)

    def lookup(self, method: str, path: str) -> StubResponse:
        route = self.routes.get((method.upper(), path))
        if isinstance(route, _Sequence):
            return route.next()
        if route is not None:
            return route
        for (route_method, route_path), response in self.routes.items():
            if (
                route_method == method.upper()
                and route_path.endswith("*")
                and path.startswith(route_path[:-1])
            ):
                return response
        return StubResponse(status=404, body={"error": "not found"})

    def count(self, method: str | None = None) -> int:
        if method is None:
            return len(self.requests)
        return sum(1 for request in self.requests if request.method == method.upper())

    def close(self) -> None:
        self._server.shutdown()
        self._server.server_close()


def ollama_tags(*models: str) -> dict[str, Any]:
    return {
        "models": [
            {
                "name": name,
                "model": name,
                "size": 4_661_224_676,
                "details": {
                    "family": "llama",
                    "parameter_size": "8.0B",
                    "quantization_level": "Q4_K_M",
                },
            }
            for name in models
        ]
    }


def ollama_chat(text: str, *, prompt_tokens: int = 12, eval_tokens: int = 34) -> dict[str, Any]:
    return {
        "model": "llama3.1:8b",
        "message": {"role": "assistant", "content": text},
        "done": True,
        "prompt_eval_count": prompt_tokens,
        "eval_count": eval_tokens,
    }


def openai_chat(
    text: str, *, prompt_tokens: int = 10, completion_tokens: int = 20
) -> dict[str, Any]:
    return {
        "id": "chatcmpl-test",
        "model": "gpt-4o-mini",
        "choices": [{"index": 0, "message": {"role": "assistant", "content": text}}],
        "usage": {
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": prompt_tokens + completion_tokens,
        },
    }
