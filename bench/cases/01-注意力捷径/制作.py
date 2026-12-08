"""RSI 基准用例 01：暗底正式稿（封面＋10 张内页），覆盖纸条红圈/下划线、照片出血、整页压暗底图、大数字、问句贴条、
typo 正文、聊天截图、大字定义页和编号收尾。素材由 bench/make_assets.py 生成，内容是虚构的玩具论文，只用来量排版。

由 tools/rsi_score.py 调用：环境变量 RSI_NOTE 是笔记目录（素材已生成在里面），手排.py 已在 sys.path 上。
改这个文件会改变基准，只能由维护者改。
"""
import os
from pathlib import Path

import 手排 as S
from 手排 import H, headline, big, body, sticker, label, bottom, page, backdrop

S.init(Path(os.environ["RSI_NOTE"]), protect=["AI", "copy task"])
A = "assets/"
PDF = "research/pdf/toy_paper.pdf"
FULL = 1490
pages = S.pages
pages.clear()


def strip_of(phrase, **kw):
    b = S.find(PDF, 0, phrase)
    return S.strip(PDF, 0, [0.08, b[1] - 0.006, 0.94, b[3] + 0.006], FULL, **kw)


# 封面
cv = S.Canvas()
ph = cv.put(S.photo(A + "lab.jpg", 1300, crop=[0.05, 0.1, 0.95, 0.7]), 0, 120, bleed="full")
st = cv.put(strip_of("previous token", circles=["previous token"]), 0, (ph[1] + ph[3]) * H - 40, bleed="full")
c = cv.save("P00")
pages.append(page(c, [label("实验用的小模型", 0.05, ph[1] + 0.02),
                      headline("小模型学会了抄近路，", 0.055, 0.74, 112),
                      headline("[[它真的懂了吗？]]", 0.055, 0.83, 140)], layout="cover"))

# P1 反差钩子：大数字
cv = S.Canvas()
h = headline("48 个注意力头，\n[[37 个只看上一个词]]", 0.035, 0.022, 108)
s = cv.put(strip_of("37 of 48 heads", unders=["37 of 48 heads"]), 0, (bottom(h) + 0.2) * H, bleed="full")
c = cv.save("P01")
t = body("训练到第 2000 步，大部分注意力头只盯着前一个词——它们学会的不是理解，而是抄。", 0.035, s[1] + s[3] + 0.01, 0.93, 58, typo=True)
pages.append(page(c, [h, big("37 个", 0.035, bottom(h) + 0.01, 200, w=0.6), t, sticker("这算学会了吗？", 0.035, bottom(t) + 0.03, 72)],
                  backdrop=backdrop(A + "server.jpg", 0.6)))

# P2 一个看得懂的大例子：删掉这些头
cv = S.Canvas()
h = headline("把它们删掉，\n[[准确率掉了一半]]", 0.035, 0.022, 116)
s = cv.put(strip_of("accuracy drops", circles=["54.8%"]), 0, bottom(h) * H + 30, bleed="full")
d = cv.put(S.photo(A + "desk.jpg", 760, crop=[0.1, 0.2, 0.9, 0.8]), 0, (s[1] + s[3]) * H + 10, bleed="right")
c = cv.save("P02")
pages.append(page(c, [h, big("91.2%\n→54.8%", 0.035, d[1] + 0.02, 130, w=0.45),
                      body("复制任务上，删掉这 37 个头，模型几乎不会做了。", 0.035, d[1] + d[3] + 0.01, 0.93, 58, typo=True)]))

# P3 聊天截图当证据
cv = S.Canvas()
h = headline("问它这篇论文在不在，\n[[它说：复查过了]]", 0.035, 0.022, 110)
q = cv.put(S.photo(A + "chat.png", 1200, circles=[[0.04, 0.3, 0.62, 0.42]]), 0, bottom(h) * H + 20, bleed="left")
c = cv.save("P03")
t = body("这篇论文是虚构的，可回答一样流畅、一样肯定。", 0.035, q[1] + q[3] + 0.02, 0.93, 60, typo=True)
pages.append(page(c, [h, t, sticker("它为什么这么肯定？", 0.035, bottom(t) + 0.03, 68)]))

