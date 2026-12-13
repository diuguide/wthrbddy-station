import network
import utime
import json
from config import CREDENTIALS_FILE


def save_wifi_credentials(ssid, password):
    """Save credentials only after a successful connection."""
    with open(CREDENTIALS_FILE, 'w') as f:
        json.dump({'ssid': ssid, 'password': password}, f)
    print("WiFi credentials saved to file.")


def connect_to_wifi(ssid, password, max_attempts=10, delay=2, progress=None):
    """Connect with bounded polling and optional, actual-state OLED updates."""
    def report(*lines):
        print(*lines)
        if progress is not None:
            progress(*lines)

    wlan = network.WLAN(network.STA_IF)
    try:
        wlan.active(True)
        # Stop a previous timed-out attempt before trying new credentials.
        wlan.disconnect()
        report("Connecting WiFi", ssid)
        wlan.connect(ssid, password)
        failures = (
            (getattr(network, 'STAT_WRONG_PASSWORD', -3), "Wrong password"),
            (getattr(network, 'STAT_NO_AP_FOUND', -2), "Network not found"),
            (getattr(network, 'STAT_CONNECT_FAIL', -1), "WiFi failed"),
        )
        # Include a final check after the last wait so late success is accepted.
        for attempt in range(max_attempts + 1):
            if wlan.isconnected():
                report("WiFi connected", wlan.ifconfig()[0])
                return True
            status = wlan.status()
            for code, message in failures:
                if status == code:
                    report(message, "Check home WiFi", "and try again")
                    wlan.disconnect()
                    return False
            if attempt == max_attempts:
                break
            report("Connecting WiFi", ssid, "Waiting for IP" if status == 2
                   else "Joining network", "Check %d/%d" % (attempt + 1, max_attempts))
            utime.sleep(delay)
        report("WiFi timed out", "Check home WiFi", "and try again")
    except Exception as error:
        print("WiFi error:", error)
        report("WiFi error", "Please try again")
    # Pico W can otherwise keep retrying indefinitely in the background.
    try:
        wlan.disconnect()
    except Exception:
        pass
    return False
