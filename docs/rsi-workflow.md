# RSI：让 Skill 自己找问题、自己改进

RSI（Recursive Self-Improvement，递归自我改进）是在 [Agent 驱动的反馈处理工作流](agent-workflow.md) 之外的另一条线：那条线等用户提 issue，这条线由 Agent **自己用 Skill 做一遍**，从做的过程里找问题，再改 Skill 本身。每一轮的改进会让下一轮试做更顺，下一轮又能暴露更深一层的问题——这就是「递归」。

合并永远由维护者决定；维护者关掉 PR 时留下的原因，会作为下一轮的输入。

```
            ┌──────────────────────────────────────────────────────────────┐
            │                                                              │
            ▼                                                              │
 ① 跑固定基准 → 基线分（仅供参考）                                      │
            │                                                              │
            ▼                                                              │
 ② 试做 Agent：只照 SKILL.md 做一套轮播 → 成品 + 卡点.md → 裁判打分          │
            │                                                              │
            ▼                                                              │
 ③ 改进 Agent：读卡点、分数、成品图、往期 PR 和维护者意见 → 改一处            │
            │                                                              │
            ▼                                                              │
 ④ 独立 job 里的裁判重跑基线与候选；成图有变化时看图评审对比前后             │
            │                                                              │
            ▼                                                              │
 ⑤ 门禁：无新增错误、阻断/建议项不增加、不变慢、评审不说变差 → 提 PR          │
            │                                                              │
            ▼                                                              │
 ⑥ 维护者审查：合并 / 关闭并留原因 ──────────── 下一轮读到 ──────────────────┘
```

## 组成

| 部分 | 位置 | 作用 |
|---|---|---|
| 基准用例 | `bench/cases/` | 固定的 `制作.py`，覆盖纸条、照片出血、压暗底图、大字、贴条、字体切换、图层顺序。衡量代码改动有没有让成品变差 |
| 测试素材 | `bench/make_assets.py` | 按固定种子生成玩具论文 PDF、抽象照片、聊天截图（CC0 夹具），CI 里离线可跑，逐字节可复现 |
| 试做题目 | `bench/briefs/` | 给试做 Agent 的题目和事实表，按周轮换；衡量 `SKILL.md` 好不好用 |
| 评分 | `tools/rsi_score.py` | `bench` 跑基准、`probe` 给试做成品打分、`compare` 比较前后并给出判定 |
| Agent 提示 | `.github/agent/rsi-probe.md`、`rsi-improve.md`、`rsi-review.md` | 试做、改进、看图评审 |
| 工作流 | `.github/workflows/agent-rsi.yml` | 每周一 03:17（北京时间）运行，也可手动运行 |
| 辅助脚本 | `.github/scripts/rsi_report.py`、`open_rsi_pr.sh` | 改动边界检查、往期 PR 记录、PR 说明、运行摘要 |

## 打分信号

两类信号，都由**冻结在基线提交上的裁判**给出：

1. **机器检查**：在固定基准上跑 `check_all.py --strict-visual`，统计红线/技术错误、严格视觉阻断、建议项和渲染耗时；试做成品同样打分，并检查交付文件是否齐全。
2. **看图评审**：只有成图发生变化时才运行。评审 Agent 逐页对比改动前后的原尺寸图，输出 `better / same / worse`。它读得到改进方写的 PR 说明，但被要求以图为准。

门禁（`compare`）的规则：

- 原来能跑的用例崩了、出现新的错误 → 拒绝；
- 候选结果少了基准用例 → 拒绝；
- 任一用例的严格视觉阻断或建议项数量增加 → 拒绝（按用例比较，一个用例变好不能抵消另一个变差）；
- 渲染耗时超过基线的 1.5 倍再加 2 秒 → 拒绝；
- 成图有变化且看图评审判 `worse` → 拒绝；
- 成图有变化但没有有效的评审结果（评审没运行、没写 `review.json`、`verdict` 不合法）→ 拒绝；
- 其余情况提 PR，PR 里写明哪些变好了、哪些页的成图有变化。

