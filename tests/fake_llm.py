"""A tiny OpenAI-compatible HTTP server for tests and the mock eval mode.

It speaks just enough of ``POST /v1/chat/completions`` for the real transport code (OpenAI SDK, headers,
timeouts, status mapping) to run end to end without a paid provider. Everything it returns is synthetic.
"""

from __future__ import annotations

import json
import threading
import time
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Callable, Dict, List, Optional


@dataclass
class Reply:
    status: int = 200
    content: Optional[str] = None  # assistant message content (a JSON string for a normal reply)
    usage: tuple = (40, 12)  # prompt, completion tokens
    reasoning_tokens: int = 0  # reported inside completion tokens, like the real API
    cached_tokens: int = 0  # reported inside prompt tokens
    headers: Dict[str, str] = field(default_factory=dict)
    delay: float = 0.0
    error_text: str = "synthetic error"


Responder = Callable[[Dict[str, Any]], Reply]


class FakeProvider:
    """Records every request (body and Authorization header) and answers via ``responder``."""

    def __init__(self, responder: Optional[Responder] = None):
        self.responder: Responder = responder or (lambda req: Reply(content="{}"))
        self.requests: List[Dict[str, Any]] = []
        self._lock = threading.Lock()
        provider = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args, **kwargs):  # quiet
                return

            def do_POST(self):  # noqa: N802
                length = int(self.headers.get("Content-Length") or 0)
                try:
                    body = json.loads(self.rfile.read(length) or b"{}")
                except ValueError:
                    body = {}
                record = {
                    "path": self.path,
                    "authorization": self.headers.get("Authorization"),
                    "subscription_key": self.headers.get("api-subscription-key"),
                    "body": body,
                }
                with provider._lock:
                    provider.requests.append(record)
                reply = provider.responder(body)
                if reply.delay:
                    time.sleep(reply.delay)
                try:
                    if reply.status != 200:
                        payload = json.dumps(
                            {"error": {"message": reply.error_text, "type": "synthetic", "code": "synthetic"}}
                        ).encode()
                    else:
                        payload = json.dumps(
                            {
                                "id": "chatcmpl-synthetic",
                                "object": "chat.completion",
                                "created": 0,
                                "model": body.get("model", "synthetic"),
                                "choices": [
                                    {
                                        "index": 0,
                                        "message": {"role": "assistant", "content": reply.content or ""},
                                        "finish_reason": "stop",
                                    }
                                ],
                                "usage": {
                                    "prompt_tokens": reply.usage[0],
                                    "completion_tokens": reply.usage[1],
                                    "total_tokens": reply.usage[0] + reply.usage[1],
                                    "completion_tokens_details": {"reasoning_tokens": reply.reasoning_tokens},
                                    "prompt_tokens_details": {"cached_tokens": reply.cached_tokens},
                                },
                            }
                        ).encode()
                    self.send_response(reply.status)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(payload)))
                    for key, value in reply.headers.items():
                        self.send_header(key, value)
                    self.end_headers()
                    self.wfile.write(payload)
                except (BrokenPipeError, ConnectionResetError):
                    pass  # the client gave up (timeout test)

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self._server.daemon_threads = True
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self._server.server_address[1]}/v1"

    def start(self) -> "FakeProvider":
        self._thread.start()
        return self

    def stop(self) -> None:
        self._server.shutdown()
        self._server.server_close()

    def env(self, **extra: str) -> Dict[str, str]:
        """Environment that points Shift's provider layer at this server."""
        env = {
            "SHIFT_LLM_PROVIDER": "openai_compatible",
            "SHIFT_LLM_BASE_URL": self.base_url,
            "SHIFT_LLM_MODEL": "synthetic-model",
            "SHIFT_LLM_API_KEY": "synthetic-test-key-0123456789",
            "SHIFT_LLM_TIMEOUT_SECONDS": "2",
            "SHIFT_LLM_MAX_RETRIES": "1",
        }
        env.update(extra)
        return env


def json_reply(obj: Dict[str, Any], **kwargs: Any) -> Reply:
    return Reply(content=json.dumps(obj), **kwargs)