# P4 整页压暗底图配大数字
pages.append(page(None, [headline("100 次提问里，\n[[14 次编了出处]]", 0.035, 0.022, 112),
                         big("14%", 0.035, 0.36, 220),
                         body("编出来的引文有作者、有年份、有期刊名，看起来和真的没有区别。", 0.035, 0.56, 0.9, 60, typo=True)],
                  backdrop=backdrop(A + "street.jpg", 0.55)))

# P5 原话纸条＋中文译句
cv = S.Canvas()
h = headline("论文作者自己写：\n[[它不理解文本]]", 0.035, 0.022, 116)
s = cv.put(strip_of("does not understand", circles=["does not understand"]), 0, bottom(h) * H + 40, bleed="full")
c = cv.save("P05")
pages.append(page(c, [h, body("「模型并不理解文本，它只是在预测下一个词。」", 0.035, s[1] + s[3] + 0.03, 0.93, 64, typo=True),
                      big("预测下一个词", 0.035, s[1] + s[3] + 0.16, 140)],
                  backdrop=backdrop(A + "screen.jpg", 0.65)))

# P6 照片出血＋两段正文
cv = S.Canvas()
h = headline("流利，\n[[不等于正确]]", 0.035, 0.022, 124)
p = cv.put(S.photo(A + "board.jpg", 900, crop=[0.1, 0.1, 0.9, 0.9]), 0, bottom(h) * H + 10, bleed="right")
c = cv.save("P06")
pages.append(page(c, [h, body("训练目标只奖励「猜对下一个词」，没有一项奖励「说的是真的」。", 0.035, p[1] + p[3] + 0.01, 0.93, 58, typo=True),
                      body("所以它越会说，越像懂了。", 0.035, p[1] + p[3] + 0.1, 0.93, 58, typo=True)]))

# P7 大字定义页
pages.append(page(None, [headline("一句话说清：\n[[捷径复制]]", 0.035, 0.022, 120),
                         big("像在推理，\n其实在抄近路", 0.035, 0.3, 150, align="left"),
                         body("论文把这种现象叫作 shortcut copying。", 0.035, 0.78, 0.9, 58, typo=True)]))

# P8 纸条下划线
cv = S.Canvas()
h = headline("为什么它会\n[[编得这么像]]", 0.035, 0.022, 120)
s = cv.put(strip_of("Nothing in the loss", unders=["Nothing in the loss rewards truth"]), 0, bottom(h) * H + 30, bleed="full")
s2 = cv.put(strip_of("fluent answer", circles=["fluent"]), 0, (s[1] + s[3]) * H + 10, bleed="full")
c = cv.save("P08")
pages.append(page(c, [h, body("损失函数里没有一项在奖励「真」，流利和正确就被混在了一起。", 0.035, s2[1] + s2[3] + 0.02, 0.93, 58, typo=True)],
                  backdrop=backdrop(A + "lab.jpg", 0.7)))

# P9 收尾：毛笔金句＋三条编号思考
pages.append(page(None, [headline("会说，\n[[不等于会想]]", 0.035, 0.022, 130),
                         body("1. 看到流利的回答，先问一句出处。", 0.035, 0.32, 0.9, 60, typo=True),
                         body("2. 准确率高，不代表它学会了你以为的东西。", 0.035, 0.44, 0.9, 60, typo=True),
                         body("3. 删掉一部分再看，常常比看整体更能说明问题。", 0.035, 0.56, 0.9, 60, typo=True),
                         sticker("你被它骗过吗？", 0.035, 0.72, 72)]))

# 骨架、文字位置、视觉焦点：严格视觉检查按这些记录判断连续同骨架。
TAGS = [None, ("底图+大数字", "上", "数字"), ("纸条+照片", "下", "纸条"), ("截图", "下", "截图"), ("底图+大数字", "中", "数字"),
        ("纸条+大字", "中", "纸条"), ("照片出血", "下", "照片"), ("大字定义", "中", "定义"), ("双纸条", "下", "纸条"),
        ("编号收尾", "中", "金句")]
for pg, tag in zip(pages, TAGS):
    if tag:
        pg["skeleton"], pg["text_position"], pg["visual_focus"] = tag

S.write_script("RSI 基准 01：注意力捷径", "bench/cases/01-注意力捷径/制作.py", account="基准账号")
