"""Si7021 protocol, CRC rejection, conversions, and sensor selection."""

from pathlib import Path
import sys
import types
import unittest
from unittest.mock import Mock, call, patch

from test_weather_display import load_module
from test_reliability import Clock


class Si7021Tests(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.addCleanup(patch.stopall)
        patch.dict(sys.modules, {'utime': self.clock}).start()
        module = load_module('si7021_test', 'si7021.py')
        self.bus = Mock()
        self.sensor = module.Si7021(self.bus)

    def test_identity_requires_model_and_both_serial_crcs(self):
        for data, expected in ((b'\x15\x01\x28\x02\x03\x8a', True),
                               (b'\x14\x01\x28\x02\x03\x8a', False),
                               (b'\x15\x01\x00\x02\x03\x8a', False),
                               (b'\x15\x01\x28\x02\x03\x00', False),
                               (b'\x2a\xa1\xff\xff\xff\xff', False),
                               (b'', False)):
            with self.subTest(data=data):
                self.bus.readfrom.return_value = data
                self.assertEqual(self.sensor.identify(), expected)
        self.bus.readfrom.side_effect = OSError('Disconnected')
        self.assertFalse(self.sensor.identify())

    def test_crc_vectors_status_bits_and_conversions(self):
        # Fixed CRC vectors include RH status bits; temperature has both bits clear.
        self.bus.readfrom.side_effect = [b'\x68\x3a\x7c', b'\x66\x64\x70']
        self.sensor.measure()
        self.assertAlmostEqual(self.sensor.humidity(), 44.8880615234375)
        self.assertAlmostEqual(self.sensor.temperature(), 23.43156494140625)
        self.assertEqual(self.bus.writeto.call_args_list,
                         [call(0x40, b'\xf5'), call(0x40, b'\xf3')])
        self.assertEqual(self.bus.readfrom.call_args_list, [call(0x40, 3), call(0x40, 3)])
        self.assertEqual(self.clock.now, 80 + 30 + 15)

    def test_humidity_conversion_clamps_datasheet_overshoot(self):
        for humidity, expected in ((b'\x00\x02\x62', 0), (b'\xff\xfe\x1c', 100)):
            with self.subTest(expected=expected):
                self.bus.readfrom.side_effect = [humidity, b'\x66\x64\x70']
                self.sensor.measure()
                self.assertEqual(self.sensor.humidity(), expected)

    def test_bad_crc_and_short_reads_do_not_expose_stale_measurements(self):
        for bad in (b'\x68\x3a\x00', b'', b'\x68\x3a'):
            for failing_command in (0, 1):
                with self.subTest(bad=bad, failing_command=failing_command):
                    self.bus.readfrom.side_effect = [b'\x68\x3a\x7c', b'\x66\x64\x70']
                    self.sensor.measure()
                    responses = [b'\x68\x3a\x7c', b'\x66\x64\x70']
                    responses[failing_command] = bad
                    self.bus.readfrom.side_effect = responses
                    with self.assertRaises(OSError):
                        self.sensor.measure()
                    self.assertIsNone(self.sensor.temperature())
                    self.assertIsNone(self.sensor.humidity())

    def test_missing_sensor_is_bounded_and_recovers_on_next_measurement(self):
        self.bus.writeto.side_effect = OSError('No ACK')
        with self.assertRaises(OSError):
            self.sensor.measure()
        self.assertEqual(self.clock.now, 80)
        self.bus.writeto.side_effect = None
        self.bus.readfrom.side_effect = [b'\x68\x3a\x7c', b'\x66\x64\x70']
        self.sensor.measure()
        self.assertIsNotNone(self.sensor.temperature())


class SelectionTests(unittest.TestCase):
    def test_station_profiles_select_driver_and_dedicated_i2c_pins(self):
        source = Path(load_module('config_test', 'config.py').__file__).read_text()
        for station_id in (1, 2, 3, 4):
            with self.subTest(station_id=station_id):
                namespace = {}
                exec(source.replace('STATION_ID = 1', 'STATION_ID = %d' % station_id), namespace)
                config = types.SimpleNamespace(**namespace)
                pins = Mock(side_effect=lambda pin: pin)
                bus = Mock()
                dht = Mock()
                si = Mock()
                with patch.dict(sys.modules, {
                    'config': config, 'machine': types.SimpleNamespace(Pin=pins, I2C=bus),
                    'dht': types.SimpleNamespace(DHT22=dht),
                    'si7021': types.SimpleNamespace(Si7021=si),
                }):
                    factory = load_module('factory_test', 'weather_sensor.py')
                    sensor = factory.create_sensor()
                if station_id in (1, 2):
                    self.assertIs(sensor, dht.return_value)
                    dht.assert_called_once_with(15)
                    bus.assert_not_called()
                    si.assert_not_called()
                else:
                    self.assertIs(sensor, si.return_value)
                    bus.assert_called_once_with(1, sda=26, scl=27, freq=400000, timeout=50000)
                    si.assert_called_once_with(bus.return_value)
                    dht.assert_not_called()


if __name__ == '__main__':
    unittest.main()
