import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/lynx"))
import mktap  # noqa: E402
from lynxtape import find_tape  # noqa: E402

WORDS = mktap.read_tokens()


class MkTapTests(unittest.TestCase):
    def test_crunch(self):
        # expected bytes are what BASIC itself stores for these lines
        for text, expected in (
                ('PRINT TAB(3)"TO"', b'\x97 \x9d3)"TO"'),
                ("IFA>=BTHENGOTO10", b"\x8aA\xab\xacB\xa1\x8810"),
                ('?"A?B":DATA PRINT, "X:Y",TO:PRINT', b'\x97"A?B":\x83 PRINT, "X:Y",TO:\x97'),
                ("REM PRINT: ?", b"\x8e PRINT: ?"),
                ('A$="OPEN', b'A$\xac"OPEN')):
            with self.subTest(text=text):
                self.assertEqual(mktap.crunch(text, WORDS), expected)

    def test_rejects_unordered_lines(self):
        with self.assertRaises(SystemExit):
            mktap.program("20 END\n10 END", WORDS)

    def test_game_tapes_match_their_listings(self):
        for bas in (ROOT / "games").glob("*.bas"):
            with self.subTest(game=bas.name):
                tape = bas.with_suffix(".tap").read_bytes()
                self.assertEqual(find_tape(tape), (0, len(tape)))
                self.assertEqual(tape, mktap.make_tape(mktap.program(bas.read_text(), WORDS)),
                                 "run tools/lynx/mktap.py " + bas.name)


if __name__ == "__main__":
    unittest.main()
