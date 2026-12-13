"""Host-side hardware fakes: python3 -m unittest discover -s tests -v."""

import importlib.util
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import Mock, patch


ROOT = Path(__file__).resolve().parents[1]


def load_module(name, filename):
    spec = importlib.util.spec_from_file_location(name, ROOT / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class StopStation(BaseException):
    """Stop the existing infinite loop without entering its error handler."""


class DisplayTests(unittest.TestCase):
    def setUp(self):
        self.events = []
        self.frame = Mock()
        self.frame.show.side_effect = lambda: self.events.append("display")
        self.bus = Mock()
        self.bus.scan.return_value = [0x3C]
        self.pin = Mock()
        self.pin.value.return_value = 1
        self.pin_factory = Mock(return_value=self.pin, IN=0, OUT=1, PULL_UP=2)
        self.machine = types.SimpleNamespace(
            Pin=self.pin_factory, I2C=Mock(return_value=self.bus), reset=Mock())
        self.wlan = Mock()
        self.wlan.isconnected.return_value = True
        self.network = types.SimpleNamespace(
            STA_IF=0, AP_IF=1, WLAN=Mock(return_value=self.wlan))
        self.driver = types.SimpleNamespace(SSD1306_I2C=Mock(return_value=self.frame))
        self.modules = {
            "machine": self.machine, "network": self.network, "ssd1306": self.driver,
        }
        self.addCleanup(patch.stopall)
        patch.dict(sys.modules, self.modules).start()
        patch("builtins.print").start()
        self.oled = load_module("weather_display_test", "weather_display.py")

    def text_lines(self):
        return [call.args for call in self.frame.text.call_args_list]

    def test_scan_wiring_startup_and_initialize_only_once(self):
        self.assertTrue(self.oled.initialize())
        self.assertTrue(self.oled.initialize())
        self.machine.I2C.assert_called_once_with(
            0, scl=self.pin, sda=self.pin, freq=400000, timeout=50000)
        self.assertEqual(self.pin_factory.call_args_list[0].args, (1,))
        self.assertEqual(self.pin_factory.call_args_list[1].args, (0,))
        self.bus.scan.assert_called_once_with()
        self.driver.SSD1306_I2C.assert_called_once_with(128, 64, self.bus, addr=0x3C)
        self.assertEqual(self.text_lines(), [("wthrbddy", 32, 0)])
        self.frame.fill_rect.assert_called()
        self.wlan.active.assert_not_called()
        self.wlan.connect.assert_not_called()
        self.network.WLAN.assert_not_called()

    def test_large_readings_units_centering_and_screen_bounds(self):
        self.oled.initialize()
        for temp_f, humidity, expected_temp, expected_humidity in (
            (42.5, 65.0, "42.5°F", "65.0%"),
            (-40.0, 0.0, "-40.0°F", "0.0%"),
            (176.0, 100.0, "176.0°F", "100.0%"),
            (None, None, "--.-°F", "--.-%"),
        ):
            self.frame.text.reset_mock()
            self.frame.fill_rect.reset_mock()
            with patch.object(self.oled, "_draw_large", wraps=self.oled._draw_large) as draw:
                self.assertTrue(self.oled.update(temp_f, humidity))
            self.assertEqual([call.args for call in draw.call_args_list],
                             [(expected_temp, 13), (expected_humidity, 40)])
            self.assertEqual(self.text_lines(), [("wthrbddy", 32, 0)])
            rows = {13: [], 40: []}
            for call in self.frame.fill_rect.call_args_list:
                x, y, width, height, color = call.args
                self.assertEqual((width, height, color), (3, 3, 1))
                self.assertGreaterEqual(x, 0)
                self.assertLessEqual(x + width, 128)
                self.assertGreaterEqual(y, 13)
                self.assertLessEqual(y + height, 61)
                rows[13 if y < 40 else 40].append((x, y))
            for top, pixels in rows.items():
                left = min(x for x, _ in pixels)
                right = max(x for x, _ in pixels) + 3
                self.assertLessEqual(abs(left - (128 - right)), 1)
                self.assertEqual(max(y for _, y in pixels) + 3 - top, 21)
        self.network.WLAN.assert_not_called()

    def test_large_font_renders_fahrenheit_and_percent_symbols(self):
        self.oled.initialize()
        self.frame.fill_rect.reset_mock()
        self.oled._draw_large("F%", 13)
        pixels = set()
        for call in self.frame.fill_rect.call_args_list:
            x, y, width, height, _ = call.args
            pixels.update((px, py) for px in range(x, x + width)
                          for py in range(y, y + height))
        # Independent bitmap checks catch mirrored/transposed glyphs and scaling errors.
        expected = (
            "#####.##..#",
            "#.....##..#",
            "#........#.",
            "####....#..",
            "#......#...",
            "#.....#..##",
            "#.....#..##",
        )
        expected_pixels = {
            (47 + column * 3 + dx, 13 + row * 3 + dy)
            for row, line in enumerate(expected)
            for column, value in enumerate(line) if value == "#"
            for dx in range(3) for dy in range(3)
        }
        self.assertEqual(pixels, expected_pixels)

    def test_setup_messages_wrap_and_stay_inside_screen(self):
        self.oled.initialize()
        self.frame.text.reset_mock()
        self.assertTrue(self.oled.message('x' * 32, 'home\u00e9', 'a', 'b', 'c', 'overflow'))
        lines = self.text_lines()
        self.assertEqual(lines[0], ('wthrbddy', 32, 0))
        self.assertEqual(lines[1:4], [('x' * 16, 0, 16), ('x' * 16, 0, 24),
                                      ('home?', 0, 32)])
        self.assertEqual(len(lines), 7)
        for text, x, y in lines[1:]:
            self.assertLessEqual(x + len(text) * 8, 128)
            self.assertLessEqual(y + 8, 64)

    def test_setup_message_failure_disables_display_but_not_readings(self):
        self.oled.initialize()
        self.frame.show.side_effect = OSError('unplugged')
        self.assertFalse(self.oled.message('Starting setup'))
        self.frame.reset_mock()
        self.assertFalse(self.oled.message('WiFi connected'))
        self.assertFalse(self.oled.update(72.4, 65))
        self.frame.fill.assert_not_called()

    def test_missing_display_is_not_retried(self):
        self.bus.scan.return_value = [0x3D]
        self.assertFalse(self.oled.initialize())
        self.assertFalse(self.oled.initialize())
        self.assertFalse(self.oled.update(42.5, 65.0))
        self.bus.scan.assert_called_once_with()
        self.driver.SSD1306_I2C.assert_not_called()

    def test_scan_and_initialization_errors_are_contained(self):
        for failing_call in (self.machine.I2C, self.bus.scan, self.driver.SSD1306_I2C):
            with self.subTest(failing_call=failing_call):
                oled = load_module("weather_display_test", "weather_display.py")
                failing_call.side_effect = OSError("bus failure")
                self.assertFalse(oled.initialize())
                self.assertFalse(oled.update(42.5, 65.0))
                failing_call.side_effect = None

    def test_missing_driver_is_contained(self):
        with patch.dict(sys.modules, {"ssd1306": None}):
            self.assertFalse(self.oled.initialize())
            self.assertFalse(self.oled.update(42.5, 65.0))

    def test_drawing_and_refresh_errors_disable_further_display_io(self):
        for failing_call in (self.frame.show, self.frame.fill_rect):
            with self.subTest(failing_call=failing_call):
                oled = load_module("weather_display_test", "weather_display.py")
                self.assertTrue(oled.initialize())
                failing_call.side_effect = OSError("disconnected")
                self.assertFalse(oled.update(42.5, 65.0))
                self.frame.reset_mock()
                self.assertFalse(oled.update(43.0, 66.0))
                self.assertFalse(oled.initialize())
                self.frame.fill.assert_not_called()
                failing_call.side_effect = None

    def test_vendored_driver_sends_128_by_64_buffer_to_expected_address(self):
        class FrameBuffer:
            def __init__(self, buffer, width, height, format):
                pass

            def fill(self, value):
                pass

        with patch.dict(sys.modules, {
            "framebuf": types.SimpleNamespace(FrameBuffer=FrameBuffer, MONO_VLSB=0),
            "micropython": types.SimpleNamespace(const=lambda value: value),
        }):
            driver = load_module("ssd1306_test", "ssd1306.py")
            oled = driver.SSD1306_I2C(128, 64, self.bus, addr=0x3C)
            self.assertEqual(len(oled.buffer), 1024)
            self.bus.writevto.assert_called_once_with(0x3C, [b"\x40", oled.buffer])
            self.bus.writeto.side_effect = OSError("no acknowledgement")
            with self.assertRaises(OSError):
                oled.show()


if __name__ == "__main__":
    unittest.main()
