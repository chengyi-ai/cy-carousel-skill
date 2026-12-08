# bench：RSI 的基准与试做题目

这里是 [RSI 工作流](../docs/rsi-workflow.md) 的裁判数据，不属于 Skill 流程，只由维护者修改（RSI 的改进 Agent 改了会被整轮拒收）。

- `cases/<名字>/制作.py`：固定的手排脚本。`tools/rsi_score.py bench` 会先用 `make_assets.py` 生成素材，再设 `RSI_NOTE` 为笔记目录运行它，然后渲染、用 `check_all.py --strict-visual` 检查。改动这些文件等于换了考卷，历史分数就不可比了。
- `briefs/<名字>.md`：给试做 Agent 的题目、素材清单和事实表，工作流按周轮换。
- `make_assets.py`：按固定种子生成玩具论文 PDF、抽象照片和聊天截图。内容是虚构的测试夹具（CC0），只用来量排版和流程，不能当真实素材或事实出处。

本地运行：

```bash
python tools/rsi_score.py bench --out .rsi/baseline
```
