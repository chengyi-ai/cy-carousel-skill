import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from 验证背景 import bright_text_error, FULL_DARK_MIN  # noqa: E402


class BrightTextErrorTest(unittest.TestCase):
    def test_message_has_darken_and_threshold(self):
        msg = bright_text_error(10, '记住三件事', 0.28, 142.4)
        self.assertIn('P10亮图文字缺少贴条', msg)
        self.assertIn('darken=0.28', msg)
        self.assertIn('0.3', msg)
        self.assertIn('142', msg)
        self.assertEqual(FULL_DARK_MIN, 0.30)


if __name__ == '__main__':
    unittest.main()
