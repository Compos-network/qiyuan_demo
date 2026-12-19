"""对话上下文管理。

只保留最近 N 轮对话，并按字符预算裁剪，防止上下文无限膨胀推高成本。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class Message:
    role: str
    content: str
    meta: dict[str, Any] = field(default_factory=dict)


class Conversation:
    def __init__(self, max_turns: int = 4, max_chars: int = 1200) -> None:
        self.max_turns = max_turns
        self.max_chars = max_chars
        self.messages: list[Message] = []

    def add(
        self,
        role: str,
        content: str,
        meta: dict[str, Any] | None = None,
    ) -> Message:
        if role not in ("user", "assistant"):
            raise ValueError(f"不支持的角色: {role}")
        message = Message(role=role, content=content, meta=meta or {})
        self.messages.append(message)
        return message

    def history(self, max_turns: int | None = None) -> list[dict[str, str]]:
        keep = (max_turns or self.max_turns) * 2
        recent = self.messages[-keep:] if keep > 0 else []
        return [
            {"role": message.role, "content": message.content}
            for message in recent
            if message.role in ("user", "assistant")
        ]

    def clear(self) -> None:
        self.messages.clear()


def render_history(
    history: list[dict[str, str]] | None,
    *,
    max_chars: int = 1200,
) -> str:
    """把历史消息渲染成 Prompt 中的纯文本，超长时从头部截断。"""
    if not history:
        return ""
    lines: list[str] = []
    for message in history:
        role = "用户" if message.get("role") == "user" else "助手"
        content = " ".join(message.get("content", "").split())
        if content:
            lines.append(f"{role}：{content}")
    text = "\n".join(lines)
    if len(text) > max_chars:
        text = "……" + text[-(max_chars - 2) :]
    return text
