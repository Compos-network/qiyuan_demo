# 第三阶段：Git 协作规范（Gitee + GitHub）

> 适用：两人小组、两周冲刺、需要同时维护 GitHub 组织仓库与 Gitee 镜像。
> 目标：**主分支永远可演示，任何改动可追溯、可回滚、可审查。**

---

## 0. 前置配置

### 0.1 安装与身份

```powershell
git --version
git config --global user.name "你的名字"
git config --global user.email "you@example.com"
git config --global init.defaultBranch main
git config --global pull.rebase true
```

### 0.2 SSH Key（GitHub 与 Gitee 可复用同一把）

```powershell
ssh-keygen -t ed25519 -C "compos-qiyuan@example.com"
Get-Content $env:USERPROFILE\.ssh\id_ed25519.pub | Set-Clipboard
```

- GitHub：Settings → SSH and GPG keys → New SSH key；
- Gitee：设置 → SSH 公钥 → 添加公钥。

验证：

```powershell
ssh -T git@github.com
ssh -T git@gitee.com
```

---

## 1. 仓库拓扑：一个主仓，两个远端

### 1.1 为什么双远端

| 平台 | 角色 | 用途 |
| --- | --- | --- |
| GitHub 组织仓库 | **唯一事实源（canonical）** | PR、Code Review、Actions CI、Issue |
| Gitee 仓库 | **镜像 / 国内备份** | 国内访问、演示拉取、灾备 |

关键原则：**只在一个平台合并 PR**。不要 GitHub 合一次、Gitee 再合一次，否则历史分叉，
后续同步会成为灾难。推荐 GitHub 合并，Gitee 只做只读镜像。

### 1.2 创建仓库

**GitHub：**

1. 打开 <https://github.com/organizations/new> 创建组织，例如 `compos-qiyuan`；
2. 组织下 New repository：`qiyuan-zhisource`，Private 或 Public；
3. 不要勾选自动生成 README（本地已有代码）；
4. Settings → Branches → 添加 `main`、`dev` 保护规则（见 1.4）。

**Gitee：**

1. 打开 <https://gitee.com/organizations/new> 创建组织；
2. 新建仓库 `qiyuan-zhisource`，**不要**初始化 README；
3. 仓库 → 管理 → 分支设置 → 保护分支，保护 `main`、`dev`；
4. 可选：仓库 → 管理 → 仓库镜像管理，配置从 GitHub 定时拉取（只读镜像）。

### 1.3 本地绑定双远端

```powershell
git init
git add .
git commit -m "chore: 初始化项目骨架"
git branch -M main

git remote add origin git@github.com:compos-qiyuan/qiyuan-zhisource.git
git remote add gitee  git@gitee.com:compos-qiyuan/qiyuan-zhisource.git

git push -u origin main
git push -u gitee  main

# 创建集成分支
git switch -c dev
git push -u origin dev
git push -u gitee  dev
```

检查：

```powershell
git remote -v
# origin  git@github.com:compos-qiyuan/qiyuan-zhisource.git (fetch/push)
# gitee   git@gitee.com:compos-qiyuan/qiyuan-zhisource.git  (fetch/push)
```

### 1.4 分支保护清单

**GitHub → Settings → Branches → Add branch protection rule：**

- Branch name pattern：`main`，再来一条 `dev`；
- ✅ Require a pull request before merging；
- ✅ Require approvals：1；
- ✅ Dismiss stale pull request approvals when new commits are pushed；
- ✅ Require conversation resolution before merging；
- ✅ Require status checks to pass：选择 CI 的 `test`；
- ✅ Require linear history；
- ✅ Do not allow bypassing the above settings；
- ❌ Allow force pushes；
- ❌ Allow deletions。

**Gitee → 仓库 → 管理 → 分支设置 → 保护分支：**

- 保护 `main`、`dev`；
- 禁止直接 Push；
- 合并需通过 Pull Request；
- 至少 1 人审查通过；
- 如接入 Gitee Go，可勾选流水线通过后才可合并。

> 如果 Gitee 只做**只读镜像**：保护规则要允许镜像账号（或直接用 Gitee 的“仓库镜像”功能自动拉取），
> 不要让“禁止直接 Push”把同步账号也挡住。人类开发者仍然走 PR，同步账号单独 bypass。

---

## 2. 分支模型

