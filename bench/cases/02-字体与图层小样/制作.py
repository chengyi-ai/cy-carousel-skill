"""RSI 基准用例 02：三页小样（mode=sample），覆盖正文字体切换（文楷）、两端对齐、hscale、
图片压文字的图层顺序（split_shadow + text-under-images）和中英混排 typo。素材由 bench/make_assets.py 生成。

由 tools/rsi_score.py 调用：环境变量 RSI_NOTE 是笔记目录，手排.py 已在 sys.path 上。改这个文件会改变基准，只能由维护者改。
"""
import json
import os
from pathlib import Path

import 手排 as S
from 手排 import H, headline, big, body, sticker, label, bottom, page, backdrop

NOTE = Path(os.environ["RSI_NOTE"])
S.init(NOTE, protect=["GPT-4o", "AI"])
A = "assets/"
pages = S.pages
pages.clear()

# 封面
cv = S.Canvas()
ph = cv.put(S.photo(A + "screen.jpg", 1300, crop=[0.1, 0.05, 0.9, 0.65]), 0, 110, bleed="full")
c = cv.save("Q00")
pages.append(page(c, [label("一块旧屏幕", 0.05, ph[1] + 0.02),
                      headline("同一句话，", 0.055, 0.74, 112),
                      headline("[[换一种字体读]]", 0.055, 0.83, 140)], layout="cover"))

# P1 文楷正文、两端对齐、横向压缩、中英混排
pages.append(page(None, [
    headline("正文字体，\n[[跟着题材走]]", 0.035, 0.022, 118),
    body("2024 年发布的 GPT-4o 能直接听声音、看图片——过去要三个模型接力完成的事，现在一个模型就够了……"
         "这句话用来检查破折号、省略号和数字换字体。", 0.035, 0.3, 0.93, 60, font="文楷", typo=True, justify=True),
    body("同样的内容，压到 0.95 宽度再排一次，看行尾是否还整齐，标点有没有挤到行首。", 0.035, 0.58, 0.93, 60,
         font="文楷", typo=True, justify=True, hscale=0.95),
    sticker("你更愿意读哪一段？", 0.035, 0.78, 68)],
    backdrop=backdrop(A + "desk.jpg", 0.7)))

# P2 图片压住文字边缘
cv = S.Canvas(split_shadow=True)
h = headline("图片压住字，\n[[层次就出来了]]", 0.035, 0.022, 116)
p = cv.put(S.photo(A + "server.jpg", 980, crop=[0.1, 0.1, 0.9, 0.8]), 0, bottom(h) * H + 120, bleed="right")
c = cv.save("Q02")
pages.append(page(c, [h, big("3 → 1", 0.035, bottom(h) + 0.02, 200, w=0.6),
                      body("底色、投影、文字、图片，四层从下往上叠。", 0.035, p[1] + p[3] + 0.01, 0.93, 58, font="文楷", typo=True)],
                  layer_order="text-under-images"))

S.write_script("RSI 基准 02：字体与图层小样", "bench/cases/02-字体与图层小样/制作.py", account="基准账号")
spec = NOTE / "页面脚本.json"
data = json.loads(spec.read_text(encoding="utf-8"))
data["mode"] = "sample"
spec.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
