"""轻量中文分词：ASCII 词 + 汉字二元组。

不引入 jieba 等重型依赖，保证 Demo 在任何机器上零下载运行。
BM25 与哈希向量共用同一套 tokenizer，避免「检索器 A 能命中、检索器 B 命中不了」
这类分词不一致问题。
"""

from __future__ import annotations

import re
import unicodedata

_WORD = re.compile(r"[a-z0-9_]+")
_CJK = re.compile(r"[\u4e00-\u9fff]+")

# 只用于查询侧：去掉高频疑问词 / 虚词，避免“是什么”“怎么”“多少”这类词
# 把完全不相关的问题也拉出 BM25 分数。文档侧不做过滤，保证索引完整。
_QUERY_STOPWORDS = frozenset(
    {
        "什么",
        "是什",
        "么是",
        "怎么",
        "怎样",
        "么样",
        "如何",
        "为何",
        "为什",
        "哪些",
        "哪个",
        "哪里",
        "多少",
        "是否",
        "可以",
        "能否",
        "一下",
        "请问",
        "这个",
        "那个",
        "这些",
        "那些",
        "我们",
        "你们",
        "他们",
        "以及",
        "关于",
        "对于",
    }
)


def tokenize(text: str) -> list[str]:
    """返回用于检索的 token 列表。

    - 英文 / 数字按词切分并转小写；
    - 中文按连续汉字切二元组（bigram），单字成词；
    - 使用 NFKC 归一化，兼容全角字符。
    """
    normalized = unicodedata.normalize("NFKC", text).lower()
    tokens = _WORD.findall(normalized)
    for run in _CJK.findall(normalized):
        if len(run) == 1:
            tokens.append(run)
        else:
            tokens.extend(run[index : index + 2] for index in range(len(run) - 1))
    return tokens


def tokenize_query(text: str) -> list[str]:
    """查询侧分词：在 tokenize 基础上去掉高频疑问词 / 虚词。"""
    return [token for token in tokenize(text) if token not in _QUERY_STOPWORDS]