```text
main        ●────────────●────────────●       只接受 release / hotfix PR，永远可演示
             \          / \          /
dev          ●──●──●──●───●──●──●───●         日常集成，功能分支都合到这里
                \    /       \    /
feature/*        ●──●         ●──●            单个功能，生命周期 ≤ 3 天
```

| 分支 | 来源 | 合并到 | 命名示例 | 说明 |
| --- | --- | --- | --- | --- |
| `main` | — | — | `main` | 受保护，只接受发布 PR |
| `dev` | `main` | `main`（发布时） | `dev` | 受保护，日常集成分支 |
| `feature/*` | `dev` | `dev` | `feature/12-hybrid-retrieval` | 新功能 |
| `fix/*` | `dev` | `dev` | `fix/18-chunker-overlap` | 非紧急 Bug |
| `docs/*` | `dev` | `dev` | `docs/readme-quickstart` | 文档 |
| `chore/*` | `dev` | `dev` | `chore/ci-ruff` | 构建、依赖、配置 |
| `release/*` | `dev` | `main` | `release/0.1.0` | 发布准备，只改版本与文档 |
| `hotfix/*` | `main` | `main` + `dev` | `hotfix/0.1.1` | 线上 / 演示现场紧急修复 |

命名规则（正则）：

```text
^(feature|fix|docs|chore|release|hotfix)/[a-z0-9]+(?:-[a-z0-9]+)*$
```

要求：

- 全小写、短横线分隔、带 Issue 编号（有 Issue 时）；
- 一个分支只做一件事；
- 合并后立即删除远端分支，避免“僵尸分支”。

---

## 3. Commit 规范

采用 Conventional Commits：

```text
<type>(<scope>): <subject>

<body：为什么改、改了什么、怎么验证>

<footer：Closes #12>
```

**type：**

| type | 含义 |
| --- | --- |
| `feat` | 新功能 |
| `fix` | Bug 修复 |
| `refactor` | 重构，不改变外部行为 |
| `docs` | 文档 |
| `test` | 测试 |
| `chore` | 构建、依赖、配置 |
| `perf` | 性能优化 |
| `ci` | CI 配置 |

**scope：** `retriever` / `chunker` / `prompt` / `ui` / `eval` / `docs` / `ci`。

**示例：**

```text
feat(retriever): 增加 BM25 与向量的 RRF 融合

- 两路各召回 Top-30，RRF k=60
- BM25 与向量都无信号时返回空，交给上层拒答
- 新增 test_retriever.py 覆盖命中与空结果

Closes #12
```

```text
fix(chunker): 修复 overlap 在 flush 后被清空的问题

flush() 会重置 current，导致重叠尾部永远为空。
改为先取尾部再重置，并补充回归测试。
```

反例：

- `update`、`fix bug`、`修改一下`：无法审查；
- 一次提交 30 个文件、混着格式化与功能：无法回滚；
- 把 `.env`、密钥、数据库文件提交进来：安全事故。

---

## 4. 日常协作流（两人）

### 4.1 每天开始

```powershell
git switch dev
git pull --rebase origin dev
git switch -c feature/21-citation-guard
```

### 4.2 开发与提交

```powershell
git status
git diff
git add src/rag/retriever.py tests/test_retriever.py
git commit -m "feat(retriever): 增加低相关度兜底"
git push -u origin HEAD
```

小步提交建议：

- 能独立跑通一个测试就提交；
- 单次提交不超过 300 行 diff；
- 不提交 `.env`、`data/*.db`、`__pycache__`。

### 4.3 同步与变基

```powershell
git fetch origin
git rebase origin/dev
# 解决冲突后
git add <file>
git rebase --continue
git push --force-with-lease
```

> `--force-with-lease` 只用于**自己的功能分支**；`main` / `dev` 永远不要强推。

### 4.4 合并后清理

```powershell
git switch dev
git pull --rebase origin dev
git branch -d feature/21-citation-guard
git push origin --delete feature/21-citation-guard
```

---

## 5. PR（Pull Request）流程

### 5.1 流程总览

```text
Issue → 分支 → 开发 → Draft PR → CI 绿 → 请求 Review
      → 修改 → Approve → Squash Merge → 删除分支 → 同步 dev
```

### 5.2 开 PR 的时机

- **Draft PR 尽早开**：让队友看到方向，避免最后一天大爆炸；
- PR 标题与 commit 规范一致，例如 `feat(retriever): RRF 混合检索`；
- 描述里写：改了什么、为什么、怎么验证、风险与回滚；
- UI 变更附截图或 10 秒录屏；
- Prompt / 检索策略变更附 `python -m scripts.eval` 前后对比。

