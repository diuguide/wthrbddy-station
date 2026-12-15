"""Read locally even when offline; retry network work without long idle sleeps."""

import utime
import network
import urequests
from conn import connect_to_wifi
from weather_sensor import create_sensor
from config import (MAX_TEMPERATURE_C, BASE_URL, STATION_ID, SAMPLE_INTERVAL_MS,
                    UPLOAD_INTERVAL_MS, UPLOAD_RETRY_MS, MAX_UPLOAD_RETRY_MS,
                    WIFI_RETRY_MS, HTTP_TIMEOUT)


def upload_sample(temperature, humidity):
    url = '{}{:.1f}-{:.1f}-{}'.format(BASE_URL, temperature, humidity, STATION_ID)
    response = urequests.get(url, timeout=HTTP_TIMEOUT)
    try:
        if not 200 <= response.status_code < 300:
            raise OSError('Upload HTTP %d' % response.status_code)
        # Do not allocate/read an unbounded response body just for logging.
        print('Weather uploaded:', response.status_code)
    finally:
        response.close()


def main(oled=None, button=None, ssid=None, password=None):
    if button is None:
        # Direct execution follows the same setup/reset behavior as main.py.
        from main import make_button
        button = make_button(oled)
    sensor = None
    wlan = network.WLAN(network.STA_IF)
    temperature = humidity = None
    sample_valid = False
    upload_ok = True
    next_sample = next_upload = next_wifi = utime.ticks_ms()
    retry_ms = UPLOAD_RETRY_MS
    previous_frame = None

    def render():
        nonlocal previous_frame
        if button.pressed or button.click_count:
            return
        title = ('Sensor retry' if not sample_valid else
                 'WiFi offline' if not wlan.isconnected() else
                 'Upload retry' if not upload_ok else None)
        # I2C sensors resolve much smaller changes than the OLED can show.
        # Compare the displayed precision to avoid identical framebuffer writes.
        frame = (None if temperature is None else '%.1f' % temperature,
                 None if humidity is None else '%.1f' % humidity, title)
        if oled is not None and frame != previous_frame:
            oled.update(temperature, humidity, status=title)
        previous_frame = frame

    while True:
        if button.poll():
            return
        now = utime.ticks_ms()
        if utime.ticks_diff(now, next_sample) >= 0:
            try:
                if sensor is None:
                    sensor = create_sensor()
                sensor.measure()
                celsius = sensor.temperature()
                humidity = sensor.humidity()
                if not (-40 <= celsius <= MAX_TEMPERATURE_C and 0 <= humidity <= 100):
                    raise ValueError('Sensor reading out of range')
                temperature = celsius * 9 / 5 + 32
                sample_valid = True
                print('Temperature:', temperature, 'F; humidity:', humidity, '%')
            except Exception as error:
                print('Sensor error:', error)
                temperature = humidity = None
                sample_valid = False
            next_sample = utime.ticks_add(utime.ticks_ms(), SAMPLE_INTERVAL_MS)
        render()
        interacting = button.pressed or button.click_count
        if not interacting and not wlan.isconnected() and ssid and utime.ticks_diff(now, next_wifi) >= 0:
            # A short attempt; button polling can cancel it for setup/reset.
            connect_to_wifi(ssid, password, max_attempts=5, delay=1, service=button.poll)
            next_wifi = utime.ticks_add(utime.ticks_ms(), WIFI_RETRY_MS)
            previous_frame = None
            # Reconnection can outlast the sample interval. Service the button
            # and take any overdue measurement before uploading again.
            continue
        if button.poll():
            return
        interacting = button.pressed or button.click_count
        now = utime.ticks_ms()
        if not interacting and sample_valid and wlan.isconnected() and utime.ticks_diff(now, next_upload) >= 0:
            try:
                upload_sample(temperature, humidity)
                upload_ok = True
                retry_ms = UPLOAD_RETRY_MS
                next_upload = utime.ticks_add(utime.ticks_ms(), UPLOAD_INTERVAL_MS)
            except Exception as error:
                print('Upload failed:', error)
                upload_ok = False
                next_upload = utime.ticks_add(utime.ticks_ms(), retry_ms)
                retry_ms = min(retry_ms * 2, MAX_UPLOAD_RETRY_MS)
        render()
        # Clear a hold/click prompt after release, even if readings are unchanged.
        if button.pressed or button.click_count:
            previous_frame = None
        utime.sleep_ms(50)


if __name__ == '__main__':
    from main import main as run_station
    run_station()
