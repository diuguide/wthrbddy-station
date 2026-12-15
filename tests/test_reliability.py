"""Failure and recovery tests with a deterministic MicroPython clock."""

import json
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import Mock, patch

from test_weather_display import load_module, StopStation


class Clock:
    def __init__(self):
        self.now = 0

    def ticks_ms(self):
        return self.now % (1 << 30)

    @staticmethod
    def ticks_add(value, delta):
        return (value + delta) % (1 << 30)

    @staticmethod
    def ticks_diff(a, b):
        return (a - b + (1 << 29)) % (1 << 30) - (1 << 29)

    def sleep_ms(self, delay):
        self.now += delay

    def sleep(self, seconds):
        self.now += int(seconds * 1000)


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / 'wifi.json'
        config = types.SimpleNamespace(CREDENTIALS_FILE=str(self.path))
        self.addCleanup(patch.stopall)
        patch.dict(sys.modules, {'config': config, 'network': Mock(), 'utime': Clock()}).start()
        patch('builtins.print').start()
        self.conn = load_module('storage_test', 'conn.py')

    def test_valid_save_load_and_replacement(self):
        self.conn.save_wifi_credentials('old', 'one')
        self.conn.save_wifi_credentials('home', '')
        self.assertEqual(self.conn.load_wifi_credentials(), ('home', ''))
        self.assertFalse(Path(str(self.path) + '.tmp').exists())

    def test_failed_save_preserves_working_settings(self):
        self.conn.save_wifi_credentials('old', 'good')
        with patch.object(self.conn.json, 'dump', side_effect=OSError('Flash full')):
            with self.assertRaises(OSError):
                self.conn.save_wifi_credentials('new', 'wrong')
        self.assertEqual(self.conn.load_wifi_credentials(), ('old', 'good'))
        self.assertFalse(Path(str(self.path) + '.tmp').exists())

    def test_failed_rename_preserves_working_settings(self):
        self.conn.save_wifi_credentials('old', 'good')
        with patch.object(self.conn.os, 'rename', side_effect=OSError('Flash error')):
            with self.assertRaises(OSError):
                self.conn.save_wifi_credentials('new', 'secret')
        self.assertEqual(self.conn.load_wifi_credentials(), ('old', 'good'))

    def test_missing_corrupt_and_wrong_type_settings_need_setup(self):
        self.assertEqual(self.conn.load_wifi_credentials(), (None, None))
        for value in ('{bad', '[]', 'null', '{"ssid":7}', '{"ssid":""}', '{"ssid":"ok","password":2}'):
            with self.subTest(value=value):
                self.path.write_text(value)
                self.assertEqual(self.conn.load_wifi_credentials(), (None, None))

    def test_utf8_byte_limits_and_whitespace_are_preserved(self):
        self.assertEqual(self.conn.validate_credentials(' home ', ' pass '), (' home ', ' pass '))
        with self.assertRaises(ValueError):
            self.conn.validate_credentials('é' * 17, '')
        with self.assertRaises(ValueError):
            self.conn.validate_credentials('home', 'é' * 33)

    def test_reset_removes_both_files_and_is_idempotent(self):
        self.conn.save_wifi_credentials('home', 'secret')
        Path(str(self.path) + '.tmp').write_text('partial')
        self.conn.remove_wifi_credentials()
        self.conn.remove_wifi_credentials()
        self.assertFalse(self.path.exists())
        self.assertFalse(Path(str(self.path) + '.tmp').exists())


