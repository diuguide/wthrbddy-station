"""Credential storage and bounded, cancellable WiFi connection attempts."""

import network
import utime
import json
import os
from config import CREDENTIALS_FILE


def validate_credentials(ssid, password):
    if (not isinstance(ssid, str) or not 1 <= len(ssid.encode()) <= 32 or
            not isinstance(password, str) or len(password.encode()) > 64):
        raise ValueError('Enter a WiFi name (1-32 bytes) and a password up to 64 bytes.')
    return ssid, password


def load_wifi_credentials():
    try:
        with open(CREDENTIALS_FILE, 'r') as file:
            data = json.load(file)
        if not isinstance(data, dict):
            raise ValueError('Invalid settings')
        return validate_credentials(data.get('ssid'), data.get('password', ''))
    except (OSError, ValueError, TypeError):
        return None, None


def save_wifi_credentials(ssid, password):
    """Replace the working settings only after the new file is fully written."""
    validate_credentials(ssid, password)
    temporary = CREDENTIALS_FILE + '.tmp'
    try:
        with open(temporary, 'w') as file:
            json.dump({'ssid': ssid, 'password': password}, file)
            file.flush()
        os.rename(temporary, CREDENTIALS_FILE)
    finally:
        try:
            os.remove(temporary)
        except OSError:
            pass
    print('WiFi settings saved.')


def remove_wifi_credentials():
    for path in (CREDENTIALS_FILE, CREDENTIALS_FILE + '.tmp'):
        try:
            os.remove(path)
        except OSError as error:
            if error.args[0] != 2:  # Missing settings are already cleared.
                raise


def connect_to_wifi(ssid, password, max_attempts=10, delay=2, progress=None, service=None):
    """Poll the real radio state; service buttons during each wait."""
    def report(*lines):
        print(*lines)
        if progress:
            progress(*lines)

    wlan = network.WLAN(network.STA_IF)
    try:
        validate_credentials(ssid, password)
        wlan.active(True)
        wlan.disconnect()
        report('Connecting WiFi', ssid)
        wlan.connect(ssid, password)
        failures = (
            (getattr(network, 'STAT_WRONG_PASSWORD', -3), 'Wrong password'),
            (getattr(network, 'STAT_NO_AP_FOUND', -2), 'Network not found'),
            (getattr(network, 'STAT_CONNECT_FAIL', -1), 'WiFi failed'),
        )
        for attempt in range(max_attempts + 1):
            if service and service():
                report('Opening setup')
                break
            if wlan.isconnected():
                report('WiFi connected', wlan.ifconfig()[0])
                return True
            status = wlan.status()
            failure = None
            for code, text in failures:
                if status == code:
                    failure = text
                    break
            if failure:
                report(failure, 'Check home WiFi', 'and try again')
                break
            if attempt == max_attempts:
                report('WiFi timed out', 'Check home WiFi', 'and try again')
                break
            state = 'Waiting for IP' if status == 2 else 'Joining network'
            report('Connecting WiFi', ssid, state, 'Check %d/%d' % (attempt + 1, max_attempts))
            if service:
                until = utime.ticks_add(utime.ticks_ms(), int(delay * 1000))
                while utime.ticks_diff(until, utime.ticks_ms()) > 0:
                    if service():
                        break
                    utime.sleep_ms(50)
            else:
                utime.sleep(delay)
    except Exception as error:
        print('WiFi error:', error)
        report('WiFi error', 'Please try again')
    try:
        wlan.disconnect()
    except OSError:
        pass
    return False
