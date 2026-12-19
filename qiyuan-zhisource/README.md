# 启元·知源

> **让每一个回答，都能回到知识的源头。**

「构元 Compos」内部试水活动 ·「启元」主题 · A 赛道 A2 代码组

| 项 | 状态 |
| --- | --- |
| Gitee 仓库 | 待填（`https://gitee.com/…/qiyuan-zhisource`） |
| GitHub 镜像 / 组织 PR | 待填（`https://github.com/…/qiyuan-zhisource`） |
| CI | GitHub Actions，推送到 `main` / `dev` 与 PR 时自动跑 |
| 演示录屏 | 待补（见 [`docs/05-验收自查表.md`](docs/05-验收自查表.md)） |


启元·知源是一个**可溯源的垂直领域知识智能体**：把散落的 Markdown / TXT 文档变成可提问、
可引用、可评测的知识库。它不追求“什么都能聊”，而是保证**每个结论都能点回原文**；
资料不足时，它会明确说“无法确定”。

---

## 1. 与「启元」的契合点

| 「启元」的含义 | 项目中的对应设计 |
| --- | --- |
| **从 0 到 1** | 两人两周，从空仓库到可运行 Demo：入库、检索、生成、引用、评测、CI 全链路 |
| **回到源头** | 回答强制带 `[S1]` 引用，UI 可展开原文；引用编号越界会被检测并提示 |
| **开启新元** | 检索 / Prompt / 记忆 / 评测分层解耦，换模型、换 embedding、换 Prompt 版本都不用改业务代码 |

一句话：**“启元”不是再造一个聊天框，而是让知识从文档里“启”出来，并且有源可溯。**

---

## 2. 核心能力

- **混合检索**：BM25（精确词命中）+ 中文 bigram 哈希向量（词法近似）+ RRF 融合；
- **引用护栏**：Prompt 强制引用 `[S1]…[Sn]`，生成后校验编号，越界即告警；
- **拒答兜底**：检索无相关结果时直接拒答，不调用大模型，省钱且避免幻觉；
- **多轮记忆**：滑动窗口裁剪 + 指代消解式查询改写（“那它呢？”→ 完整问题）；
- **Prompt 版本化**：`v1/v2` 双版本，环境变量或 UI 一键灰度，便于 A/B 与回滚；
- **流式输出**：首 token 即渲染；流式中断保留已输出内容，不整体重试；
- **零 Key 演示**：未配置 `DEEPSEEK_API_KEY` 自动进入 Mock 模式，全链路仍可跑通；
- **可复现评测**：Hit@K、MRR、引用覆盖率、拒答准确率，一条命令输出 Markdown 表格；
- **工程化**：SQLite 持久化、增量去重入库、pytest 单测、ruff、GitHub Actions CI。

---

## 3. 系统架构

```mermaid
flowchart TB
    subgraph FE["展示层 · Streamlit"]
        UI["对话界面 / 来源卡片 / 参数面板"]
    end

    subgraph APP["应用层 · 与 UI 解耦"]
        P["RagPipeline<br/>入库 / 检索 / 生成 / 引用校验"]
        C["Conversation<br/>窗口裁剪 / 历史渲染"]
        CLI["CLI：ingest / ask / eval"]
    end

    subgraph RET["检索层"]
        CH["Chunker<br/>标题继承 + 句子装箱 + overlap"]
        BM["BM25"]
        VE["Hashing / OpenAI Embedding"]
        RRF["RRF 融合"]
    end

    subgraph LLM["模型层"]
        PR["Prompt Registry<br/>rag_answer@v1/v2"]
        DS["DeepSeekClient<br/>流式 + 重试 + 友好错误"]
        MK["MockLLM<br/>无 Key 演示"]
    end

    DB[("SQLite<br/>documents / chunks")]

    UI --> P
    CLI --> P
    P --> C
    P --> CH
    P --> BM
    P --> VE
    BM --> RRF
    VE --> RRF
    P --> PR
    PR --> DS
    PR --> MK
    P --> DB
```

**一次提问的完整链路：**

