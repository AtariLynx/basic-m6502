import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def unpack(data, bpp):
    """Decode a packed Suzy sprite into lines of pixel values."""
    lines, i = [], 0
    while data[i]:
        bits = "".join(format(b, "08b") for b in data[i + 1:i + data[i]])
        i += data[i]
        line, p = [], 0
        while len(bits) - p > 5 and bits[p:p + 5] != "00000":
            literal, count = bits[p] == "1", int(bits[p + 1:p + 5], 2) + 1
            p += 5
            for _ in range(count if literal else 1):
                # the hardware loses a pixel that ends on the last bit
                assert p + bpp < len(bits)
                line += [int(bits[p:p + bpp], 2)] * (1 if literal else count)
                p += bpp
        lines.append(line)
    assert i == len(data) - 1
    return lines


class BootScreenTest(unittest.TestCase):
    def test_linked_sprites_show_the_single_picture(self):
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            subprocess.run([sys.executable, str(ROOT / "tools/lynx/mktitle.py"), directory],
                           check=True)
            literal = (out / "titleimg.bin").read_bytes()
            want = [[n for b in literal[y * 82 + 1:y * 82 + 81] for n in (b >> 4, b & 15)]
                    for y in range(102)]
            equ = dict(re.findall(r"^(\w+)\t\.EQ\t(\S+)$", (out / "titleparts.i").read_text(), re.M))
            screen = [[None] * 160 for _ in range(102)]
            for name in ("BACK", "CHIP", "TEXT"):
                bpp = {"ONE": 1, "TWO": 2, "THREE": 3, "FOUR": 4}[equ[name + "_BITS"].split("_")[0]]
                pens = [int(d, 16) for key in sorted(equ) if key.startswith(name + "_PENS")
                        for d in equ[key][1:]]
                x, y = int(equ[name + "_HPOS"]), int(equ[name + "_VPOS"])
                data = (out / ("title%s.bin" % name.lower())).read_bytes()
                for dy, line in enumerate(unpack(data, bpp)):
                    for dx, value in enumerate(line):
                        if name == "BACK" or pens[value]:
                            screen[y + dy][x + dx] = pens[value]
            self.assertEqual(screen, want)


if __name__ == "__main__":
    unittest.main()
