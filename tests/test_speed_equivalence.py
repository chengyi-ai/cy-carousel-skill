"""提速改动不得改变结果：立体标题只处理有字区域、检查缓存、后台存图。"""
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import render as RD  # noqa: E402
import 成图缓存  # noqa: E402
import 验证背景  # noqa: E402

CFG = {"accent": "#00E5FF", "tone": "暗"}


def full_canvas_3d(base, element):
    """参照实现：阴影、挤出层都在整张画布上做。"""
    canvas = base.copy()
    face = Image.new("RGBA", canvas.size)
    plain = {k: v for k, v in element.items() if k not in ("effect", "soft_shadow")}
    plain.update(stroke=1, tight_punctuation="all", punctuation_shift=.35)
    RD.draw_text(face, plain, CFG, 1440, 1920, [])
    mask = face.getchannel("A")
    shadow = element["soft_shadow"]
    soft = Image.new("RGBA", canvas.size, "#000000")
    soft.putalpha(mask.filter(ImageFilter.GaussianBlur(shadow["blur"])).point(lambda a: round(a * shadow["opacity"])))
    canvas.alpha_composite(soft, tuple(shadow["offset"]))
    solid = Image.new("RGBA", canvas.size, "#0C0C0C")
    solid.putalpha(mask)
    for offset in range(7, 0, -1):
        canvas.alpha_composite(solid, (offset, offset))
    canvas.alpha_composite(face)
    return canvas


class SpeedEquivalenceTests(unittest.TestCase):
    def test_3d_title_matches_full_canvas(self):
        base = Image.radial_gradient("L").resize((1440, 1920)).convert("RGBA")
        # 页中、贴右下角、超出左上角
        for box in ([.05, .3, .9, .2], [.75, .93, .5, .2], [-.03, -.02, .9, .2]):
            for blur in (0, 5, 14):
                element = {"kind": "text", "text": "抄近路，\n懂了吗", "box": box, "size": 118, "font": "headline",
                           "effect": "3d", "soft_shadow": {"blur": blur, "offset": [6, 7], "opacity": .43}}
                actual = base.copy()
                RD.draw_text(actual, element, CFG, 1440, 1920, [])
                self.assertEqual(actual.tobytes(), full_canvas_3d(base, element).tobytes(), (box, blur))

    def test_page_pixels_follow_file_changes(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "p01.png"
            Image.new("RGB", (1440, 1920), "#000000").save(path)
            self.assertEqual(成图缓存.page_pixels(path, (180, 240)).max(), 0)
            Image.new("RGB", (1440, 1920), "#FFFFFF").save(path)
            pixels = 成图缓存.page_pixels(path, (180, 240))
            self.assertEqual((pixels.shape, int(pixels.min())), ((240, 180, 3), 255))
            with self.assertRaises(ValueError):
                pixels[0, 0] = np.zeros(3)

    def test_visual_mask_follows_asset_changes(self):
        with tempfile.TemporaryDirectory() as td:
            script, asset = Path(td) / "页面脚本.json", Path(td) / "a.png"
            element = {"kind": "image", "path": "a.png", "box": [0, 0, 1, 1], "fit": "contain"}
            Image.new("RGBA", (1440, 1920), (255, 0, 0, 0)).save(asset)
            self.assertIsNone(验证背景.visual_mask(element, script, {"cover_only": False})[1])
            Image.new("RGBA", (1440, 1920), (255, 0, 0, 255)).save(asset)
            self.assertEqual(验证背景.visual_mask(element, script, {"cover_only": False})[1], [0, 0, 1440, 1920])

    def test_pages_before_a_failure_are_fully_saved(self):
        good = {"layout": "cover", "elements": [{"kind": "text", "text": "好", "box": [.1, .1, .8, .2]}]}
        bad = {"layout": "story", "elements": [{"kind": "text", "text": "溢出" * 80, "box": [.1, .1, .3, .02]}]}
        with tempfile.TemporaryDirectory() as td:
            script, out = Path(td) / "页面脚本.json", Path(td) / "pages"
            script.write_text(json.dumps({"pages": [good, bad]}, ensure_ascii=False), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "文字溢出"):
                RD.render(script, out)
            with Image.open(out / "p01.png") as im:
                im.load()
            script.write_text(json.dumps({"pages": [good]}, ensure_ascii=False), encoding="utf-8")
            report = RD.render(script, out)[0]
            self.assertEqual(report["sha256"], hashlib.sha256((out / "p01.png").read_bytes()).hexdigest())


if __name__ == "__main__":
    unittest.main()
