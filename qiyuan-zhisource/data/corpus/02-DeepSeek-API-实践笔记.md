# DeepSeek API 实践笔记

## 1. 接入方式

DeepSeek 提供 OpenAI 兼容接口：

- Base URL：`https://api.deepseek.com`
- 鉴权：`Authorization: Bearer $DEEPSEEK_API_KEY`
- 官方推荐使用 `openai` Python SDK，把 `base_url` 指向 DeepSeek 即可，业务代码几乎不用改。

最小调用示例：

```python
from openai import OpenAI

client = OpenAI(api_key=key, base_url="https://api.deepseek.com")
response = client.chat.completions.create(
    model="deepseek-chat",
    messages=[{"role": "user", "content": "你好"}],
)
print(response.choices[0].message.content)
```

## 2. 模型选择

| 模型 | 定位 | 适用场景 |
| --- | --- | --- |
| deepseek-chat | 通用对话模型（V3 系列） | RAG 问答、摘要、改写，延迟低 |
| deepseek-reasoner | 推理模型（R1 系列） | 复杂推理、数学、代码，延迟高、成本高 |

RAG 场景通常选 deepseek-chat：检索已经提供了事实，模型主要做归纳与表达；reasoner 更适合需要多步推理的离线任务。

## 3. 流式输出

请求体设置 `stream=True`，响应为 SSE。每个 chunk 的 `choices[0].delta.content` 是增量文本；reasoner 还会返回 `reasoning_content`（思维链），展示时应与最终答案分开。

流式输出的工程价值：

- 首 token 时间明显缩短，用户感知更快；
- 可以在前端逐字渲染，配合「停止生成」；
- 必须处理「已经输出一半后失败」的情况，不能简单整体重试。

## 4. 错误码与重试

| HTTP | 含义 | 处理 |
| --- | --- | --- |
| 400 | 请求格式错误 | 修正参数，不重试 |
| 401 | 鉴权失败 | 检查 Key，不重试 |
| 402 | 余额不足 | 充值，不重试 |
| 422 | 参数非法 | 修正参数，不重试 |
| 429 | 触发限流 | 指数退避重试 |
| 500 / 503 | 服务端错误 | 指数退避重试 |

重试只对幂等请求安全；流式响应一旦已经输出部分 token，不应整体重试，否则用户会看到重复内容。正确做法是保留已输出内容，提示「生成中断」，让用户手动重试。

## 5. 参数建议

- RAG 问答 temperature 取 0.0–0.3，降低随机性；
- max_tokens 控制在 800–1500，避免长篇跑题；
- 需要结构化结果时使用 `response_format={"type": "json_object"}`，并在 Prompt 中明确写出 JSON 结构；
- 不要在客户端日志里打印完整请求头，避免 Key 泄漏。

## 6. 安全约束

- Key 只放在环境变量或密钥管理服务中，`.env` 必须写入 `.gitignore`；
- 仓库开启 secret scanning，提交前用 `git diff --cached` 自检；
- 一旦发现泄漏，立即在控制台吊销并轮换，而不是只删除提交记录。
