import importlib.util
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from epyxbin import parse_bin
from sym2txt import parse


ROOT = Path(__file__).resolve().parents[1]
HAS_PY65 = importlib.util.find_spec("py65") is not None
if HAS_PY65:
    from py65.devices.mpu65c02 import MPU


@unittest.skipUnless(HAS_PY65 and shutil.which("asm"), "requires py65 and HandyAsm")
class KeyboardColorTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        (ROOT / "build").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / "build") as directory:
            name = Path(directory).name
            subprocess.run(
                ["asm", "basic.src", "+DSERIAL=0", "+DLCD=1", "+DKEYBOARD=1",
                 f"+O/build/{name}/basic.bin", f"+S/build/{name}/basic.sym"],
                cwd=ROOT / "src", check=True, stdout=subprocess.DEVNULL,
            )
            _, blocks = parse_bin((Path(directory) / "basic.bin").read_bytes())
            cls.image = bytearray(0x10000)
            for address, data in blocks:
                cls.image[address:address + len(data)] = data
            cls.symbols = dict(parse((Path(directory) / "basic.sym").read_bytes()))

    def setUp(self):
        self.memory = list(self.image)
        self.cpu = MPU(memory=self.memory)
        self.memory[self.symbols["ConRows"]] = 17

    def call(self, name, a=0, x=0, y=0):
        self.cpu.a, self.cpu.x, self.cpu.y = a, x, y
        self.cpu.sp = 0xff
        self.cpu.stPushWord(0x02ff)
        self.cpu.pc = self.symbols[name]
        for _ in range(500000):
            if self.cpu.pc == 0x0300:
                return
            self.cpu.step()
        self.fail(f"{name} did not return")

    def pixels(self, row, column, columns=1):
        return [
            pixel
            for y in range(row * 6, row * 6 + 6)
            for x in range(column * 2, (column + columns) * 2)
            for byte in [self.memory[0xdc00 + y * 80 + x]]
            for pixel in (byte >> 4, byte & 15)
        ]

    def test_keyboard_and_console_colors_survive_selection_and_hide(self):
        self.call("KbdShow")
        self.assertEqual(set(self.pixels(11, 7, 26)), {0, 2})
        self.assertEqual(set(self.pixels(12, 0)), {2})
        self.assertEqual(self.memory[self.symbols["KbdInk"]], 0)

        self.call("ConDrawAt", a=ord("1"), x=0, y=0)
        console = self.pixels(0, 0)
        self.assertEqual(set(console), {0, 1})

        self.memory[self.symbols["KbdPrev"]] = 0x20  # JOY_RIGHT
        self.call("KbdMove")
        self.assertEqual(set(self.pixels(12, 0)), {0})
        self.assertEqual(set(self.pixels(12, 3)), {2})
        self.assertEqual(self.pixels(12, 1), [pixel * 2 for pixel in console])
        self.assertEqual(self.memory[self.symbols["KbdInk"]], 0)

        self.call("KbdHide")
        self.assertEqual(set(self.pixels(12, 3)), {0})
        self.assertEqual(set(self.pixels(0, 0)), {0, 1})
        self.assertEqual(self.memory[self.symbols["ConRows"]], 17)


if __name__ == "__main__":
    unittest.main()
