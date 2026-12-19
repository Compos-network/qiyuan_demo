# data 目录说明

| 路径 | 是否入库 | 说明 |
| --- | --- | --- |
| `corpus/` | ✅ 提交 | 示例语料，同时是 Demo 知识库；4 篇 Markdown |
| `eval/questions.jsonl` | ✅ 提交 | 评测集（7 条可回答 + 2 条不可回答） |
| `app.db` | ❌ 不提交 | 由 `python -m scripts.ingest` 生成，已在 `.gitignore` 中 |

## 为什么数据库不入库

- 二进制文件每次 ingest 都会变，提交会产生大量无意义 diff；
- 语料变更后旧库会过期，宁可让使用者**现跑一次 ingest**，保证与 `corpus/` 一致；
- 干净克隆后的第一步就是入库，也能顺带验证环境是否装好。

```bash
python -m scripts.ingest   # 生成 data/app.db（约 40 KB）
```
