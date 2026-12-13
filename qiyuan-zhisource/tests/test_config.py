from src.config import Settings


def test_mock_mode_by_default_without_key() -> None:
    settings = Settings.load(env={})
    assert settings.mock is True
    assert settings.api_key == ""


def test_real_mode_when_key_present() -> None:
    settings = Settings.load(env={"DEEPSEEK_API_KEY": "sk-test"})
    assert settings.mock is False
    assert settings.api_key == "sk-test"


def test_explicit_mock_switch() -> None:
    settings = Settings.load(env={"DEEPSEEK_API_KEY": "sk-test", "LLM_MOCK": "1"})
    assert settings.mock is True


def test_prompt_overrides_are_parsed() -> None:
    settings = Settings.load(env={"PROMPT_OVERRIDES": "rag_answer=v1, query_rewrite=v2"})
    assert settings.prompt_overrides == {
        "rag_answer": "v1",
        "query_rewrite": "v2",
    }


def test_invalid_numbers_fall_back_to_defaults() -> None:
    settings = Settings.load(env={"TOP_K": "abc", "LLM_TEMPERATURE": ""})
    assert settings.top_k == 5
    assert settings.temperature == 0.2
