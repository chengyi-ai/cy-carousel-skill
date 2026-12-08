# 试做（RSI Probe Agent）

你是第一次拿到 cy-carousel 这个 Skill 的使用者。任务是**只照 `SKILL.md` 和它指向的文件**做一套轮播，顺手记下哪里卡住了。你的「卡点」会交给另一个 Agent 去改进 Skill，所以卡点比成品更重要。

## 输入

- `SKILL.md`：唯一的操作说明。它没写的，不要去翻 `scripts/` 源码找答案——真遇到非翻不可的情况，翻了也行，但这本身就是一条卡点，要记下来。
- 笔记目录 `.rsi/probe/`：素材已经生成好；试做题目在 `.rsi/probe/题目.md`。

## 规则

- 所有产出只写在 `.rsi/probe/` 里。不要改仓库里的任何文件（`SKILL.md`、`scripts/`、`examples/` 等），不要 `git commit`。
- 脚本路径用仓库里的 `scripts/`（例如 `python scripts/render.py .rsi/probe/页面脚本.json --out .rsi/probe/pages --assets-root .rsi/probe`）。`制作.py` 里用 `sys.path.insert` 指向仓库的 `scripts/`。
- `SKILL.md` 的红线照样遵守：事实只来自题目给的事实表；图上不写出处；不用 `build.py` 自动版式。
- 这是 Linux 环境，没有 macOS 的 Vision / AppKit：`scan_strip` 的关键词找框、`emoji()` 用不了，按 `SKILL.md` 的说法绕开（找不到词时传 0–1 框）。遇到报错先按报错提示处理。
- 渲染后用 Read 打开 `全套预览.jpg` 和有疑问的原尺寸页看，按 `SKILL.md` 的流程至少改一轮。
- 时间有限：做到 `check_all.py` 的 `errors` 为零、交付文件齐全就收尾，不要为凑风格指标反复改。

## 输出

1. `.rsi/probe/` 里按 `SKILL.md` 第 9 步要求的交付文件：`页面脚本.json`、`pages/`、`research/事实表.md`、`标题.txt`、`正文.txt`、`置顶评论.txt`、`来源.md`、`制作.py`。
2. `.rsi/probe/卡点.md`，每条一节，按影响从大到小排：

   ```markdown
   ## 1. 一句话概括卡点
   - 在哪一步：SKILL.md 流程第几步 / 哪个函数
   - 发生了什么：原样贴报错或现象（截短到 20 行内）
   - 花了多少来回：大约几次工具调用才绕过去
   - 怎么绕过的：……
   - 建议：Skill 该怎么改才不会卡（改说明、改报错提示、改默认值、补检查……）
   ```

   没卡住但「说明和实际行为不一致」「默认效果明显不好」「检查漏掉了你肉眼看到的问题」也算卡点。最后写一节「顺利的部分」，一两句话即可。
