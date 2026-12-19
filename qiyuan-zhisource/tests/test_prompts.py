import pytest

from src.llm.prompts import REGISTRY, PromptError, PromptRegistry, PromptTemplate


def test_latest_version_is_v2() -> None:
    assert REGISTRY.versions("rag_answer") == ["v1", "v2"]
    assert REGISTRY.get("rag_answer").version == "v2"


def test_render_produces_system_and_user_messages() -> None:
    rendered = REGISTRY.render(
        "rag_answer",
        context="[S1] 示例资料",
        question="示例问题",
        history="（无）",
    )
    assert rendered.name == "rag_answer"
    assert rendered.version == "v2"
    assert [message["role"] for message in rendered.messages] == [
        "system",
        "user",
    ]
    assert "示例资料" in rendered.messages[1]["content"]


def test_missing_variable_raises() -> None:
    with pytest.raises(PromptError, match="缺少变量"):
        REGISTRY.render("rag_answer", context="只有上下文")


def test_version_can_be_pinned() -> None:
    assert REGISTRY.get("rag_answer", "v1").version == "v1"
    with pytest.raises(PromptError, match="没有版本"):
        REGISTRY.get("rag_answer", "v9")


def test_duplicate_registration_raises() -> None:
    registry = PromptRegistry()
    template = PromptTemplate(
        name="demo",
        version="v1",
        system="system",
        user="{{question}}",
    )
    registry.register(template)
    with pytest.raises(PromptError, match="重复注册"):
        registry.register(template)
