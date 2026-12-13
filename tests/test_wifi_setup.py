"""Exercise provisioning with fake radio, sockets, clock and OLED."""

import json
import sys
import types
import unittest
from unittest.mock import Mock, patch

from test_weather_display import load_module


class WifiTests(unittest.TestCase):
    def setUp(self):
        self.config = load_module('config_test', 'config.py')
        self.wlan = Mock()
        self.wlan.ifconfig.return_value = ('192.168.1.20', '', '', '')
        self.wlan.isconnected.return_value = False
        self.network = types.SimpleNamespace(
            STA_IF=0, AP_IF=1, WLAN=Mock(return_value=self.wlan),
            STAT_WRONG_PASSWORD=-3, STAT_NO_AP_FOUND=-2, STAT_CONNECT_FAIL=-1)
        self.clock = types.SimpleNamespace(sleep=Mock(), ticks_ms=lambda: 0,
                                           ticks_add=lambda a,b:a+b, ticks_diff=lambda a,b:a-b)
        self.addCleanup(patch.stopall)
        patch.dict(sys.modules, {
            'config': self.config, 'network': self.network, 'utime': self.clock,
        }).start()
        patch('builtins.print').start()
        self.conn = load_module('conn_test', 'conn.py')
        self.progress = Mock()

    def test_success_requires_ip_and_reports_real_address(self):
        self.wlan.isconnected.side_effect = [False, False, True]
        self.wlan.status.side_effect = [1, 2]
        self.assertTrue(self.conn.connect_to_wifi('home', 'secret', progress=self.progress))
        self.assertEqual(self.clock.sleep.call_count, 2)
        self.assertIn(('Connecting WiFi', 'home', 'Waiting for IP', 'Check 2/10'),
                      [c.args for c in self.progress.call_args_list])
        self.assertEqual(self.progress.call_args.args, ('WiFi connected', '192.168.1.20'))

    def test_radio_errors_report_reason_and_stop_background_attempt(self):
        for status, reason in [(-3, 'Wrong password'), (-2, 'Network not found'),
                               (-1, 'WiFi failed')]:
            with self.subTest(status=status):
                self.wlan.reset_mock()
                self.wlan.status.return_value = status
                self.assertFalse(self.conn.connect_to_wifi('home', 'secret', progress=self.progress))
                self.assertEqual(self.progress.call_args.args[0], reason)
                self.assertEqual(self.wlan.disconnect.call_count, 2)
                self.clock.sleep.assert_not_called()

    def test_timeout_does_not_claim_success_from_status_alone(self):
        self.wlan.status.return_value = 3
        self.assertFalse(self.conn.connect_to_wifi(
            'home', 'secret', max_attempts=2, progress=self.progress))
        self.assertEqual(self.clock.sleep.call_count, 2)
        self.assertEqual(self.progress.call_args.args[0], 'WiFi timed out')
        self.assertFalse(any(c.args[0] == 'WiFi connected' for c in self.progress.call_args_list))
        self.assertEqual(self.wlan.disconnect.call_count, 2)

    def test_success_after_last_wait_and_open_network(self):
        self.wlan.isconnected.side_effect = [False, True]
        self.wlan.status.return_value = 1
        self.assertTrue(self.conn.connect_to_wifi('open', '', max_attempts=1))
        self.wlan.connect.assert_called_once_with('open', '')

    def test_driver_exception_returns_failure(self):
        self.wlan.connect.side_effect = OSError('radio failed')
        self.assertFalse(self.conn.connect_to_wifi('home', 'secret', progress=self.progress))
        self.assertEqual(self.progress.call_args.args[0], 'WiFi error')

    def test_button_can_cancel_connection_without_waiting_for_timeout(self):
        self.wlan.status.return_value = 1
        self.assertFalse(self.conn.connect_to_wifi('home', 'secret', progress=self.progress,
                                                  service=Mock(return_value=True)))
        self.clock.sleep.assert_not_called()
        self.assertEqual(self.progress.call_args.args[0], 'Opening setup')

    def test_existing_connection_does_not_skip_checking_new_password(self):
        self.wlan.isconnected.return_value = True
        self.assertTrue(self.conn.connect_to_wifi('home', 'new password'))
        self.wlan.connect.assert_called_once_with('home', 'new password')