### 5.3 合并策略

| 平台 | 操作 | 说明 |
| --- | --- | --- |
| GitHub | **Squash and merge** | 一个 PR 一个 commit，`dev` 历史干净 |
| Gitee | 合并时选择“压缩合并” | 若 Gitee 不支持，至少保证 PR 内 commit 清晰 |

合并前必须：

- [ ] CI 全绿（ruff + pytest）；
- [ ] 至少 1 人 Approve；
- [ ] 无未解决的 review comment；
- [ ] 分支与 `dev` 无冲突；
- [ ] 没有密钥、数据库、大文件。

### 5.4 Gitee 的差异

- Gitee 的 PR 也叫 “Pull Request”，入口在仓库首页 → Pull Requests → 新建；
- 保护分支与审查规则在 **仓库 → 管理 → 分支设置**；
- Gitee 的 CI（Gitee Go）与 GitHub Actions 语法不同，本项目以 GitHub Actions 为准；
- Gitee 只做镜像时，**不要在 Gitee 合并 PR**，否则双平台历史分叉。

---

## 6. Code Review 要点

### 6.1 必须阻断（[must]）

- **安全**：密钥、Token、内部数据、`.env` 被提交；
- **正确性**：边界条件、空值、异常路径明显错误；
- **数据**：删除/覆盖用户数据没有确认或备份；
- **流式**：中断后整体重试导致重复输出；
- **Prompt**：改了 Prompt 却没有评测对比；
- **测试**：核心逻辑没有对应测试。

### 6.2 建议修改（[should]）

- 错误信息是否对用户友好；
- 是否有不必要的网络请求 / 重复 embedding；
- 命名是否表达意图；
- 日志是否泄漏敏感信息；
- 文档是否同步更新。

### 6.3 风格建议（[nit]）

- 行宽、空行、import 顺序（ruff 会自动管）；
- 注释是否解释“为什么”而不是“是什么”。

### 6.4 评论约定

| 前缀 | 含义 | 是否阻塞 |
| --- | --- | --- |
| `[must]` | 必须改，否则不合并 | 是 |
| `[should]` | 强烈建议，作者可说明理由 | 否 |
| `[nit]` | 风格细节，可不改 | 否 |
| `[question]` | 我没看懂，请解释 | 否 |

### 6.5 审查 SLA

- 收到 Review 请求后 **24 小时内**给出第一轮反馈；
- 两人小组可以更短：**4 小时**内；
- 作者卡住超过 30 分钟，直接语音 / 结对，不要在小问题上耗一天。

---

## 7. 发布与双平台同步

### 7.1 发布流程

```powershell
# 1. 从 dev 切 release 分支
git switch dev
git pull --rebase origin dev
git switch -c release/0.1.0

# 2. 只改版本号、CHANGELOG、文档
git commit -m "chore(release): 0.1.0"
git push -u origin HEAD

# 3. 在 GitHub 开 PR：release/0.1.0 -> main，审查并 Squash Merge

# 4. 打 tag
git switch main
git pull --rebase origin main
git tag -a v0.1.0 -m "启元·知源 v0.1.0"
git push origin v0.1.0
git push gitee  v0.1.0

# 5. 把 main 合回 dev，避免下次发布漏代码
# dev 受保护，不能直接 push；用同步分支走 PR
git switch dev
git pull --rebase origin dev
git switch -c chore/sync-main-0.1.0
git merge --no-ff main
git push -u origin HEAD
# 在 GitHub 开 PR：chore/sync-main-0.1.0 -> dev，Squash Merge
```

### 7.2 同步到 Gitee

方式一：本地显式推送（推荐，简单可控）

```powershell
git push gitee main dev --tags
```

> 如果 Gitee 保护分支拒绝了这次 push，说明同步账号没有 bypass 权限：
> 改用 Gitee 的“仓库镜像”自动拉取，或在保护规则里只给同步账号放行。
> 不要为了同步而彻底关闭保护。

方式二：Gitee 仓库镜像（自动拉取 GitHub）

- Gitee 仓库 → 管理 → 仓库镜像管理 → 添加镜像；
- 选择 GitHub 仓库与同步频率；
- 镜像仓库通常只读，适合展示与备份。

方式三：GitHub Actions 定时镜像（可选，需要配置 SSH Secret）

