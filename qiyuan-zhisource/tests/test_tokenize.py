from src.rag.tokenize import tokenize, tokenize_query


def test_chinese_bigrams_and_ascii_words() -> None:
    tokens = tokenize("DeepSeek API 返回 429")
    assert "deepseek" in tokens
    assert "api" in tokens
    assert "429" in tokens
    assert "返回" in tokens


def test_query_stopwords_are_removed() -> None:
    tokens = tokenize_query("今天天气怎么样")
    assert "怎么" not in tokens
    assert "天气" in tokens


def test_query_keeps_domain_terms() -> None:
    tokens = tokenize_query("RRF 公式里的 k 一般取多少？")
    assert "rrf" in tokens
    assert "公式" in tokens
    assert "多少" not in tokens
