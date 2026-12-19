from src.memory.conversation import Conversation, render_history


def test_history_keeps_recent_turns() -> None:
    conversation = Conversation(max_turns=2)
    for index in range(3):
        conversation.add("user", f"问题{index}")
        conversation.add("assistant", f"回答{index}")
    history = conversation.history()
    assert len(history) == 4
    assert history[0] == {"role": "user", "content": "问题1"}
    assert history[-1] == {"role": "assistant", "content": "回答2"}


def test_render_history_truncates_from_head() -> None:
    history = [
        {"role": "user", "content": "很长的问题" * 100},
        {"role": "assistant", "content": "很长的回答" * 100},
    ]
    text = render_history(history, max_chars=100)
    assert len(text) == 100
    assert text.startswith("……")


def test_invalid_role_rejected() -> None:
    conversation = Conversation()
    try:
        conversation.add("system", "x")
    except ValueError as exc:
        assert "不支持的角色" in str(exc)
    else:  # pragma: no cover - 正常不会走到这里
        raise AssertionError("应当拒绝 system 角色")


def test_clear() -> None:
    conversation = Conversation()
    conversation.add("user", "你好")
    conversation.clear()
    assert conversation.messages == []