```yaml
name: mirror-to-gitee
on:
  push:
    branches: [main]
jobs:
  mirror:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
      - name: Push to Gitee
        env:
          GITEE_SSH_KEY: ${{ secrets.GITEE_SSH_KEY }}
        run: |
          mkdir -p ~/.ssh
          echo "$GITEE_SSH_KEY" > ~/.ssh/id_ed25519
          chmod 600 ~/.ssh/id_ed25519
          ssh-keyscan gitee.com >> ~/.ssh/known_hosts
          git remote add gitee git@gitee.com:compos-qiyuan/qiyuan-zhisource.git
          git push gitee main --tags
```

> 注意：Secret 一旦泄漏，立即轮换；镜像 Action 只推 `main`，不要推开发分支。

---

## 8. 冲突处理

```powershell
git fetch origin
git switch feature/21-citation-guard
git rebase origin/dev
# 冲突文件会标记 <<<<<<<
# 手工解决后：
git add <file>
git rebase --continue
git push --force-with-lease
```

原则：

- **谁的改动更新，谁负责 rebase**；
- 不直接在 GitHub 网页上解决复杂冲突；
- 冲突解决后必须重新跑 `pytest` 与 `ruff`；
- 数据库 schema、接口字段冲突，先沟通再改。

---

## 9. 紧急修复（Hotfix）

```powershell
git switch main
git pull --rebase origin main
git switch -c hotfix/0.1.1
# 修复 + 测试
git commit -m "fix(pipeline): 修复空知识库启动报错"
git push -u origin HEAD
# PR: hotfix/0.1.1 -> main，Squash Merge
git switch main
git pull --rebase origin main
git tag -a v0.1.1 -m "hotfix 0.1.1"
git push origin v0.1.1
git push gitee  v0.1.1
# 合回 dev（dev 受保护，走 PR）
git switch dev
git pull --rebase origin dev
git switch -c chore/sync-hotfix-0.1.1
git merge --no-ff main
git push -u origin HEAD
# 在 GitHub 开 PR：chore/sync-hotfix-0.1.1 -> dev，Squash Merge
```

演示当天原则：**只修阻断演示的问题，不做重构。**

---

## 10. 密钥泄漏应急

1. **立即吊销**：DeepSeek 控制台删除旧 Key，生成新 Key；
2. **停止扩散**：通知队友，暂停 push；
3. **清理工作区**：从 `.env` 移除，确认 `.gitignore` 生效；
4. **清理历史**（如果已推送）：
   ```powershell
   pip install git-filter-repo
   git filter-repo --path .env --invert-paths
   git push --force-with-lease origin main
   ```
   > 改写历史会影响所有人，必须提前同步；操作后所有人重新 clone。
5. **复盘**：在 SUMMARY 中记录原因与改进（如 pre-commit hook、secret scanning）。

---

## 11. 两人小组的额外约定

- **文件所有权**：A 负责 `src/rag/*`、`src/llm/*`；B 负责 `app.py`、`scripts/*`、`docs/*`；
  跨目录改动先在群里说一声。
- **接口冻结**：D3 后 `TokenEvent` / `DoneEvent` / `RagAnswer` 不改名，只加默认字段。
- **每日 10 分钟同步**：昨天做了什么、今天做什么、哪里卡住。
- **PR 不超过 400 行**：超过就拆，Review 质量会断崖式下降。
- **周五不合并大重构**：留出回归时间。
- **Bus factor**：两个人都必须能独立启动 Demo、跑评测、处理 Key 失效。

---

## 12. 检查清单

### 提交前

- [ ] `git diff` 看过每一行；
- [ ] 没有 `.env`、`data/*.db`、密钥；
- [ ] `ruff check .` 通过；
- [ ] `ruff format --check src scripts tests app.py` 通过；
- [ ] `pytest -q` 通过。

### 开 PR 前

- [ ] 分支从最新 `dev` 切出；
- [ ] PR 标题符合规范；
- [ ] 描述写清“为什么 / 怎么验证 / 风险”；
- [ ] UI 变更附截图；
- [ ] Prompt / 检索变更附评测对比。

### 合并前

- [ ] CI 绿；
- [ ] 1 人 Approve；
- [ ] 无 `[must]` 未解决；
- [ ] 合并方式为 Squash；
- [ ] 合并后删除分支并同步 `dev`。

### 发布前

- [ ] `main` 与 `dev` 一致（或已 merge back）；
- [ ] tag 与版本号一致；
- [ ] Gitee 镜像已同步；
- [ ] README 的“运行说明”在干净环境验证过。