建议项只作参考（`SKILL.md`：别为凑指标改版式），所以门禁只要求它**不增加**，不要求减少。

## 为什么裁判要冻结

如果改进 Agent 能改评分标准，最省事的「改进」就是放宽标准。所以：

- 运行 Agent 的 job 和打分、判定的 job 分开（`improve`、`review` 运行 Agent；`judge`、`gate` 不运行）。`judge` 和 `gate` 在全新的 runner 上检出基线提交当裁判，只从 `improve` 拿走改动补丁 `change.patch`、从 `review` 拿走 `review.json`。Agent 在自己工作区里改裁判文件、改基线分数，都带不到打分的 job 里；想影响分数只能写进补丁，也就一定出现在 PR 的 diff 里，由维护者审查。
- 基准用例、素材生成、`check_all.py` 和 `rsi_score.py` 都取裁判这边的；补丁打在另一份副本上，只提供 `scripts/` 里的手排和渲染代码。
- 改进 Agent 不能修改 `bench/`、`tools/rsi_score.py`、`tests/test_rsi.py`、`.github/`、`LICENSE`、`assets/fonts/`，改了整轮作废。
- 改到 `check_all.py`、`render.py`、`build.py`、`手排.py` 的 PR 自动加 `risk:high`，并提示审查者对照前后样张。即使本轮评分不受影响，合并后它会成为下一轮的裁判，所以必须人工把关。
- 试做 Agent 只能写被忽略的 `.rsi/` 目录，碰了仓库文件即中止；看图评审 Agent 所在 job 只交出 `review.json`，别的改动不会被用到。
- 剩下的风险是补丁里的代码在打分时做手脚（例如渲染时改写检查结果）。这类改动一定出现在 PR 的 diff 里，审查时要留意。

## 防止原地打转

- **一轮只改一处**，PR 说明要引用卡点编号、报错或页码作为证据。
- **往期记录**：改进 Agent 会读到最近 10 个带 `rsi` 标签的 PR 的结果和**维护者**的评论与审查意见（其他人的评论被过滤掉）。被关闭的方向不再提；关 PR 时写一句原因最有用。
- **不叠加**：还有未处理的 `rsi` PR 时，本轮跳过。
- **没把握就不改**：改进 Agent 可以只写分析（`.agent-out/no-change.md`），这一轮不出 PR，分析出现在运行摘要里。

## 一次性配置

在 [Agent 工作流的一次性配置](agent-workflow.md#一次性配置) 之外：

1. Variables 里加 `AGENT_RSI = true` 打开每周定时运行（手动运行不受这个开关限制）。
2. 运行一次 **Sync Labels**，同步新增的 `rsi` 标签。

每轮大约运行三个 Agent（试做最多 120 轮、改进最多 80 轮、评审最多 40 轮），注意用量。

## 常用操作

| 想做什么 | 怎么做 |
|---|---|
| 立刻跑一轮 | Actions → **Agent RSI** → Run workflow，可指定试做题目 |
| 看本轮发生了什么 | 运行页的 Summary；成品、卡点、前后样张在运行产物 `rsi-<run_id>` 里 |
| 不接受某个方向 | 关闭 PR 并评论原因，下一轮会读到 |
| 本地跑基准 | `python tools/rsi_score.py bench --out .rsi/baseline` |
| 本地比较两次结果 | `python tools/rsi_score.py compare .rsi/baseline/score.json .rsi/candidate/score.json --allow-missing-review`（不加时成图有变化必须给 `--review`） |
| 新增基准用例或试做题目 | 维护者在 `bench/cases/<名字>/制作.py` 或 `bench/briefs/<名字>.md` 里加；素材只能来自 `bench/make_assets.py` |

## 局限

- 基准素材是生成的夹具，量得出排版、断行、检查和流程的问题，量不出查证和找素材的能力（CI 里不联网下载素材）。
- macOS 专用的 Vision / AppKit 工具在 CI 里用不了，涉及它们的改进只能由维护者在本机验证。
- 试做每轮只做一个题目，结果有随机性；单轮的卡点只当线索，靠多轮累积和维护者判断取舍。
