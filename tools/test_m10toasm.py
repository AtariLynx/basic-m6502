import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TRANSLATOR = ROOT / "tools/m10toasm.py"


class LoadSaveTranslationTest(unittest.TestCase):
    def translate(self, *args):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "m6502.src"
            subprocess.run(
                [sys.executable, str(TRANSLATOR), str(ROOT / "m6502.asm"),
                 str(output), *args],
                check=True, capture_output=True, text=True,
            )
            return output.read_text()

    def test_load_save_can_be_omitted(self):
        enabled = self.translate()
        disabled = self.translate("--define", "DISKO=0")
        for symbol in ("CQCOUT", "CQCSIN", "A1L", "A2L"):
            self.assertIn("\t" + symbol, enabled)
        for instruction in ("\tJSR\tCQCOUT", "\tJMP\tCQCOUT",
                            "\tJSR\tCQCSIN", "\tSTWD\tA1L", "\tSTWD\tA2L"):
            self.assertFalse(instruction in disabled, instruction)
        for keyword in ('\t.AT\t"LOAD"', '\t.AT\t"SAVE"'):
            self.assertIn(keyword, enabled)
            self.assertNotIn(keyword, disabled)


if __name__ == "__main__":
    unittest.main()