class Client:
    def __init__(self, packets, fail_send=False):
        self.packets = list(packets)
        self.sent = b''
        self.closed = False
        self.fail_send = fail_send
        self.timeout = None

    def recv(self, size):
        if not self.packets:
            return b''
        packet = self.packets.pop(0)
        if len(packet) > size:
            self.packets.insert(0, packet[size:])
        return packet[:size]

    def sendall(self, data):
        if self.fail_send:
            raise OSError('Phone left setup WiFi')
        self.sent += data

    def settimeout(self, timeout):
        self.timeout = timeout

    def close(self):
        self.closed = True


def post(data):
    body = json.dumps(data).encode()
    return (b'POST /wifi HTTP/1.1\r\ncontent-length: ' + str(len(body)).encode()
            + b'\r\n\r\n' + body)


class PortalTests(unittest.TestCase):
    def setUp(self):
        self.config = load_module('config_test', 'config.py')
        self.ap = Mock()
        self.ap.active.return_value = True
        self.ap.ifconfig.return_value = ('192.168.4.1', '', '', '')
        self.network = types.SimpleNamespace(AP_IF=1, WLAN=Mock(return_value=self.ap))
        self.server = Mock()
        self.socket = types.SimpleNamespace(
            socket=Mock(return_value=self.server),
            getaddrinfo=Mock(return_value=[(0, 0, 0, '', ('0.0.0.0', 80))]))
        self.clock = types.SimpleNamespace(sleep=Mock(), ticks_ms=lambda: 0,
                                           ticks_add=lambda a,b:a+b, ticks_diff=lambda a,b:a-b)
        self.connect = Mock(return_value=True)
        self.save = Mock()
        self.progress = Mock()
        self.addCleanup(patch.stopall)
        with patch.dict(sys.modules, {'config': self.config, 'network': self.network, 'utime': self.clock}):
            validator = load_module('conn_validation_test', 'conn.py').validate_credentials
        patch.dict(sys.modules, {
            'config': self.config, 'network': self.network, 'time': self.clock, 'utime': self.clock,
            'socket': self.socket, 'utime': self.clock,
            'conn': types.SimpleNamespace(connect_to_wifi=self.connect,
                                         save_wifi_credentials=self.save,
                                         validate_credentials=validator),
        }).start()
        patch('builtins.print').start()
        self.portal = load_module('portal_test', 'new_1.py')

    def run_portal(self, clients):
        self.server.accept.side_effect = [(c, ('phone', 123)) for c in clients]
        return self.portal.run_setup(self.progress)

    def test_packed_and_fragmented_requests_preserve_body(self):
        request = post({'ssid': 'home', 'password': 'secret'})
        for packets in ([request], [request[:17], request[17:61], request[61:]]):
            with self.subTest(packets=len(packets)):
                method, path, body = self.portal.read_request(Client(packets))
                self.assertEqual((method, path), ('POST', '/wifi'))
                self.assertEqual(json.loads(body), {'ssid': 'home', 'password': 'secret'})

    def test_incomplete_and_oversized_requests_rejected(self):
        for packets in ([b'GET / HTTP/1.1'], [b'x' * 4097],
                        [b'POST /wifi HTTP/1.1\r\nContent-Length: 1025\r\n\r\n'],
                        [b'POST /wifi HTTP/1.1\r\nContent-Length: 10\r\n\r\nx']):
            with self.subTest(packets=packets[:1]):
                with self.assertRaises(ValueError):
                    self.portal.read_request(Client(packets))

    def test_phone_flow_prompts_only_after_server_ready_and_actual_request(self):
        page = Client([b'GET / HTTP/1.1\r\n\r\n'])
        submit = Client([post({'ssid': 'home', 'password': 'secret'})])
        self.assertTrue(self.run_portal([page, submit]))
        self.connect.assert_called_once()
        self.save.assert_called_once_with('home', 'secret')
        self.assertIn(b'200 OK', page.sent)
        self.assertIn(b'e.preventDefault()', page.sent)
        self.assertIn(b'WiFi connected and saved!', submit.sent)
        messages = [c.args for c in self.progress.call_args_list]
        self.assertIn(('Join on iPhone:', self.config.AP_SSID, 'Key:' + self.config.AP_PASSWORD,
                       'Open Safari:', 'http://', '192.168.4.1/'), messages)
        self.assertIn(('In Safari open:', 'http://', '192.168.4.1/',
                       'Enter home WiFi', 'SSID + password', 'Tap Connect'), messages)
        self.assertLess([m[0] for m in messages].index('Details received'),
                        [m[0] for m in messages].index('Settings saved'))
        self.assertEqual(self.ap.active.call_args.args, (False,))
        self.assertTrue(all(c.closed for c in (page, submit)))
        self.server.close.assert_called_once()

    def test_failed_credentials_allow_retry_and_only_success_is_saved(self):
        def connect(ssid, password, progress):
            if password == 'bad':
                progress('Wrong password', 'Check home WiFi')
                return False
            progress('WiFi connected', '192.168.1.20')
            return True

        self.connect.side_effect = connect
        bad = Client([post({'ssid': 'home', 'password': 'bad'})])
        good = Client([post({'ssid': 'home', 'password': 'good'})])
        self.assertTrue(self.run_portal([bad, good]))
        self.assertEqual(self.connect.call_count, 2)
        self.save.assert_called_once_with('home', 'good')
        self.assertIn(b'400 Bad Request', bad.sent)
        self.assertIn(b'Wrong password', bad.sent)
        self.assertNotIn(b'success', bad.sent)
        self.assertIn(('Wrong password', 'Retry on phone', 'Check SSID/key',
                       'Safari: http://', '192.168.4.1/'),
                      [c.args for c in self.progress.call_args_list])

    def test_invalid_and_save_failed_submissions_can_retry(self):
        self.save.side_effect = [OSError('flash full'), None]
        invalid = Client([post({'ssid': '', 'password': 'bad'})])
        save_failed = Client([post({'ssid': 'home', 'password': 'valid'})])
        good = Client([post({'ssid': 'home', 'password': 'valid'})])
        self.assertTrue(self.run_portal([invalid, save_failed, good]))
        self.assertEqual(self.connect.call_count, 2)
        self.assertIn(b'400 Bad Request', invalid.sent)
        self.assertIn(b'400 Bad Request', save_failed.sent)
        self.assertIn(b'200 OK', good.sent)

    def test_success_survives_phone_disconnect_before_response(self):
        client = Client([post({'ssid': 'home', 'password': ''})], fail_send=True)
        self.assertTrue(self.run_portal([client]))
        self.save.assert_called_once_with('home', '')
        self.assertEqual(self.progress.call_args.args[0], 'Settings saved')

    def test_ap_timeout_is_bounded_and_retry_is_offered(self):
        self.ap.active.return_value = False
        self.assertFalse(self.run_portal([]))
        self.assertEqual(self.clock.sleep.call_count, 10)
        self.assertEqual(self.progress.call_args.args, ('Setup unavailable', 'Click 5x to retry'))
        self.socket.socket.assert_not_called()

    def test_ambiguous_lengths_and_chunked_requests_are_rejected(self):
        for headers in (b'Content-Length: 1\r\nContent-Length: 1',
                        b'Transfer-Encoding: chunked', b'X-Test: no length'):
            with self.subTest(headers=headers):
                with self.assertRaises(ValueError):
                    self.portal.read_request(Client([b'POST /wifi HTTP/1.1\r\n'+headers+b'\r\n\r\nx']))

    def test_slow_request_has_a_total_deadline(self):
        from test_reliability import Clock
        clock=Clock()
        client=Client([b'GET / ', b'HTTP/1.1', b'\r\n\r\n'])
        original=client.recv
        def receive(size):
            clock.sleep_ms(6000)
            return original(size)
        client.recv=receive
        self.portal.utime=clock
        with self.assertRaises(OSError):
            self.portal.read_request(client)

    def test_cleanup_errors_do_not_negate_a_saved_connection(self):
        client=Client([post({'ssid':'home','password':'good'})])
        client.close=Mock(side_effect=OSError('Closed'))
        self.server.close.side_effect=OSError('Closed')
        self.assertTrue(self.run_portal([client]))
        self.save.assert_called_once_with('home','good')

    def test_non_object_json_can_retry_and_is_not_saved(self):
        bad=Client([post(['home','secret'])])
        good=Client([post({'ssid':'home','password':'good'})])
        self.assertTrue(self.run_portal([bad,good]))
        self.assertIn(b'400 Bad Request',bad.sent)
        self.save.assert_called_once_with('home','good')


if __name__ == '__main__':
    unittest.main()
