"""对照.py 在用不了 Vision OCR 的环境要给出可读报错。"""

import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import 对照  # noqa: E402


class CompareOcrErrorTest(unittest.TestCase):
    def assert_explained(self, platform, swiftc):
        with mock.patch.object(对照, "OCR", Path("/nonexistent/bin/ocr")), \
                mock.patch.object(对照.sys, "platform", platform), \
                mock.patch("shutil.which", return_value=swiftc), \
                mock.patch.object(Path, "mkdir"), \
                mock.patch.object(对照.subprocess, "run", side_effect=FileNotFoundError("swiftc")):
            with self.assertRaisesRegex(SystemExit, "--no-ocr"):
                对照.ocr_lines("不会读到.png")

    def test_macos_without_swiftc(self):
        self.assert_explained("darwin", None)

    def test_not_macos(self):
        self.assert_explained("linux", "/usr/bin/swiftc")


if __name__ == "__main__":
    unittest.main()
