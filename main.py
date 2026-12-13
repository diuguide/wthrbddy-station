"""Station entry point: five clicks open setup; a ten-second hold clears WiFi."""

import machine
import utime
import network
from button import Button
from conn import connect_to_wifi, load_wifi_credentials, remove_wifi_credentials


def make_button(oled):
    def show(*lines):
        if oled is not None:
            oled.message(*lines)

    def clicked(count):
        if count:
            show('WiFi setup', 'Button: %d/5' % count, 'Keep clicking')
        else:
            show('Click button 5x', 'to open setup')

    def held(seconds):
        show('Reset WiFi?', 'Hold button 10s', '%d/10 seconds' % seconds, 'Release to cancel')

    def reset():
        try:
            remove_wifi_credentials()
        except OSError as error:
            print('Cannot clear WiFi:', error)
            show('Could not reset', 'Release button', 'and try again')
            return
        show('WiFi cleared', 'Restarting')
        machine.reset()

    return Button(on_click=clicked, on_hold=held, on_reset=reset)


def main():
    try:
        import weather_display as oled
        oled.initialize()
    except Exception as error:
        oled = None
        print('OLED unavailable:', error)

    def show(*lines):
        if oled is not None:
            oled.message(*lines)

    button = make_button(oled)
    network.WLAN(network.AP_IF).active(False)
    show('Starting station', 'Loading settings')
    ssid, password = load_wifi_credentials()
    if ssid:
        def wifi_progress(*lines):
            if not button.pressed and not button.click_count:
                show(*lines)
        connect_to_wifi(ssid, password, progress=wifi_progress, service=button.poll)
    while True:
        if ssid and not button.setup_requested:
            from temp_1 import main as run_weather
            run_weather(oled, button, ssid, password)
        if not button.setup_requested:
            show('WiFi setup', 'Click button 5x', 'to open setup')
            print('Listening for button....')
            while not button.poll():
                utime.sleep_ms(50)
        button.setup_requested = False
        button.click_count = 0
        show('Starting setup')
        from new_1 import run_setup
        if run_setup(progress=show):
            ssid, password = load_wifi_credentials()
        # On failure, retain the old settings and resume monitoring/recovery.


if __name__ == '__main__':
    main()