1. 用户提问，前端把最近 4 轮对话传给 `RagPipeline`；
2. 若存在历史，先调用模型做**查询改写**，得到不依赖上下文的检索式；
3. `HybridRetriever` 分别用 BM25 与向量召回 Top-N，再用 RRF 融合、截取 Top-K；
4. 把 chunk 组装成 `[S1] 文档名 · 章节` 的上下文，套用版本化 Prompt；
5. `DeepSeekClient` 流式生成，前端逐字渲染；
6. 生成结束做**引用校验**：解析 `[S1]`、检查越界、计算覆盖率；
7. `DoneEvent` 携带 `answer / sources / latency / prompt_version` 返回前端，渲染来源卡片。

更完整的设计说明见 [`docs/01-选题与架构.md`](docs/01-选题与架构.md)。

---

## 4. AI 模型选型与调用说明

### 4.1 选型

| 用途 | 默认 | 备选 | 理由 |
| --- | --- | --- | --- |
| 生成 | `deepseek-chat` | `deepseek-reasoner` | RAG 的事实由检索提供，chat 延迟低、成本低；reasoner 适合离线多步推理 |
| 向量 | `hash`（本地） | OpenAI 兼容 embedding（BGE-M3 等） | Demo 零依赖；需要语义检索时按需切换 |
| 兜底 | `MockLLM` | — | 无 Key / 断网也能演示全链路 |

切换生成模型只改环境变量：

```dotenv
CHAT_MODEL=deepseek-reasoner
```

### 4.2 调用方式

DeepSeek 提供 OpenAI 兼容接口，因此直接使用官方 `openai` SDK，只替换 `base_url`：

```python
import os

from openai import OpenAI

client = OpenAI(
    api_key=os.environ["DEEPSEEK_API_KEY"],
    base_url="https://api.deepseek.com",
)

messages = [{"role": "user", "content": "你好"}]
stream = client.chat.completions.create(
    model="deepseek-chat",
    messages=messages,
    stream=True,
    temperature=0.2,
    max_tokens=1200,
)
for chunk in stream:
    delta = chunk.choices[0].delta.content
    if delta:
        print(delta, end="", flush=True)
```

项目中的封装在 `src/llm/client.py`：

- `DeepSeekClient.stream()`：SSE 增量 → `TokenEvent`；
- `DeepSeekClient.complete()`：非流式，用于多轮查询改写；
- 429 / 5xx / 网络错误：指数退避，最多 `LLM_MAX_RETRIES` 次；
- 401 / 402 / 400：不重试，返回可读错误；
- 已输出 token 后失败：不整体重试，保留内容并提示中断。

### 4.3 密钥与成本

- Key 只从 `DEEPSEEK_API_KEY` 读取，`.env` 已加入 `.gitignore`；
- 日志只打印错误摘要，不打印请求头；
- 检索为空时直接拒答，不产生生成费用；
- `LLM_MOCK=1` 可在无额度时完整演示，不产生任何费用。

---

## 5. 快速开始

### 5.1 环境要求

- Python 3.10+（开发环境为 3.12）
- 无需数据库、无需 Docker、无需向量库
- 可选：DeepSeek API Key（没有也能以 Mock 模式跑通）

### 5.2 安装

```bash
python -m venv .venv

# Windows PowerShell
.\.venv\Scripts\Activate.ps1
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
```

### 5.3 配置

```bash
# Windows
Copy-Item .env.example .env
# macOS / Linux
cp .env.example .env
```

编辑 `.env`：

```dotenv
DEEPSEEK_API_KEY=sk-你的Key
CHAT_MODEL=deepseek-chat
```

> 不填 Key 也能启动：程序会自动进入 **Mock 模式**，回答为占位文本，但检索、引用、
> 流式事件、来源卡片都真实工作，适合演示兜底与 CI。

### 5.4 入库示例语料

```bash
python -m scripts.ingest
```

输出示例：

```text
状态   文档 ID                    块数  标题
------------------------------------------------------------------------------
新增   01-构元活动手册              6  构元 Compos 内部试水活动手册
新增   02-DeepSeek-API-实践笔记     7  DeepSeek API 实践笔记
新增   03-RAG-工程手册              6  RAG 工程手册（节选）
新增   04-项目复盘模板              7  项目复盘模板
------------------------------------------------------------------------------
完成：4 篇文档 / 26 个片段；LLM=mock，Embedder=hash-512
```

