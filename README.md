# Xiaoshuo

`xiaoshuo` 是一个面向 Codex 的本地协作写作框架。

它不追求“一口气自动写完整本”，而是把创作拆成一系列可以停下、确认、修正、回退、留痕的阶段，让你保留主导权，Codex 负责协助推进、诊断、整理和扩写。

## 适合什么

- 你已经有脑洞，但还没定型
- 你想保留自己的审美和判断，不想把创作完全外包给模型
- 你想让写作过程可追溯，而不是每一轮对话说完就散掉
- 你更在意“能不能稳定地从脑洞推进到可写正文”，而不是一次性爆量生成

## 不追求什么

- 一次性自动生成到底
- 用更密的反转和更狠的台词硬顶阅读体验
- 在方向、结构、人物未成立前直接堆长文
- 依赖复杂 hooks 解决本质上属于流程和审稿的问题

## 仓库结构

```text
.
├─ AGENTS.md
├─ README.md
├─ AI_WRITING_SOP.md
├─ PROJECT_RULES.md
├─ CONTENT_FRAMEWORK.md
├─ templates/
│  └─ project/
├─ scripts/
│  ├─ guard.py
│  ├─ compare_runs.py
│  └─ init_project.sh
└─ output/
```

## 快速开始

1. 初始化一个新项目：

```bash
bash scripts/init_project.sh my-story "真假千金反杀"
```

2. 项目会生成在 `output/my-story/`。

3. 查看项目状态：

```bash
python3 scripts/guard.py status my-story
```

4. 如果要回到上一步或指定步骤：

```bash
python3 scripts/guard.py rewind my-story previous
python3 scripts/guard.py rewind my-story 1
python3 scripts/guard.py rewind my-story premise_test
```

5. 如果某条旧思路、失败样本或有价值片段想沉淀进知识库：

```bash
python3 scripts/guard.py capture my-story lesson "Premise check came too late" \
  --summary "这个样本暴露出前提因果校验应该前移到裂变之前。" \
  --source stage_logs/00_intake/02_premise-pressure-test-failed.md \
  --tag workflow
```

6. 如果你想筛选候选知识，先生成审核文档：

```bash
python3 scripts/guard.py review-create my-story
```

然后在生成的 `knowledge/reviews/*.md` 里，只改每条候选的：

- `处理: 保留`
- `处理: 丢弃`
- `处理: 合并:<候选ID>`
- `处理: 稍后`

7. 应用审核结果，把 `保留` 的条目正式入库：

```bash
python3 scripts/guard.py review-apply my-story knowledge/reviews/001_candidate-review.md
```

8. 如果你要把 Claude、Codex、用户自己的文本分开存，再做对比：

```bash
python3 scripts/compare_runs.py record my-story claude "Claude 首轮判断" \
  --stage premise_test \
  --file stage_logs/00_intake/claude-round-01.md

python3 scripts/compare_runs.py record my-story codex "Codex 首轮判断" \
  --stage premise_test \
  --file stage_logs/00_intake/codex-round-01.md

python3 scripts/compare_runs.py review-create my-story --left 1 --right 2
```

9. 然后直接在仓库根目录和 Codex 对话，例如：

```text
我准备开始 output/my-story 这个项目。
脑洞是：……
先帮我做 intake 和前提因果校验。
```

## 核心文档

- `AI_WRITING_SOP.md`
  说明从脑洞到成文，阶段如何推进。
- `PROJECT_RULES.md`
  说明确认门槛、停止条件、留痕规则和文件纪律。
- `CONTENT_FRAMEWORK.md`
  说明内容写法、节奏控制和阅读体验要求。
- `AGENTS.md`
  说明 Codex 进入仓库后的默认工作方式。

## 推荐工作方式

1. 先用 `scripts/init_project.sh` 创建项目目录
2. 从 intake 和前提因果校验开始
3. 前提因果校验没过，不进入脑洞裂变
4. 每推进一轮，都同步更新阶段总文件和 `stage_logs/`
5. 不抢跑，不跳阶段
6. 先把最小流程跑通，再根据真实使用问题补自动化

## 两种使用模式

### 1. 写作模式

目标是把一个项目往前推进，关注故事成立、结构成立和扩写读感。

### 2. 框架调试模式

目标是用一个实际脑洞去压测流程本身。

在这个模式里：

- 脑洞是否写成成品不重要
- 当前文章是否好看不重要
- 重要的是流程有没有在正确的时间问出正确的问题
- 一旦发现前提不通，就应该停下来修框架，而不是继续替脑洞找补

当前仓库默认支持这两种模式，但如果用户明确说“优化项目比写故事更重要”，就应优先进入框架调试模式。

## 新项目生成内容

每次初始化后，项目目录默认包含：

- `PROJECT_INFO.md`
- `project_state.json`
- `00_Brainstorm.md`
- `00_Creative_Chat_Log.md`
- `01_Evaluation_Log.md`
- `02_Structure.md`
- `03_Outline.md`
- `04_Prototype.md`
- `chapters/`
- `knowledge/`
- `comparisons/`
- `stage_logs/`

## 当前原则

这个仓库刻意保持最小化：

- 先保留 SOP、规则、内容框架和模板
- 先用显式脚本和目录约定，不用复杂 hooks
- 先验证 Codex 是否能顺畅协作，再决定后续抽技能或加工具
- 只把阶段、确认、回退和文件状态这类硬约束写进代码，不把审美判断硬编码
- 回退默认是非破坏性的；旧思路和失败样本应整理进 `knowledge/`

## 知识三层

`knowledge/` 默认分三层：

1. `candidates/`
   放候选条目，允许粗糙。
2. `reviews/`
   放审核文档，用中文动作标记去留。
3. `entries/`
   放正式知识，只保留确认过的高价值内容。

## 对比归档

如果你要拿 Claude、Codex、用户自己的文本做对比，不要混着扔进 `stage_logs/` 或知识库。

推荐单独放进 `comparisons/`：

1. `sources/`
   只存原始文本，按来源区分。
2. `reviews/`
   只存对比结论。

这样以后回看时，能一眼看出哪段话是谁写的，不会串。
