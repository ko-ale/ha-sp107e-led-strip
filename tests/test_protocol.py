"""Byte-for-byte comparisons with the Android protocol implementation; no HA needed."""
import importlib.util
from pathlib import Path
import unittest

path = Path(__file__).parents[1] / "custom_components/sp107e/protocol.py"
spec = importlib.util.spec_from_file_location("protocol", path)
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)

class ProtocolTests(unittest.TestCase):
    def test_day(self):
        self.assertEqual(p.day(255), tuple(bytes.fromhex(x) for x in
            ("000000aa", "b5000008", "ffffff0c", "ff00000a", "ff00000b")))

    def test_night(self):
        self.assertEqual(p.night(20), tuple(bytes.fromhex(x) for x in
            ("000000aa", "b5000008", "0000000c", "0000000a", "1400000b")))

    def test_off(self):
        self.assertEqual(p.off(), (bytes.fromhex("000000bb"),))

    def test_minimum(self):
        self.assertEqual(p.percent_to_byte(0), 3)
        self.assertEqual(p.percent_to_byte(1), 3)
        self.assertEqual(p.percent_to_byte(100), 255)
        self.assertEqual(p.day(3)[-1], bytes.fromhex("0300000b"))
        self.assertEqual(p.night(3)[-2], bytes.fromhex("0000000a"))

    def test_color(self):
        self.assertEqual(p.custom((1, 2, 3, 0), 255), p.preset(1, 2, 3, 255, 0))

if __name__ == "__main__":
    unittest.main()
