"""模型客户端的集成测试：用本地假 API 验证流式、重试与错误映射。

不访问外网，也不需要真实 Key；CI 可直接运行。
"""

from __future__ import annotations

import json
import threading
from collections import defaultdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from src.config import Settings
from src.llm.client import DeepSeekClient, LLMError

CALLS: dict[str, int] = defaultdict(int)


class _FakeHandler(BaseHTTPRequestHandler):
    def log_message(self, *args: object) -> None:  # noqa: D102 - 静默测试日志
        return

    def do_POST(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler 约定
        length = int(self.headers.get("Content-Length", "0"))
        body = json.loads(self.rfile.read(length) or b"{}")

        if "/retry" in self.path:
            CALLS["retry"] += 1
            if CALLS["retry"] == 1:
                self._json(429, {"error": {"message": "rate limit"}})
                return
        if "/unauthorized" in self.path:
            CALLS["unauthorized"] += 1
            self._json(401, {"error": {"message": "bad key"}})
            return

        if body.get("stream"):
            self._stream()
            return
        self._json(
            200,
            {
                "id": "chatcmpl-test",
                "object": "chat.completion",
                "created": 0,
                "model": "deepseek-chat",
                "choices": [
                    {
                        "index": 0,
                        "message": {
                            "role": "assistant",
                            "content": "完整回答",
                        },
                        "finish_reason": "stop",
                    }
                ],
                "usage": {
                    "prompt_tokens": 3,
                    "completion_tokens": 4,
                    "total_tokens": 7,
                },
            },
        )

    def _json(self, status: int, data: dict) -> None:
        payload = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def _stream(self) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        for text in ("你好", "，", "世界"):
            chunk = {
                "id": "chatcmpl-test",
                "object": "chat.completion.chunk",
                "created": 0,
                "model": "deepseek-chat",
                "choices": [
                    {
                        "index": 0,
                        "delta": {"content": text},
                        "finish_reason": None,
                    }
                ],
            }
            line = f"data: {json.dumps(chunk, ensure_ascii=False)}\n\n"
            self.wfile.write(line.encode("utf-8"))
            self.wfile.flush()
        self.wfile.write(b"data: [DONE]\n\n")
        self.wfile.flush()


@pytest.fixture(scope="module")
def api_base() -> str:
    server = ThreadingHTTPServer(("127.0.0.1", 0), _FakeHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def make_client(api_base: str, path: str = "", retries: int = 2) -> DeepSeekClient:
    return DeepSeekClient(
        Settings(
            api_key="sk-test",
            base_url=api_base + path,
            mock=False,
            max_retries=retries,
            request_timeout=10,
        )
    )


MESSAGES = [{"role": "user", "content": "你好"}]


def test_stream_and_complete(api_base: str) -> None:
    client = make_client(api_base)
    assert "".join(client.stream(MESSAGES)) == "你好，世界"

    result = client.complete(MESSAGES)
    assert result.text == "完整回答"
    assert result.usage["total_tokens"] == 7


def test_retry_on_429_then_success(api_base: str) -> None:
    CALLS.clear()
    result = make_client(api_base, "/retry").complete(MESSAGES)
    assert result.text == "完整回答"
    assert CALLS["retry"] == 2


def test_401_is_not_retried(api_base: str) -> None:
    CALLS.clear()
    with pytest.raises(LLMError, match="API Key 无效"):
        make_client(api_base, "/unauthorized").complete(MESSAGES)
    assert CALLS["unauthorized"] == 1