### 5.5 启动 Web

```bash
streamlit run app.py
```

浏览器打开 `http://localhost:8501`。左侧可加载示例语料、上传文档、切换 Prompt 版本与 top_k。

### 5.6 命令行验证（不启动 Web）

```bash
python -m scripts.ask "A2 代码组的评审更看重什么？"
python -m scripts.ask "429 限流怎么处理？" --show-context
```

### 5.7 运行评测

```bash
# 只跑检索，不消耗 API 额度
python -m scripts.eval

# 同时评测生成质量（需要真实 Key）
python -m scripts.eval --generate --top-k 5
```

---

## 6. 配置项

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `DEEPSEEK_API_KEY` | 空 | 为空时自动 Mock |
| `DEEPSEEK_BASE_URL` | `https://api.deepseek.com` | OpenAI 兼容地址 |
| `CHAT_MODEL` | `deepseek-chat` | 生成模型；可换 `deepseek-reasoner` |
| `LLM_MOCK` | 自动 | `1` 强制 Mock，`0` 强制真实调用 |
| `LLM_TEMPERATURE` | `0.2` | RAG 场景建议 0–0.3 |
| `LLM_MAX_TOKENS` | `1200` | 单次回答上限 |
| `LLM_MAX_RETRIES` | `2` | 429/5xx/网络错误的额外重试次数 |
| `EMBEDDING_BACKEND` | `hash` | `hash` 零依赖；`openai` 走远端 embedding |
| `EMBEDDING_MODEL` | `text-embedding-3-small` | 仅 `openai` 后端生效 |
| `EMBEDDING_API_KEY` | 空 | 仅 `openai` 后端必填，避免把 DeepSeek Key 发给第三方 |
| `TOP_K` | `5` | 最终交给模型的资料条数 |
| `CHUNK_SIZE` / `CHUNK_OVERLAP` | `420` / `80` | 切块预算与重叠字符数 |
| `PROMPT_OVERRIDES` | 空 | 例：`rag_answer=v1` 固定旧版 Prompt |

完整列表见 [`.env.example`](.env.example)。

---

## 7. 项目结构

```text
启元知源/                          # Gitee / GitHub 仓库名：qiyuan-zhisource
├── app.py                      # Streamlit 展示层
├── src/
│   ├── config.py               # 环境变量配置
│   ├── llm/
│   │   ├── client.py           # DeepSeek / Mock / 重试 / 流式
│   │   └── prompts.py          # Prompt 注册表与版本
│   ├── rag/
│   │   ├── chunker.py          # 标题感知切块
│   │   ├── tokenize.py         # 中文 bigram + ASCII 词
│   │   ├── bm25.py             # BM25
│   │   ├── embedder.py         # 哈希向量 / OpenAI 兼容 embedding
│   │   ├── retriever.py        # RRF 混合检索
│   │   ├── store.py            # SQLite 持久化
│   │   └── pipeline.py         # 入库 → 检索 → 生成 → 引用校验
│   └── memory/conversation.py  # 多轮上下文
├── scripts/                    # ingest / ask / eval
├── tests/                      # 单元测试
├── data/
│   ├── corpus/                 # 示例语料（同时是 Demo 知识库）
│   └── eval/questions.jsonl    # 评测集（含不可回答问题）
├── docs/                       # 选题架构 / Git 规范 / 演示脚本
├── .github/                    # CI + PR 模板
├── requirements.txt
└── .env.example
```

---

## 8. 关键设计取舍

| 选择 | 为什么 | 代价 / 何时替换 |
| --- | --- | --- |
| **自己实现检索，不用 LangChain** | 链路可控、可解释、可测试；答辩时每一行都能讲清楚 | 生态能力少；复杂 Agent 场景可引入框架 |
| **SQLite + 进程内索引** | 零外部服务，单文件备份，启动即用 | 单机上限约万级 chunk；更大规模换 Postgres/pgvector 或 ES |
| **默认哈希向量而非模型 embedding** | 无需下载模型、无需额外 API，CI 可离线跑 | 只有词法相似度；语义检索请切 `EMBEDDING_BACKEND=openai` |
| **中文 bigram 而非 jieba** | 零依赖、跨平台一致，专有名词召回不差 | 细粒度语义弱；可替换为 jieba / HanLP |
| **RRF 而非分数加权** | BM25 与余弦量纲不可比，RRF 只看排名，稳定 | 丢失分数绝对值；可加 rerank 模型 |
| **Streamlit 而非 Vue** | 两人两周，前端成本最低，Python 全栈 | 定制化有限；对外产品化再换前端 |

