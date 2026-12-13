"""Prompt 模板注册表。

设计要点：
- 每个 Prompt 带 name/version，可被环境变量 ``PROMPT_OVERRIDES`` 灰度切换；
- 渲染时强制校验变量，避免运行期出现「空上下文」这类静默错误；
- Prompt 是代码资产：改动应走 PR，并用评测集验证效果。
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_VAR = re.compile(r"\{\{(\w+)\}\}")


class PromptError(ValueError):
    """Prompt 不存在、版本不存在或变量缺失。"""


@dataclass(frozen=True)
class PromptTemplate:
    name: str
    version: str
    system: str
    user: str
    description: str = ""

    @property
    def required_vars(self) -> tuple[str, ...]:
        return tuple(sorted(set(_VAR.findall(self.system + self.user))))


@dataclass(frozen=True)
class RenderedPrompt:
    name: str
    version: str
    messages: list[dict[str, str]]


def _render_text(text: str, values: dict[str, object], *, where: str) -> str:
    missing = sorted(set(_VAR.findall(text)) - set(values))
    if missing:
        raise PromptError(f"{where} 缺少变量: {', '.join(missing)}")
    return _VAR.sub(lambda match: str(values[match.group(1)]), text)


class PromptRegistry:
    """按 name 管理多个版本，默认取最后注册的版本（即最新版）。"""

    def __init__(self, templates: list[PromptTemplate] | None = None) -> None:
        self._items: dict[str, list[PromptTemplate]] = {}
        for template in templates or []:
            self.register(template)

    def register(self, template: PromptTemplate) -> None:
        versions = self._items.setdefault(template.name, [])
        if any(item.version == template.version for item in versions):
            raise PromptError(f"Prompt {template.name}@{template.version} 重复注册")
        versions.append(template)

    def versions(self, name: str) -> list[str]:
        return [item.version for item in self._items.get(name, [])]

    def get(self, name: str, version: str | None = None) -> PromptTemplate:
        versions = self._items.get(name)
        if not versions:
            raise PromptError(f"未注册的 Prompt: {name}")
        if version in (None, "", "latest"):
            return versions[-1]
        for item in versions:
            if item.version == version:
                return item
        available = ", ".join(item.version for item in versions)
        raise PromptError(f"Prompt {name} 没有版本 {version}，可用版本: {available}")

    def render(self, name: str, version: str | None = None, **values: object) -> RenderedPrompt:
        template = self.get(name, version)
        system = _render_text(template.system, values, where=f"{name}@{template.version}.system")
        user = _render_text(template.user, values, where=f"{name}@{template.version}.user")
        return RenderedPrompt(
            name=template.name,
            version=template.version,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        )


_RAG_SYSTEM_V1 = """你是知识库问答助手。
请根据用户提供的【参考资料】回答问题；如果资料中没有答案，请直接说明，不要编造。"""

_RAG_USER_V1 = """【参考资料】
{{context}}

【问题】
{{question}}"""

_RAG_SYSTEM_V2 = """你是「启元·知源」的知识溯源助手，唯一知识来源是用户消息中的【参考资料】。

必须遵守的规则：
1. 只使用【参考资料】中的信息作答，不得用模型自身记忆补充事实。
2. 每个关键结论后标注来源编号，格式如 [S1]、[S2]；编号必须真实存在。
3. 资料不足时，明确回答「根据现有资料无法确定」，并说明还缺什么信息。
4. 不得编造数字、人名、日期、链接或结论。
5. 用简体中文作答：先给结论，再列依据，控制在 300 字以内。"""

_RAG_USER_V2 = """【对话历史】
{{history}}

【参考资料】
{{context}}

【问题】
{{question}}

请基于【参考资料】作答，并在关键结论后标注来源："""

_REWRITE_SYSTEM = """你是检索查询改写器。
根据对话历史，把用户的最新问题改写成一条不依赖上下文、适合知识库检索的独立查询。
要求：只输出改写后的查询，不要解释；保留专有名词和数字；如果问题已经独立，原样输出。"""

_REWRITE_USER = """【对话历史】
{{history}}

【最新问题】
{{question}}"""


REGISTRY = PromptRegistry(
    [
        PromptTemplate(
            name="rag_answer",
            version="v1",
            system=_RAG_SYSTEM_V1,
            user=_RAG_USER_V1,
            description="基础问答，仅要求不编造，不强制引用。",
        ),
        PromptTemplate(
            name="rag_answer",
            version="v2",
            system=_RAG_SYSTEM_V2,
            user=_RAG_USER_V2,
            description="强制引用 + 资料不足时拒答，作为默认版本。",
        ),
        PromptTemplate(
            name="query_rewrite",
            version="v1",
            system=_REWRITE_SYSTEM,
            user=_REWRITE_USER,
            description="多轮对话中的指代消解式查询改写。",
        ),
    ]
)
