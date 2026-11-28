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

    def test_day_to_night(self):
        self.assertEqual(p.transition(p.day(255), p.night(20)), tuple(bytes.fromhex(x) for x in
            ("0000000a", "1400000b", "0000000c")))

    def test_night_to_day(self):
        self.assertEqual(p.transition(p.night(20), p.day(255)), tuple(bytes.fromhex(x) for x in
            ("ffffff0c", "ff00000b", "ff00000a")))

    def test_night_brightness_only(self):
        self.assertEqual(p.transition(p.night(20), p.night(3)), (bytes.fromhex("0300000b"),))

    def test_day_brightness_only(self):
        self.assertEqual(p.transition(p.day(255), p.day(128)), tuple(bytes.fromhex(x) for x in
            ("8000000a", "8000000b")))

    def test_unknown_off_and_repeat_reassert(self):
        target = p.day(255)
        for previous in (None, p.off(), target):
            self.assertEqual(p.transition(previous, target), target)

    def test_color_change_dims_before_rgb(self):
        previous = p.custom((255, 0, 0, 0), 255)
        target = p.custom((0, 255, 0, 0), 20)
        self.assertEqual(p.transition(previous, target), tuple(bytes.fromhex(x) for x in
            ("1400000a", "00ff000c")))

    def test_all_deltas_reach_target_register_values(self):
        presets = [p.day(255), p.day(3), p.night(20), p.night(3),
                   p.custom((10, 20, 30, 60), 128), p.custom((0, 0, 0, 255), 50)]
        for previous in presets:
            for target in presets:
                with self.subTest(previous=previous, target=target):
                    registers = {packet[3]: packet for packet in previous}
                    for packet in p.transition(previous, target):
                        registers[packet[3]] = packet
                    self.assertEqual(registers, {packet[3]: packet for packet in target})

    def test_status_query(self):
        self.assertEqual(p.STATUS_QUERY, bytes.fromhex("00000002"))

    def test_parse_status(self):
        data = bytearray(26)
        data[0], data[5], data[10], data[11] = 1, 0xb5, 0, 20
        data[13:16] = bytes((0, 0, 0))
        first = bytes((0, 1)) + bytes(data[:13])
        second = bytes((0, 2)) + bytes(data[13:])
        self.assertEqual(p.parse_status(first, second), {
            "power": True, "effect": 181, "rgb_brightness": 0,
            "white_brightness": 20, "rgb": [0, 0, 0],
        })
        self.assertIsNone(p.parse_status(second, first))
        self.assertIsNone(p.parse_status(first[:-1], second))

    def test_prepare_without_power_on(self):
        self.assertEqual(p.prepare_packets(p.night(20)), tuple(bytes.fromhex(x) for x in
            ("b5000008", "0000000a", "0000000c", "1400000b")))

    def test_verified_off_preparation(self):
        status = {"power": False, "effect": 181, "rgb_brightness": 1,
                  "white_brightness": 20, "rgb": [0, 0, 0]}
        self.assertTrue(p.matches_preset(status, p.night(20), power=False))
        self.assertFalse(p.matches_preset(status, p.night(20), power=True))
        self.assertFalse(p.matches_preset({**status, "white_brightness": 255}, p.night(20), power=False))
        self.assertFalse(p.matches_preset(None, p.night(20), power=False))
        self.assertFalse(p.matches_preset(status, p.day(255), power=False))
        self.assertTrue(p.matches_preset({**status, "power": True, "rgb_brightness": 255,
            "white_brightness": 255, "rgb": [255, 255, 255]}, p.day(255), power=True))

if __name__ == "__main__":
    unittest.main()
