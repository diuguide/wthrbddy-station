"""HDC1080 identification, paired conversion, and failure recovery."""

import sys
import types
import unittest
from unittest.mock import Mock, call, patch

from test_reliability import Clock
from test_weather_display import load_module


class HDC1080Tests(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.addCleanup(patch.stopall)
        patch.dict(sys.modules, {'utime': self.clock}).start()
        self.bus = Mock()
        self.driver = load_module('hdc1080_test', 'hdc1080.py')
        self.sensor = self.driver.HDC1080(self.bus)

    def test_both_identity_registers_must_match(self):
        for manufacturer, device, expected in (
                (b'\x54\x49', b'\x10\x50', True),
                (b'\x54\x49', b'\x10\x00', False),
                (b'\xff\xff', b'\x10\x50', False)):
            with self.subTest(manufacturer=manufacturer, device=device):
                self.bus.readfrom_mem.side_effect = [manufacturer, device]
                self.assertEqual(self.sensor.identify(), expected)
        self.bus.readfrom_mem.side_effect = OSError('Disconnected')
        self.assertFalse(self.sensor.identify())

    def test_pair_conversion_and_heater_disabled(self):
        self.bus.readfrom.return_value = b'\x60\x00\x80\x00'
        self.sensor.measure()
        self.assertEqual(self.sensor.temperature(), 21.875)
        self.assertEqual(self.sensor.humidity(), 50)
        self.assertEqual(self.bus.writeto.call_args_list,
                         [call(0x40, b'\x02\x10\x00'), call(0x40, b'\x00')])
        self.bus.readfrom.assert_called_once_with(0x40, 4)
        self.assertEqual(self.clock.now, 20)

    def test_incomplete_or_invalid_data_clears_previous_sample(self):
        for data in (b'', b'\x60\x00', b'\xff\xff\xff\xff', b'\x60\x01\x80\x00',
                     b'\x60\x00\x80\x01'):
            with self.subTest(data=data):
                self.bus.readfrom.return_value = b'\x60\x00\x80\x00'
                self.sensor.measure()
                self.bus.readfrom.return_value = data
                with self.assertRaises(OSError):
                    self.sensor.measure()
                self.assertIsNone(self.sensor.temperature())
                self.assertIsNone(self.sensor.humidity())

    def test_disconnect_recovers_using_same_sensor_and_reapplies_configuration(self):
        self.bus.readfrom.return_value = b'\x60\x00\x80\x00'
        self.sensor.measure()
        self.bus.readfrom.side_effect = OSError('Disconnected')
        with self.assertRaises(OSError):
            self.sensor.measure()
        self.assertIsNone(self.sensor.temperature())
        self.bus.readfrom.side_effect = None
        self.sensor.measure()
        self.assertEqual(self.sensor.temperature(), 21.875)
        self.assertEqual(self.bus.writeto.call_args_list.count(call(0x40, b'\x02\x10\x00')), 3)


class DetectionTests(unittest.TestCase):
    def test_i2c_sensor_selection_requires_positive_identity(self):
        for si_matches, hdc_matches in ((True, False), (False, True), (False, False)):
            with self.subTest(si=si_matches, hdc=hdc_matches):
                config = load_module('config_test', 'config.py')
                config.SENSOR_TYPE = 'auto_i2c'
                si = Mock(identify=Mock(return_value=si_matches))
                hdc = Mock(identify=Mock(return_value=hdc_matches))
                with patch.dict(sys.modules, {
                    'config': config, 'machine': types.SimpleNamespace(Pin=Mock(), I2C=Mock()),
                    'si7021': types.SimpleNamespace(Si7021=Mock(return_value=si)),
                    'hdc1080': types.SimpleNamespace(HDC1080=Mock(return_value=hdc)),
                }), patch('builtins.print'):
                    factory = load_module('factory_test', 'weather_sensor.py')
                    if si_matches or hdc_matches:
                        self.assertIs(factory.create_sensor(), si if si_matches else hdc)
                    else:
                        with self.assertRaises(OSError):
                            factory.create_sensor()


if __name__ == '__main__':
    unittest.main()