---

## 9. 评测

评测集包含 7 条可回答问题 + 2 条不可回答问题（1 条检索层硬拒答、1 条生成层软拒答），
覆盖 4 篇示例文档，既测召回也测拒答。

```text
== 检索评测 ==
Hit@5: 7/7 = 100.0%
MRR: 0.929
硬拒答（检索无结果）: 1/1
```

> 真实运行结果；生成指标（引用覆盖率 / 拒答准确率）需配置真实 Key 后
> 执行 `python -m scripts.eval --generate`。Mock 模式下脚本会明确跳过生成评测，
> 不伪造指标。

指标定义：

- **Hit@K**：期望文档是否出现在检索结果前 K 条；
- **MRR**：期望文档排名的倒数均值；
- **引用覆盖率**：回答引用的来源数 / 提供的来源数；
- **拒答准确率**：无答案问题中，正确拒答的比例。

---

## 10. 测试与 CI

```bash
pip install -r requirements-dev.txt
ruff check .
ruff format --check src scripts tests app.py
pytest -q
```

覆盖点：切块边界与 overlap、章节元数据、BM25/向量召回、Prompt 版本与变量校验、
多轮上下文裁剪、入库去重、GB18030 解码、端到端 Mock 问答、引用越界检测、
模型客户端流式 / 429 重试 / 401 错误映射（本地假 API，不访问外网）。

CI 配置见 [`.github/workflows/ci.yml`](.github/workflows/ci.yml)。

---

## 11. 已知限制与 Roadmap

**限制：**

- 默认哈希向量是词法相似度，不是真正的语义向量；跨语言、同义改写召回有限；
- 仅支持 Markdown / TXT，暂不支持 PDF、Word、图片 OCR；
- 单进程内存索引，未做多租户、权限与并发写入控制；
- 没有 rerank 模型，Top-K 精度还可提升；
- 对话只保存在浏览器会话内，刷新后不持久化。

**Roadmap：**

1. 接入 BGE-M3 / text-embedding-3-small，对比 Hit@K 与 MRR；
2. 增加 Cross-Encoder rerank，Top-5 精度目标 +10%；
3. PDF / Word 解析与表格保留；
4. 会话持久化与分享链接；
5. 评测集扩充到 50 条，加入人工标注的答案要点。

---

## 12. 两周排期与分工

| 阶段 | 时间 | 交付 |
| --- | --- | --- |
| 选题与验证 | D1–D3 | 3 选 1、API 打通、架构定稿 |
| 核心开发 | D4–D8 | 入库、检索、生成、引用、UI |
| 联调与评测 | D9–D10 | 评测集、指标、修 Bug、功能冻结 |
| 文档与彩排 | D11–D13 | README / SUMMARY / 录屏 / 彩排 |
| 答辩 | D14 | 5 分钟演示 |

两人分工：

- **成员 A（检索 / 模型）**：chunker、BM25、embedding、RRF、LLM 客户端、评测；
- **成员 B（应用 / 交付）**：Streamlit、交互、SQLite、CI、文档、演示；
- **共同**：接口契约（`TokenEvent` / `DoneEvent` / `RagAnswer`）、Code Review、评测集。

---

## 13. 文档

- [选题与架构设计](docs/01-选题与架构.md)
- [Git 协作规范（Gitee + GitHub）](docs/02-Git协作规范.md)
- [5 分钟演示脚本](docs/03-演示脚本.md)
- [协作与提交记录](docs/04-协作记录.md)
- [验收自查表](docs/05-验收自查表.md)
- [试水总结](SUMMARY.md)

---

## 14. License

[MIT](LICENSE) © 2026 构元 Compos · 启元 A2 小组
