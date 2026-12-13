"""大模型调用层。

- 统一封装 DeepSeek（OpenAI 兼容）与 Mock 两种实现；
- 流式输出 + 指数退避重试 + 友好错误信息；
- 密钥只从 Settings 读取，绝不出现在日志里。
"""

from __future__ import annotations

import time
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any

from src.config import Settings


class LLMError(RuntimeError):
    """模型调用失败（网络、鉴权、限流、服务端错误等）。"""


@dataclass
class LLMResult:
    text: str
    model: str
    usage: dict[str, int] = field(default_factory=dict)


class BaseLLM:
    is_mock = False
    model = "base"

    def stream(self, messages: list[dict[str, str]], **kwargs: Any) -> Iterator[str]:
        raise NotImplementedError

    def complete(self, messages: list[dict[str, str]], **kwargs: Any) -> LLMResult:
        return LLMResult(
            text="".join(self.stream(messages, **kwargs)),
            model=self.model,
        )


class DeepSeekClient(BaseLLM):
    """DeepSeek Chat Completions 客户端。"""

    def __init__(self, settings: Settings) -> None:
        if not settings.api_key:
            raise LLMError(
                "缺少 DEEPSEEK_API_KEY：请在 .env 中配置，或设置 LLM_MOCK=1 以演示模式运行"
            )
        try:
            import openai
        except ImportError as exc:  # pragma: no cover - 依赖缺失时的兜底
            raise LLMError("缺少 openai 依赖，请先执行 pip install -r requirements.txt") from exc

        self.settings = settings
        self.model = settings.chat_model
        self._sdk = openai
        self._client = openai.OpenAI(
            api_key=settings.api_key,
            base_url=settings.base_url,
            timeout=settings.request_timeout,
            max_retries=0,
        )

    # ---- 对外接口 -------------------------------------------------
    def stream(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float | None = None,
        max_tokens: int | None = None,
        model: str | None = None,
    ) -> Iterator[str]:
        params = self._params(temperature, max_tokens, model)
        for attempt in range(self.settings.max_retries + 1):
            emitted = False
            try:
                stream = self._client.chat.completions.create(
                    messages=messages, stream=True, **params
                )
                for chunk in stream:
                    if not chunk.choices:
                        continue
                    content = chunk.choices[0].delta.content
                    if content:
                        emitted = True
                        yield content
                return
            except Exception as exc:  # noqa: BLE001 - 统一转换为 LLMError
                if emitted or attempt >= self.settings.max_retries or not self._retryable(exc):
                    raise LLMError(self._describe(exc)) from exc
                time.sleep(min(2**attempt, 8))

    def complete(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.0,
        max_tokens: int = 800,
        model: str | None = None,
    ) -> LLMResult:
        params = self._params(temperature, max_tokens, model)
        for attempt in range(self.settings.max_retries + 1):
            try:
                response = self._client.chat.completions.create(
                    messages=messages, stream=False, **params
                )
                choice = response.choices[0]
                usage: dict[str, int] = {}
                if response.usage is not None:
                    usage = {
                        "prompt_tokens": response.usage.prompt_tokens,
                        "completion_tokens": response.usage.completion_tokens,
                        "total_tokens": response.usage.total_tokens,
                    }
                return LLMResult(
                    text=choice.message.content or "",
                    model=params["model"],
                    usage=usage,
                )
            except Exception as exc:  # noqa: BLE001 - 统一转换为 LLMError
                if attempt >= self.settings.max_retries or not self._retryable(exc):
                    raise LLMError(self._describe(exc)) from exc
                time.sleep(min(2**attempt, 8))
        raise LLMError("模型调用失败：重试次数已用尽")

    # ---- 内部工具 -------------------------------------------------
    def _params(
        self,
        temperature: float | None,
        max_tokens: int | None,
        model: str | None,
    ) -> dict[str, Any]:
        return {
            "model": model or self.model,
            "temperature": (self.settings.temperature if temperature is None else temperature),
            "max_tokens": (self.settings.max_tokens if max_tokens is None else max_tokens),
        }

    def _retryable(self, exc: Exception) -> bool:
        status = getattr(exc, "status_code", None)
        if status in (408, 409, 429):
            return True
        if isinstance(status, int) and status >= 500:
            return True
        return isinstance(
            exc,
            (self._sdk.APIConnectionError, self._sdk.APITimeoutError),
        )

    @staticmethod
    def _describe(exc: Exception) -> str:
        status = getattr(exc, "status_code", None)
        hints = {
            401: "API Key 无效或已失效",
            402: "账户余额不足",
            429: "触发限流，请稍后重试",
        }
        if status in hints:
            return f"{hints[status]}（HTTP {status}）"
        if isinstance(status, int) and status >= 500:
            return f"DeepSeek 服务端错误（HTTP {status}），请稍后重试"
        text = " ".join(str(exc).split())
        return text[:300] or exc.__class__.__name__


class MockLLM(BaseLLM):
    """无 Key 演示模式：不发起网络请求，但完整走通流式与引用链路。"""

    is_mock = True
    model = "mock"

    def stream(
        self,
        messages: list[dict[str, str]],
        **kwargs: Any,
    ) -> Iterator[str]:
        # 只检查用户消息：system 里的格式示例也会出现 [S1]/[S2]，
        # 若一起匹配会导致 Mock 引用不存在的来源。
        prompt = "\n".join(
            item.get("content", "") for item in messages if item.get("role") == "user"
        )
        if "[S1]" in prompt:
            extra = "；[S2] 可作为交叉验证" if "[S2]" in prompt else ""
            text = (
                "（演示模式）根据检索到的资料，[S1] 与问题最相关"
                f"{extra}。当前未调用真实模型，配置 DEEPSEEK_API_KEY "
                "后将生成正式回答。"
            )
        else:
            text = "根据现有资料无法确定。"
        for start in range(0, len(text), 8):
            yield text[start : start + 8]

    def complete(
        self,
        messages: list[dict[str, str]],
        **kwargs: Any,
    ) -> LLMResult:
        prompt = next(
            (item.get("content", "") for item in reversed(messages) if item.get("role") == "user"),
            "",
        )
        if "【最新问题】" in prompt:
            prompt = prompt.split("【最新问题】", 1)[1]
        text = prompt.strip().splitlines()[0].strip() if prompt.strip() else ""
        return LLMResult(text=text, model=self.model)


def build_llm(settings: Settings) -> BaseLLM:
    if settings.mock:
        return MockLLM()
    return DeepSeekClient(settings)
