"""Optional OLED output; failures must never stop the weather station."""

_display = None
_wlan = None
_initialized = False


def initialize():
    """Scan and initialize once per boot. Return False if OLED is unavailable."""
    global _display, _wlan, _initialized
    if _initialized:
        return _display is not None
    _initialized = True

    try:
        import machine
        import network

        # GP1 = physical pin 2 (SCL); GP0 = physical pin 1 (SDA).
        # The timeout bounds failed transfers, including a stuck bus.
        i2c = machine.I2C(0, scl=machine.Pin(1), sda=machine.Pin(0),
                          freq=400000, timeout=50000)
        addresses = i2c.scan()
        print("OLED I2C scan:", [hex(address) for address in addresses])
        if 0x3C not in addresses:
            print("OLED not found at 0x3C; continuing without display.")
            return False

        from ssd1306 import SSD1306_I2C

        _display = SSD1306_I2C(128, 64, i2c, addr=0x3C)
        _wlan = network.WLAN(network.STA_IF)
        return update()
    except Exception as error:
        _disable(error)
        return False


def _disable(error):
    global _display, _wlan
    _display = None
    _wlan = None
    print("OLED disabled until restart:", error)


def update(temperature_f=None, humidity=None):
    """Render existing readings and station WiFi status, with no sensor reads."""
    if _display is None:
        return False

    try:
        _display.fill(0)
        _display.text("WEATHER STATION", 4, 0)
        _display.hline(0, 11, 128, 1)
        if temperature_f is None:
            _display.text("Temp:  --.- F", 0, 16)
            _display.text("Temp:  --.- C", 0, 28)
        else:
            temperature_c = (temperature_f - 32) * 5 / 9
            _display.text("Temp: %5.1f F" % temperature_f, 0, 16)
            _display.text("Temp: %5.1f C" % temperature_c, 0, 28)
        humidity_text = "Hum:   --.- %" if humidity is None else "Hum:  %5.1f %%" % humidity
        _display.text(humidity_text, 0, 40)
        status = "Connected" if _wlan.isconnected() else "Offline"
        _display.text("WiFi: " + status, 0, 56)
        _display.show()
        return True
    except Exception as error:
        # Do not retry the bus or enter the station's ten-second error sleep.
        _disable(error)
        return False
