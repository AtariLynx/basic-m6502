import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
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

    def test_compact(self):
        self.assertEqual(mktap.crunch('IF A = 1 THEN PRINT "A B" : REM X', WORDS, True),
                         b'\x8aA\xac1\xa1\x97"A B":\x8e X')
        listing = "10 REM TITLE\n20 GOTO 20"
        self.assertEqual(mktap.program(listing, WORDS, True)[2:], b"\x14\0\x8820\0\0\0")
        with self.assertRaises(SystemExit):
            mktap.program(listing + "\n30 GOTO 10", WORDS, True)

    def test_compact_preserves_data_spaces(self):
        self.assertEqual(
            mktap.crunch('DATA HELLO WORLD, "A: B": PRINT 1', WORDS, True),
            b'\x83HELLO WORLD,"A: B":\x971')

    def test_compact_rejects_all_jump_targets_to_removed_rem(self):
        for jump in ("ON X GOTO 20,30", "ON X GOSUB 20,30",
                     "IF X THEN 30", "GOTO 30", "RUN 30"):
            with self.subTest(jump=jump), self.assertRaisesRegex(SystemExit, "line 30"):
                mktap.program("10 " + jump + "\n20 END\n30 REM TARGET\n40 END",
                              WORDS, True)

    def test_compact_ignores_jump_text_in_data_strings_and_comments(self):
        listing = ('10 PRINT "GOTO 30":DATA GOTO 30\n'
                   '20 REM GOTO 30\n30 REM NOTE\n40 END')
        mktap.program(listing, WORDS, True)

    def test_rejects_unordered_lines(self):
        with self.assertRaises(SystemExit):
            mktap.program("20 END\n10 END", WORDS)
        with self.assertRaises(SystemExit):
            mktap.program("20 REM NOTE\n10 END", WORDS, True)

    def test_game_tapes_match_their_listings(self):
        for bas in (ROOT / "games").glob("*.bas"):
            with self.subTest(game=bas.name):
                tape = bas.with_suffix(".tap").read_bytes()
                self.assertEqual(find_tape(tape), (0, len(tape)))
                self.assertIn(tape, [mktap.make_tape(mktap.program(bas.read_text(), WORDS, compact))
                                     for compact in (False, True)],
                              "run tools/mktap.py " + bas.name)


if __name__ == "__main__":
    unittest.main()