class ButtonTests(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.pin = Mock()
        self.pin.value.return_value = 1
        factory = Mock(return_value=self.pin, IN=0, OUT=1, PULL_UP=2)
        self.click = Mock()
        self.reset = Mock()
        self.hold = Mock()
        self.addCleanup(patch.stopall)
        patch.dict(sys.modules, {'utime': self.clock, 'machine': types.SimpleNamespace(Pin=factory),
                                'config': load_module('config_test', 'config.py')}).start()
        module = load_module('button_test', 'button.py')
        self.button = module.Button(self.click, self.hold, self.reset)

    def edge(self, value, duration=40):
        self.pin.value.return_value = value
        self.button.poll()
        self.clock.sleep_ms(duration)
        self.button.poll()

    def click_once(self):
        self.edge(0)
        self.edge(1)

    def test_bounce_is_ignored_and_five_releases_request_setup(self):
        self.edge(0, 10)
        self.edge(1, 10)
        self.click.assert_not_called()
        for _ in range(5):
            self.click_once()
        self.assertTrue(self.button.setup_requested)
        self.assertEqual([c.args[0] for c in self.click.call_args_list], [1,2,3,4,5])

    def test_timeout_resets_count_and_tick_wrap_is_supported(self):
        self.clock.now = (1 << 30) - 50
        self.click_once()
        self.clock.sleep_ms(1100)
        self.button.poll()
        self.assertEqual(self.button.click_count, 0)
        self.click_once()
        self.assertEqual(self.button.click_count, 1)

    def test_hold_warns_then_resets_once_and_release_cancels(self):
        self.edge(0)
        self.clock.sleep_ms(2000)
        self.button.poll()
        self.hold.assert_called_once_with(2)
        self.edge(1)
        self.reset.assert_not_called()
        self.edge(0)
        self.clock.sleep_ms(10000)
        self.button.poll()
        self.button.poll()
        self.reset.assert_called_once_with()
        self.assertFalse(self.button.setup_requested)


class RuntimeTests(unittest.TestCase):
    def run_station(self, duration=6500, status=200, http_error=False, sensor_error=False,
                    wifi=False, recover=False, oled_failure=False, latency=0,
                    station_id=1, init_error=False, fail_after=None, hdc=False,
                    connect_latency=0, press_before_upload=False, temperatures=None):
        clock = Clock()
        sensor = Mock()
        measured_at = []
        def measure():
            measured_at.append(clock.now)
            if sensor_error or (fail_after is not None and len(measured_at) > fail_after):
                raise OSError('Sensor disconnected')
        sensor.measure.side_effect = measure
        sensor.temperature.return_value = 20
        if temperatures is not None:
            sensor.temperature.side_effect = temperatures
        sensor.humidity.return_value = 50
        dht = types.SimpleNamespace(DHT22=Mock(return_value=sensor))
        wlan = Mock()
        wlan.isconnected.return_value = wifi
        button = types.SimpleNamespace(pressed=False, click_count=0,
                                       poll=Mock(side_effect=lambda: clock.now >= duration))
        if press_before_upload:
            def poll():
                if button.poll.call_count == 2:
                    button.pressed = True
                return clock.now >= duration
            button.poll.side_effect = poll
        oled = Mock()
        oled.update.return_value = not oled_failure
        response = Mock(status_code=status)
        uploads_at = []
        def get(*args, **kwargs):
            uploads_at.append(clock.now)
            clock.now += latency
            if http_error:
                raise OSError('Network unreachable')
            return response
        requests = types.SimpleNamespace(get=Mock(side_effect=get))
        def connect(*args, **kwargs):
            clock.now += connect_latency
            if recover:
                wlan.isconnected.return_value = True
            return recover
        connector = Mock(side_effect=connect)
        config = load_module('config_test', 'config.py')
        config.STATION_ID = station_id
        config.SENSOR_TYPE = 'auto_i2c' if station_id in (3, 4) else 'dht22'
        config.MAX_TEMPERATURE_C = 80 if config.SENSOR_TYPE == 'dht22' else 125
        bus_factory = Mock(side_effect=OSError('I2C unavailable')) if init_error else Mock()
        sensor.identify.return_value = True
        si_factory = Mock(return_value=Mock(identify=Mock(return_value=False)) if hdc else sensor)
        hdc_factory = Mock(return_value=sensor)
        with patch.dict(sys.modules, {
            'config':config, 'dht':dht, 'machine':types.SimpleNamespace(Pin=Mock(), I2C=bus_factory),
            'si7021':types.SimpleNamespace(Si7021=si_factory),
            'hdc1080':types.SimpleNamespace(HDC1080=hdc_factory),
            'utime':clock, 'network':types.SimpleNamespace(STA_IF=0,WLAN=Mock(return_value=wlan)),
            'urequests':requests, 'conn':types.SimpleNamespace(connect_to_wifi=connector),
        }), patch('builtins.print'):
            module = load_module('runtime_test', 'temp_1.py')
            module.main(oled, button, 'home', 'secret')
        return types.SimpleNamespace(module=module, sensor=sensor, dht=dht, measured_at=measured_at,
            requests=requests, uploads_at=uploads_at, response=response, connector=connector,
            button=button, oled=oled, clock=clock, config=config,
            bus_factory=bus_factory, si_factory=si_factory, hdc_factory=hdc_factory)

    def test_hdc1080_detection_uploads_with_station_three_id(self):
        run = self.run_station(wifi=True, station_id=3, hdc=True)
        run.hdc_factory.assert_called_once()
        run.dht.DHT22.assert_not_called()
        self.assertEqual(run.requests.get.call_args.args, (run.config.BASE_URL+'68.0-50.0-3',))

    def test_hdc1080_read_failure_stops_uploads_until_sensor_recovers(self):
        run = self.run_station(wifi=True, station_id=3, hdc=True, fail_after=1)
        self.assertEqual(run.uploads_at, [0])
        self.assertEqual(run.oled.update.call_args.kwargs, {'status':'Sensor retry'})

    def test_si7021_stations_reuse_sensor_and_upload_with_correct_id(self):
        for station_id in (3, 4):
            with self.subTest(station_id=station_id):
                run = self.run_station(wifi=True, station_id=station_id)
                run.si_factory.assert_called_once()
                run.dht.DHT22.assert_not_called()
                self.assertEqual(run.measured_at, [0,2000,4000,6000])
                self.assertEqual(run.requests.get.call_args.args,
                                 (run.config.BASE_URL+'68.0-50.0-%d' % station_id,))

    def test_si7021_bus_initialization_failure_retries_without_stopping_buttons(self):
        run = self.run_station(wifi=True, station_id=3, init_error=True)
        self.assertEqual(run.bus_factory.call_count, 4)
        run.requests.get.assert_not_called()
        self.assertGreater(run.button.poll.call_count, 100)
        self.assertEqual(run.oled.update.call_args.kwargs, {'status':'Sensor retry'})

    def test_si7021_disconnection_never_uploads_old_measurement(self):
        run = self.run_station(wifi=True, station_id=3, fail_after=1)
        self.assertEqual(run.uploads_at, [0])
        self.assertEqual(run.oled.update.call_args.args, (None, None))
        self.assertEqual(run.oled.update.call_args.kwargs, {'status':'Sensor retry'})

    def test_station_two_keeps_dht22_and_its_upload_id(self):
        run = self.run_station(wifi=True, station_id=2)
        run.dht.DHT22.assert_called_once()
        run.si_factory.assert_not_called()
        run.bus_factory.assert_not_called()
        self.assertEqual(run.requests.get.call_args.args, (run.config.BASE_URL+'68.0-50.0-2',))

    def test_reuses_sensor_paces_samples_and_uploads_independently(self):
        run = self.run_station(wifi=True)
        run.dht.DHT22.assert_called_once()
        self.assertEqual(run.measured_at, [0,2000,4000,6000])
        self.assertEqual(run.uploads_at, [0,5000])
        self.assertEqual(run.response.close.call_count, 2)
        self.assertEqual(run.requests.get.call_args.kwargs, {'timeout':run.config.HTTP_TIMEOUT})
        self.assertEqual(run.requests.get.call_args.args, (run.config.BASE_URL+'68.0-50.0-1',))
        # The server's response body is never read or allocated.
        self.assertNotIn('text', run.response.__dict__)

    def test_upload_failures_back_off_but_sensor_and_button_keep_running(self):
        run = self.run_station(wifi=True, http_error=True, duration=31500)
        self.assertEqual(run.uploads_at, [0,10000,30000])
        self.assertGreater(len(run.measured_at), 10)
        self.assertGreater(run.button.poll.call_count, 100)
        self.assertTrue(any(c.kwargs.get('status') == 'Upload retry' for c in run.oled.update.call_args_list))

    def test_non_success_http_is_failure_and_socket_is_closed(self):
        run = self.run_station(wifi=True, status=503)
        run.response.close.assert_called_once()
        self.assertEqual(run.uploads_at, [0])
        self.assertTrue(any(c.kwargs.get('status') == 'Upload retry' for c in run.oled.update.call_args_list))

    def test_lost_wifi_keeps_reading_and_recovers_with_saved_credentials(self):
        run = self.run_station(wifi=False, recover=True)
        run.connector.assert_called_once()
        self.assertIs(run.connector.call_args.kwargs['service'], run.button.poll)
        self.assertGreater(len(run.uploads_at), 0)
        self.assertTrue(any(c.kwargs.get('status') == 'WiFi offline' for c in run.oled.update.call_args_list))

    def test_offline_retries_are_paced(self):
        run = self.run_station(wifi=False, duration=31000)
        self.assertEqual(run.connector.call_count, 2)
        run.requests.get.assert_not_called()
        self.assertGreater(len(run.measured_at), 10)

    def test_reconnection_samples_again_before_uploading_an_overdue_reading(self):
        run = self.run_station(wifi=False, recover=True, connect_latency=5000,
                               duration=6000)
        self.assertGreaterEqual(run.uploads_at[0], 5000)
        self.assertEqual(run.uploads_at[0], run.measured_at[1])

    def test_button_detected_before_upload_defers_blocking_network_work(self):
        run = self.run_station(wifi=True, press_before_upload=True, duration=1000)
        run.requests.get.assert_not_called()

    def test_sub_display_precision_changes_do_not_redraw_oled(self):
        run = self.run_station(wifi=True, temperatures=[20, 20.001, 20.002, 20.003])
        self.assertEqual(len(run.measured_at), 4)
        self.assertEqual(len(run.uploads_at), 2)
        run.oled.update.assert_called_once()

    def test_bad_sensor_never_uploads_stale_or_fake_values(self):
        run = self.run_station(wifi=True, sensor_error=True)
        run.requests.get.assert_not_called()
        self.assertEqual(run.oled.update.call_args.args, (None,None))
        self.assertEqual(run.oled.update.call_args.kwargs, {'status':'Sensor retry'})
        self.assertGreater(run.button.poll.call_count, 100)

    def test_slow_upload_never_causes_sensor_reads_closer_than_two_seconds(self):
        run = self.run_station(wifi=True, latency=3000, duration=11000)
        self.assertTrue(all(b-a >= 2000 for a,b in zip(run.measured_at,run.measured_at[1:])))

    def test_failed_oled_does_not_prevent_weather_uploads(self):
        run = self.run_station(wifi=True, oled_failure=True)
        self.assertEqual(len(run.uploads_at), 2)


class BootTests(unittest.TestCase):
    def run_boot(self, saved=None, connection=False, setup_results=(True,)):
        button = Mock(pressed=False, click_count=0, setup_requested=False)
        def poll():
            button.setup_requested = True
            return True
        button.poll.side_effect = poll
        oled = Mock()
        loader = Mock(side_effect=[saved or (None,None), ('home','secret')])
        connector = Mock(return_value=connection)
        setup = Mock(side_effect=setup_results)
        weather = Mock(side_effect=StopStation)
        clock = Clock()
        with patch.dict(sys.modules, {
            'machine':Mock(), 'utime':clock, 'network':Mock(), 'weather_display':oled,
            'button':types.SimpleNamespace(Button=Mock(return_value=button)),
            'conn':types.SimpleNamespace(connect_to_wifi=connector,load_wifi_credentials=loader,
                                         remove_wifi_credentials=Mock()),
            'new_1':types.SimpleNamespace(run_setup=setup),
            'temp_1':types.SimpleNamespace(main=weather),
        }), patch('builtins.print'):
            module=load_module('boot_test','main.py')
            # Importing modules cannot start a blocking station loop.
            weather.assert_not_called()
            setup.assert_not_called()
            with self.assertRaises(StopStation):
                module.main()
        return connector,setup,weather

    def test_unconfigured_boot_enters_setup_only_after_button_request(self):
        connector,setup,weather=self.run_boot()
        connector.assert_not_called()
        setup.assert_called_once()
        self.assertEqual(weather.call_args.args[2:],('home','secret'))

    def test_saved_wifi_failure_starts_local_monitoring_with_recovery(self):
        connector,setup,weather=self.run_boot(('home','secret'),False)
        connector.assert_called_once()
        setup.assert_not_called()
        self.assertEqual(weather.call_args.args[2:],('home','secret'))

    def test_failed_portal_can_be_opened_again(self):
        _,setup,_=self.run_boot(setup_results=(False,True))
        self.assertEqual(setup.call_count,2)


if __name__ == '__main__':
    unittest.main()
