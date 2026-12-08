#!/usr/bin/env python3
"""给 RSI 基准用例生成离线素材：一份小 PDF「论文」、几张抽象照片、一张聊天截图。

这些是测试夹具，不是交付素材：文字和图形都由本脚本按固定种子生成（CC0），
只用来在没有网络、没有 macOS 的 CI 里稳定地跑「手排 → 渲染 → 检查」。
同样的种子每次生成的字节一样，基准分数才可比。

    python bench/make_assets.py 输出目录
"""
import argparse
import random
import sys
from pathlib import Path

import pymupdf
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
SANS = ROOT / "assets/fonts/NotoSansSC[wght].ttf"

# 「论文」正文：基准用例只截其中含关键词的一两行做纸条。
PAPER = [
    ("A Toy Study of Attention in Small Language Models", 15),
    ("Anonymous Benchmark Authors", 10),
    ("Abstract", 12),
    ("We train a small model on a toy corpus and find that attention heads specialize early.", 10),
    ("After 2,000 steps, 37 of 48 heads attend mostly to the previous token.", 10),
    ("When we remove these heads, accuracy drops from 91.2% to 54.8% on the copy task.", 10),
    ("The model does not understand the text; it only predicts the next token.", 10),
    ("We call this behaviour shortcut copying and discuss why it looks like reasoning.", 10),
    ("1 Introduction", 12),
    ("Language models are trained to guess the next word. Nothing in the loss rewards truth.", 10),
    ("A fluent answer and a correct answer are different things, even when they look the same.", 10),
    ("In our experiments the model invented a citation in 14 of 100 prompts.", 10),
]


def make_pdf(path):
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    y = 72
    for text, size in PAPER:
        page.insert_text((60, y), text, fontsize=size, fontname="tiro" if size <= 10 else "tibo")
        y += size * 2.1 + (10 if size >= 12 else 0)
    doc.save(path)
    doc.close()


def scene(path, seed, size=(1600, 2000), palette=None):
    """抽象「照片」：渐变底 + 模糊色块 + 几何物体，有明暗和主体，够裁 3:4。"""
    rng = random.Random(seed)
    w, h = size
    c0, c1 = palette or [(rng.randrange(20, 90), rng.randrange(20, 90), rng.randrange(40, 120)) for _ in range(2)]
    im = Image.new("RGB", size)
    d = ImageDraw.Draw(im)
    for y in range(h):
        t = y / h
        d.line([(0, y), (w, y)], fill=tuple(round(a + (b - a) * t) for a, b in zip(c0, c1)))
    blobs = Image.new("RGB", size, (0, 0, 0))
    bd = ImageDraw.Draw(blobs)
    for _ in range(9):
        x, y, r = rng.randrange(w), rng.randrange(h), rng.randrange(120, 420)
        bd.ellipse([x - r, y - r, x + r, y + r], fill=tuple(rng.randrange(60, 230) for _ in range(3)))
    im = Image.blend(im, blobs.filter(ImageFilter.GaussianBlur(90)), 0.45)
    d = ImageDraw.Draw(im)
    for _ in range(5):
        x0, y0 = rng.randrange(w // 6, w * 2 // 3), rng.randrange(h // 6, h * 2 // 3)
        x1, y1 = x0 + rng.randrange(160, 520), y0 + rng.randrange(160, 620)
        fill = tuple(rng.randrange(120, 250) for _ in range(3))
        (d.rectangle if rng.random() < 0.5 else d.ellipse)([x0, y0, x1, y1], fill=fill, outline=(15, 15, 15), width=6)
    im.save(path, quality=90)


def chat(path):
    """浅色聊天截图：一问一答，英文，答案里有可圈的关键词。"""
    w, h = 1200, 760
    im = Image.new("RGB", (w, h), (247, 247, 248))
    d = ImageDraw.Draw(im)
    f = ImageFont.truetype(str(SANS), 34)
    rows = [
        ("user", "Is this paper real? Smith et al. 2019, Journal of Toy Models."),
        ("bot", "Yes, it is a real paper. I double-checked it,"),
        ("bot", "and you can find it in major research databases."),
    ]
    y = 60
    for who, text in rows:
        x = 520 if who == "user" else 60
        box = d.textbbox((x, y), text if who == "bot" else "Is this paper real?", font=f)
        if who == "user":
            d.rounded_rectangle([box[0] - 24, box[1] - 18, box[2] + 24, box[3] + 18], 22, fill=(225, 236, 255))
            d.text((x, y), "Is this paper real?", font=f, fill=(20, 20, 20))
            y += 110
            d.text((60, y), "Smith et al. 2019, Journal of Toy Models.", font=f, fill=(90, 90, 90))
        else:
            d.text((x, y), text, font=f, fill=(20, 20, 20))
        y += 90
    im.save(path)


PHOTOS = {
    "lab.jpg": (11, [(18, 30, 52), (70, 90, 120)]),
    "server.jpg": (23, [(10, 40, 40), (30, 110, 110)]),
    "desk.jpg": (37, [(60, 40, 20), (150, 120, 80)]),
    "street.jpg": (41, [(30, 30, 30), (120, 100, 90)]),
    "board.jpg": (53, [(20, 50, 20), (90, 140, 90)]),
    "screen.jpg": (67, [(5, 5, 25), (40, 60, 160)]),
}


def make(out):
    out = Path(out)
    (out / "assets").mkdir(parents=True, exist_ok=True)
    (out / "research/pdf").mkdir(parents=True, exist_ok=True)
    make_pdf(out / "research/pdf/toy_paper.pdf")
    for name, (seed, palette) in PHOTOS.items():
        scene(out / "assets" / name, seed, palette=palette)
    chat(out / "assets/chat.png")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out", type=Path)
    make(ap.parse_args(argv).out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
